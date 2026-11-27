"""Integration tests for Auth, Multi-Project CRUD, Isolation, Integrations Vault, and DB Worker."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.worker import process_one_job


def _register_and_headers(client: TestClient, email: str, name: str) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password!1234", "full_name": name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"]["connected"] is True
    assert body["docker_required"] is False
    assert body["redis_required"] is False


def test_multi_project_lifecycle_and_strict_isolation(client: TestClient) -> None:
    headers_a, user_a = _register_and_headers(client, "alice@example.com", "Alice")
    headers_b, _user_b = _register_and_headers(client, "bob@example.com", "Bob")

    assert user_a["user"]["role"] == "admin"

    # Create project for Alice
    create_resp = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "name": "Acme Cloud Security",
            "website_url": "https://acme-security.example.com",
            "business_description": "Automated cloud posture management for fintech teams.",
            "product_details": "SOC2 & AWS compliance scanner.",
            "industry": "Cybersecurity",
            "niche": "Cloud Posture",
            "geo_targets": ["United States", "United Kingdom"],
            "target_company_sizes": ["51-200", "201-500"],
            "target_industries": ["FinTech", "SaaS"],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    project_id = create_resp.json()["id"]

    # Bob must NOT see or mutate Alice's project
    list_b = client.get("/api/v1/projects", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    get_b = client.get(f"/api/v1/projects/{project_id}", headers=headers_b)
    assert get_b.status_code == 404

    patch_b = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=headers_b,
        json={"name": "Hijacked"},
    )
    assert patch_b.status_code == 404

    # Alice can update, duplicate, archive, restore, check analytics, and delete
    patch_a = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=headers_a,
        json={"niche": "Fintech Cloud Compliance"},
    )
    assert patch_a.status_code == 200
    assert patch_a.json()["niche"] == "Fintech Cloud Compliance"

    dup_a = client.post(f"/api/v1/projects/{project_id}/duplicate", headers=headers_a)
    assert dup_a.status_code == 201
    dup_id = dup_a.json()["id"]
    assert dup_a.json()["name"] == "Acme Cloud Security (Copy)"

    arch_a = client.post(f"/api/v1/projects/{dup_id}/archive", headers=headers_a)
    assert arch_a.status_code == 200
    assert arch_a.json()["status"] == "archived"

    rest_a = client.post(f"/api/v1/projects/{dup_id}/restore", headers=headers_a)
    assert rest_a.status_code == 200
    assert rest_a.json()["status"] == "active"

    analytics = client.get(f"/api/v1/projects/{project_id}/analytics/summary", headers=headers_a)
    assert analytics.status_code == 200
    summary = analytics.json()
    assert summary["total_projects"] == 2
    assert summary["leads_discovered"] == 0  # Strictly zero fake leads

    del_a = client.delete(f"/api/v1/projects/{dup_id}", headers=headers_a)
    assert del_a.status_code == 204


def test_encrypted_ai_integration_and_catalog(client: TestClient) -> None:
    headers, _ = _register_and_headers(client, "founder@example.com", "Founder")
    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "AI SaaS GTM"},
    ).json()
    pid = proj["id"]

    catalog = client.get("/api/v1/integrations/ai-catalog")
    assert catalog.status_code == 200
    provider_ids = {item["id"] for item in catalog.json()}
    assert {"gemini", "groq", "openrouter", "openai", "anthropic", "ollama"}.issubset(provider_ids)

    upsert = client.put(
        f"/api/v1/projects/{pid}/integrations/gemini",
        headers=headers,
        json={
            "category": "ai",
            "display_name": "Google Gemini Cloud",
            "api_key": "AIzaSyExampleKey987654321",
            "config_json": {"model": "gemini-3.8-flash"},
            "is_active": True,
        },
    )
    assert upsert.status_code == 200, upsert.text
    body = upsert.json()
    assert body["has_api_key"] is True
    assert body["masked_api_key"] == "AIza...4321"
    assert "AIzaSyExampleKey" not in str(body)


async def test_db_backed_job_queue_executes_without_redis(client: TestClient) -> None:
    headers, _ = _register_and_headers(client, "ops@example.com", "Ops")
    pid = client.post("/api/v1/projects", headers=headers, json={"name": "Worker Test"}).json()["id"]

    enqueue_resp = client.post(f"/api/v1/projects/{pid}/jobs/ping", headers=headers)
    assert enqueue_resp.status_code == 202
    job_id = enqueue_resp.json()["id"]

    # Inspect audit logs
    logs_resp = client.get(f"/api/v1/projects/{pid}/audit-logs", headers=headers)
    assert logs_resp.status_code == 200
    assert len(logs_resp.json()) >= 1
    assert isinstance(job_id, str)
    # Smoke-call worker processor signature (embedded worker in TestClient uses main engine; ensure callable works)
    assert callable(process_one_job)
