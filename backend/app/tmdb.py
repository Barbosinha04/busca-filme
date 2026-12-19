"""Cliente da API do TMDB (The Movie Database).

Para cada filme (pelo id do TMDB que ja vem no CSV) busca:
  - nota (vote_average) e numero de votos atualizados
  - titulo e sinopse em portugues
  - poster e imagem de fundo, que sao BAIXADOS para backend/media/
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import BACKDROPS_DIR, POSTERS_DIR, settings
from .models import Movie

API = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p"
POSTER_SIZE = "w500"
BACKDROP_SIZE = "w780"


def image_url(kind: str, path: str) -> str:
    return f"{IMG}/{POSTER_SIZE if kind == 'posters' else BACKDROP_SIZE}{path}"


class TMDBNotConfigured(RuntimeError):
    pass


def _auth(key: str) -> tuple[dict, dict]:
    """Aceita a API Key v3 (curta) ou o Read Access Token v4 (JWT longo)."""
    key = key.strip()
    if not key:
        raise TMDBNotConfigured("TMDB_API_KEY nao configurada no backend/.env")
    if key.startswith("eyJ"):
        return {"Authorization": f"Bearer {key}"}, {}
    return {}, {"api_key": key}


@dataclass
class SyncResult:
    movie_id: int
    ok: bool
    error: str | None = None
    data: dict = field(default_factory=dict)


async def _download(client: httpx.AsyncClient, url: str, dest) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        return True
    r = await client.get(url)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        return False
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(r.content)
    tmp.replace(dest)
    return True


async def fetch_movie(
    client: httpx.AsyncClient,
    movie_id: int,
    headers: dict,
    params: dict,
    backdrops: bool,
    force_images: bool = False,
) -> SyncResult:
    for attempt in range(4):
        try:
            r = await client.get(
                f"{API}/movie/{movie_id}",
                params={**params, "language": "pt-BR"},
                headers=headers,
            )
            if r.status_code == 429:  # limite de requisicoes: espera e tenta de novo
                await asyncio.sleep(float(r.headers.get("Retry-After", 2)) + attempt)
                continue
            if r.status_code == 401:
                return SyncResult(movie_id, False, "Chave do TMDB invalida (401)")
            if r.status_code == 404:
                return SyncResult(movie_id, False, "Filme nao encontrado no TMDB")
            r.raise_for_status()
            d = r.json()
            break
        except httpx.HTTPError as e:
            if attempt == 3:
                return SyncResult(movie_id, False, f"Erro de rede: {e}")
            await asyncio.sleep(1 + attempt)
    else:
        return SyncResult(movie_id, False, "Limite de requisicoes excedido")

    data = {
        "vote_average": d.get("vote_average"),
        "vote_count": d.get("vote_count"),
        "title_pt": d.get("title") or None,
        "overview_pt": d.get("overview") or None,
        "popularity": d.get("popularity"),
    }

    if settings.serverless:  # sem disco: guarda o caminho e o navegador busca a imagem no TMDB
        data["poster_file"] = d.get("poster_path") or None
        data["backdrop_file"] = d.get("backdrop_path") or None
        return SyncResult(movie_id, True, data=data)

    if d.get("poster_path"):
        dest = POSTERS_DIR / f"{movie_id}.jpg"
        if force_images and dest.exists():
            dest.unlink()
        if await _download(client, f"{IMG}/{POSTER_SIZE}{d['poster_path']}", dest):
            data["poster_file"] = dest.name

    if backdrops and d.get("backdrop_path"):
        dest = BACKDROPS_DIR / f"{movie_id}.jpg"
        if force_images and dest.exists():
            dest.unlink()
        if await _download(client, f"{IMG}/{BACKDROP_SIZE}{d['backdrop_path']}", dest):
            data["backdrop_file"] = dest.name

    return SyncResult(movie_id, True, data=data)


def apply_result(movie: Movie, res: SyncResult) -> None:
    for k, v in res.data.items():
        if v is not None:
            setattr(movie, k, v)
    movie.tmdb_synced_at = datetime.now(timezone.utc)


async def sync_movies(
    db: Session,
    movie_ids: list[int],
    *,
    backdrops: bool = True,
    concurrency: int = 16,
    force_images: bool = False,
    progress=None,
) -> list[SyncResult]:
    headers, params = _auth(settings.tmdb_api_key)
    sem = asyncio.Semaphore(concurrency)
    results: list[SyncResult] = []
    limits = httpx.Limits(max_connections=concurrency * 2)

    async with httpx.AsyncClient(timeout=30, limits=limits, follow_redirects=True) as client:

        async def worker(mid: int):
            async with sem:
                res = await fetch_movie(client, mid, headers, params, backdrops, force_images)
                results.append(res)
                if progress:
                    progress(res, len(results), len(movie_ids))
                return res

        # Processa em lotes para gravar no banco aos poucos
        batch = 200
        for i in range(0, len(movie_ids), batch):
            chunk = movie_ids[i : i + batch]
            chunk_res = await asyncio.gather(*(worker(m) for m in chunk))
            if any(r.error and "401" in r.error for r in chunk_res):
                raise TMDBNotConfigured("Chave do TMDB invalida (401). Verifique TMDB_API_KEY.")
            movies = {m.id: m for m in db.scalars(select(Movie).where(Movie.id.in_(chunk)))}
            for r in chunk_res:
                if r.ok and r.movie_id in movies:
                    apply_result(movies[r.movie_id], r)
            db.commit()
    return results
