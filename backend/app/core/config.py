"""Centralized application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.providers.database import detect_provider_from_url, get_database_adapter

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"
IS_VERCEL = os.environ.get("VERCEL") == "1"


def default_sqlite_url() -> str:
    if IS_VERCEL:
        # Fallback for unconfigured Vercel previews (ephemeral; attach PostgreSQL in production).
        return "sqlite:////tmp/leadpulse.db"
    return f"sqlite:///{(BACKEND_DIR / 'data' / 'leadpulse.db').as_posix()}"


class Settings(BaseSettings):
    """Application settings with modular database provider resolution (NeonDB / Supabase / Postgres / Optional SQLite)."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LeadPulse"
    app_env: str = "production" if IS_VERCEL else "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8100

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Pluggable Database Selection (`auto` | `neondb` | `supabase` | `postgres_local` | `sqlite` | `custom_sql`)
    db_provider: str = "auto"
    database_url: str = ""
    neon_database_url: str = ""
    postgres_url: str = ""
    postgres_prisma_url: str = ""
    supabase_db_url: str = ""
    local_postgres_url: str = ""
    optional_sqlite_url: str = ""
    active_database_provider: str = "sqlite"

    @model_validator(mode="after")
    def _resolve_database_target(self) -> "Settings":
        provider_pref = (self.db_provider or "auto").strip().lower()
        explicit_db_arg = "database_url" in self.model_fields_set and bool((self.database_url or "").strip())

        if explicit_db_arg and provider_pref == "auto":
            raw_url = self.database_url.strip()
        elif explicit_db_arg and provider_pref != "sqlite":
            raw_url = self.database_url.strip()
        elif provider_pref == "sqlite":
            raw_url = (self.optional_sqlite_url or "").strip() or default_sqlite_url()
        elif provider_pref == "neondb":
            raw_url = (
                (self.neon_database_url or "").strip()
                or (self.database_url or "").strip()
                or (self.postgres_url or "").strip()
                or (self.postgres_prisma_url or "").strip()
                or default_sqlite_url()
            )
        elif provider_pref == "supabase":
            raw_url = (
                (self.supabase_db_url or "").strip()
                or (self.database_url or "").strip()
                or (self.postgres_url or "").strip()
                or default_sqlite_url()
            )
        elif provider_pref == "postgres_local":
            raw_url = (
                (self.local_postgres_url or "").strip()
                or (self.database_url or "").strip()
                or (self.postgres_url or "").strip()
                or default_sqlite_url()
            )
        else:
            raw_url = (
                (self.database_url or "").strip()
                or (self.neon_database_url or "").strip()
                or (self.postgres_url or "").strip()
                or (self.postgres_prisma_url or "").strip()
                or (self.supabase_db_url or "").strip()
                or (self.local_postgres_url or "").strip()
                or (self.optional_sqlite_url or "").strip()
                or default_sqlite_url()
            )

        inferred = detect_provider_from_url(raw_url)
        resolved_provider = inferred if provider_pref in {"", "auto"} else (
            inferred if (provider_pref == "custom_sql" or raw_url == default_sqlite_url()) else provider_pref
        )
        if explicit_db_arg:
            resolved_provider = inferred

        adapter = get_database_adapter(resolved_provider, raw_url)
        self.database_url = adapter.normalize_dsn(raw_url)
        self.active_database_provider = detect_provider_from_url(self.database_url)
        return self

    # Security
    jwt_secret_key: str = "dev-only-change-me-leadpulse-jwt-secret-32chars"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7
    app_encryption_key: str = "dev-only-change-me-encryption-key-32bytes"

    # Background Worker (disabled automatically in Vercel serverless functions)
    enable_embedded_worker: bool = Field(default=not IS_VERCEL)
    worker_poll_interval_seconds: float = 1.5

    # Default AI Provider (cloud-first defaults; Ollama remains an optional preset)
    default_ai_provider: str = "gemini"
    default_ai_model: str = "gemini-3.8-flash"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = ""
    openrouter_api_key: str = ""
    groq_api_key: str = ""
    anthropic_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434/v1"

    # Crawling & SSRF Limits
    crawl_max_pages: int = 8
    crawl_timeout_seconds: float = 12.0
    crawl_max_bytes: int = 5_242_880
    crawl_user_agent: str = "LeadPulseBot/1.0 (+https://leadpulse.local/bot)"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    """Clear settings cache so updated .env/environment DB config takes effect immediately."""
    get_settings.cache_clear()
    return get_settings()
