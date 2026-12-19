from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
MEDIA_DIR = BASE_DIR / "media"
POSTERS_DIR = MEDIA_DIR / "posters"
BACKDROPS_DIR = MEDIA_DIR / "backdrops"
DATA_DIR = PROJECT_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    tmdb_api_key: str = ""
    frontend_origin: str = "http://localhost:5173"
    cookie_secure: bool = False
    cookie_name: str = "bf_session"
    docs_enabled: bool = True  # em producao: false (nao expoe /docs nem /openapi.json)
    api_rate_per_minute: int = 0  # requisicoes por IP na API; 0 = sem limite

    # Protecao contra forca bruta no login
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    # Busca inteligente (por significado) com embeddings multilingues locais
    semantic_search: bool = True
    semantic_model: str = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
    # Fora da pasta do projeto: no Windows, caminhos longos quebram o carregamento do modelo
    semantic_cache_dir: str = str(Path.home() / ".cache" / "busca_filme" / "models")

    # Hospedagem sem disco nem processo permanente (Vercel, veja deploy/vercel): imagens vem direto do
    # TMDB, nada roda em segundo plano e os vetores iniciais vem de um arquivo
    serverless: bool = False
    semantic_model_dir: str = ""  # pasta com model_optimized.onnx e tokenizer.json (dispensa o fastembed)
    semantic_base_file: str = ""  # .npz com os vetores calculados antes da publicacao
    frontend_dist: str = str(PROJECT_DIR / "frontend" / "dist")

    @field_validator("database_url")
    @classmethod
    def _driver(cls, v: str) -> str:
        # provedores entregam "postgres://" ou "postgresql://"; o SQLAlchemy precisa do nome do driver
        scheme, sep, rest = v.partition("://")
        return f"postgresql+psycopg://{rest}" if sep and scheme in ("postgres", "postgresql") else v


settings = Settings()

if len(settings.jwt_secret) < 32:
    raise RuntimeError("JWT_SECRET precisa ter pelo menos 32 caracteres.")

if not settings.serverless:  # la o disco e somente leitura
    for d in (POSTERS_DIR, BACKDROPS_DIR):
        d.mkdir(parents=True, exist_ok=True)
