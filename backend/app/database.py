from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

if settings.serverless:
    # varias instancias pequenas atras de um pooler (PgBouncer), que nao aceita prepared statements
    engine = create_engine(
        settings.database_url, pool_pre_ping=True, pool_size=2, max_overflow=3, connect_args={"prepare_threshold": None}
    )
else:
    engine = create_engine(settings.database_url, pool_pre_ping=True, pool_size=10, max_overflow=20)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
