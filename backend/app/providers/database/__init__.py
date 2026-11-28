"""Database provider registry exports."""

from app.providers.database.base import DatabaseProviderAdapter, DatabaseProviderSpec
from app.providers.database.registry import (
    DATABASE_PROVIDER_CATALOG,
    detect_provider_from_url,
    get_database_adapter,
    get_provider_spec,
    mask_database_url,
)

__all__ = [
    "DATABASE_PROVIDER_CATALOG",
    "DatabaseProviderAdapter",
    "DatabaseProviderSpec",
    "detect_provider_from_url",
    "get_database_adapter",
    "get_provider_spec",
    "mask_database_url",
]
