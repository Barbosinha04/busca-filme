"""Cria (ou troca a senha de) um administrador do site publicado na Vercel. Rode com o Python do venv.

  python deploy/vercel/criar_admin.py --username SEU_USUARIO

Le a conexao do banco na sua conta da Vercel (precisa de "vercel login") e nao deixa o segredo salvo no PC.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent


def main():
    npx = shutil.which("npx") or sys.exit("npx nao encontrado (instale o Node.js).")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "prod.env"
        r = subprocess.run([npx, "--yes", "vercel@69.5.1", "env", "pull", str(f), "--environment", "production", "--yes"],
                           cwd=HERE / "pacote", stdin=subprocess.DEVNULL, capture_output=True)  # fmt: skip
        if r.returncode or not f.exists():
            sys.exit("Nao consegui ler a conexao. Rode: npx vercel login")
        url = dotenv_values(f).get("DATABASE_URL_UNPOOLED") or sys.exit("DATABASE_URL_UNPOOLED nao encontrada.")
    env = {**os.environ, "DATABASE_URL": url}
    sys.exit(subprocess.run([sys.executable, "-m", "scripts.create_admin", *sys.argv[1:]],
                            cwd=HERE.parent.parent / "backend", env=env).returncode)  # fmt: skip


if __name__ == "__main__":
    main()
