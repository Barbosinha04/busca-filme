from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas import ChangePasswordIn, LoginIn, UserOut
from ..security import (
    audit,
    client_ip,
    create_token,
    get_current_user,
    hash_password,
    login_limiter,
    validate_password_strength,
    verify_dummy,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["autenticacao"])

INVALID = "Usuario ou senha invalidos."


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.cookie_name,
        token,
        max_age=settings.jwt_expire_minutes * 60,
        httponly=True,  # JavaScript nao consegue ler o token
        secure=settings.cookie_secure,  # so trafega via HTTPS em producao
        samesite="strict",  # nao e enviado por outros sites (anti-CSRF)
        path="/",
    )


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    login_limiter.check(client_ip(request))

    user = db.scalar(select(User).where(User.username == data.username.strip().lower()))
    now = datetime.now(timezone.utc)

    if not user or not user.is_active:
        verify_dummy()  # mesmo tempo de resposta: nao revela se o usuario existe
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID)

    if user.locked_until and user.locked_until > now:
        mins = int((user.locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(status.HTTP_423_LOCKED, f"Conta bloqueada por tentativas erradas. Tente em {mins} min.")

    if not verify_password(data.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            user.failed_attempts = 0
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID)

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login = now
    audit(db, user, "login", request)
    db.commit()
    _set_cookie(response, create_token(user))
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, request: Request, db: Session = Depends(get_db)):
    # Se houver sessao valida, invalida todos os tokens dela no servidor
    try:
        user = get_current_user(request, db)
        user.token_version += 1
        db.commit()
    except HTTPException:
        pass
    response.delete_cookie(settings.cookie_name, path="/")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/change-password", status_code=204)
def change_password(
    data: ChangePasswordIn,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Senha atual incorreta.")
    try:
        validate_password_strength(data.new_password)
    except ValueError as e:
        raise HTTPException(422, str(e))
    user.password_hash = hash_password(data.new_password)
    user.token_version += 1  # derruba as outras sessoes
    audit(db, user, "change_password", request)
    db.commit()
    _set_cookie(response, create_token(user))
