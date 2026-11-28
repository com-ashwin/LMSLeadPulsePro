"""Integration tests for Phase 3 Discovery (20 leads), Deduplication, Enrichment, and Scoring API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.agents import contact_verification


def _setup_project_with_approved_icp(client: TestClient, email: str) -> tuple[dict[str, str], str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password!1234", "full_name": "GTM Lead"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    pid = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "Dental Booking SaaS",
            "industry": "Dental Clinics",
            "geo_targets": ["Austin, TX"],
            "target_company_sizes": ["11-50"],
        },
    ).json()["id"]

    analysis = client.post(
        f"/api/v1/projects/{pid}/analyze-business",
        headers=headers,
        json={"business_description": "Online dental booking software.", "use_ai": False},
    ).json()
    client.patch(
        f"/api/v1/projects/{pid}/analyses/{analysis['id']}",
        headers=headers,
        json={"approve": True},
    )
    icp = client.post(
        f"/api/v1/projects/{pid}/icp/generate",
        headers=headers,
        json={"analysis_id": analysis["id"], "use_ai": False},
    ).json()
    return headers, pid, icp["id"]


def test_phase3_discovery_requires_approved_icp_and_supports_20_leads_dedupe_and_scoring(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(contact_verification, "_check_mx_sync", lambda _dom: True)
    headers, pid, icp_id = _setup_project_with_approved_icp(client, "leadops@example.com")
    other_headers, _other_pid, _ = _setup_project_with_approved_icp(client, "other@example.com")

    # Blocked before ICP approval (409)
    csv_rows = [
        {
            "company_name": f"Austin Dental Clinic {i}",
            "website": f"https://clinic{i}.example",
            "industry": "Dental Clinics",
            "location": "Austin, TX",
            "company_size": "11-50",
            "email": f"hello@clinic{i}.example",
            "decision_maker": f"Dr. Smith {i}",
            "title": "Owner",
        }
        for i in range(1, 21)
    ]
    blocked = client.post(
        f"/api/v1/projects/{pid}/discovery/runs",
        headers=headers,
        json={"provider": "csv_import", "target_count": 20, "csv_rows": csv_rows},
    )
    assert blocked.status_code == 409

    # Approve ICP
    assert (
        client.patch(
            f"/api/v1/projects/{pid}/icps/{icp_id}",
            headers=headers,
            json={"target_industries": ["Dental Clinics"], "geographic_locations": ["Austin, TX"], "approve": True},
        ).status_code
        == 200
    )

    # Run 20-lead discovery
    run1 = client.post(
        f"/api/v1/projects/{pid}/discovery/runs",
        headers=headers,
        json={"provider": "csv_import", "target_count": 20, "csv_rows": csv_rows},
    )
    assert run1.status_code == 201, run1.text
    assert run1.json()["found_count"] == 20
    assert run1.json()["deduped_count"] == 0

    # Re-running same rows deduplicates all 20
    run2 = client.post(
        f"/api/v1/projects/{pid}/discovery/runs",
        headers=headers,
        json={"provider": "csv_import", "target_count": 20, "csv_rows": csv_rows},
    )
    assert run2.status_code == 201
    assert run2.json()["found_count"] == 0
    assert run2.json()["deduped_count"] == 20

    # List leads & verify isolated from other user
    leads_res = client.get(f"/api/v1/projects/{pid}/leads", headers=headers)
    assert leads_res.status_code == 200
    assert leads_res.json()["total"] == 20
    first_lead = leads_res.json()["items"][0]
    assert first_lead["score"]["overall_score"] > 0

    assert client.get(f"/api/v1/projects/{pid}/leads", headers=other_headers).status_code == 404

    # Verify a discovered contact
    contact_id = first_lead["contacts"][0]["id"]
    ver = client.post(f"/api/v1/projects/{pid}/contacts/{contact_id}/verify", headers=headers)
    assert ver.status_code == 200
    assert ver.json()["verification_status"] == "domain_checked"
    assert ver.json()["mx_valid"] is True

    # Adjust scoring weights & check real analytics
    weights = client.put(
        f"/api/v1/projects/{pid}/scoring-weights",
        headers=headers,
        json={
            "icp_match": 25,
            "industry_relevance": 25,
            "business_compatibility": 10,
            "opportunity_strength": 10,
            "company_size_compatibility": 10,
            "geographic_compatibility": 10,
            "contact_availability": 5,
            "data_confidence": 5,
        },
    )
    assert weights.status_code == 200

    summary = client.get(f"/api/v1/projects/{pid}/analytics/summary", headers=headers).json()
    assert summary["leads_discovered"] == 20
    assert summary["verified_contacts"] == 1
    assert summary["pipeline_stage_status"]["lead_discovery"] == "completed"
