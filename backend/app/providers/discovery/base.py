"""Base contracts, normalization, deduplication, and provider catalog for Lead Discovery."""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field


class DiscoveryProviderError(RuntimeError):
    """Raised when a discovery provider call fails or lacks required credentials."""


class DiscoveryQuery(BaseModel):
    industry: str = ""
    location: str = ""
    business_category: str = ""
    company_size: str = ""
    keywords: list[str] = Field(default_factory=list)
    target_count: int = Field(default=20, ge=1, le=100)
    csv_rows: list[dict[str, Any]] = Field(default_factory=list)


class DiscoveredContactHint(BaseModel):
    contact_type: str
    value: str
    label: str = "unknown"
    source_url: str | None = None


class DiscoveredPersonHint(BaseModel):
    full_name: str
    role_title: str = ""
    profile_url: str | None = None
    source_url: str | None = None


class DiscoveredBusiness(BaseModel):
    company_name: str
    website_url: str | None = None
    domain: str | None = None
    industry: str = ""
    category: str = ""
    location_full: str = ""
    city: str = ""
    state: str = ""
    country: str = ""
    description: str = ""
    company_size: str | None = None
    source_provider: str
    source_url: str | None = None
    contacts: list[DiscoveredContactHint] = Field(default_factory=list)
    decision_makers: list[DiscoveredPersonHint] = Field(default_factory=list)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


@dataclass
class DiscoveryBatchResult:
    businesses: list[DiscoveredBusiness] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def extract_domain(url: str | None) -> str | None:
    if not url or not url.strip():
        return None
    cand = url.strip()
    if "://" not in cand:
        cand = f"https://{cand}"
    host = (urlparse(cand).hostname or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host or None


def compute_dedupe_key(company_name: str, domain: str | None, location_full: str) -> str:
    if domain:
        return f"dom:{domain.lower().strip()}"
    name_norm = re.sub(r"[^a-z0-9]+", " ", company_name.lower()).strip()
    loc_norm = re.sub(r"[^a-z0-9]+", " ", location_full.lower()).strip()
    digest = hashlib.sha1(f"{name_norm}|{loc_norm}".encode("utf-8")).hexdigest()[:20]
    return f"biz:{digest}"


class BaseDiscoveryProvider(ABC):
    provider_id: str
    display_name: str
    requires_api_key: bool = False

    @abstractmethod
    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        """Fetch real business records matching `query`, never inventing missing data."""


DISCOVERY_PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "id": "openstreetmap",
        "name": "OpenStreetMap (Nominatim + Overpass)",
        "mode": "free_oss",
        "requires_api_key": False,
        "note": "100% free OSS business/POI discovery by location and category; sparse websites on niche B2B.",
    },
    {
        "id": "google_places",
        "name": "Google Places API (New)",
        "mode": "cloud_paid",
        "requires_api_key": True,
        "note": "Official Google Places Text Search; high accuracy for local & SMB businesses (requires API key).",
    },
    {
        "id": "apollo",
        "name": "Apollo.io Organizations API",
        "mode": "cloud_paid",
        "requires_api_key": True,
        "note": "Licensed B2B company & headcount discovery via Apollo API key.",
    },
    {
        "id": "serper_search",
        "name": "Serper Google Search API",
        "mode": "cloud_paid",
        "requires_api_key": True,
        "note": "Official Search API discovering B2B websites matching ICP keywords & location.",
    },
    {
        "id": "csv_import",
        "name": "CSV / Bring Your Own List",
        "mode": "free_oss",
        "requires_api_key": False,
        "note": "Import legitimate business lists directly for enrichment, scoring, and opportunity analysis.",
    },
]
