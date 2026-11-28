"""Official Google Places API (New) discovery provider."""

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


class GooglePlacesProvider(BaseDiscoveryProvider):
    provider_id = "google_places"
    display_name = "Google Places API (New)"
    requires_api_key = True

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not api_key:
            raise DiscoveryProviderError("Google Places API key is required.")
        self.api_key = api_key
        self._transport = transport

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        text_parts = [query.business_category or query.industry, *query.keywords[:2]]
        if query.location:
            text_parts.append(f"in {query.location}")
        text_query = " ".join(p.strip() for p in text_parts if p and p.strip()) or "B2B services"

        field_mask = ",".join(
            [
                "places.id",
                "places.displayName",
                "places.formattedAddress",
                "places.websiteUri",
                "places.internationalPhoneNumber",
                "places.primaryTypeDisplayName",
                "places.googleMapsUri",
                "places.editorialSummary",
                "places.rating",
                "places.userRatingCount",
                "nextPageToken",
            ]
        )

        businesses: list[DiscoveredBusiness] = []
        warnings: list[str] = []
        page_token: str | None = None

        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), transport=self._transport) as client:
            for _page in range(3):
                if len(businesses) >= query.target_count:
                    break
                body: dict[str, object] = {
                    "textQuery": text_query,
                    "pageSize": min(20, query.target_count - len(businesses)),
                }
                if page_token:
                    body["pageToken"] = page_token

                try:
                    resp = await client.post(
                        "https://places.googleapis.com/v1/places:searchText",
                        headers={
                            "X-Goog-Api-Key": self.api_key,
                            "X-Goog-FieldMask": field_mask,
                            "Content-Type": "application/json",
                        },
                        json=body,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                except Exception as exc:
                    raise DiscoveryProviderError(f"Google Places API error: {exc}") from exc

                for place in data.get("places", []):
                    name = ((place.get("displayName") or {}).get("text") or "").strip()
                    if not name:
                        continue
                    website = (place.get("websiteUri") or "").strip() or None
                    phone = (place.get("internationalPhoneNumber") or "").strip()
                    maps_url = place.get("googleMapsUri")
                    cat = ((place.get("primaryTypeDisplayName") or {}).get("text") or query.business_category).strip()
                    desc = ((place.get("editorialSummary") or {}).get("text") or "").strip()
                    addr = (place.get("formattedAddress") or "").strip()

                    contacts: list[DiscoveredContactHint] = []
                    if phone:
                        contacts.append(
                            DiscoveredContactHint(
                                contact_type="phone", value=phone, label="main_line", source_url=maps_url
                            )
                        )

                    businesses.append(
                        DiscoveredBusiness(
                            company_name=name,
                            website_url=website,
                            domain=extract_domain(website),
                            industry=query.industry or cat,
                            category=cat,
                            location_full=addr or query.location,
                            description=desc,
                            source_provider=self.provider_id,
                            source_url=maps_url,
                            contacts=contacts,
                            raw_metadata={
                                "place_id": place.get("id"),
                                "rating": place.get("rating"),
                                "review_count": place.get("userRatingCount"),
                            },
                        )
                    )

                page_token = data.get("nextPageToken")
                if not page_token:
                    break

        return DiscoveryBatchResult(businesses=businesses[: query.target_count], warnings=warnings)
