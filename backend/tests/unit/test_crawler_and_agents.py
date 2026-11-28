"""Unit tests for polite SSRF-safe crawler, robots.txt handling, and Phase 2 agents."""

from __future__ import annotations

import httpx

from app.agents.icp_generator import ICPGenerationAgent, ICPGenerationInput
from app.agents.website_intelligence import (
    WebsiteIntelligenceAgent,
    WebsiteIntelligenceInput,
)
from app.providers.ai.base import AIRequest, AIResponse, BaseAIProvider
from app.services.crawler import crawl_website


class _StubAIProvider(BaseAIProvider):
    provider_id = "stub"
    model = "stub-model"

    async def generate(self, request: AIRequest) -> AIResponse:
        if "Ideal Customer Profile" in request.prompt:
            return AIResponse(
                text="{}",
                parsed_json={
                    "target_industries": ["FinTech", "SaaS"],
                    "target_company_types": ["Growth B2B"],
                    "company_sizes": ["51-200"],
                    "geographic_locations": ["United States"],
                    "business_categories": ["Cloud Security"],
                    "decision_maker_roles": ["CISO", "VP Engineering"],
                    "business_characteristics": ["SOC2 compliance needs"],
                    "pain_points": ["Manual security reviews"],
                    "buying_signals": ["Hiring security engineers"],
                    "exclusion_criteria": ["Consumer apps"],
                    "notes": "AI generated ICP",
                },
                provider="stub",
                model="stub-model",
            )
        return AIResponse(
            text="{}",
            parsed_json={
                "summary": "Cloud compliance automation platform.",
                "business_model": "B2B SaaS",
                "target_audience": "Mid-market fintech engineering teams",
                "core_functionalities": ["Automated SOC2 scans"],
                "products_services": ["Compliance Autopilot"],
                "value_propositions": ["Cut audit prep by 60%"],
                "problems_solved": ["Manual evidence collection"],
                "industries_served": ["FinTech"],
                "keywords": ["soc2", "compliance", "cloud"],
                "customer_segments": ["Series A-C SaaS"],
            },
            provider="stub",
            model="stub-model",
        )


async def test_crawler_respects_robots_and_extracts_content() -> None:
    pages = {
        "https://acme.example.com/robots.txt": (
            200,
            {"content-type": "text/plain"},
            "User-agent: *\nDisallow: /private\n",
        ),
        "https://acme.example.com": (
            200,
            {"content-type": "text/html"},
            """
            <html>
              <head><title>Acme Cloud | Home</title><meta name="description" content="Automated cloud security." /></head>
              <body>
                <h1>Secure Your Cloud Faster</h1>
                <p>Acme Cloud automates SOC2 and AWS posture checks for fintech teams.</p>
                <a href="/about">About Us</a>
                <a href="/pricing">Pricing</a>
                <a href="/private">Secret</a>
              </body>
            </html>
            """,
        ),
        "https://acme.example.com/about": (
            200,
            {"content-type": "text/html"},
            "<html><head><title>About Acme</title></head><body><h2>Our Mission</h2><p>Built by security engineers.</p></body></html>",
        ),
        "https://acme.example.com/pricing": (
            200,
            {"content-type": "text/html"},
            "<html><head><title>Pricing</title></head><body><h2>Subscription Tiers</h2><p>Starts at $499/month.</p></body></html>",
        ),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        key = str(request.url).rstrip("/")
        if key not in pages:
            key = str(request.url)
        if key in pages:
            code, hdrs, body = pages[key]
            return httpx.Response(code, headers=hdrs, text=body)
        return httpx.Response(404, headers={"content-type": "text/html"}, text="Not found")

    transport = httpx.MockTransport(handler)
    res = await crawl_website(
        "https://acme.example.com",
        max_pages=4,
        transport=transport,
        resolve_dns=False,
    )

    urls = [p.url for p in res.pages]
    assert len(res.pages) == 3
    assert any(u.endswith("/about") for u in urls)
    assert any(u.endswith("/pricing") for u in urls)
    assert all("/private" not in u for u in urls)
    assert any("robots.txt" in w for w in res.warnings)
    assert "Acme Cloud" in res.pages[0].title


async def test_crawler_blocks_ssrf_redirect_to_metadata_ip() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"location": "http://169.254.169.254/latest/meta-data/"},
        )

    transport = httpx.MockTransport(handler)
    res = await crawl_website(
        "https://redirect.example.com",
        max_pages=2,
        transport=transport,
        resolve_dns=False,
    )
    assert len(res.pages) == 0
    assert any("SSRF blocked" in w for w in res.warnings)


async def test_agents_with_stub_ai_and_heuristic_fallback() -> None:
    intel_agent = WebsiteIntelligenceAgent()
    icp_agent = ICPGenerationAgent()

    # Heuristic fallback without AI key
    heur_intel = await intel_agent.run(
        WebsiteIntelligenceInput(
            project_name="DentalFlow",
            manual_description="Online booking and SMS reminders for dental practices.",
            product_details="Patient portal, automated recall campaigns",
            industry_hint="Healthcare",
            niche_hint="Dental Clinics",
        ),
        ai_provider=None,
    )
    assert heur_intel.generation_mode == "heuristic_no_ai_key"
    assert "Healthcare" in heur_intel.industries_served

    # Structured AI provider mode
    stub = _StubAIProvider()
    ai_intel = await intel_agent.run(
        WebsiteIntelligenceInput(project_name="Acme", manual_description="SOC2 tool"),
        ai_provider=stub,
    )
    assert ai_intel.generation_mode == "ai:stub/stub-model"
    assert ai_intel.business_model == "B2B SaaS"

    ai_icp = await icp_agent.run(
        ICPGenerationInput(
            project_name="Acme",
            summary=ai_intel.summary,
            business_model=ai_intel.business_model,
            target_audience=ai_intel.target_audience,
        ),
        ai_provider=stub,
    )
    assert ai_icp.decision_maker_roles == ["CISO", "VP Engineering"]
