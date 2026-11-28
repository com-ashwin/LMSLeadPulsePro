"""Unit tests for Phase 4 passive website signals, opportunity classification, pitch generation & exports."""

from __future__ import annotations

import io
import json
import uuid

import httpx
from openpyxl import load_workbook

from app.agents.opportunity_intelligence import OpportunityIntelligenceAgent
from app.agents.pitch_generation import (
    PITCH_FORMATS,
    PITCH_TONES,
    PitchGenerationAgent,
    verify_no_fabrication,
)
from app.models.leads import Contact, EvidenceRecord, Lead, LeadScore
from app.models.project import Project
from app.services.exporter import (
    export_csv_bytes,
    export_json_bytes,
    export_pdf_bytes,
    export_xlsx_bytes,
)
from app.services.signals import inspect_website_signals


async def test_signal_inspector_separates_observed_facts_and_hypotheses() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /", headers={"content-type": "text/plain"})
        html = """
        <html>
          <head><title>Legacy Clinic</title></head>
          <body>
            <h1>Family Care</h1>
            <p>Call us for manual appointments.</p>
            <footer>Copyright 2020 Legacy Clinic</footer>
          </body>
        </html>
        """
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    transport = httpx.MockTransport(_handler)
    report = await inspect_website_signals(
        "http://legacyclinic.example",
        max_pages=2,
        transport=transport,
        resolve_dns=False,
    )
    assert report.reachable is True
    by_type = {s.signal_type: s for s in report.signals}

    # Factual DOM / HTTP observations
    assert "missing_https" in by_type
    assert by_type["missing_https"].fact_classification == "observed_fact"
    assert "missing_mobile_viewport" in by_type
    assert by_type["missing_mobile_viewport"].fact_classification == "observed_fact"
    assert "missing_lead_capture_form" in by_type
    assert by_type["missing_lead_capture_form"].fact_classification == "observed_fact"
    assert "outdated_copyright" in by_type
    assert by_type["outdated_copyright"].fact_classification == "observed_fact"

    # Investigation hypotheses (not guaranteed problems)
    assert "missing_online_booking" in by_type
    assert by_type["missing_online_booking"].fact_classification == "hypothesis"


async def test_signal_inspector_missing_site_marks_fact_without_fake_dom() -> None:
    report = await inspect_website_signals(None, resolve_dns=False)
    assert report.reachable is False
    assert len(report.signals) == 1
    assert report.signals[0].signal_type == "digital_presence_gap"


async def test_pitch_agent_8_tones_x_7_formats_and_no_fabrication_guard() -> None:
    assert len(PITCH_TONES) == 8
    assert len(PITCH_FORMATS) == 7

    ok, warns = verify_no_fabrication(
        subject_line="Quick idea for [Company Name]",
        body="We guarantee 300% ROI and we spoke last Tuesday!",
        pitch_format="cold_email",
        has_evidence=True,
    )
    assert ok is False
    assert len(warns) >= 2

    project = Project(
        id=str(uuid.uuid4()),
        owner_id=str(uuid.uuid4()),
        name="BookingFlow AI",
        business_description="Automated scheduling & online lead capture",
        product_details="Instant website intake forms and 24/7 appointment booking",
    )
    lead = Lead(
        id=str(uuid.uuid4()),
        project_id=project.id,
        company_name="BrightSmile Dental",
        website_url="https://brightsmile.example",
        domain="brightsmile.example",
        industry="Dental Clinics",
        location_full="Austin, TX",
        description="Local family dental office.",
    )
    report = await inspect_website_signals(None, resolve_dns=False)
    opps = await OpportunityIntelligenceAgent().generate_opportunities(
        project=project,
        analysis=None,
        lead=lead,
        signal_report=report,
        ai_provider=None,
    )
    assert len(opps) == 1

    ev = EvidenceRecord(
        id=str(uuid.uuid4()),
        project_id=project.id,
        lead_id=lead.id,
        fact_type="digital_presence_gap",
        fact_classification="observed_fact",
        source_url="https://brightsmile.example",
        snippet="Zero online booking CTA found on inspected pages.",
    )
    pitch = await PitchGenerationAgent().generate_pitch(
        project=project,
        analysis=None,
        lead=lead,
        opportunity=opps[0],
        evidence_records=[ev],
        tone="consultative",
        pitch_format="linkedin_connection",
        ai_provider=None,
    )
    assert pitch.fact_check_passed is True
    assert len(pitch.body) <= 300


async def test_multi_format_exporter_produces_valid_csv_xlsx_pdf_json() -> None:
    project = Project(id="p1", owner_id="u1", name="CloudOps Advisory", industry="SaaS")
    lead = Lead(
        id="l1",
        project_id="p1",
        company_name="Acme Dental",
        website_url="https://acmedental.example",
        domain="acmedental.example",
        industry="Dental Clinics",
        category="Dentist",
        location_full="Austin, TX",
        company_size="11-50",
        source_provider="csv_import",
        source_url="https://acmedental.example",
        pipeline_stage="qualified",
        enrichment_status="enriched",
    )
    lead.contacts = [
        Contact(
            id="c1",
            project_id="p1",
            lead_id="l1",
            contact_type="email",
            value="hello@acmedental.example",
            label="general",
            verification_status="domain_checked",
            mx_valid=True,
            source_url="https://acmedental.example/contact",
            provider_name="html_extractor",
        )
    ]
    lead.score = LeadScore(
        id="s1",
        project_id="p1",
        lead_id="l1",
        overall_score=84.5,
        priority="high",
    )

    opps_map = {}
    pitches_map = {}

    csv_bytes = export_csv_bytes(project, [lead], opps_map, pitches_map)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
    assert b"Acme Dental" in csv_bytes
    assert b"hello@acmedental.example" in csv_bytes

    xlsx_bytes = export_xlsx_bytes(project, [lead], opps_map, pitches_map)
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    assert wb.sheetnames == ["Leads Overview", "Contacts & Verification", "Opportunities", "Pitches"]
    assert wb["Leads Overview"]["A2"].value == "Acme Dental"

    pdf_bytes = export_pdf_bytes(project, [lead], opps_map, pitches_map)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500

    json_bytes = export_json_bytes(project, [lead], opps_map, pitches_map)
    parsed = json.loads(json_bytes.decode("utf-8"))
    assert parsed["total_leads"] == 1
    assert parsed["leads"][0]["company_name"] == "Acme Dental"
