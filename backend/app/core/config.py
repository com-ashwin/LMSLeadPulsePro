"""Centralized application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Application settings with safe local development defaults."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LeadPulse"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8100

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Isolated local SQLite inside d:\Work\LeadPulse\backend\data by default;
    # swap to PostgreSQL 17 DSN (`postgresql+psycopg://...`) via .env.
    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'data' / 'leadpulse.db').as_posix()}"
    )

    # Security
    jwt_secret_key: str = "dev-only-change-me-leadpulse-jwt-secret-32chars"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7
    app_encryption_key: str = "dev-only-change-me-encryption-key-32bytes"

    # Background Worker
    enable_embedded_worker: bool = True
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
