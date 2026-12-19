"""Rotas publicas: apenas leitura. Qualquer visitante pode ver e buscar filmes."""

import math
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import extract, false, func, or_, select, true
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Movie
from ..schemas import Interpretation, MovieCard, MovieDetail, MoviePage, Stats
from ..semantic import index as semantic_index
from ..semantic import normalize, parse_intent
from ..tmdb import image_url

router = APIRouter(prefix="/api", tags=["filmes"])


def _media_url(kind: str, filename: str | None, m: Movie) -> str | None:
    if not filename:
        return None
    if filename.startswith("/"):  # caminho no TMDB (modo serverless)
        return image_url(kind, filename)
    v = int(m.updated_at.timestamp()) if m.updated_at else 0
    return f"/media/{kind}/{filename}?v={v}"


def to_card(m: Movie) -> MovieCard:
    return MovieCard(
        id=m.id,
        title=m.title,
        title_pt=m.title_pt,
        release_date=m.release_date,
        genres=m.genres or [],
        vote_average=m.vote_average,
        vote_count=m.vote_count,
        popularity=m.popularity,
        poster_url=_media_url("posters", m.poster_file, m),
        backdrop_url=_media_url("backdrops", m.backdrop_file, m),
    )


def to_detail(m: Movie) -> MovieDetail:
    return MovieDetail(
        **to_card(m).model_dump(),
        original_title=m.original_title,
        overview=m.overview,
        overview_pt=m.overview_pt,
        tagline=m.tagline,
        runtime=m.runtime,
        keywords=m.keywords or [],
        original_language=m.original_language,
        homepage=m.homepage,
        budget=m.budget,
        revenue=m.revenue,
        director=m.director,
        cast=m.cast or [],
        tmdb_synced_at=m.tmdb_synced_at,
        updated_at=m.updated_at,
    )


SORTS = {
    "popularity": Movie.popularity,
    "rating": Movie.vote_average,
    "votes": Movie.vote_count,
    "year": Movie.release_date,
    "title": Movie.title,
}


def _like(text: str) -> str:
    # escapa curingas do LIKE; o valor vai como parametro (sem SQL injection)
    return "%" + text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _text_filter(text: str):
    term = _like(text)
    return or_(
        Movie.title.ilike(term, escape="\\"),
        Movie.title_pt.ilike(term, escape="\\"),
        Movie.original_title.ilike(term, escape="\\"),
        Movie.director.ilike(term, escape="\\"),
    )


def _page(rows, total, page, page_size, interpretation=None) -> MoviePage:
    return MoviePage(
        items=[to_card(m) for m in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
        interpretation=interpretation,
    )


def _ordered(stmt, sort: str, order: str):
    col = SORTS[sort]
    col = col.desc().nulls_last() if order == "desc" else col.asc().nulls_last()
    return stmt.order_by(col, Movie.id)


SEMANTIC_MIN = 0.30  # similaridade minima para entrar no resultado
SEMANTIC_MAX = 60  # mais que isso vira ruido


def _relevance(m: Movie, sem: float, qn: str, genres: list[str]) -> float:
    titles = [normalize(t) for t in (m.title, m.title_pt, m.original_title) if t]
    score = sem
    if qn and any(t == qn for t in titles):
        score += 1.0
    elif qn and any(qn in t for t in titles):
        score += 0.6
    elif qn and m.director and qn in normalize(m.director):
        score += 0.6
    score += 0.08 * sum(g in (m.genres or []) for g in genres)
    # preferencia por filmes conhecidos: quem descreve um filme sem lembrar o nome quase sempre fala de um famoso
    # (calibrado com 18 descricoes de teste: peso 0.3 colocou todas no top 5)
    score += 0.3 * min(math.log10((m.vote_count or 0) + 1) / 4, 1)
    return score


@router.get("/movies", response_model=MoviePage)
def list_movies(
    db: Session = Depends(get_db),
    q: str | None = Query(None, max_length=200),
    smart: bool = Query(True, description="Busca inteligente: entende generos e descricoes ('brinquedos que falam')"),
    genre: str | None = Query(None, max_length=50),
    sort: Literal["relevance", "popularity", "rating", "votes", "year", "title"] | None = None,
    order: Literal["asc", "desc"] = "desc",
    min_rating: float = Query(0, ge=0, le=10),
    min_votes: int = Query(0, ge=0),
    year_from: int | None = Query(None, ge=1800, le=2100),
    year_to: int | None = Query(None, ge=1800, le=2100),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
):
    q = (q or "").strip()
    stmt = select(Movie)
    if genre:
        stmt = stmt.where(Movie.genres.contains([genre]))
    if min_rating:
        stmt = stmt.where(Movie.vote_average >= min_rating)
    if min_votes:
        stmt = stmt.where(Movie.vote_count >= min_votes)
    if year_from:
        stmt = stmt.where(extract("year", Movie.release_date) >= year_from)
    if year_to:
        stmt = stmt.where(extract("year", Movie.release_date) <= year_to)

    interp = None
    if q and smart:
        intent = parse_intent(q)
        interp = Interpretation(
            mode="smart",
            genres=intent.genres,
            best=intent.best,
            semantic_ready=semantic_index.ready,
            year_from=intent.year_from,
            year_to=intent.year_to,
        )
        # "antes de 2000", "anos 80": filtra de verdade (soma com os filtros da tela)
        if intent.year_from:
            stmt = stmt.where(extract("year", Movie.release_date) >= intent.year_from)
        if intent.year_to:
            stmt = stmt.where(extract("year", Movie.release_date) <= intent.year_to)

        if intent.only_filters:
            # "filmes de terror", "melhores comedias romanticas": vira filtro + ordenacao
            interp.mode = "genre"
            for g in intent.genres:
                stmt = stmt.where(Movie.genres.contains([g]))
            if intent.best:
                stmt = stmt.where(Movie.vote_count >= 300)
            eff_sort = sort if sort and sort != "relevance" else ("rating" if intent.best else "popularity")
            total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            rows = db.scalars(_ordered(stmt, eff_sort, order).offset((page - 1) * page_size).limit(page_size)).all()
            return _page(rows, total, page, page_size, interp)

        # titulo/diretor parecido + significado da frase
        text = intent.text  # sem o periodo, que ja virou filtro
        qn = normalize(text)
        # com periodo, muitos candidatos caem no filtro de ano: busca em todo o acervo
        limit = 10_000 if intent.year_from or intent.year_to else 400
        scores: dict[int, float] = {}
        if semantic_index.ready:
            for mid, sc in semantic_index.search(text, limit=limit):
                if sc >= SEMANTIC_MIN:
                    scores[mid] = sc
        else:
            interp.mode = "text"
        text_ids = db.scalars(
            select(Movie.id).where(or_(_text_filter(text), _text_filter(intent.rest) if intent.rest else false())).limit(200)
        ).all()
        for mid in text_ids:
            scores.setdefault(mid, 0.0)

        movies = db.scalars(stmt.where(Movie.id.in_(list(scores)))).all() if scores else []
        ranked = sorted(movies, key=lambda m: _relevance(m, scores[m.id], qn, intent.genres), reverse=True)
        text_set = set(text_ids)
        keep = [m for m in ranked if m.id in text_set][:200]
        keep += [m for m in ranked if m.id not in text_set][: max(0, SEMANTIC_MAX - len(keep))]
        keep_ids = {m.id for m in keep}
        ranked = [m for m in ranked if m.id in keep_ids]
        if sort and sort != "relevance":
            col = {"popularity": "popularity", "rating": "vote_average", "votes": "vote_count", "year": "release_date",
                   "title": "title"}[sort]
            present = [m for m in ranked if getattr(m, col) is not None]
            missing = [m for m in ranked if getattr(m, col) is None]
            ranked = sorted(present, key=lambda m: getattr(m, col), reverse=order == "desc") + missing
        total = len(ranked)
        return _page(ranked[(page - 1) * page_size : page * page_size], total, page, page_size, interp)

    if q:
        stmt = stmt.where(_text_filter(q))
        interp = Interpretation(mode="text", genres=[], best=False, semantic_ready=semantic_index.ready)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    eff_sort = sort if sort and sort != "relevance" else "popularity"
    rows = db.scalars(_ordered(stmt, eff_sort, order).offset((page - 1) * page_size).limit(page_size)).all()
    return _page(rows, total, page, page_size, interp)


@router.get("/movies/{movie_id}/similar", response_model=list[MovieCard])
def similar_movies(movie_id: int, limit: int = Query(12, ge=1, le=48), db: Session = Depends(get_db)):
    """Filmes parecidos (pelo significado da sinopse, generos e palavras-chave)."""
    m = db.get(Movie, movie_id)
    if not m:
        raise HTTPException(404, "Filme nao encontrado.")
    neigh = dict(semantic_index.similar(movie_id, limit=80))
    if not neigh:
        return []
    cands = db.scalars(select(Movie).where(Movie.id.in_(list(neigh)))).all()
    genres = set(m.genres or [])

    def score(c: Movie) -> float:
        overlap = len(genres & set(c.genres or [])) / max(len(genres), 1)
        votes = min(math.log10((c.vote_count or 0) + 1) / 4, 1)
        return neigh[c.id] + 0.15 * overlap + 0.06 * votes

    return [to_card(c) for c in sorted(cands, key=score, reverse=True)[:limit]]


@router.get("/movies/{movie_id}", response_model=MovieDetail)
def get_movie(movie_id: int, db: Session = Depends(get_db)):
    m = db.get(Movie, movie_id)
    if not m:
        raise HTTPException(404, "Filme nao encontrado.")
    return to_detail(m)


@router.get("/genres", response_model=list[str])
def genres(db: Session = Depends(get_db)):
    g = func.jsonb_array_elements_text(Movie.genres).table_valued("value")
    rows = db.execute(select(g.c.value).select_from(Movie).join(g, true()).distinct().order_by(g.c.value))
    return [r[0] for r in rows]


def _round(v):
    return round(float(v), 2) if v is not None else None


@router.get("/stats", response_model=Stats)
def stats(db: Session = Depends(get_db)):
    g = func.jsonb_array_elements_text(Movie.genres).table_valued("value")
    genre_rows = db.execute(
        select(g.c.value, func.count()).select_from(Movie).join(g, true()).group_by(g.c.value).order_by(func.count().desc())
    ).all()
    return Stats(
        total_movies=db.scalar(select(func.count(Movie.id))) or 0,
        with_poster=db.scalar(select(func.count(Movie.id)).where(Movie.poster_file.is_not(None))) or 0,
        synced=db.scalar(select(func.count(Movie.id)).where(Movie.tmdb_synced_at.is_not(None))) or 0,
        avg_rating=_round(db.scalar(select(func.avg(Movie.vote_average)).where(Movie.vote_count > 0))),
        genres=[{"name": n, "count": c} for n, c in genre_rows],
        tmdb_configured=bool(settings.tmdb_api_key.strip()),
        semantic=semantic_index.status,
    )
