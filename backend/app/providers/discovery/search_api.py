"""Serper Google Search API discovery provider."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

from app.providers.discovery.base import (
    BaseDiscoveryProvider,
    DiscoveredBusiness,
    DiscoveryBatchResult,
    DiscoveryProviderError,
    DiscoveryQuery,
    extract_domain,
)


class SerperSearchProvider(BaseDiscoveryProvider):
    provider_id = "serper_search"
    display_name = "Serper Google Search API"
    requires_api_key = True

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not api_key:
            raise DiscoveryProviderError("Serper API key is required.")
        self.api_key = api_key
        self._transport = transport

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        q_str = " ".join(
            filter(
                None,
                [
                    query.business_category or query.industry,
                    *query.keywords[:3],
                    query.location,
                ],
            )
        ).strip() or "B2B company"

        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), transport=self._transport) as client:
            try:
                resp = await client.post(
                    "https://google.serper.dev/search",
                    headers={"X-API-KEY": self.api_key, "Content-Type": "application/json"},
                    json={"q": q_str, "num": min(query.target_count, 30)},
                )
                resp.raise_for_status()
                data = resp.json()
            except Exception as exc:
                raise DiscoveryProviderError(f"Serper API error: {exc}") from exc

        businesses: list[DiscoveredBusiness] = []
        for item in data.get("organic", []):
            link = (item.get("link") or "").strip()
            title = (item.get("title") or "").strip()
            if not link or not title:
                continue
            domain = extract_domain(link)
            if not domain:
                continue
            company_name = title.split(" - ")[0].split(" | ")[0].strip()[:180] or domain
            origin = f"{urlparse(link).scheme}://{urlparse(link).netloc}"
            businesses.append(
                DiscoveredBusiness(
                    company_name=company_name,
                    website_url=origin,
                    domain=domain,
                    industry=query.industry or query.business_category,
                    category=query.business_category,
                    location_full=query.location,
                    description=(item.get("snippet") or "").strip(),
                    source_provider=self.provider_id,
                    source_url=link,
                )
            )
        return DiscoveryBatchResult(businesses=businesses[: query.target_count])
