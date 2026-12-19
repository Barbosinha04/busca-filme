"""Rotas de administracao. TODAS exigem usuario autenticado com is_admin=True
(dependencia require_admin no router). Cada alteracao e registrada no audit_log."""

import asyncio
import secrets
import threading
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import POSTERS_DIR, settings
from ..database import SessionLocal, get_db
from ..models import AuditLog, Movie, User
from ..schemas import AuditOut, MovieCreate, MovieDetail, MovieIn
from ..security import audit, require_admin
from ..semantic import index as semantic_index
from ..tmdb import TMDBNotConfigured, sync_movies
from .movies import to_detail

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

MAX_UPLOAD = 5 * 1024 * 1024
MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png", b"RIFF": "webp"}


def _needs_server():
    if settings.serverless:
        raise HTTPException(501, "Indisponivel na hospedagem gratuita. Use o botao de sincronizar de cada filme.")


def _get(db: Session, movie_id: int) -> Movie:
    m = db.get(Movie, movie_id)
    if not m:
        raise HTTPException(404, "Filme nao encontrado.")
    return m


def _dump(data: MovieIn, exclude_unset: bool = False) -> dict:
    d = data.model_dump(exclude_unset=exclude_unset)
    if d.get("homepage") is not None:
        d["homepage"] = str(d["homepage"])
    return d


@router.post("/movies", response_model=MovieDetail, status_code=201)
def create_movie(
    data: MovieCreate, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    d = _dump(data)
    mid = d.pop("id", None)
    if mid is None:
        # id fora da faixa do TMDB para filmes cadastrados manualmente
        mid = max(db.scalar(select(Movie.id).order_by(Movie.id.desc()).limit(1)) or 0, 900_000_000) + 1
    elif db.get(Movie, mid):
        raise HTTPException(409, "Ja existe um filme com esse id.")
    m = Movie(id=mid, **d)
    db.add(m)
    audit(db, admin, "create_movie", request, mid, title=m.title)
    db.commit()
    db.refresh(m)
    semantic_index.schedule_refresh(m.id)
    return to_detail(m)


@router.put("/movies/{movie_id}", response_model=MovieDetail)
def update_movie(
    movie_id: int,
    data: MovieIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    m = _get(db, movie_id)
    changes = {}
    for k, v in _dump(data, exclude_unset=True).items():
        old = getattr(m, k)
        if old != v:
            changes[k] = {"de": str(old)[:200] if old is not None else None, "para": str(v)[:200] if v is not None else None}
            setattr(m, k, v)
    if changes:
        audit(db, admin, "update_movie", request, movie_id, changes=changes)
    db.commit()
    db.refresh(m)
    if changes:
        semantic_index.schedule_refresh(m.id)
    return to_detail(m)


@router.delete("/movies/{movie_id}", status_code=204)
def delete_movie(movie_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    m = _get(db, movie_id)
    audit(db, admin, "delete_movie", request, movie_id, title=m.title)
    db.delete(m)
    db.commit()
    semantic_index.schedule_refresh()


@router.post("/movies/{movie_id}/sync", response_model=MovieDetail)
def sync_one(movie_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    m = _get(db, movie_id)
    try:
        [res] = asyncio.run(sync_movies(db, [movie_id], force_images=True, concurrency=1))
    except TMDBNotConfigured as e:
        raise HTTPException(503, str(e))
    if not res.ok:
        raise HTTPException(502, res.error or "Falha ao consultar o TMDB.")
    audit(db, admin, "sync_movie", request, movie_id, vote_average=res.data.get("vote_average"))
    db.commit()
    db.refresh(m)
    semantic_index.schedule_refresh(m.id)  # sinopse em portugues melhora a busca
    return to_detail(m)


@router.post("/movies/{movie_id}/poster", response_model=MovieDetail)
async def upload_poster(
    movie_id: int,
    request: Request,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _needs_server()
    m = _get(db, movie_id)
    content = await file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, "Imagem maior que 5 MB.")
    # Valida pelo conteudo real do arquivo (magic bytes), nao pela extensao
    ext = next((e for sig, e in MAGIC.items() if content.startswith(sig)), None)
    if ext == "webp" and content[8:12] != b"WEBP":
        ext = None
    if not ext:
        raise HTTPException(415, "Envie uma imagem JPG, PNG ou WEBP.")
    name = f"{movie_id}-{secrets.token_hex(6)}.{ext}"  # nome gerado pelo servidor
    (POSTERS_DIR / name).write_bytes(content)
    old = m.poster_file
    m.poster_file = name
    if old and old != name and "-" in old:
        (POSTERS_DIR / old).unlink(missing_ok=True)
    audit(db, admin, "upload_poster", request, movie_id, file=name)
    db.commit()
    db.refresh(m)
    return to_detail(m)


# ------------------------------------------------ sincronizacao em massa (segundo plano)
_sync_state = {"running": False, "done": 0, "total": 0, "errors": 0, "message": "", "finished_at": None}
_sync_lock = threading.Lock()


def _run_sync(ids: list[int]):
    db = SessionLocal()

    def progress(res, done, total):
        _sync_state["done"] = done
        if not res.ok:
            _sync_state["errors"] += 1

    try:
        asyncio.run(sync_movies(db, ids, progress=progress))
        _sync_state["message"] = "Concluido"
    except Exception as e:  # noqa: BLE001
        _sync_state["message"] = f"Erro: {e}"
    finally:
        db.close()
        _sync_state["running"] = False
        semantic_index.schedule_refresh()
        _sync_state["finished_at"] = datetime.now(timezone.utc).isoformat()


@router.post("/sync")
def sync_all(
    request: Request,
    only_missing: bool = Query(True),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    _needs_server()
    if not settings.tmdb_api_key.strip():
        raise HTTPException(503, "TMDB_API_KEY nao configurada no backend/.env")
    with _sync_lock:
        if _sync_state["running"]:
            raise HTTPException(409, "Ja existe uma sincronizacao em andamento.")
        stmt = select(Movie.id).order_by(Movie.popularity.desc().nulls_last())
        if only_missing:
            stmt = stmt.where(Movie.tmdb_synced_at.is_(None))
        ids = list(db.scalars(stmt))
        _sync_state.update(running=True, done=0, total=len(ids), errors=0, message="Sincronizando...", finished_at=None)
    audit(db, admin, "sync_all", request, total=len(ids), only_missing=only_missing)
    db.commit()
    threading.Thread(target=_run_sync, args=(ids,), daemon=True).start()
    return _sync_state


@router.get("/sync")
def sync_status():
    return _sync_state


@router.get("/audit", response_model=list[AuditOut])
def audit_log(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)):
    return db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()


@router.post("/semantic/rebuild")
def semantic_rebuild(request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Atualiza o indice da busca inteligente (so recalcula filmes alterados)."""
    semantic_index.schedule_refresh()
    audit(db, admin, "semantic_rebuild", request)
    db.commit()
    return semantic_index.status
