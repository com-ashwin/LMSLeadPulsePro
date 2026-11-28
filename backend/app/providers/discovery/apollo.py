"""Apollo.io Organizations API discovery provider."""

from __future__ import annotations

import httpx

from app.providers.discovery.base import (
    BaseDiscoveryProvider,
    DiscoveredBusiness,
    DiscoveredContactHint,
    DiscoveryBatchResult,
    DiscoveryProviderError,
    DiscoveryQuery,
    extract_domain,
)


class ApolloDiscoveryProvider(BaseDiscoveryProvider):
    provider_id = "apollo"
    display_name = "Apollo.io Organizations API"
    requires_api_key = True

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not api_key:
            raise DiscoveryProviderError("Apollo.io API key is required.")
        self.api_key = api_key
        self._transport = transport

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        businesses: list[DiscoveredBusiness] = []
        per_page = min(25, query.target_count)
        pages = max(1, (query.target_count + per_page - 1) // per_page)

        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), transport=self._transport) as client:
            for page in range(1, min(pages, 4) + 1):
                if len(businesses) >= query.target_count:
                    break
                payload: dict[str, object] = {
                    "page": page,
                    "per_page": per_page,
                }
                if query.location:
                    payload["organization_locations"] = [query.location]
                q_terms = " ".join(
                    filter(None, [query.business_category, query.industry, *query.keywords[:3]])
                ).strip()
                if q_terms:
                    payload["q_organization_keyword_tags"] = [t for t in q_terms.split()[:5]]

                try:
                    resp = await client.post(
                        "https://api.apollo.io/api/v1/mixed_companies/search",
                        headers={
                            "X-Api-Key": self.api_key,
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                except Exception as exc:
                    raise DiscoveryProviderError(f"Apollo API error: {exc}") from exc

                orgs = data.get("organizations") or data.get("accounts") or []
                if not orgs:
                    break
                for org in orgs:
                    name = (org.get("name") or "").strip()
                    if not name:
                        continue
                    website = (org.get("website_url") or "").strip() or None
                    emp = org.get("estimated_num_employees")
                    size_str = str(emp) if emp is not None else None
                    phone = (org.get("phone") or "").strip()
                    city = (org.get("city") or "").strip()
                    state = (org.get("state") or "").strip()
                    country = (org.get("country") or "").strip()
                    loc = ", ".join(filter(None, [city, state, country]))
                    src_url = org.get("linkedin_url") or website

                    contacts: list[DiscoveredContactHint] = []
                    if phone:
                        contacts.append(
                            DiscoveredContactHint(
                                contact_type="phone", value=phone, label="main_line", source_url=src_url
                            )
                        )

                    businesses.append(
                        DiscoveredBusiness(
                            company_name=name,
                            website_url=website,
                            domain=extract_domain(website) or org.get("primary_domain"),
                            industry=(org.get("industry") or query.industry or "").strip(),
                            category=query.business_category or (org.get("industry") or ""),
                            location_full=loc or query.location,
                            city=city,
                            state=state,
                            country=country,
                            description=(org.get("short_description") or "").strip(),
                            company_size=size_str,
                            source_provider=self.provider_id,
                            source_url=src_url,
                            contacts=contacts,
                            raw_metadata={"apollo_id": org.get("id")},
                        )
                    )

        return DiscoveryBatchResult(businesses=businesses[: query.target_count])
