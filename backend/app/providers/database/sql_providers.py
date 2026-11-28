"""Relational SQL database adapters: NeonDB, Supabase, Local Postgres, SQLite (Optional), Custom SQL."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.providers.database.base import DatabaseProviderAdapter


def _normalize_psycopg3_postgres_url(raw_url: str, *, require_ssl_if_remote: bool = False) -> str:
    raw = (raw_url or "").strip()
    if raw.startswith("postgres://"):
        raw = "postgresql+psycopg://" + raw[len("postgres://") :]
    elif raw.startswith("postgresql://"):
        raw = "postgresql+psycopg://" + raw[len("postgresql://") :]

    if not raw.startswith("postgresql+psycopg://"):
        return raw

    if require_ssl_if_remote:
        parts = urlsplit(raw)
        host = (parts.hostname or "").lower()
        is_local = host in {"localhost", "127.0.0.1", "::1"}
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        if not is_local and "sslmode" not in query:
            query["sslmode"] = "require"
            raw = urlunsplit(
                (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
            )
    return raw


def _is_pgbouncer_pooler_url(url: str) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return (
        "-pooler" in host
        or "pooler." in host
        or parts.port == 6543
        or "pgbouncer=true" in parts.query.lower()
    )


class NeonDatabaseProvider(DatabaseProviderAdapter):
    """Neon Serverless PostgreSQL adapter (supports pooled `-pooler` & direct hosts)."""

    provider_id = "neondb"
    display_name = "NeonDB (Serverless PostgreSQL)"

    def normalize_dsn(self, raw_url: str) -> str:
        return _normalize_psycopg3_postgres_url(raw_url, require_ssl_if_remote=True)

    def build_connect_args(self, normalized_url: str) -> dict[str, Any]:
        # Neon's PgBouncer transaction pooler (`-pooler`) rejects multi-statement prepared cache collisions.
        if _is_pgbouncer_pooler_url(normalized_url):
            return {"prepare_threshold": None}
        return {}


class SupabaseDatabaseProvider(DatabaseProviderAdapter):
    """Supabase PostgreSQL adapter (direct :5432 or Supavisor transaction pooler :6543)."""

    provider_id = "supabase"
    display_name = "Supabase (PostgreSQL)"

    def normalize_dsn(self, raw_url: str) -> str:
        return _normalize_psycopg3_postgres_url(raw_url, require_ssl_if_remote=True)

    def build_connect_args(self, normalized_url: str) -> dict[str, Any]:
        if _is_pgbouncer_pooler_url(normalized_url):
            return {"prepare_threshold": None}
        return {}


class LocalPostgresProvider(DatabaseProviderAdapter):
    """Localhost / Docker / RDS / VPS PostgreSQL adapter."""

    provider_id = "postgres_local"
    display_name = "PostgreSQL (Local / Self-Hosted)"

    def normalize_dsn(self, raw_url: str) -> str:
        return _normalize_psycopg3_postgres_url(raw_url, require_ssl_if_remote=False)


class SQLiteOptionalProvider(DatabaseProviderAdapter):
    """Optional zero-config local/isolated SQLite adapter (admin-selectable)."""

    provider_id = "sqlite"
    display_name = "SQLite (Optional Isolated Local)"

    def normalize_dsn(self, raw_url: str) -> str:
        raw = (raw_url or "").strip()
        if not raw:
            return "sqlite:///./data/leadpulse.db"
        if raw.startswith("sqlite:///") and raw != "sqlite:///:memory:":
            raw_path = raw.replace("sqlite:///", "", 1)
            Path(raw_path).resolve().parent.mkdir(parents=True, exist_ok=True)
        return raw

    def build_connect_args(self, normalized_url: str) -> dict[str, Any]:
        return {"check_same_thread": False}

    def build_engine_kwargs(self, normalized_url: str, *, is_serverless: bool = False) -> dict[str, Any]:
        return {
            "echo": False,
            "future": True,
            "pool_pre_ping": True,
            "connect_args": self.build_connect_args(normalized_url),
        }


class CustomSQLDatabaseProvider(DatabaseProviderAdapter):
    """Generic SQLAlchemy URL adapter for future SQL databases (MySQL, CockroachDB, etc.)."""

    provider_id = "custom_sql"
    display_name = "Custom SQLAlchemy Database"

    def normalize_dsn(self, raw_url: str) -> str:
        raw = (raw_url or "").strip()
        if raw.startswith(("postgres://", "postgresql://")):
            return _normalize_psycopg3_postgres_url(raw, require_ssl_if_remote=False)
        return raw

    def build_connect_args(self, normalized_url: str) -> dict[str, Any]:
        if _is_pgbouncer_pooler_url(normalized_url):
            return {"prepare_threshold": None}
        return {}
