"""OpenStreetMap (Nominatim + fast mirrored Overpass API + Photon OSM fallback) free discovery provider."""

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

_OVERPASS_MIRRORS: tuple[str, ...] = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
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
    "event": [("amenity", "events_venue"), ("tourism", "hotel"), ("office", "company")],
    "salon": [("shop", "hairdresser"), ("shop", "beauty")],
    "fitness": [("leisure", "fitness_centre")],
    "gym": [("leisure", "fitness_centre")],
    "auto": [("shop", "car_repair"), ("shop", "car")],
    "repair": [("shop", "car_repair"), ("craft", "electronics_repair")],
    "law": [("office", "lawyer")],
    "legal": [("office", "lawyer")],
    "accounting": [("office", "accountant")],
    "finance": [("office", "financial"), ("amenity", "bank")],
    "insurance": [("office", "insurance")],
    "real estate": [("office", "estate_agent")],
    "marketing": [("office", "advertising_agency"), ("office", "consulting")],
    "advertising": [("office", "advertising_agency")],
    "agency": [("office", "advertising_agency"), ("office", "consulting"), ("office", "it")],
    "design": [("office", "graphic_design"), ("office", "architect"), ("office", "consulting")],
    "software": [("office", "it"), ("office", "company")],
    "saas": [("office", "it"), ("office", "company")],
    "consulting": [("office", "consulting"), ("office", "company")],
    "logistics": [("office", "logistics"), ("office", "company")],
    "travel": [("shop", "travel_agency"), ("office", "travel_agent")],
    "retail": [("shop", "supermarket"), ("shop", "department_store"), ("shop", "mall")],
    "ecommerce": [("office", "it"), ("office", "company")],
    "school": [("amenity", "school"), ("amenity", "college")],
    "education": [("amenity", "school"), ("amenity", "college"), ("amenity", "university")],
}

_PHOTON_TYPE_MAP = {"N": "node", "W": "way", "R": "relation"}
_IGNORED_OSM_VALUES = {"government", "residential", "yes", "bus_stop", "apartments", "city", "suburb"}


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
    return matched[:3]


def _fmt_exc(exc: Exception) -> str:
    msg = str(exc).strip()
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


class OpenStreetMapProvider(BaseDiscoveryProvider):
    provider_id = "openstreetmap"
    display_name = "OpenStreetMap (Nominatim + Overpass)"
    requires_api_key = False

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    async def _photon_osm_fallback(
        self,
        client: httpx.AsyncClient,
        *,
        query: DiscoveryQuery,
        location: str,
        tags: list[tuple[str, str]],
        south: float,
        west: float,
        north: float,
        east: float,
    ) -> list[DiscoveredBusiness]:
        """Query Photon (live OpenStreetMap search index) by text & osm_tag within bounding box."""
        bbox_str = f"{west},{north},{east},{south}"
        terms = [
            t
            for t in [query.business_category, query.industry, *query.keywords]
            if t and "homepage" not in t.lower() and "offerings" not in t.lower()
        ]
        requests_plan: list[dict[str, str | int]] = []
        if terms:
            requests_plan.append(
                {
                    "q": f"{terms[0]} {location}",
                    "bbox": f"{west},{south},{east},{north}",
                    "limit": min(query.target_count, 30),
                }
            )
        for k, v in tags[:2]:
            requests_plan.append(
                {
                    "q": location,
                    "bbox": f"{west},{south},{east},{north}",
                    "osm_tag": f"{k}:{v}",
                    "limit": min(query.target_count, 30),
                }
            )
        if not requests_plan:
            requests_plan.append(
                {
                    "q": location,
                    "bbox": bbox_str,
                    "osm_tag": "office",
                    "limit": min(query.target_count, 30),
                }
            )

        seen_keys: set[str] = set()
        results: list[DiscoveredBusiness] = []

        for params in requests_plan:
            if len(results) >= query.target_count:
                break
            try:
                resp = await client.get("https://photon.komoot.io/api/", params=params, timeout=7.0)
                if resp.status_code != 200:
                    continue
                features = resp.json().get("features", [])
            except Exception:
                continue

            for feat in features:
                if len(results) >= query.target_count:
                    break
                props = feat.get("properties") or {}
                name = (props.get("name") or "").strip()
                osm_id = props.get("osm_id")
                osm_short = str(props.get("osm_type") or "N").upper()
                osm_type = _PHOTON_TYPE_MAP.get(osm_short, "node")
                osm_val = str(props.get("osm_value") or "").lower()
                osm_key = str(props.get("osm_key") or "").lower()

                if not name or osm_val in _IGNORED_OSM_VALUES or osm_key in {"highway", "natural", "boundary", "place"}:
                    continue
                dedupe = f"{osm_type}:{osm_id}" if osm_id else name.lower()
                if dedupe in seen_keys:
                    continue
                seen_keys.add(dedupe)

                street = " ".join(filter(None, [props.get("housenumber"), props.get("street")]))
                city = (props.get("city") or props.get("district") or props.get("locality") or "").strip()
                state = (props.get("state") or "").strip()
                country = (props.get("country") or "").strip()
                full_addr = ", ".join(filter(None, [street, city, state, country])) or location
                src_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else None

                results.append(
                    DiscoveredBusiness(
                        company_name=name,
                        website_url=None,
                        domain=None,
                        industry=query.industry or osm_val.replace("_", " ").title(),
                        category=osm_val or query.business_category,
                        location_full=full_addr,
                        city=city,
                        state=state,
                        country=country,
                        description=f"OpenStreetMap POI ({osm_key}={osm_val})",
                        source_provider=self.provider_id,
                        source_url=src_url,
                        contacts=[],
                    )
                )

        return results

    async def discover(self, query: DiscoveryQuery) -> DiscoveryBatchResult:
        settings = get_settings()
        headers = {"User-Agent": settings.crawl_user_agent, "Accept": "application/json"}
        location = (query.location or "United States").strip()
        warnings: list[str] = []

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(8.0, connect=4.0),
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
                raise DiscoveryProviderError(
                    f"Nominatim geocoding failed for {location!r}: {_fmt_exc(exc)}"
                ) from exc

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
            if (north - south) > 0.35 or (east - west) > 0.35:
                lat_c = float(places[0]["lat"])
                lon_c = float(places[0]["lon"])
                south, north = lat_c - 0.14, lat_c + 0.14
                west, east = lon_c - 0.14, lon_c + 0.14
                warnings.append(
                    f"Metro location {location!r} focused to a 0.28° core box so Overpass responds cleanly."
                )

            tags = _resolve_osm_tags(query)
            overpass_clauses = "\n".join(
                f'  nw["{k}"="{v}"]["name"]({south},{west},{north},{east});'
                for k, v in tags
            )
            overpass_ql = (
                f"[out:json][timeout:6];(\n{overpass_clauses}\n);"
                f"out center {min(query.target_count * 2, 80)};"
            )

            ov_data: dict | None = None
            mirror_errors: list[str] = []
            for mirror_url in _OVERPASS_MIRRORS:
                try:
                    ov_resp = await client.post(
                        mirror_url,
                        data={"data": overpass_ql},
                        timeout=6.0,
                    )
                    if ov_resp.status_code in {429, 502, 503, 504}:
                        mirror_errors.append(f"{mirror_url.split('/')[2]} HTTP {ov_resp.status_code}")
                        continue
                    ov_resp.raise_for_status()
                    ov_data = ov_resp.json()
                    break
                except Exception as exc:
                    mirror_errors.append(f"{mirror_url.split('/')[2]} ({_fmt_exc(exc)})")

            if ov_data is None:
                fallback_leads = await self._photon_osm_fallback(
                    client,
                    query=query,
                    location=location,
                    tags=tags,
                    south=south,
                    west=west,
                    north=north,
                    east=east,
                )
                if fallback_leads:
                    warnings.append(
                        f"Overpass mirrors busy ({'; '.join(mirror_errors)}); retrieved businesses via Photon OpenStreetMap index."
                    )
                    return DiscoveryBatchResult(businesses=fallback_leads, warnings=warnings)
                raise DiscoveryProviderError(
                    f"Overpass API mirrors unavailable ({'; '.join(mirror_errors)}). Try CSV Import or Google Places."
                )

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

            cat = (
                el_tags.get("office")
                or el_tags.get("amenity")
                or el_tags.get("tourism")
                or el_tags.get("shop")
                or el_tags.get("healthcare")
                or el_tags.get("leisure")
                or query.business_category
                or ""
            )

            results.append(
                DiscoveredBusiness(
                    company_name=name,
                    website_url=website,
                    domain=extract_domain(website),
                    industry=query.industry or cat.replace("_", " ").title(),
                    category=cat,
                    location_full=full_addr,
                    city=city,
                    state=state,
                    country=country,
                    description=el_tags.get("description") or f"OpenStreetMap listing ({cat})" if cat else "",
                    source_provider=self.provider_id,
                    source_url=src_url,
                    contacts=contacts,
                )
            )

        if not results:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(8.0, connect=4.0),
                headers=headers,
                transport=self._transport,
            ) as client:
                fallback_leads = await self._photon_osm_fallback(
                    client,
                    query=query,
                    location=location,
                    tags=tags,
                    south=south,
                    west=west,
                    north=north,
                    east=east,
                )
                if fallback_leads:
                    warnings.append(
                        f"Overpass returned 0 matches for '{location}'; supplemented via Photon OpenStreetMap index."
                    )
                    results = fallback_leads
                else:
                    warnings.append(
                        f"OpenStreetMap returned 0 tagged businesses in {location!r} for filters ({tags}). Try broader city/category or Google Places / CSV."
                    )

        return DiscoveryBatchResult(businesses=results, warnings=warnings)
