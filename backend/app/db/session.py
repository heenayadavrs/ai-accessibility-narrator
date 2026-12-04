from __future__ import annotations

from functools import lru_cache

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.base import Base


@lru_cache
def get_engine():
    settings = get_settings()
    url = settings.database_url
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(url, future=True, connect_args=connect_args)
    if "postgresql" in url:

        @event.listens_for(engine, "connect")
        def _register_vector(dbapi_conn, _):  # noqa: ANN001
            try:
                from pgvector.psycopg import register_vector

                register_vector(dbapi_conn)
            except Exception:  # noqa: BLE001
                pass

    return engine


def session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    """Create tables (dev/sqlite). Prefer Alembic in postgres deployments."""
    # Import models so metadata is populated.
    from app.db import models  # noqa: F401

    engine = get_engine()
    if "postgresql" in str(engine.url):
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)


def get_db():
    SessionLocal = session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
