"""Database provider catalog, adapter factory, and credential-safe URL masking."""

from __future__ import annotations

from typing import Any

from sqlalchemy.engine import make_url

from app.providers.database.base import DatabaseProviderAdapter, DatabaseProviderSpec
from app.providers.database.nosql_providers import FirebaseFirestoreAdapter
from app.providers.database.sql_providers import (
    CustomSQLDatabaseProvider,
    LocalPostgresProvider,
    NeonDatabaseProvider,
    SQLiteOptionalProvider,
    SupabaseDatabaseProvider,
)

DATABASE_PROVIDER_CATALOG: tuple[DatabaseProviderSpec, ...] = (
    DatabaseProviderSpec(
        id="neondb",
        name="NeonDB (Serverless PostgreSQL)",
        backend_kind="relational_sql",
        driver="postgresql+psycopg",
        supports_orm_migrations=True,
        is_cloud=True,
        is_optional_fallback=False,
        is_active_capable=True,
        dsn_template="postgresql://USER:PASSWORD@ep-...-pooler...neon.tech/DB?sslmode=require",
        notes="Primary cloud serverless Postgres. Handles Neon pooler (`-pooler`) & SSL automatically.",
    ),
    DatabaseProviderSpec(
        id="supabase",
        name="Supabase (PostgreSQL)",
        backend_kind="relational_sql",
        driver="postgresql+psycopg",
        supports_orm_migrations=True,
        is_cloud=True,
        is_optional_fallback=False,
        is_active_capable=True,
        dsn_template="postgresql://postgres.REF:PASSWORD@aws-0-REGION.pooler.supabase.com:6543/postgres",
        notes="Supports Supabase direct (:5432) and Supavisor pooler (:6543) out of the box.",
    ),
    DatabaseProviderSpec(
        id="postgres_local",
        name="PostgreSQL (Local / Self-Hosted / RDS)",
        backend_kind="relational_sql",
        driver="postgresql+psycopg",
        supports_orm_migrations=True,
        is_cloud=False,
        is_optional_fallback=False,
        is_active_capable=True,
        dsn_template="postgresql+psycopg://postgres:PASSWORD@127.0.0.1:5432/leadpulse",
        notes="Dedicated PostgreSQL 12–17+ instance running locally, in Docker, or on a cloud VM.",
    ),
    DatabaseProviderSpec(
        id="sqlite",
        name="SQLite (Optional Local Fallback)",
        backend_kind="relational_sql",
        driver="sqlite",
        supports_orm_migrations=True,
        is_cloud=False,
        is_optional_fallback=True,
        is_active_capable=True,
        dsn_template="sqlite:///d:/Work/LeadPulse/backend/data/leadpulse.db",
        notes="Optional zero-config single-file database selectable by admins whenever desired.",
    ),
    DatabaseProviderSpec(
        id="custom_sql",
        name="Custom SQL Database (SQLAlchemy DSN)",
        backend_kind="relational_sql",
        driver="sqlalchemy",
        supports_orm_migrations=True,
        is_cloud=False,
        is_optional_fallback=False,
        is_active_capable=True,
        dsn_template="postgresql+psycopg://user:pass@host:port/dbname",
        notes="Connect any SQLAlchemy-compatible SQL engine (CockroachDB, AWS RDS, Cloud SQL, etc.).",
    ),
    DatabaseProviderSpec(
        id="firebase_firestore",
        name="Firebase Firestore (Future Document Adapter)",
        backend_kind="document_nosql",
        driver="firebase-admin",
        supports_orm_migrations=False,
        is_cloud=True,
        is_optional_fallback=False,
        is_active_capable=False,
        dsn_template="firebase://PROJECT_ID",
        notes="Adapter contract scaffolded; requires Firebase Admin SDK repository layer if selected later.",
    ),
)

_ADAPTER_MAP: dict[str, DatabaseProviderAdapter] = {
    "neondb": NeonDatabaseProvider(),
    "supabase": SupabaseDatabaseProvider(),
    "postgres_local": LocalPostgresProvider(),
    "sqlite": SQLiteOptionalProvider(),
    "custom_sql": CustomSQLDatabaseProvider(),
    "firebase_firestore": FirebaseFirestoreAdapter(),
}


def detect_provider_from_url(url: str) -> str:
    """Infer logical provider ID safely from a database URL."""
    lower = (url or "").strip().lower()
    if not lower or lower.startswith("sqlite"):
        return "sqlite"
    if "neon.tech" in lower:
        return "neondb"
    if "supabase." in lower:
        return "supabase"
    if lower.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        return "postgres_local"
    if lower.startswith("firebase://"):
        return "firebase_firestore"
    return "custom_sql"


def get_database_adapter(provider_id: str | None = None, url: str = "") -> DatabaseProviderAdapter:
    """Return concrete DatabaseProviderAdapter for a requested provider or inferred from DSN."""
    pid = (provider_id or "").strip().lower()
    if pid in {"", "auto"}:
        pid = detect_provider_from_url(url)
    return _ADAPTER_MAP.get(pid, _ADAPTER_MAP["custom_sql"])


def get_provider_spec(provider_id: str) -> DatabaseProviderSpec:
    for spec in DATABASE_PROVIDER_CATALOG:
        if spec.id == provider_id:
            return spec
    return DATABASE_PROVIDER_CATALOG[-2]


def mask_database_url(url: str, *, provider_hint: str | None = None) -> dict[str, Any]:
    """Extract non-sensitive display metadata (never returning username/password)."""
    pid = (
        provider_hint.strip().lower()
        if provider_hint and provider_hint not in {"", "auto"}
        else detect_provider_from_url(url)
    )
    spec = get_provider_spec(pid)
    raw = (url or "").strip()
    if raw.startswith("sqlite"):
        path_display = raw.replace("sqlite:///", "", 1)
        if len(path_display) > 48:
            path_display = "..." + path_display[-45:]
        return {
            "provider": pid,
            "provider_label": spec.name,
            "dialect": "sqlite",
            "host": "local-file",
            "database": path_display or ":memory:",
            "is_cloud": False,
        }

    try:
        parsed = make_url(raw)
        return {
            "provider": pid,
            "provider_label": spec.name,
            "dialect": parsed.get_dialect().name,
            "host": parsed.host or "unknown",
            "database": parsed.database or "unknown",
            "is_cloud": spec.is_cloud,
        }
    except Exception:
        return {
            "provider": pid,
            "provider_label": spec.name,
            "dialect": "unknown",
            "host": "masked",
            "database": "masked",
            "is_cloud": spec.is_cloud,
        }
