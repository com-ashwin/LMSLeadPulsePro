"""Integration tests for Phase 4 Opportunity Intelligence, Pitch Studio & Export APIs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.v1 import phase4 as phase4_api
from app.services.signals import DetectedSignal, WebsiteSignalReport


def test_phase4_opportunity_pitch_export_and_isolation(client: TestClient, monkeypatch) -> None:
    async def _fake_inspect(raw_url: str | None, *, max_pages: int = 3, **kwargs) -> WebsiteSignalReport:
        return WebsiteSignalReport(
            target_url=raw_url,
            reachable=True,
            signals=[
                DetectedSignal(
                    signal_type="missing_online_booking",
                    title="No visible online booking or demo scheduling workflow",
                    observed_evidence=f"Inspected 2 pages at {raw_url}; no scheduling CTA found.",
                    source_url=raw_url,
                    confidence_level="high",
                    fact_classification="observed_fact",
                    explanation="Automated intake could streamline appointment capture.",
                )
            ],
        )

    monkeypatch.setattr(phase4_api, "inspect_website_signals", _fake_inspect)

    # Register Owner A
    reg_a = client.post(
        "/api/v1/auth/register",
        json={"email": "owner_p4@example.com", "password": "Password!1234", "full_name": "Owner P4"},
    )
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    # Create Project, Approve Analysis & ICP, Import Lead
    proj_res = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "name": "PatientBook SaaS",
            "industry": "Dental Clinics",
            "business_description": "Automated online booking & enquiry routing for clinics.",
            "geo_targets": ["Austin, TX"],
        },
    )
    assert proj_res.status_code == 201
    pid = proj_res.json()["id"]

    ana = client.post(
        f"/api/v1/projects/{pid}/analyze-business",
        headers=headers_a,
        json={"business_description": "Online dental booking and intake automation.", "use_ai": False},
    )
    assert ana.status_code == 201
    assert client.patch(
        f"/api/v1/projects/{pid}/analyses/{ana.json()['id']}",
        headers=headers_a,
        json={"approve": True},
    ).status_code == 200

    icp = client.post(f"/api/v1/projects/{pid}/icp/generate", headers=headers_a, json={"use_ai": False})
    assert icp.status_code == 201
    assert client.patch(
        f"/api/v1/projects/{pid}/icps/{icp.json()['id']}",
        headers=headers_a,
        json={"approve": True},
    ).status_code == 200

    run = client.post(
        f"/api/v1/projects/{pid}/discovery/runs",
        headers=headers_a,
        json={
            "provider": "csv_import",
            "target_count": 5,
            "csv_rows": [
                {
                    "company_name": "Riverbend Dental",
                    "website_url": "https://riverbend.example",
                    "industry": "Dental Clinics",
                    "location": "Austin, TX",
                    "email": "care@riverbend.example",
                }
            ],
        },
    )
    assert run.status_code == 201
    leads = client.get(f"/api/v1/projects/{pid}/leads", headers=headers_a).json()["items"]
    lead_id = leads[0]["id"]

    # 1. Analyze Opportunities
    opps_res = client.post(
        f"/api/v1/projects/{pid}/leads/{lead_id}/analyze-opportunities",
        headers=headers_a,
        json={"use_ai": False, "max_pages": 2},
    )
    assert opps_res.status_code == 200
    opps = opps_res.json()
    assert len(opps) == 1
    assert opps[0]["source_url"] == "https://riverbend.example"
    opp_id = opps[0]["id"]

    # 2. Check Pitch Catalog & Generate Grounded Pitch
    catalog = client.get("/api/v1/pitches/catalog")
    assert catalog.status_code == 200
    assert len(catalog.json()["tones"]) == 8
    assert len(catalog.json()["formats"]) == 7

    pitch_res = client.post(
        f"/api/v1/projects/{pid}/leads/{lead_id}/pitches/generate",
        headers=headers_a,
        json={
            "tone": "consultative",
            "pitch_format": "cold_email",
            "opportunity_id": opp_id,
            "use_ai": False,
        },
    )
    assert pitch_res.status_code == 201
    pitch = pitch_res.json()
    assert pitch["status"] == "draft"
    assert pitch["fact_check_passed"] is True
    assert "https://riverbend.example" in pitch["cited_source_urls"]

    # 3. Edit & Approve Pitch
    approved = client.patch(
        f"/api/v1/projects/{pid}/pitches/{pitch['id']}",
        headers=headers_a,
        json={"approve": True},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    # 4. Analytics summary reflects Phase 4 counts & status
    summary = client.get(f"/api/v1/projects/{pid}/analytics/summary", headers=headers_a).json()
    assert summary["opportunities_detected"] == 1
    assert summary["pitches_generated"] == 1
    assert summary["pipeline_stage_status"]["opportunity_analysis"] == "completed"
    assert summary["pipeline_stage_status"]["pitch_studio"] == "completed"

    # 5. Export in all 4 formats (CSV, XLSX, PDF, JSON)
    for fmt, prefix in [("csv", b"\xef\xbb\xbf"), ("xlsx", b"PK"), ("pdf", b"%PDF"), ("json", b"{")]:
        exp = client.post(f"/api/v1/projects/{pid}/exports", headers=headers_a, json={"format": fmt})
        assert exp.status_code == 200
        assert exp.content.startswith(prefix)
        assert f".{fmt}" in exp.headers.get("content-disposition", "")

    # 6. Cross-user tenant isolation enforced
    reg_b = client.post(
        "/api/v1/auth/register",
        json={"email": "outsider_p4@example.com", "password": "Password!1234", "full_name": "Outsider"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    assert client.get(f"/api/v1/projects/{pid}/opportunities", headers=headers_b).status_code == 404
    assert client.post(
        f"/api/v1/projects/{pid}/exports", headers=headers_b, json={"format": "csv"}
    ).status_code == 404
