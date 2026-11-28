"""Integration tests for Phase 2 Business Analysis & Editable ICP approval workflow."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register(client: TestClient, email: str, name: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password!1234", "full_name": name},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_phase2_analysis_approval_gates_icp_and_syncs_project(client: TestClient) -> None:
    headers_a = _register(client, "owner@acme.com", "Owner")
    headers_b = _register(client, "other@other.com", "Other")

    proj = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "name": "Formap Online",
            "website_url": "https://saved-but-overridden.invalid",
            "industry": "SaaS",
            "niche": "AI Form Builder",
            "geo_targets": ["India", "United States"],
            "target_company_sizes": ["11-50"],
        },
    ).json()
    pid = proj["id"]

    # Reject empty input
    bad = client.post(
        f"/api/v1/projects/{pid}/analyze-business",
        headers=headers_a,
        json={"website_url": None, "business_description": ""},
    )
    assert bad.status_code == 422

    # Reject SSRF internal URL
    ssrf = client.post(
        f"/api/v1/projects/{pid}/analyze-business",
        headers=headers_a,
        json={"website_url": "http://127.0.0.1:8100/admin"},
    )
    assert ssrf.status_code == 422

    # Explicitly passing website_url=None overrides saved project.website_url for manual mode
    analyze = client.post(
        f"/api/v1/projects/{pid}/analyze-business",
        headers=headers_a,
        json={
            "website_url": None,
            "business_description": "We build customizable online forms and lead-capture workflows for agencies and clinics.",
            "product_details": "Conditional logic forms; Webhook integrations; PDF exports",
            "use_ai": False,
        },
    )
    assert analyze.status_code == 201, analyze.text
    analysis = analyze.json()
    assert analysis["source_mode"] == "manual"
    assert analysis["is_approved"] is False

    # Generating ICP BEFORE approving analysis must fail with 409
    blocked_icp = client.post(
        f"/api/v1/projects/{pid}/icp/generate",
        headers=headers_a,
        json={"analysis_id": analysis["id"], "use_ai": False},
    )
    assert blocked_icp.status_code == 409

    # Edit & approve business analysis
    approve_analysis = client.patch(
        f"/api/v1/projects/{pid}/analyses/{analysis['id']}",
        headers=headers_a,
        json={
            "business_model": "B2B SaaS Subscription",
            "industries_served": ["Digital Agencies", "Healthcare Clinics"],
            "approve": True,
        },
    )
    assert approve_analysis.status_code == 200
    assert approve_analysis.json()["is_approved"] is True
    assert approve_analysis.json()["business_model"] == "B2B SaaS Subscription"

    # Now generate ICP
    icp_resp = client.post(
        f"/api/v1/projects/{pid}/icp/generate",
        headers=headers_a,
        json={"analysis_id": analysis["id"], "use_ai": False},
    )
    assert icp_resp.status_code == 201, icp_resp.text
    icp = icp_resp.json()
    assert icp["version"] == 1
    assert icp["is_approved"] is False

    # Edit & approve ICP
    approve_icp = client.patch(
        f"/api/v1/projects/{pid}/icps/{icp['id']}",
        headers=headers_a,
        json={
            "decision_maker_roles": ["Agency Founder", "Clinic Operations Manager"],
            "exclusion_criteria": ["Hobby blogs"],
            "approve": True,
        },
    )
    assert approve_icp.status_code == 200
    assert approve_icp.json()["is_approved"] is True

    # Project and analytics summary reflect approved state
    proj_after = client.get(f"/api/v1/projects/{pid}", headers=headers_a).json()
    assert proj_after["icp_profile"]["approved"] is True

    summary = client.get(f"/api/v1/projects/{pid}/analytics/summary", headers=headers_a).json()
    assert summary["pipeline_stage_status"]["website_intelligence"] == "completed"
    assert summary["pipeline_stage_status"]["ideal_customer_profile"] == "completed"

    # Cross-user isolation check
    assert client.get(f"/api/v1/projects/{pid}/analyses/latest", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/projects/{pid}/icp/latest", headers=headers_b).status_code == 404
