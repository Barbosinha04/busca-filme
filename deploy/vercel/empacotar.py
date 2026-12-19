"""Monta deploy/vercel/pacote, a pasta que vai para a Vercel. Rode com o Python do venv.

  python deploy/vercel/empacotar.py

Calcula os vetores com o modelo menor e busca no TMDB o endereco das imagens (fica em cache/).
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CACHE, OUT = HERE / "cache", HERE / "pacote"
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
# so o fastembed, o servidor local ou o Windows usam
LOCAL_ONLY = {"fastembed", "pillow", "py_rust_stemmers", "mmh3", "loguru", "requests", "colorama", "win32_setctime",
              "watchfiles", "websockets", "uvicorn", "httptools", "tzdata"}  # fmt: skip

os.environ.update(SEMANTIC_MODEL=MODEL, SEMANTIC_MODEL_DIR=str(CACHE / "modelo"), SERVERLESS="true")
sys.path[:0] = [str(HERE), str(ROOT / "backend")]


def vectors(movies):
    import numpy as np

    from app.semantic import _hash, index, movie_text

    dest = CACHE / "vetores.npz"
    texts = {m.id: movie_text(m) for m in movies}
    hashes = {i: _hash(t) for i, t in texts.items()}
    known = {}
    if dest.exists():
        with np.load(dest) as z:
            known = {int(i): (str(h), v) for i, h, v in zip(z["ids"], z["hashes"], z["vectors"])}
    out = {i: known[i][1] for i, h in hashes.items() if i in known and known[i][0] == h}
    todo = [i for i in texts if i not in out]
    print(f"Vetores: {len(todo)} para calcular", flush=True)
    for k in range(0, len(todo), 320):
        part = todo[k : k + 320]
        out.update(zip(part, index.embed([texts[i] for i in part])))
        print(f"  {k + len(part)}/{len(todo)}", flush=True)
    ids = sorted(out)
    np.savez(dest, ids=np.array(ids), hashes=np.array([hashes[i] for i in ids]), vectors=np.stack([out[i] for i in ids]))


async def images(movies):
    import httpx

    from app.config import settings
    from app.tmdb import _auth, fetch_movie

    dest = CACHE / "imagens.json"
    known = json.loads(dest.read_text()) if dest.exists() else {}
    todo = [m.id for m in movies if str(m.id) not in known and (m.poster_file or m.backdrop_file)]
    print(f"Imagens: {len(todo)} filmes para consultar no TMDB", flush=True)
    headers, params = _auth(settings.tmdb_api_key)
    sem, errors = asyncio.Semaphore(16), 0
    async with httpx.AsyncClient(timeout=30) as client:

        async def one(mid):
            async with sem:
                return await fetch_movie(client, mid, headers, params, True)

        for k in range(0, len(todo), 400):
            for r in await asyncio.gather(*(one(i) for i in todo[k : k + 400])):
                if r.ok:
                    known[str(r.movie_id)] = [r.data["poster_file"], r.data["backdrop_file"]]
                else:
                    errors += 1
            dest.write_text(json.dumps(known))
    print(f"Imagens prontas. Sem resposta: {errors}", flush=True)


def package():
    npm = shutil.which("npm") or sys.exit("npm nao encontrado.")
    subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", check=True, stdout=subprocess.DEVNULL)
    OUT.mkdir(exist_ok=True)
    for p in OUT.iterdir():
        if p.name != ".vercel":  # ligacao com o projeto na Vercel
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(ROOT / "backend" / "app", OUT / "app", ignore=shutil.ignore_patterns("__pycache__"))
    dist = ROOT / "frontend" / "dist"
    shutil.copytree(dist, OUT / "public")  # servido pela CDN
    (OUT / "site").mkdir()
    shutil.copy(dist / "index.html", OUT / "site")  # resposta do FastAPI para /admin, /filme/...
    (OUT / "site" / "assets").mkdir()
    (OUT / "site" / "assets" / ".keep").touch()
    shutil.copy(CACHE / "vetores.npz", OUT / "vetores.npz")
    for f in ("vercel.json", "baixar_modelo.py"):
        shutil.copy(HERE / f, OUT)
    reqs = (ROOT / "backend" / "requirements.txt").read_text().split()
    (OUT / "requirements.txt").write_text("\n".join(r for r in reqs if re.split("==", r)[0] not in LOCAL_ONLY) + "\n")
    (OUT / ".python-version").write_text("3.13\n")
    print("Pacote pronto:", OUT)


def main():
    from sqlalchemy import select

    import baixar_modelo
    from app.database import SessionLocal
    from app.models import Movie

    CACHE.mkdir(exist_ok=True)
    baixar_modelo.main(CACHE / "modelo")
    with SessionLocal() as db:
        movies = db.scalars(select(Movie).order_by(Movie.id)).all()
    asyncio.run(images(movies))
    vectors(movies)
    package()


if __name__ == "__main__":
    main()
