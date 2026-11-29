"""Tests for NVIDIA NIM, multi-LLM profiles per provider, editable project SMTP, custom vault & overview endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.database import session_scope
from app.core.security import decrypt_secret
from app.models.platform import IntegrationConfig
from app.providers.ai.factory import resolve_project_ai_provider


def _auth_headers(client: TestClient) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "integrations_owner@leadpulse.example",
            "password": "Password!1234",
            "full_name": "Integrations Owner",
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_multi_llm_nvidia_profiles_smtp_edit_custom_vault_and_fast_overviews(
    client: TestClient,
) -> None:
    headers = _auth_headers(client)
    pid = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "NVIDIA Multi-LLM Workspace", "industry": "B2B SaaS"},
    ).json()["id"]

    # 1. Native NVIDIA NIM catalog preset exists
    catalog = client.get("/api/v1/integrations/ai-catalog").json()
    nvidia = next((c for c in catalog if c["id"] == "nvidia"), None)
    assert nvidia is not None
    assert nvidia["default_base_url"] == "https://integrate.api.nvidia.com/v1"

    # 2. Configure MULTIPLE LLMs from the SAME provider (`nvidia`) without conflict
    m1 = client.post(
        f"/api/v1/projects/{pid}/integrations/nvidia",
        headers=headers,
        json={
            "category": "ai",
            "display_name": "NVIDIA Kimi K3.1 Pro",
            "api_key": "nvapi-first-key-11111",
            "config_json": {
                "model": "moonshotai/kimi-k3.1-pro",
                "base_url": "https://integrate.api.nvidia.com/v1",
            },
            "is_active": True,
            "is_default": True,
        },
    )
    assert m1.status_code == 201, m1.text
    id1 = m1.json()["id"]
    assert m1.json()["is_default"] is True

    m2 = client.post(
        f"/api/v1/projects/{pid}/integrations/nvidia",
        headers=headers,
        json={
            "category": "ai",
            "display_name": "NVIDIA Llama 3.3 70B",
            "api_key": "nvapi-second-key-22222",
            "config_json": {
                "model": "meta/llama-3.3-70b-instruct",
                "base_url": "https://integrate.api.nvidia.com/v1",
            },
            "is_active": True,
            "is_default": False,
        },
    )
    assert m2.status_code == 201, m2.text
    id2 = m2.json()["id"]
    assert m2.json()["is_default"] is False

    # Resolver picks id1 initially, then switches to id2 on set-default
    with session_scope() as db:
        ai1 = resolve_project_ai_provider(db, pid)
        assert ai1.model == "moonshotai/kimi-k3.1-pro"

    sw = client.post(f"/api/v1/projects/{pid}/integrations/configs/{id2}/set-default", headers=headers)
    assert sw.status_code == 200
    assert sw.json()["is_default"] is True

    with session_scope() as db:
        ai2 = resolve_project_ai_provider(db, pid)
        assert ai2.model == "meta/llama-3.3-70b-instruct"

    # 3. Project SMTP server add & edit WITHOUT re-entering password
    smtp_add = client.post(
        f"/api/v1/projects/{pid}/integrations/smtp",
        headers=headers,
        json={
            "category": "email",
            "display_name": "Primary Zoho Relay",
            "api_key": "super-secret-smtp-app-pass",
            "config_json": {
                "host": "smtp.zoho.in",
                "port": 587,
                "username": "sales@acme.example",
                "security": "starttls",
                "use_tls": True,
            },
            "is_active": True,
            "is_default": True,
        },
    )
    assert smtp_add.status_code == 201
    smtp_id = smtp_add.json()["id"]

    smtp_edit = client.patch(
        f"/api/v1/projects/{pid}/integrations/configs/{smtp_id}",
        headers=headers,
        json={
            "category": "email",
            "display_name": "Primary Zoho SSL Relay",
            # api_key omitted! Must preserve existing encrypted password!
            "config_json": {
                "host": "smtppro.zoho.in",
                "port": 465,
                "username": "founder@acme.example",
                "security": "ssl",
                "use_tls": False,
            },
            "is_active": True,
            "is_default": True,
        },
    )
    assert smtp_edit.status_code == 200
    assert smtp_edit.json()["has_api_key"] is True
    assert smtp_edit.json()["config_json"]["host"] == "smtppro.zoho.in"
    assert smtp_edit.json()["config_json"]["port"] == 465

    with session_scope() as db:
        row_in_db = db.get(IntegrationConfig, smtp_id)
        assert row_in_db is not None
        assert decrypt_secret(row_in_db.encrypted_api_key) == "super-secret-smtp-app-pass"

    # 4. Generic Custom Discovery & Verification Vault entries
    custom_disc = client.post(
        f"/api/v1/projects/{pid}/integrations/custom_tavily_search",
        headers=headers,
        json={
            "category": "discovery",
            "display_name": "Tavily Search API",
            "api_key": "tvly-secret-token-999",
            "config_json": {
                "base_url": "https://api.tavily.com/search",
                "auth_mode": "bearer",
            },
            "is_active": True,
        },
    )
    assert custom_disc.status_code == 201

    custom_ver = client.post(
        f"/api/v1/projects/{pid}/integrations/custom_millionverifier",
        headers=headers,
        json={
            "category": "verification",
            "display_name": "MillionVerifier",
            "api_key": "mv-key-888",
            "config_json": {
                "base_url": "https://api.millionverifier.com/api/v3/",
                "auth_mode": "query_param",
            },
            "is_active": True,
        },
    )
    assert custom_ver.status_code == 201

    # 5. Fast Single-Roundtrip Overview Endpoints (`/intelligence/overview` & `/discovery/overview`)
    intel_ov = client.get(f"/api/v1/projects/{pid}/intelligence/overview", headers=headers)
    assert intel_ov.status_code == 200
    assert "analysis" in intel_ov.json() and "icp" in intel_ov.json()

    disc_ov = client.get(f"/api/v1/projects/{pid}/discovery/overview", headers=headers)
    assert disc_ov.status_code == 200
    disc_data = disc_ov.json()
    prov_ids = {p["id"] for p in disc_data["providers"]}
    assert "openstreetmap" in prov_ids
    assert "custom_tavily_search" in prov_ids
    assert any(d["provider"] == "custom_tavily_search" for d in disc_data["discovery_integrations"])

    # Clean delete works by exact ID without deleting sibling profiles
    del1 = client.delete(f"/api/v1/projects/{pid}/integrations/configs/{id1}", headers=headers)
    assert del1.status_code == 204
    remaining = client.get(f"/api/v1/projects/{pid}/integrations", headers=headers).json()
    remaining_ids = {r["id"] for r in remaining}
    assert id1 not in remaining_ids
    assert id2 in remaining_ids
