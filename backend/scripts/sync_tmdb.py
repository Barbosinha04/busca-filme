"""Busca cada filme na API do TMDB: baixa poster (e imagem de fundo) e atualiza a nota.

Uso (dentro de backend/):
  .venv\\Scripts\\python -m scripts.sync_tmdb               # so os que ainda nao foram sincronizados
  .venv\\Scripts\\python -m scripts.sync_tmdb --all         # todos de novo (atualiza notas)
  .venv\\Scripts\\python -m scripts.sync_tmdb --limit 50    # teste rapido com os 50 mais populares
  .venv\\Scripts\\python -m scripts.sync_tmdb --no-backdrops  # so posters (menos espaco em disco)
"""

import argparse
import asyncio
import sys
import time

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Movie
from app.tmdb import TMDBNotConfigured, sync_movies


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-backdrops", action="store_true")
    ap.add_argument("--concurrency", type=int, default=16)
    args = ap.parse_args()

    db = SessionLocal()
    stmt = select(Movie.id).order_by(Movie.popularity.desc().nulls_last())
    if not args.all:
        stmt = stmt.where(Movie.tmdb_synced_at.is_(None))
    if args.limit:
        stmt = stmt.limit(args.limit)
    ids = list(db.scalars(stmt))
    if not ids:
        print("Nada para sincronizar (use --all para atualizar todos).")
        return

    print(f"Sincronizando {len(ids)} filmes com o TMDB...")
    start = time.time()
    errors = []

    def progress(res, done, total):
        if not res.ok:
            errors.append(res)
        if done % 25 == 0 or done == total:
            rate = done / max(time.time() - start, 0.001)
            print(f"  {done}/{total}  ({rate:.1f}/s)  erros: {len(errors)}", flush=True)

    try:
        asyncio.run(
            sync_movies(db, ids, backdrops=not args.no_backdrops, concurrency=args.concurrency, progress=progress)
        )
    except TMDBNotConfigured as e:
        sys.exit(f"ERRO: {e}")
    finally:
        db.close()

    print(f"Concluido em {time.time() - start:.0f}s. Erros: {len(errors)}")
    for e in errors[:10]:
        print(f"  - filme {e.movie_id}: {e.error}")


if __name__ == "__main__":
    main()
