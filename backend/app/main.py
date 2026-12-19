from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import MEDIA_DIR, settings
from .database import Base, engine
from .routers import admin, auth, movies
from .security import RateLimiter, client_ip
from .semantic import index as semantic_index

FRONTEND_DIST = Path(settings.frontend_dist)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.serverless:  # la as tabelas sao criadas antes, por deploy/vercel/enviar_banco.py
        Base.metadata.create_all(engine)
    semantic_index.schedule_refresh()  # carrega/atualiza os vetores em segundo plano
    yield


app = FastAPI(
    title="Busca Filme API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)
api_limiter = RateLimiter(max_hits=settings.api_rate_per_minute, window_seconds=60)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # Limite geral por IP: a busca por significado usa bastante CPU
    if settings.api_rate_per_minute and request.url.path.startswith("/api/") and request.url.path != "/api/health":
        try:
            api_limiter.check(client_ip(request))
        except HTTPException as e:
            return JSONResponse({"detail": e.detail}, status_code=e.status_code, headers=e.headers)

    # Anti-CSRF: requisicoes que alteram dados precisam do cabecalho X-Requested-With.
    # Um site malicioso nao consegue envia-lo sem passar pelo CORS (que so libera o nosso frontend).
    if request.method in ("POST", "PUT", "DELETE", "PATCH") and request.url.path.startswith("/api/"):
        if request.headers.get("x-requested-with") != "busca-filme":
            return JSONResponse({"detail": "Requisicao bloqueada (CSRF)."}, status_code=403)

    response = await call_next(request)
    h = response.headers
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "strict-origin-when-cross-origin"
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not request.url.path.startswith("/docs"):
        h["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob: https://image.tmdb.org; style-src 'self' 'unsafe-inline'; "
            "font-src 'self' data:; script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
        )
    if settings.cookie_secure:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/"):
        h["Cache-Control"] = "no-store"
    return response


app.include_router(movies.router)
app.include_router(auth.router)
app.include_router(admin.router)

if not settings.serverless:
    app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Em producao, o proprio backend serve o site compilado (frontend/dist)
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = (FRONTEND_DIST / path).resolve()
        if path and f.is_file() and FRONTEND_DIST.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(FRONTEND_DIST / "index.html")
