"""Test fixtures using an isolated temporary SQLite database per test (never touches NeonDB)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.config import reload_settings
from app.core.database import Base, get_db, switch_database_engine
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_leadpulse.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DB_PROVIDER", "sqlite")
    monkeypatch.setenv("OPTIONAL_SQLITE_URL", db_url)
    monkeypatch.setenv("DATABASE_URL", db_url)
    reload_settings()
    switch_database_engine(db_url, provider_id="sqlite")

    test_engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=test_engine)

    app = create_app()

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as c:
        yield c

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    reload_settings()
