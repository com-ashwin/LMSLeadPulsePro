"""Resolver building configured discovery providers from project vault."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.platform import IntegrationConfig
from app.providers.discovery.apollo import ApolloDiscoveryProvider
from app.providers.discovery.base import BaseDiscoveryProvider, DiscoveryProviderError
from app.providers.discovery.csv_import import CSVImportProvider
from app.providers.discovery.google_places import GooglePlacesProvider
from app.providers.discovery.openstreetmap import OpenStreetMapProvider
from app.providers.discovery.search_api import SerperSearchProvider


def resolve_discovery_provider(db: Session, project_id: str, provider_id: str) -> BaseDiscoveryProvider:
    pid = provider_id.strip().lower()
    if pid == "openstreetmap":
        return OpenStreetMapProvider()
    if pid == "csv_import":
        return CSVImportProvider()

    row = (
        db.execute(
            select(IntegrationConfig).where(
                IntegrationConfig.project_id == project_id,
                IntegrationConfig.provider == pid,
                IntegrationConfig.is_active.is_(True),
            )
        )
        .scalars()
        .first()
    )
    api_key = decrypt_secret(row.encrypted_api_key) if (row and row.encrypted_api_key) else ""

    if pid == "google_places":
        return GooglePlacesProvider(api_key=api_key)
    if pid == "apollo":
        return ApolloDiscoveryProvider(api_key=api_key)
    if pid == "serper_search":
        return SerperSearchProvider(api_key=api_key)

    raise DiscoveryProviderError(f"Unsupported discovery provider: {provider_id!r}")
