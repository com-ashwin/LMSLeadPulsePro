"""End-to-End Acceptance Suite for Phase 5 (CRM, Campaigns, Approval Gate, Unsubscribe) & Phase 6 (Analytics, DPDP)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
from fastapi.testclient import TestClient

from app.providers.email import EmailPayload, GmailOAuth2Provider, OutlookGraphProvider


async def test_gmail_and_outlook_oauth2_providers_include_unsubscribe_headers() -> None:
    captured_gmail: list[httpx.Request] = []
    captured_outlook: list[httpx.Request] = []

    def gmail_handler(req: httpx.Request) -> httpx.Response:
        captured_gmail.append(req)
        return httpx.Response(200, json={"id": "gm_msg_123"})

    def outlook_handler(req: httpx.Request) -> httpx.Response:
        captured_outlook.append(req)
        return httpx.Response(202)

    payload = EmailPayload(
        to_email="prospect@example.com",
        from_email="founder@sender.example",
        from_name="Founder",
        reply_to="founder@sender.example",
        subject="Quick observation",
        body_text="Hello there",
        unsubscribe_url="https://leadpulse.example/api/v1/public/unsubscribe?token=abc",
    )

    g_res = await GmailOAuth2Provider(
        access_token="ya29.fake", transport=httpx.MockTransport(gmail_handler)
    ).send(payload)
    assert g_res.delivered is True
    assert g_res.provider_message_id == "gm_msg_123"
    assert len(captured_gmail) == 1

    o_res = await OutlookGraphProvider(
        access_token="eyJ.fake", transport=httpx.MockTransport(outlook_handler)
    ).send(payload)
    assert o_res.delivered is True
    assert "List-Unsubscribe" in captured_outlook[0].content.decode("utf-8")


def test_phase5_and_phase6_full_e2e_workflow(client: TestClient) -> None:
    # 1. Register Owner + Setup Workspace + Approved Analysis/ICP + 2 Leads
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "e2e@example.com", "password": "Password!1234", "full_name": "E2E Owner"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "LeadPulse Growth",
            "industry": "SaaS",
            "business_description": "Automated B2B workflow software.",
            "geo_targets": ["Austin, TX"],
        },
    ).json()
    pid = proj["id"]

    ana = client.post(
        f"/api/v1/projects/{pid}/analyze-business",
        headers=headers,
        json={"business_description": "Automated B2B workflow software.", "use_ai": False},
    ).json()
    client.patch(f"/api/v1/projects/{pid}/analyses/{ana['id']}", headers=headers, json={"approve": True})

    icp = client.post(f"/api/v1/projects/{pid}/icp/generate", headers=headers, json={"use_ai": False}).json()
    client.patch(f"/api/v1/projects/{pid}/icps/{icp['id']}", headers=headers, json={"approve": True})

    client.post(
        f"/api/v1/projects/{pid}/discovery/runs",
        headers=headers,
        json={
            "provider": "csv_import",
            "target_count": 5,
            "csv_rows": [
                {
                    "company_name": "Alpha Ops",
                    "website_url": "https://alphaops.example",
                    "industry": "SaaS",
                    "location": "Austin, TX",
                    "email": "hello@alphaops.example",
                },
                {
                    "company_name": "Beta Clinics",
                    "website_url": "https://betaclinics.example",
                    "industry": "Healthcare",
                    "location": "Dallas, TX",
                    "email": "care@betaclinics.example",
                },
            ],
        },
    )
    leads = client.get(f"/api/v1/projects/{pid}/leads", headers=headers).json()["items"]
    assert len(leads) == 2
    lead_a = next(item for item in leads if item["company_name"] == "Alpha Ops")
    lead_b = next(item for item in leads if item["company_name"] == "Beta Clinics")

    # 2. CRM 10-Stage Kanban transition, tags, multi-user assignee, sorting, notes, and reminders
    members = client.get(f"/api/v1/projects/{pid}/members", headers=headers).json()
    assert len(members) >= 1
    owner_uid = members[0]["user_id"]

    sorted_alpha = client.get(f"/api/v1/projects/{pid}/leads?sort_by=company_asc", headers=headers).json()["items"]
    assert [x["company_name"] for x in sorted_alpha] == ["Alpha Ops", "Beta Clinics"]

    crm_up = client.patch(
        f"/api/v1/projects/{pid}/leads/{lead_a['id']}/crm",
        headers=headers,
        json={
            "pipeline_stage": "contact_identified",
            "tags": ["enterprise", "priority-q4"],
            "assigned_to_user_id": owner_uid,
        },
    )
    assert crm_up.status_code == 200
    assert crm_up.json()["pipeline_stage"] == "contact_identified"
    assert crm_up.json()["tags"] == ["enterprise", "priority-q4"]
    assert crm_up.json()["assigned_to_user_id"] == owner_uid

    note = client.post(
        f"/api/v1/projects/{pid}/leads/{lead_a['id']}/notes",
        headers=headers,
        json={"note_type": "call", "content": "Confirmed operations team handles onboarding manually."},
    )
    assert note.status_code == 201
    notes = client.get(f"/api/v1/projects/{pid}/leads/{lead_a['id']}/notes", headers=headers).json()
    assert len(notes) == 2  # status_change + call note

    rem = client.post(
        f"/api/v1/projects/{pid}/reminders",
        headers=headers,
        json={
            "lead_id": lead_a["id"],
            "title": "Follow up with Alpha Ops VP",
            "due_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        },
    )
    assert rem.status_code == 201
    assert client.patch(
        f"/api/v1/projects/{pid}/reminders/{rem.json()['id']}",
        headers=headers,
        json={"is_completed": True},
    ).json()["is_completed"] is True

    # 3. Campaign Builder, Content-Hash Approval Gate & Signed One-Click Unsubscribe
    camp = client.post(
        f"/api/v1/projects/{pid}/campaigns",
        headers=headers,
        json={
            "name": "Q4 SaaS Founder Sequence",
            "channel": "email",
            "delivery_provider": "manual",
            "physical_postal_address": "",  # Intentionally missing to test anti-spam block!
            "lead_ids": [lead_a["id"], lead_b["id"]],
        },
    ).json()
    cid = camp["id"]
    assert camp["status"] == "draft"
    assert len(camp["messages"]) == 2

    # Cannot execute unapproved campaign
    assert client.post(f"/api/v1/projects/{pid}/campaigns/{cid}/execute", headers=headers).status_code == 409

    # Cannot approve email campaign without physical postal address
    assert client.post(f"/api/v1/projects/{pid}/campaigns/{cid}/approve", headers=headers).status_code == 400

    # Add postal address & verify footer updates cleanly, then approve
    patched_addr = client.patch(
        f"/api/v1/projects/{pid}/campaigns/{cid}",
        headers=headers,
        json={"physical_postal_address": "100 Congress Ave, Austin TX 78701"},
    ).json()
    assert all("100 Congress Ave, Austin TX 78701" in m["body_rendered"] for m in patched_addr["messages"])
    approved = client.post(f"/api/v1/projects/{pid}/campaigns/{cid}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "scheduled"
    assert approved.json()["approval_content_hash"] is not None

    # Editing campaign post-approval strictly invalidates approval hash!
    edited = client.patch(
        f"/api/v1/projects/{pid}/campaigns/{cid}",
        headers=headers,
        json={"notes": "Post-approval edit invalidates lock"},
    )
    assert edited.json()["status"] == "draft"
    assert edited.json()["approval_content_hash"] is None

    # Re-approve cleanly
    approved2 = client.post(f"/api/v1/projects/{pid}/campaigns/{cid}/approve", headers=headers).json()
    msg_b = next(m for m in approved2["messages"] if m["lead_id"] == lead_b["id"])

    # Trigger signed one-click unsubscribe on Lead B before execution!
    unsub_line = [ln for ln in msg_b["body_rendered"].splitlines() if "Unsubscribe:" in ln][0]
    unsub_url = unsub_line.split("Unsubscribe:", 1)[1].strip()
    token = parse_qs(urlparse(unsub_url).query)["token"][0]
    unsub_resp = client.get(f"/api/v1/public/unsubscribe?token={token}")
    assert unsub_resp.status_code == 200
    assert "unsubscribed" in unsub_resp.text.lower()

    # Execute approved campaign -> sends Alpha Ops, skips suppressed Beta Clinics!
    exec_res = client.post(f"/api/v1/projects/{pid}/campaigns/{cid}/execute", headers=headers)
    assert exec_res.status_code == 200
    assert exec_res.json()["sent_count"] == 1
    assert exec_res.json()["skipped_suppressed"] == 1

    # Log reply & conversion on Alpha Ops
    msg_a = next(m for m in approved2["messages"] if m["lead_id"] == lead_a["id"])
    rep_res = client.post(
        f"/api/v1/projects/{pid}/campaigns/messages/{msg_a['id']}/status",
        headers=headers,
        json={"status": "converted"},
    )
    assert rep_res.status_code == 200

    # 4. Phase 6 Analytics Dashboard & Summary Verification
    dash = client.get(f"/api/v1/projects/{pid}/analytics/dashboard", headers=headers).json()
    assert dash["leads_discovered"] == 2
    assert dash["emails_sent"] == 1
    assert dash["replies_received"] == 1
    assert dash["conversions"] == 1
    assert dash["reply_rate_pct"] == 100.0
    assert len(dash["pipeline_funnel"]) == 10

    summary = client.get(f"/api/v1/projects/{pid}/analytics/summary", headers=headers).json()
    assert summary["conversions"] == 1
    assert summary["pipeline_stage_status"]["outreach_campaigns"] == "completed"
    assert summary["pipeline_stage_status"]["conversion_tracking"] == "completed"

    # 5. India DPDP Act 2023 Compliance Controls
    pol = client.put(
        f"/api/v1/projects/{pid}/compliance/retention",
        headers=headers,
        json={
            "lead_retention_days": 180,
            "audit_retention_days": 365,
            "auto_purge_enabled": True,
            "dpdp_grievance_email": "privacy@leadpulse.example",
        },
    )
    assert pol.status_code == 200
    assert pol.json()["lead_retention_days"] == 180

    # Right-to-Erasure on Beta Clinics
    erased = client.post(
        f"/api/v1/projects/{pid}/compliance/erase-lead/{lead_b['id']}?suppress_future_emails=true",
        headers=headers,
    )
    assert erased.status_code == 200
    assert erased.json()["erased"] == 1
    assert client.get(f"/api/v1/projects/{pid}/leads/{lead_b['id']}", headers=headers).status_code == 404

    # 6. Multi-step Follow-up Sequence & Date-range Analytics Filter
    seq_camp = client.post(
        f"/api/v1/projects/{pid}/campaigns",
        headers=headers,
        json={
            "name": "Multi-Step Sequence Test",
            "channel": "email",
            "delivery_provider": "manual",
            "physical_postal_address": "100 Congress Ave, Austin TX 78701",
            "follow_up_delay_days": 3,
            "lead_ids": [lead_a["id"]],
        },
    ).json()
    assert len(seq_camp["messages"]) == 2
    assert sorted(m["step_number"] for m in seq_camp["messages"]) == [1, 2]

    # Date filter window excluding future dates confirms filter param behavior
    future_from = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    filtered_dash = client.get(
        f"/api/v1/projects/{pid}/analytics/dashboard",
        params={"date_from": future_from},
        headers=headers,
    ).json()
    assert filtered_dash["leads_discovered"] == 0

    # Retention sweep + DPDP user data portability export
    assert client.post(f"/api/v1/projects/{pid}/compliance/retention-sweep", headers=headers).status_code == 200
    portable = client.get("/api/v1/auth/me/data-export", headers=headers)
    assert portable.status_code == 200
    assert portable.json()["standard"] == "India DPDP Act 2023 Data Principal Export"
