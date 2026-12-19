"""Importa os arquivos tmdb_5000_movies.csv e tmdb_5000_credits.csv para o PostgreSQL.

Uso (dentro de backend/):  .venv\\Scripts\\python -m scripts.import_csv
Filmes que ja existem no banco sao mantidos (use --update para sobrescrever os dados do CSV).
"""

import argparse
import csv
import json
import sys
from datetime import date

from sqlalchemy.dialects.postgresql import insert

from app.config import DATA_DIR
from app.database import Base, SessionLocal, engine
from app.models import Movie

csv.field_size_limit(sys.maxsize if sys.maxsize < 2**31 else 2**31 - 1)


def names(raw: str) -> list[str]:
    try:
        return [x["name"] for x in json.loads(raw or "[]")]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def to_int(v):
    try:
        return int(float(v)) if v not in ("", None) else None
    except ValueError:
        return None


def to_float(v):
    try:
        return float(v) if v not in ("", None) else None
    except ValueError:
        return None


def to_date(v):
    try:
        return date.fromisoformat(v) if v else None
    except ValueError:
        return None


def load_credits() -> dict[int, dict]:
    out = {}
    with open(DATA_DIR / "tmdb_5000_credits.csv", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cast = json.loads(row["cast"] or "[]")
            crew = json.loads(row["crew"] or "[]")
            director = next((c["name"] for c in crew if c.get("job") == "Director"), None)
            out[int(row["movie_id"])] = {
                "director": director,
                "cast": [{"name": c["name"], "character": c.get("character")} for c in sorted(cast, key=lambda c: c.get("order", 99))[:12]],
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true", help="sobrescreve filmes ja existentes com os dados do CSV")
    args = ap.parse_args()

    Base.metadata.create_all(engine)
    credits = load_credits()
    rows = []
    with open(DATA_DIR / "tmdb_5000_movies.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            mid = int(r["id"])
            c = credits.get(mid, {})
            rows.append(
                {
                    "id": mid,
                    "title": r["title"].strip(),
                    "original_title": r["original_title"] or None,
                    "overview": r["overview"] or None,
                    "tagline": r["tagline"] or None,
                    "release_date": to_date(r["release_date"]),
                    "runtime": to_int(r["runtime"]),
                    "genres": names(r["genres"]),
                    "keywords": names(r["keywords"])[:30],
                    "original_language": r["original_language"] or None,
                    "homepage": r["homepage"] or None,
                    "budget": to_int(r["budget"]),
                    "revenue": to_int(r["revenue"]),
                    "popularity": to_float(r["popularity"]),
                    "vote_average": to_float(r["vote_average"]),
                    "vote_count": to_int(r["vote_count"]),
                    "director": c.get("director"),
                    "cast": c.get("cast", []),
                }
            )

    db = SessionLocal()
    try:
        for i in range(0, len(rows), 500):
            chunk = rows[i : i + 500]
            stmt = insert(Movie).values(chunk)
            if args.update:
                cols = {k: stmt.excluded[k] for k in chunk[0] if k != "id"}
                stmt = stmt.on_conflict_do_update(index_elements=["id"], set_=cols)
            else:
                stmt = stmt.on_conflict_do_nothing(index_elements=["id"])
            db.execute(stmt)
        db.commit()
    finally:
        db.close()
    print(f"OK: {len(rows)} filmes processados a partir do CSV.")


if __name__ == "__main__":
    main()
