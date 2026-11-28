"""Unit tests for Phase 3 discovery providers, contact enrichment, 6-state verification, and 0-100 scoring."""

from __future__ import annotations

import httpx

from app.agents import contact_verification
from app.agents.contact_enrichment import _extract_contacts_from_html
from app.models.intelligence import IdealCustomerProfile
from app.models.leads import Contact, DecisionMaker, Lead
from app.providers.discovery.base import DiscoveryQuery
from app.providers.discovery.google_places import GooglePlacesProvider
from app.providers.discovery.openstreetmap import OpenStreetMapProvider
from app.services.scoring import compute_lead_score


async def test_osm_provider_discovers_20_businesses() -> None:
    elements = [
        {
            "type": "node",
            "id": 1000 + i,
            "tags": {
                "name": f"Bright Smile Dental {i}",
                "amenity": "dentist",
                "website": f"https://dental{i}.example.com",
                "phone": f"+1-512-555-01{i:02d}",
                "addr:city": "Austin",
                "addr:state": "TX",
                "addr:country": "US",
            },
        }
        for i in range(1, 25)
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if "nominatim.openstreetmap.org" in str(request.url):
            return httpx.Response(
                200,
                json=[{"lat": "30.2672", "lon": "-97.7431", "boundingbox": ["30.1", "30.4", "-97.9", "-97.6"]}],
            )
        if "overpass-api.de" in str(request.url):
            return httpx.Response(200, json={"elements": elements})
        return httpx.Response(404)

    provider = OpenStreetMapProvider(transport=httpx.MockTransport(handler))
    res = await provider.discover(
        DiscoveryQuery(industry="Dental Clinics", location="Austin, TX", target_count=20)
    )
    assert len(res.businesses) == 20
    assert res.businesses[0].company_name == "Bright Smile Dental 1"
    assert res.businesses[0].source_provider == "openstreetmap"
    assert res.businesses[0].source_url == "https://www.openstreetmap.org/node/1001"


async def test_osm_provider_falls_back_to_photon_when_overpass_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "nominatim.openstreetmap.org" in url:
            return httpx.Response(
                200,
                json=[{"lat": "19.076", "lon": "72.877", "boundingbox": ["18.9", "19.2", "72.7", "73.0"]}],
            )
        if "overpass" in url:
            return httpx.Response(502, text="Bad Gateway")
        if "photon.komoot.io" in url:
            return httpx.Response(
                200,
                json={
                    "features": [
                        {
                            "properties": {
                                "name": "Grand Mumbai Events Hall",
                                "osm_id": 55501,
                                "osm_type": "W",
                                "osm_key": "amenity",
                                "osm_value": "events_venue",
                                "city": "Mumbai",
                                "state": "Maharashtra",
                                "country": "India",
                            }
                        }
                    ]
                },
            )
        return httpx.Response(404)

    provider = OpenStreetMapProvider(transport=httpx.MockTransport(handler))
    res = await provider.discover(
        DiscoveryQuery(industry="Event Management", location="Mumbai", target_count=5)
    )
    assert len(res.businesses) == 1
    assert res.businesses[0].company_name == "Grand Mumbai Events Hall"
    assert res.businesses[0].source_url == "https://www.openstreetmap.org/way/55501"
    assert any("Photon OpenStreetMap" in w for w in res.warnings)


async def test_google_places_provider_pagination() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                200,
                json={
                    "places": [
                        {
                            "id": "p1",
                            "displayName": {"text": "Alpha HVAC"},
                            "formattedAddress": "100 Main St, Austin, TX",
                            "websiteUri": "https://alphahvac.example.com",
                            "internationalPhoneNumber": "+1 512-555-0199",
                            "googleMapsUri": "https://maps.google.com/?cid=1",
                        }
                    ],
                    "nextPageToken": "tok-2",
                },
            )
        return httpx.Response(
            200,
            json={
                "places": [
                    {
                        "id": "p2",
                        "displayName": {"text": "Beta HVAC"},
                        "formattedAddress": "200 Oak St, Austin, TX",
                        "websiteUri": "https://betahvac.example.com",
                    }
                ]
            },
        )

    provider = GooglePlacesProvider(api_key="test-key", transport=httpx.MockTransport(handler))
    res = await provider.discover(
        DiscoveryQuery(business_category="HVAC", location="Austin, TX", target_count=2)
    )
    assert len(res.businesses) == 2
    assert calls == 2
    assert res.businesses[0].domain == "alphahvac.example.com"


def test_html_contact_extractor_finds_mailto_tel_and_jsonld() -> None:
    html = """
    <html><head>
      <script type="application/ld+json">
        {"@type": "Person", "name": "Jane Doe", "jobTitle": "Managing Partner", "email": "jane@clinic.example"}
      </script>
    </head><body>
      <a href="mailto:info@clinic.example">Email Us</a>
      <a href="tel:+14155552671">Call</a>
      <a href="https://www.linkedin.com/company/clinic-example">LinkedIn</a>
      <p>Backup contact: sara [at] clinic [dot] example</p>
      <img src="logo@2x.png" />
    </body></html>
    """
    emails, phones, socials, dms = _extract_contacts_from_html(html, "https://clinic.example/contact")
    email_map = dict(emails)
    assert email_map["info@clinic.example"] == "role"
    assert email_map["jane@clinic.example"] == "personal"
    assert email_map["sara@clinic.example"] == "personal"
    assert "+14155552671" in phones
    assert any(s[0] == "linkedin" for s in socials)
    assert dms[0][0] == "Jane Doe"


async def test_verification_states_never_overclaim_deliverability(monkeypatch) -> None:
    # Stub DNS MX check to simulate valid vs invalid domains cleanly offline
    monkeypatch.setattr(contact_verification, "_check_mx_sync", lambda dom: dom == "valid.example")

    class _FakeDB:
        def execute(self, *_args, **_kwargs):
            class _R:
                def scalars(self):
                    return self
                def first(self):
                    return None
            return _R()
        def flush(self):
            return None

    agent = contact_verification.ContactVerificationAgent()
    db = _FakeDB()

    bad = Contact(project_id="p", lead_id="l", contact_type="email", value="not-an-email")
    await agent.verify_contact(db, bad, check_dns=True)
    assert bad.verification_status == "unknown"

    no_mx = Contact(project_id="p", lead_id="l", contact_type="email", value="a@nomx.example")
    await agent.verify_contact(db, no_mx, check_dns=True)
    assert no_mx.verification_status == "unknown"
    assert no_mx.mx_valid is False

    mx_ok = Contact(project_id="p", lead_id="l", contact_type="email", value="a@valid.example")
    await agent.verify_contact(db, mx_ok, check_dns=True)
    assert mx_ok.verification_status == "domain_checked"
    assert mx_ok.mx_valid is True


def test_scoring_missing_data_never_awards_positive_points() -> None:
    icp = IdealCustomerProfile(
        project_id="p1",
        target_industries=["Dental Clinics"],
        target_company_types=["SMBs"],
        company_sizes=["11-50"],
        geographic_locations=["Austin, TX"],
        business_categories=["Dentist"],
        exclusion_criteria=["Chain Franchise"],
    )
    sparse_lead = Lead(
        id="l1",
        project_id="p1",
        dedupe_key="biz:1",
        company_name="Sparse Co",
        source_provider="openstreetmap",
    )
    score_sparse = compute_lead_score(sparse_lead, icp=icp, contacts=[], decision_makers=[])
    breakdown_map = {b["criterion"]: b for b in score_sparse.criteria_breakdown}
    assert breakdown_map["company_size_compatibility"]["earned_points"] == 0.0
    assert breakdown_map["geographic_compatibility"]["earned_points"] == 0.0
    assert breakdown_map["contact_availability"]["earned_points"] == 0.0

    rich_lead = Lead(
        id="l2",
        project_id="p1",
        dedupe_key="dom:bright.com",
        company_name="Bright Dental Austin",
        website_url="https://bright.com",
        domain="bright.com",
        industry="Dental Clinics",
        category="Dentist",
        location_full="Austin, TX, US",
        description="Family dental practice in Austin.",
        company_size="11-50",
        source_provider="openstreetmap",
        source_url="https://www.openstreetmap.org/node/1",
        enrichment_status="enriched",
    )
    score_rich = compute_lead_score(
        rich_lead,
        icp=icp,
        contacts=[Contact(project_id="p1", lead_id="l2", contact_type="email", value="hi@bright.com", verification_status="domain_checked")],
        decision_makers=[DecisionMaker(project_id="p1", lead_id="l2", full_name="Dr. Lee")],
    )
    assert score_rich.overall_score >= 70.0
    assert score_rich.priority == "high"

    excluded = Lead(
        id="l3",
        project_id="p1",
        dedupe_key="biz:3",
        company_name="National Chain Franchise Dental",
        source_provider="csv_import",
    )
    score_dq = compute_lead_score(excluded, icp=icp, contacts=[], decision_makers=[])
    assert score_dq.priority == "disqualified"
    assert score_dq.overall_score == 0.0
