"""SQLAlchemy 2.0 database engine, adapter-aware runtime switching, and SQLite PRAGMA support."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any, Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import IS_VERCEL, get_settings
from app.providers.database import get_database_adapter, mask_database_url


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy models."""


_ENGINE_LOCK = threading.RLock()


def build_engine(database_url: str | None = None, *, provider_id: str | None = None) -> Engine:
    """Create a SQLAlchemy engine tuned via the pluggable DatabaseProviderAdapter."""
    settings = get_settings()
    raw_url = database_url or settings.database_url
    active_provider = provider_id or settings.active_database_provider
    adapter = get_database_adapter(active_provider, raw_url)
    normalized_url = adapter.normalize_dsn(raw_url)
    is_sqlite = normalized_url.startswith("sqlite")

    kwargs = adapter.build_engine_kwargs(normalized_url, is_serverless=IS_VERCEL)
    target_engine = create_engine(normalized_url, **kwargs)

    if is_sqlite:
        @event.listens_for(target_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return target_engine


engine: Engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
_ACTIVE_PROVIDER: str = get_settings().active_database_provider
_ACTIVE_URL: str = get_settings().database_url


def get_engine() -> Engine:
    with _ENGINE_LOCK:
        return engine


def get_active_db_metadata() -> dict[str, Any]:
    """Return non-sensitive metadata about the currently active database backend."""
    with _ENGINE_LOCK:
        return mask_database_url(_ACTIVE_URL, provider_hint=_ACTIVE_PROVIDER)


def switch_database_engine(database_url: str, *, provider_id: str | None = None) -> Engine:
    """Safely dispose the previous engine and swap SessionLocal to a verified new backend."""
    global engine, _ACTIVE_PROVIDER, _ACTIVE_URL
    with _ENGINE_LOCK:
        adapter = get_database_adapter(provider_id, database_url)
        normalized_url = adapter.normalize_dsn(database_url)
        new_engine = build_engine(normalized_url, provider_id=provider_id)
        old_engine = engine
        engine = new_engine
        _ACTIVE_URL = normalized_url
        _ACTIVE_PROVIDER = provider_id or adapter.provider_id
        SessionLocal.configure(bind=new_engine)
        if old_engine is not None and old_engine is not new_engine:
            old_engine.dispose()
        return new_engine


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Transactional context manager for background workers and scripts."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
