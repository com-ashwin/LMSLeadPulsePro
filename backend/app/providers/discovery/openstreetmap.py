"""OpenStreetMap (Nominatim + Overpass API) free discovery provider."""

from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.providers.discovery.base import (
    BaseDiscoveryProvider,
    DiscoveredBusiness,
    DiscoveredContactHint,
    DiscoveryBatchResult,
    DiscoveryProviderError,
    DiscoveryQuery,
    extract_domain,
)

_CATEGORY_TAG_MAP: dict[str, list[tuple[str, str]]] = {
    "dental": [("amenity", "dentist"), ("healthcare", "dentist")],
    "dentist": [("amenity", "dentist"), ("healthcare", "dentist")],
    "clinic": [("amenity", "clinic"), ("healthcare", "clinic"), ("amenity", "doctors")],
    "hospital": [("amenity", "hospital")],
    "healthcare": [("amenity", "clinic"), ("amenity", "doctors"), ("amenity", "dentist")],
    "restaurant": [("amenity", "restaurant"), ("amenity", "cafe")],
    "cafe": [("amenity", "cafe")],
    "hotel": [("tourism", "hotel")],
    "salon": [("shop", "hairdresser"), ("shop", "beauty")],
    "fitness": [("leisure", "fitness_centre")],
    "gym": [("leisure", "fitness_centre")],
    "auto": [("shop", "car_repair"), ("shop", "car")],
    "repair": [("shop", "car_repair"), ("craft", "electronics_repair")],
    "law": [("office", "lawyer")],
    "legal": [("office", "lawyer")],
    "accounting": [("office", "accountant")],
    "real estate": [("office", "estate_agent")],
    "agency": [("office", "advertising_agency"), ("office", "consulting"), ("office", "it")],
    "software": [("office", "it"), ("office", "company")],
    "saas": [("office", "it"), ("office", "company")],
    "consulting": [("office", "consulting"), ("office", "company")],
    "logistics": [("office", "logistics"), ("office", "company")],
    "school": [("amenity", "school"), ("amenity", "college")],
    "education": [("amenity", "school"), ("amenity", "college"), ("amenity", "university")],
}


def _resolve_osm_tags(query: DiscoveryQuery) -> list[tuple[str, str]]:
    haystack = " ".join([query.business_category, query.industry, *query.keywords]).lower()
    matched: list[tuple[str, str]] = []
    for kw, pairs in _CATEGORY_TAG_MAP.items():
        if kw in haystack:
            for pair in pairs:
                if pair not in matched:
                    matched.append(pair)
    if not matched:
        matched = [("office", "company"), ("office", "it"), ("office", "consulting")]
    return matched[:4]


class OpenStreetMapProvider(BaseDiscoveryProvider):
    provider_id = "openstreetmap"
    display_name = "OpenStreetMap (Nominatim + Overpass)"
    requires_api_key = False

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        settings = get_settings()
        headers = {"User-Agent": settings.crawl_user_agent, "Accept": "application/json"}
        location = (query.location or "United States").strip()
        warnings: list[str] = []

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0),
            headers=headers,
            transport=self._transport,
        ) as client:
            try:
                nom_resp = await client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={"q": location, "format": "json", "limit": 1},
                )
                nom_resp.raise_for_status()
                places = nom_resp.json()
            except Exception as exc:
                raise DiscoveryProviderError(f"Nominatim geocoding failed for {location!r}: {exc}") from exc

            if not places:
                return DiscoveryBatchResult(
                    businesses=[],
                    warnings=[f"OpenStreetMap Nominatim found no region matching {location!r}."],
                )

            bbox = places[0].get("boundingbox")
            if not bbox or len(bbox) != 4:
                return DiscoveryBatchResult(
                    businesses=[],
                    warnings=[f"Missing bounding box for {location!r}."],
                )
            south, north, west, east = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
            if (north - south) > 1.5 or (east - west) > 1.5:
                lat_c = float(places[0]["lat"])
                lon_c = float(places[0]["lon"])
                south, north = lat_c - 0.35, lat_c + 0.35
                west, east = lon_c - 0.35, lon_c + 0.35
                warnings.append(
                    f"Broad location {location!r} centered to a 0.7° metro box for Overpass rate-limit safety."
                )

            tags = _resolve_osm_tags(query)
            overpass_clauses = "\n".join(
                f'  nwr["{k}"="{v}"]["name"]({south},{west},{north},{east});'
                for k, v in tags
            )
            overpass_ql = (
                f"[out:json][timeout:18];(\n{overpass_clauses}\n);"
                f"out center {min(query.target_count * 2, 120)};"
            )

            try:
                ov_resp = await client.post(
                    "https://overpass-api.de/api/interpreter",
                    data={"data": overpass_ql},
                )
                ov_resp.raise_for_status()
                ov_data = ov_resp.json()
            except Exception as exc:
                raise DiscoveryProviderError(f"Overpass API query failed: {exc}") from exc

        results: list[DiscoveredBusiness] = []
        for elem in ov_data.get("elements", []):
            if len(results) >= query.target_count:
                break
            el_tags = elem.get("tags") or {}
            name = (el_tags.get("name") or "").strip()
            if not name:
                continue

            website = (el_tags.get("website") or el_tags.get("contact:website") or "").strip() or None
            phone = (el_tags.get("phone") or el_tags.get("contact:phone") or "").strip()
            email = (el_tags.get("email") or el_tags.get("contact:email") or "").strip()

            street = " ".join(
                filter(None, [el_tags.get("addr:housenumber"), el_tags.get("addr:street")])
            )
            city = (el_tags.get("addr:city") or el_tags.get("addr:suburb") or "").strip()
            state = (el_tags.get("addr:state") or "").strip()
            country = (el_tags.get("addr:country") or "").strip()
            full_addr = ", ".join(filter(None, [street, city, state, country])) or location

            osm_type = elem.get("type", "node")
            osm_id = elem.get("id")
            src_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else None

            contacts: list[DiscoveredContactHint] = []
            if email:
                contacts.append(DiscoveredContactHint(contact_type="email", value=email.lower(), source_url=src_url))
            if phone:
                contacts.append(DiscoveredContactHint(contact_type="phone", value=phone, label="main_line", source_url=src_url))

            cat_val = (
                el_tags.get("office")
                or el_tags.get("amenity")
                or el_tags.get("shop")
                or el_tags.get("healthcare")
                or query.business_category
            )
            results.append(
                DiscoveredBusiness(
                    company_name=name,
                    website_url=website,
                    domain=extract_domain(website),
                    industry=query.industry or str(cat_val),
                    category=str(cat_val),
                    location_full=full_addr,
                    city=city,
                    state=state,
                    country=country,
                    description=(el_tags.get("description") or "").strip(),
                    company_size=None,
                    source_provider=self.provider_id,
                    source_url=src_url,
                    contacts=contacts,
                    raw_metadata={"osm_id": osm_id, "osm_type": osm_type},
                )
            )

        return DiscoveryBatchResult(businesses=results, warnings=warnings)
