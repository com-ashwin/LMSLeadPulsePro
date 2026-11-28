"""Extensible NoSQL / Document database adapters (e.g., Firebase Firestore)."""

from __future__ import annotations

from typing import Any

from app.providers.database.base import DocumentDatabaseContract


class FirebaseFirestoreAdapter(DocumentDatabaseContract):
    """
    Document-store contract stub for Firebase Firestore.

    Installing `firebase-admin` and wiring a Firestore repository implementation lets
    LeadPulse target Firebase in a future phase without changing upstream API routes.
    Currently relational ORM migrations (`neondb`, `supabase`, `postgres_local`, `sqlite`)
    are active for transactional integrity.
    """

    provider_id = "firebase_firestore"
    display_name = "Firebase Firestore (Future Document Adapter)"

    def normalize_dsn(self, raw_url: str) -> str:
        return (raw_url or "").strip()

    def put_document(self, collection: str, doc_id: str, data: dict[str, Any]) -> None:
        raise NotImplementedError(
            "Firebase Firestore document repository is not enabled for ORM models yet. "
            "Use NeonDB, Supabase PostgreSQL, Local PostgreSQL, or Optional SQLite."
        )

    def get_document(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        raise NotImplementedError(
            "Firebase Firestore document repository is not enabled for ORM models yet. "
            "Use NeonDB, Supabase PostgreSQL, Local PostgreSQL, or Optional SQLite."
        )
