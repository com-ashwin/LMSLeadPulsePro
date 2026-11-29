"""Generic SSRF-checked REST Discovery adapter for user-defined Discovery Vault APIs."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.ssrf import UnsafeURLError, validate_public_http_url
from app.providers.discovery.base import (
    BaseDiscoveryProvider,
    DiscoveredBusiness,
    DiscoveredContactHint,
    DiscoveryBatchResult,
    DiscoveryProviderError,
    DiscoveryQuery,
    extract_domain,
)


class CustomHTTPDiscoveryProvider(BaseDiscoveryProvider):
    """Calls a project's user-configured Discovery REST endpoint safely."""

    requires_api_key = False

    def __init__(
        self,
        *,
        provider_id: str,
        display_name: str,
        base_url: str,
        api_key: str = "",
        auth_mode: str = "bearer",
    ) -> None:
        self.provider_id = provider_id
        self.display_name = display_name or provider_id
        self._base_url = (base_url or "").strip()
        self._api_key = (api_key or "").strip()
        self._auth_mode = (auth_mode or "bearer").strip().lower()

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        if not self._base_url:
            raise DiscoveryProviderError(
                f"Custom discovery adapter '{self.display_name}' needs an Endpoint Base URL in Integrations."
            )
        try:
            validated_url = validate_public_http_url(self._base_url, resolve_dns=True)
        except UnsafeURLError as exc:
            raise DiscoveryProviderError(f"Blocked custom endpoint URL: {exc}") from exc

        headers: dict[str, str] = {"Accept": "application/json"}
        params: dict[str, str] = {
            "q": " ".join(p for p in [query.business_category or query.industry, query.location] if p).strip(),
            "industry": query.industry,
            "location": query.location,
            "limit": str(query.target_count),
        }
        if self._api_key:
            if self._auth_mode == "x_api_key":
                headers["X-API-Key"] = self._api_key
            elif self._auth_mode == "query_param":
                params["api_key"] = self._api_key
            else:
                headers["Authorization"] = f"Bearer {self._api_key}"

        async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
            resp = await client.get(validated_url, params=params, headers=headers)
            if resp.status_code >= 400:
                raise DiscoveryProviderError(
                    f"Custom provider '{self.display_name}' returned HTTP {resp.status_code}."
                )
            data = resp.json()

        raw_items: list[dict[str, Any]] = []
        if isinstance(data, list):
            raw_items = [x for x in data if isinstance(x, dict)]
        elif isinstance(data, dict):
            for key in ("results", "items", "businesses", "organizations", "places", "data"):
                val = data.get(key)
                if isinstance(val, list):
                    raw_items = [x for x in val if isinstance(x, dict)]
                    break

        businesses: list[DiscoveredBusiness] = []
        for item in raw_items[: query.target_count]:
            name = str(item.get("company_name") or item.get("name") or item.get("title") or "").strip()
            if not name:
                continue
            site = item.get("website_url") or item.get("website") or item.get("url")
            website_url = str(site).strip() if site else None
            contacts: list[DiscoveredContactHint] = []
            email_val = str(item.get("email") or "").strip()
            phone_val = str(item.get("phone") or "").strip()
            if email_val:
                contacts.append(
                    DiscoveredContactHint(
                        contact_type="email", value=email_val, label="public", source_url=website_url
                    )
                )
            if phone_val:
                contacts.append(
                    DiscoveredContactHint(
                        contact_type="phone", value=phone_val, label="public", source_url=website_url
                    )
                )
            businesses.append(
                DiscoveredBusiness(
                    company_name=name,
                    website_url=website_url,
                    domain=extract_domain(website_url),
                    industry=str(item.get("industry") or query.industry or "").strip(),
                    category=str(item.get("category") or query.business_category or "").strip(),
                    location_full=str(item.get("location") or query.location or "").strip(),
                    description=str(item.get("description") or item.get("snippet") or "").strip(),
                    company_size=str(item.get("company_size") or "") or None,
                    source_provider=self.provider_id,
                    source_url=str(item.get("source_url") or website_url or validated_url),
                    contacts=contacts,
                )
            )
        warnings: list[str] = []
        if not businesses:
            warnings.append(f"'{self.display_name}' returned 0 structured business records.")
        return DiscoveryBatchResult(businesses=businesses, warnings=warnings)
