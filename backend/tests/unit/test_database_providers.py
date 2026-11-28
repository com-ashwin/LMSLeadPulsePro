"""Unit & API tests for modular Database Provider abstraction (NeonDB, Supabase, Local Postgres, Optional SQLite)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.providers.database import get_database_adapter, mask_database_url


def test_neon_and_supabase_poolers_disable_prepared_statements() -> None:
    neon_url = (
        "postgresql://user:secret@ep-flat-base-pooler.c-5.ap-southeast-1.aws.neon.tech/"
        "LMSLeadPulsePro?sslmode=require"
    )
    neon_adapter = get_database_adapter("neondb", neon_url)
    normalized_neon = neon_adapter.normalize_dsn(neon_url)
    assert normalized_neon.startswith("postgresql+psycopg://")
    assert neon_adapter.build_connect_args(normalized_neon) == {"prepare_threshold": None}

    supa_url = "postgresql://postgres.ref:pw@aws-0-us-east-1.pooler.supabase.com:6543/postgres"
    supa_adapter = get_database_adapter("supabase", supa_url)
    normalized_supa = supa_adapter.normalize_dsn(supa_url)
    assert "sslmode=require" in normalized_supa
    assert supa_adapter.build_connect_args(normalized_supa) == {"prepare_threshold": None}


def test_optional_sqlite_provider_override_keeps_neon_intact(monkeypatch, tmp_path: Path) -> None:
    sqlite_url = f"sqlite:///{(tmp_path / 'opt.db').as_posix()}"
    neon_url = "postgresql://neondb_owner:secret_pw@ep-test-pooler.neon.tech/LMSLeadPulsePro"

    s_neon = Settings(
        db_provider="neondb",
        neon_database_url=neon_url,
        optional_sqlite_url=sqlite_url,
    )
    assert s_neon.active_database_provider == "neondb"
    assert s_neon.database_url.startswith("postgresql+psycopg://")

    s_sqlite = Settings(
        db_provider="sqlite",
        neon_database_url=neon_url,
        optional_sqlite_url=sqlite_url,
    )
    assert s_sqlite.active_database_provider == "sqlite"
    assert s_sqlite.database_url == sqlite_url


def test_mask_database_url_never_leaks_credentials() -> None:
    masked = mask_database_url(
        "postgresql://neondb_owner:TOP_SECRET_PASS@ep-cool-pooler.ap-southeast-1.aws.neon.tech/LMSLeadPulsePro"
    )
    assert masked["provider"] == "neondb"
    assert masked["database"] == "LMSLeadPulsePro"
    assert "TOP_SECRET_PASS" not in str(masked)
    assert "neondb_owner" not in str(masked)


def test_system_database_overview_and_admin_sqlite_test(client: TestClient, tmp_path: Path) -> None:
    # First registered user is admin
    admin_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "dbadmin@example.com", "password": "Password!1234", "full_name": "DB Admin"},
    )
    assert admin_reg.status_code == 201
    admin_headers = {"Authorization": f"Bearer {admin_reg.json()['access_token']}"}

    # Second registered user is member (non-admin)
    member_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "member@example.com", "password": "Password!1234", "full_name": "Member"},
    )
    assert member_reg.status_code == 201
    member_headers = {"Authorization": f"Bearer {member_reg.json()['access_token']}"}

    overview = client.get("/api/v1/system/database", headers=admin_headers)
    assert overview.status_code == 200
    body = overview.json()
    assert body["is_admin"] is True
    provider_ids = [p["id"] for p in body["providers"]]
    assert {"neondb", "supabase", "postgres_local", "sqlite", "custom_sql", "firebase_firestore"} <= set(provider_ids)

    # Non-admin forbidden from testing/switching database
    denied = client.post(
        "/api/v1/system/database/test",
        headers=member_headers,
        json={"provider": "sqlite"},
    )
    assert denied.status_code == 403

    # Admin can test optional SQLite connectivity cleanly
    target_sqlite = f"sqlite:///{(tmp_path / 'verify_opt.db').as_posix()}"
    tested = client.post(
        "/api/v1/system/database/test",
        headers=admin_headers,
        json={"provider": "sqlite", "connection_url": target_sqlite},
    )
    assert tested.status_code == 200
    assert tested.json()["ok"] is True
    assert tested.json()["dialect"] == "sqlite"

    # Firebase stub informs cleanly with 501
    fb = client.post(
        "/api/v1/system/database/test",
        headers=admin_headers,
        json={"provider": "firebase_firestore"},
    )
    assert fb.status_code == 501
