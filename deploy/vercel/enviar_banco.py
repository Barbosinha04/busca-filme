"""Copia o catalogo local para o banco da nuvem. Rode depois de empacotar.py, com o Python do venv.

  $env:DESTINO_URL="postgresql://..."    # conexao direta (sem pooler)
  python deploy/vercel/enviar_banco.py

Contas e historico locais NAO vao. Se o destino ja tiver filmes, para sem alterar nada.
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ["SERVERLESS"] = "true"
sys.path.insert(0, str(HERE.parent.parent / "backend"))


def main():
    import numpy as np
    from sqlalchemy import create_engine, func, insert, select

    from app.config import Settings
    from app.database import Base, engine
    from app.models import Movie, MovieEmbedding

    url = os.environ.get("DESTINO_URL") or sys.exit("Defina DESTINO_URL.")
    target = create_engine(Settings._driver(url))
    if target.url.host == engine.url.host and target.url.database == engine.url.database:
        sys.exit("O destino e o proprio banco local.")
    images = json.loads((HERE / "cache" / "imagens.json").read_text())
    with engine.connect() as c:
        rows = [dict(r) for r in c.execute(select(Movie.__table__)).mappings()]
    for r in rows:
        r["poster_file"], r["backdrop_file"] = images.get(str(r["id"]), (None, None))
    with np.load(HERE / "cache" / "vetores.npz") as z:
        model = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        vecs = [{"movie_id": int(i), "model": model, "text_hash": str(h), "vector": v.tobytes()}
                for i, h, v in zip(z["ids"], z["hashes"], z["vectors"])]  # fmt: skip
    Base.metadata.create_all(target)
    with target.begin() as c:  # tudo ou nada
        if c.scalar(select(func.count()).select_from(Movie.__table__)):
            sys.exit("O destino ja tem filmes; nada foi alterado.")
        for table, data in ((Movie.__table__, rows), (MovieEmbedding.__table__, vecs)):
            for k in range(0, len(data), 500):
                c.execute(insert(table), data[k : k + 500])
    print(f"Enviados {len(rows)} filmes, {sum(bool(r['poster_file']) for r in rows)} com poster.")


if __name__ == "__main__":
    main()
