"""Pluggable database backend provider contracts (SQL & NoSQL abstraction)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

DatabaseBackendKind = Literal["relational_sql", "document_nosql"]


@dataclass(frozen=True)
class DatabaseProviderSpec:
    """Catalog metadata describing a supported or extensible database backend."""

    id: str
    name: str
    backend_kind: DatabaseBackendKind
    driver: str
    supports_orm_migrations: bool
    is_cloud: bool
    is_optional_fallback: bool
    is_active_capable: bool
    dsn_template: str
    notes: str


class DatabaseProviderAdapter(ABC):
    """Unified adapter interface so LeadPulse can swap database engines cleanly."""

    provider_id: str
    display_name: str
    backend_kind: DatabaseBackendKind = "relational_sql"
    supports_orm_migrations: bool = True

    @abstractmethod
    def normalize_dsn(self, raw_url: str) -> str:
        """Normalize user-supplied DSN for the active driver."""

    def build_connect_args(self, normalized_url: str) -> dict[str, Any]:
        """Return driver-specific connect_args for SQLAlchemy / DBAPI."""
        return {}

    def build_engine_kwargs(self, normalized_url: str, *, is_serverless: bool = False) -> dict[str, Any]:
        """Return SQLAlchemy create_engine keyword arguments safe for this backend."""
        kwargs: dict[str, Any] = {
            "echo": False,
            "future": True,
            "connect_args": self.build_connect_args(normalized_url),
        }
        if is_serverless:
            from sqlalchemy.pool import NullPool

            # NullPool opens a fresh pooled connection directly; avoid extra `SELECT 1` round-trip per HTTP call.
            kwargs["poolclass"] = NullPool
            kwargs["pool_pre_ping"] = False
        else:
            kwargs["pool_pre_ping"] = True
            kwargs["pool_recycle"] = 300
        return kwargs


class DocumentDatabaseContract(DatabaseProviderAdapter, ABC):
    """
    Extensible contract for document/NoSQL backends (e.g., Firebase Firestore, MongoDB).

    Keeping collection names and serialization standardized lets future NoSQL repositories
    plug in without altering business/agent endpoints.
    """

    backend_kind: DatabaseBackendKind = "document_nosql"
    supports_orm_migrations: bool = False

    CORE_COLLECTIONS: tuple[str, ...] = (
        "users",
        "projects",
        "integrations",
        "background_jobs",
        "audit_logs",
        "website_analyses",
        "icps",
        "discovery_runs",
        "leads",
        "decision_makers",
        "contacts",
        "evidence_records",
        "lead_scores",
    )

    @abstractmethod
    def put_document(self, collection: str, doc_id: str, data: dict[str, Any]) -> None:
        """Persist or overwrite a document in a named collection."""

    @abstractmethod
    def get_document(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        """Fetch a document by ID."""
