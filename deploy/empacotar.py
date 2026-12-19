"""Gera deploy/pacote/busca_filme.tar para enviar ao servidor (rodar no PC, com o Python do venv).

  python deploy/empacotar.py               # codigo + banco + imagens (primeira publicacao)
  python deploy/empacotar.py --so-codigo   # atualizacoes

Nao inclui .env nem as contas e o historico locais: o admin do site e criado no servidor.
"""

import argparse
import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
SKIP = {"node_modules", "__pycache__", ".venv", "dist", "media", "pacote", "cache", "data", ".git"}


def pg_dump_path() -> str:
    found = shutil.which("pg_dump")
    if found:
        return found
    options = sorted(Path("C:/Program Files/PostgreSQL").glob("*/bin/pg_dump.exe"), key=lambda p: int(p.parts[-3]))
    if not options:
        sys.exit("pg_dump nao encontrado.")
    return str(options[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--so-codigo", action="store_true")
    args = ap.parse_args()
    out = ROOT / "deploy" / "pacote"
    out.mkdir(exist_ok=True)

    with tarfile.open(out / "busca_filme.tar", "w") as tar:

        def add(path: Path, name: str):
            tar.add(path, f"busca_filme/{name}")

        for p in sorted(ROOT.rglob("*")):
            rel = p.relative_to(ROOT)
            if not p.is_file() or SKIP & set(rel.parts) or p.name == ".env":
                continue
            data = p.read_bytes()
            if p.suffix in (".sh", ".yaml") or p.name in ("Caddyfile", "Dockerfile"):
                data = data.replace(b"\r\n", b"\n")  # Linux nao aceita fim de linha do Windows
            info = tarfile.TarInfo(f"busca_filme/{rel.as_posix()}")
            info.size, info.mtime = len(data), int(p.stat().st_mtime)
            info.mode = 0o755 if p.suffix == ".sh" else 0o644
            tar.addfile(info, io.BytesIO(data))

        if not args.so_codigo:
            from sqlalchemy import make_url

            from app.config import MEDIA_DIR, settings

            u = make_url(settings.database_url)
            dump, media = out / "banco.dump", out / "media.tar"
            subprocess.run(
                [pg_dump_path(), "-h", u.host, "-p", str(u.port or 5432), "-U", u.username, "-d", u.database, "-Fc",
                 "--no-owner", "--no-privileges", "--exclude-table-data=users", "--exclude-table-data=audit_log",
                 "-f", str(dump)],
                env={**os.environ, "PGPASSWORD": u.password or ""}, check=True,
            )  # fmt: skip
            with tarfile.open(media, "w") as m:
                for d in ("posters", "backdrops"):
                    for f in sorted((MEDIA_DIR / d).glob("*.*")):
                        m.add(f, f"{d}/{f.name}")
            add(dump, "dados/banco.dump")
            add(media, "dados/media.tar")
            dump.unlink()
            media.unlink()
    f = out / "busca_filme.tar"
    print(f"OK: {f} ({f.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
