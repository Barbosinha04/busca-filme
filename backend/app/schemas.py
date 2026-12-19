from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class CastMember(BaseModel):
    name: str
    character: str | None = None


class MovieCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    title_pt: str | None
    release_date: date | None
    genres: list[str]
    vote_average: float | None
    vote_count: int | None
    popularity: float | None
    poster_url: str | None
    backdrop_url: str | None


class MovieDetail(MovieCard):
    original_title: str | None
    overview: str | None
    overview_pt: str | None
    tagline: str | None
    runtime: int | None
    keywords: list[str]
    original_language: str | None
    homepage: str | None
    budget: int | None
    revenue: int | None
    director: str | None
    cast: list[CastMember]
    tmdb_synced_at: datetime | None
    updated_at: datetime


class Interpretation(BaseModel):
    """Como a busca inteligente entendeu a frase."""

    mode: str  # "genre" (virou filtro), "smart" (titulo + significado) ou "text" (so titulo)
    genres: list[str]
    best: bool
    semantic_ready: bool
    year_from: int | None = None  # periodo entendido na frase ("antes de 2000" -> year_to=1999)
    year_to: int | None = None


class MoviePage(BaseModel):
    items: list[MovieCard]
    total: int
    page: int
    page_size: int
    pages: int
    interpretation: Interpretation | None = None


class MovieIn(BaseModel):
    """Dados que o admin pode criar/editar. Tudo validado."""

    title: str = Field(min_length=1, max_length=300)
    title_pt: str | None = Field(None, max_length=300)
    original_title: str | None = Field(None, max_length=300)
    overview: str | None = Field(None, max_length=5000)
    overview_pt: str | None = Field(None, max_length=5000)
    tagline: str | None = Field(None, max_length=500)
    release_date: date | None = None
    runtime: int | None = Field(None, ge=0, le=1000)
    genres: list[str] = Field(default_factory=list, max_length=20)
    original_language: str | None = Field(None, max_length=10)
    homepage: HttpUrl | None = None
    budget: int | None = Field(None, ge=0)
    revenue: int | None = Field(None, ge=0)
    director: str | None = Field(None, max_length=200)
    vote_average: float | None = Field(None, ge=0, le=10)
    vote_count: int | None = Field(None, ge=0)

    @field_validator("genres")
    @classmethod
    def clean_genres(cls, v: list[str]) -> list[str]:
        out = []
        for g in v:
            g = g.strip()[:50]
            if g and g not in out:
                out.append(g)
        return out


class MovieCreate(MovieIn):
    id: int | None = Field(None, ge=1, description="Id do TMDB (opcional). Permite sincronizar imagem e nota.")


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=256)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    is_admin: bool
    last_login: datetime | None


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    action: str
    movie_id: int | None
    details: dict
    ip: str | None
    created_at: datetime


class Stats(BaseModel):
    total_movies: int
    with_poster: int
    synced: int
    avg_rating: float | None
    genres: list[dict]
    tmdb_configured: bool
    semantic: dict
