"""System database adapter catalog, runtime health testing, and optional SQLite/Postgres switching."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.api.deps import get_current_user
from app.core.config import ENV_FILE, IS_VERCEL, default_sqlite_url, get_settings, reload_settings
from app.core.database import Base, get_active_db_metadata, switch_database_engine
from app.models.user import User
from app.providers.database import (
    DATABASE_PROVIDER_CATALOG,
    get_database_adapter,
    mask_database_url,
)

router = APIRouter(prefix="/system/database", tags=["database"])


class DatabaseTestRequest(BaseModel):
    provider: str
    connection_url: str | None = Field(default=None, max_length=1000)


class DatabaseSelectRequest(BaseModel):
    provider: str
    connection_url: str | None = Field(default=None, max_length=1000)
    persist_to_env: bool = True
    create_schema: bool = True


def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace administrators can test or switch database providers.",
        )


def _resolve_target_url(provider: str, supplied_url: str | None) -> str:
    settings = get_settings()
    clean = (supplied_url or "").strip()
    if clean:
        return clean
    if provider == "sqlite":
        return (settings.optional_sqlite_url or "").strip() or default_sqlite_url()
    if provider == "neondb":
        url = (
            (settings.neon_database_url or "").strip()
            or (settings.postgres_url or "").strip()
            or (settings.postgres_prisma_url or "").strip()
            or (settings.database_url if "neon.tech" in settings.database_url else "")
        )
        if url:
            return url
    elif provider == "supabase":
        url = (
            (settings.supabase_db_url or "").strip()
            or (settings.database_url if "supabase." in settings.database_url else "")
        )
        if url:
            return url
    elif provider == "postgres_local":
        url = (
            (settings.local_postgres_url or "").strip()
            or (
                settings.database_url
                if settings.database_url.startswith("postgresql")
                and "neon.tech" not in settings.database_url
                and "supabase." not in settings.database_url
                else ""
            )
        )
        if url:
            return url
    elif provider == "custom_sql" and settings.database_url and not settings.database_url.startswith("sqlite"):
        return settings.database_url

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"No connection string configured for '{provider}'. Provide a connection URL first.",
    )


def _update_env_file(env_path: Path, updates: dict[str, str]) -> None:
    existing_lines: list[str] = []
    if env_path.exists():
        existing_lines = env_path.read_text(encoding="utf-8").splitlines()

    seen_keys: set[str] = set()
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        key = line.split("=", 1)[0].strip()
        if key in updates:
            new_lines.append(f"{key}={updates[key]}")
            seen_keys.add(key)
        else:
            new_lines.append(line)

    for key, val in updates.items():
        if key not in seen_keys:
            new_lines.append(f"{key}={val}")

    env_path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")


@router.get("")
def get_database_overview(user: User = Depends(get_current_user)) -> dict[str, Any]:
    """Return active DB provider metadata, configured optional profiles, and full catalog."""
    settings = get_settings()
    active = get_active_db_metadata()

    configured_profiles: dict[str, dict[str, Any]] = {}
    candidates = {
        "neondb": (
            (settings.neon_database_url or "").strip()
            or (settings.postgres_url or "").strip()
            or (settings.database_url if "neon.tech" in settings.database_url else "")
        ),
        "supabase": (
            (settings.supabase_db_url or "").strip()
            or (settings.database_url if "supabase." in settings.database_url else "")
        ),
        "postgres_local": (settings.local_postgres_url or "").strip(),
        "sqlite": (settings.optional_sqlite_url or "").strip() or default_sqlite_url(),
    }
    for pid, url_val in candidates.items():
        if url_val:
            masked = mask_database_url(url_val, provider_hint=pid)
            configured_profiles[pid] = {
                "configured": True,
                "host": masked["host"],
                "database": masked["database"],
            }
        else:
            configured_profiles[pid] = {"configured": False, "host": None, "database": None}

    return {
        "is_admin": user.role == "admin",
        "serverless_readonly": IS_VERCEL,
        "db_provider_setting": settings.db_provider,
        "active": {
            **active,
            "is_optional_sqlite": active["dialect"] == "sqlite",
            "persistent": not (IS_VERCEL and active["dialect"] == "sqlite"),
        },
        "configured_profiles": configured_profiles,
        "providers": [
            {
                "id": spec.id,
                "name": spec.name,
                "backend_kind": spec.backend_kind,
                "driver": spec.driver,
                "supports_orm_migrations": spec.supports_orm_migrations,
                "is_cloud": spec.is_cloud,
                "is_optional_fallback": spec.is_optional_fallback,
                "is_active_capable": spec.is_active_capable,
                "dsn_template": spec.dsn_template,
                "notes": spec.notes,
            }
            for spec in DATABASE_PROVIDER_CATALOG
        ],
    }


@router.post("/test")
def test_database_connection(
    payload: DatabaseTestRequest,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Admin-only live connection check against NeonDB, Supabase, Postgres, or Optional SQLite."""
    _require_admin(user)
    if payload.provider == "firebase_firestore":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Firebase Firestore is scaffolded as a DocumentDatabaseContract adapter for future use; select a SQL backend (NeonDB, Supabase, Local Postgres, or Optional SQLite).",
        )

    raw_url = _resolve_target_url(payload.provider, payload.connection_url)
    adapter = get_database_adapter(payload.provider, raw_url)
    normalized = adapter.normalize_dsn(raw_url)
    masked = mask_database_url(normalized, provider_hint=payload.provider)

    started = time.perf_counter()
    probe_engine = create_engine(
        normalized,
        poolclass=NullPool,
        connect_args=adapter.build_connect_args(normalized),
        future=True,
    )
    try:
        with probe_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return {
            "ok": True,
            "provider": payload.provider,
            "dialect": masked["dialect"],
            "host": masked["host"],
            "database": masked["database"],
            "latency_ms": latency_ms,
            "message": f"Connected to {masked['provider_label']} ({masked['database']}) in {latency_ms} ms.",
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database connection check failed: {type(exc).__name__}",
        ) from exc
    finally:
        probe_engine.dispose()


@router.post("/select")
def select_database_provider(
    payload: DatabaseSelectRequest,
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Admin-only runtime database switcher.

    Verifies target connection, ensures schema exists, swaps active engine/SessionLocal,
    and updates gitignored `.env` locally (keeping Neon/Supabase/SQLite presets preserved).
    """
    _require_admin(user)
    if payload.provider == "firebase_firestore":
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Firebase Firestore adapter requires enabling the DocumentStore repository layer.",
        )

    if IS_VERCEL:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="On Vercel serverless deployments, update DB_PROVIDER and DATABASE_URL in Vercel Environment Variables and redeploy.",
        )

    raw_url = _resolve_target_url(payload.provider, payload.connection_url)
    adapter = get_database_adapter(payload.provider, raw_url)
    normalized = adapter.normalize_dsn(raw_url)

    # Probe connection & bootstrap schema before switching live traffic
    probe_engine = create_engine(
        normalized,
        poolclass=NullPool,
        connect_args=adapter.build_connect_args(normalized),
        future=True,
    )
    try:
        with probe_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        if payload.create_schema:
            Base.metadata.create_all(bind=probe_engine)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot switch database; target connection failed ({type(exc).__name__}).",
        ) from exc
    finally:
        probe_engine.dispose()

    os.environ["DB_PROVIDER"] = payload.provider
    os.environ["DATABASE_URL"] = normalized
    provider_env_key = {
        "neondb": "NEON_DATABASE_URL",
        "supabase": "SUPABASE_DB_URL",
        "postgres_local": "LOCAL_POSTGRES_URL",
        "sqlite": "OPTIONAL_SQLITE_URL",
    }.get(payload.provider)
    if provider_env_key:
        os.environ[provider_env_key] = raw_url

    if payload.persist_to_env:
        env_updates = {
            "DB_PROVIDER": payload.provider,
            "DATABASE_URL": normalized,
        }
        if provider_env_key:
            env_updates[provider_env_key] = raw_url
        _update_env_file(ENV_FILE, env_updates)

    reload_settings()
    switch_database_engine(normalized, provider_id=payload.provider)
    masked = get_active_db_metadata()
    return {
        "switched": True,
        "persisted_to_env": payload.persist_to_env,
        "active": {
            **masked,
            "is_optional_sqlite": masked["dialect"] == "sqlite",
            "persistent": True,
        },
        "message": f"Switched active database to {masked['provider_label']} ({masked['database']}).",
    }
