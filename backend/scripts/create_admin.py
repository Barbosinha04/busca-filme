"""Cria (ou redefine a senha de) uma conta de ADMINISTRADOR.

Nao existe cadastro publico no site: contas so podem ser criadas por aqui,
por quem tem acesso ao servidor.

Uso (dentro de backend/):  .venv\\Scripts\\python -m scripts.create_admin
                           .venv\\Scripts\\python -m scripts.create_admin --username admin
A senha e pedida sem aparecer na tela (ou via variavel ADMIN_PASSWORD) e
guardada apenas como hash bcrypt.
"""

import argparse
import getpass
import os
import re
import sys

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password, validate_password_strength


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", default=None)
    args = ap.parse_args()

    username = (args.username or input("Usuario admin: ")).strip().lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,50}", username):
        sys.exit("Usuario invalido: use 3-50 caracteres (letras, numeros, _ . -).")

    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Senha: ")
        if password != getpass.getpass("Confirme a senha: "):
            sys.exit("As senhas nao conferem.")
    try:
        validate_password_strength(password)
    except ValueError as e:
        sys.exit(str(e))

    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.username == username))
        if user:
            user.password_hash = hash_password(password)
            user.is_admin = True
            user.is_active = True
            user.failed_attempts = 0
            user.locked_until = None
            user.token_version += 1
            msg = f"Senha do admin '{username}' redefinida."
        else:
            db.add(User(username=username, password_hash=hash_password(password), is_admin=True))
            msg = f"Admin '{username}' criado."
        db.commit()
        print(msg)
    finally:
        db.close()


if __name__ == "__main__":
    main()
