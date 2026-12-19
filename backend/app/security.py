"""Seguranca: hash de senha, tokens JWT, autenticacao e autorizacao de admin.

- Senhas: SHA-256 (para aceitar senhas longas) + bcrypt com salt e custo 12.
  Nunca guardamos a senha, apenas o hash.
- Sessao: JWT assinado (HS256) guardado em cookie HttpOnly + SameSite=Strict,
  inacessivel a JavaScript (protege contra roubo por XSS).
- token_version no usuario: trocar a senha ou sair invalida todos os tokens antigos.
- Bloqueio de conta apos N tentativas erradas + limite de tentativas por IP.
"""

import base64
import hashlib
import re
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import AuditLog, User

BCRYPT_ROUNDS = 12


def _prehash(password: str) -> bytes:
    # bcrypt so usa 72 bytes; o SHA-256 em base64 (44 bytes) evita truncamento silencioso
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), password_hash.encode())
    except ValueError:
        return False


# Hash ficticio: usado quando o usuario nao existe, para o tempo de resposta
# ser igual e nao revelar quais usuarios existem.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def verify_dummy() -> None:
    verify_password("x", _DUMMY_HASH)


def validate_password_strength(password: str) -> None:
    problems = []
    if len(password) < 10:
        problems.append("ter pelo menos 10 caracteres")
    if len(password) > 256:
        problems.append("ter no maximo 256 caracteres")
    if not re.search(r"[a-z]", password):
        problems.append("ter letra minuscula")
    if not re.search(r"[A-Z]", password):
        problems.append("ter letra maiuscula")
    if not re.search(r"\d", password):
        problems.append("ter numero")
    if not re.search(r"[^A-Za-z0-9]", password):
        problems.append("ter simbolo")
    if problems:
        raise ValueError("A senha precisa " + ", ".join(problems) + ".")


# ---------------------------------------------------------------- JWT
def create_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "ver": user.token_version,
        "adm": user.is_admin,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _decode(token: str) -> dict:
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "ver"]},
    )


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Nao autenticado.")
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise unauthorized
    try:
        payload = _decode(token)
    except jwt.PyJWTError:
        raise unauthorized
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active or user.token_version != payload["ver"]:
        raise unauthorized
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Apenas administradores podem fazer isso.")
    return user


# ---------------------------------------------------------------- Rate limit por IP
class RateLimiter:
    def __init__(self, max_hits: int, window_seconds: int):
        self.max_hits = max_hits
        self.window = window_seconds
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            if len(self.hits) > 10_000:  # esquece IPs antigos para a memoria nao crescer sem limite
                for k in [k for k, v in self.hits.items() if not v or now - v[-1] > self.window]:
                    del self.hits[k]
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.max_hits:
                retry = int(self.window - (now - q[0])) + 1
                raise HTTPException(
                    status.HTTP_429_TOO_MANY_REQUESTS,
                    f"Muitas tentativas. Tente novamente em {retry}s.",
                    headers={"Retry-After": str(retry)},
                )
            q.append(now)


login_limiter = RateLimiter(max_hits=10, window_seconds=300)


def client_ip(request: Request) -> str:
    if settings.serverless and (ip := request.headers.get("x-real-ip")):
        return ip  # a Vercel sempre sobrescreve este cabecalho: o visitante nao consegue forjar
    return request.client.host if request.client else "unknown"


def audit(db: Session, user: User, action: str, request: Request, movie_id: int | None = None, **details):
    db.add(
        AuditLog(
            user_id=user.id,
            username=user.username,
            action=action,
            movie_id=movie_id,
            details=details,
            ip=client_ip(request),
        )
    )
