"""ICP Generation Agent: synthesizes an editable Ideal Customer Profile from approved business analysis."""

from __future__ import annotations

from pydantic import Field

from app.agents.base import AgentContractModel
from app.providers.ai.base import AIProviderError, AIRequest, BaseAIProvider


class ICPGenerationInput(AgentContractModel):
    project_name: str
    summary: str
    business_model: str
    target_audience: str
    products_services: list[str] = Field(default_factory=list)
    value_propositions: list[str] = Field(default_factory=list)
    problems_solved: list[str] = Field(default_factory=list)
    industries_served: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    customer_segments: list[str] = Field(default_factory=list)
    geo_hints: list[str] = Field(default_factory=list)
    size_hints: list[str] = Field(default_factory=list)
    target_industry_hints: list[str] = Field(default_factory=list)
    custom_guidance: str = ""


class ICPGenerationOutput(AgentContractModel):
    target_industries: list[str] = Field(default_factory=list)
    target_company_types: list[str] = Field(default_factory=list)
    company_sizes: list[str] = Field(default_factory=list)
    geographic_locations: list[str] = Field(default_factory=list)
    business_categories: list[str] = Field(default_factory=list)
    decision_maker_roles: list[str] = Field(default_factory=list)
    business_characteristics: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)
    buying_signals: list[str] = Field(default_factory=list)
    exclusion_criteria: list[str] = Field(default_factory=list)
    notes: str = ""
    generation_mode: str = "heuristic_fallback"


def _build_heuristic_icp(data: ICPGenerationInput, reason: str) -> ICPGenerationOutput:
    industries = list(dict.fromkeys([*data.target_industry_hints, *data.industries_served])) or [
        "B2B Services",
        "SaaS & Technology",
    ]
    geos = data.geo_hints or ["United States", "United Kingdom", "India"]
    sizes = data.size_hints or ["11-50", "51-200"]
    categories = list(dict.fromkeys([*data.customer_segments, *data.keywords[:5]])) or industries[:3]
    pains = data.problems_solved or [
        "Manual workflows limiting customer acquisition or service delivery",
        "Lack of self-service or automated workflow tooling",
    ]

    return ICPGenerationOutput(
        target_industries=industries[:8],
        target_company_types=["SMBs", "Mid-Market Companies", "Growth-Stage B2B Firms"],
        company_sizes=sizes,
        geographic_locations=geos,
        business_categories=categories[:8],
        decision_maker_roles=[
            "Founder / CEO",
            "Head of Operations",
            "VP of Sales / Growth",
            "CTO / Head of IT",
        ],
        business_characteristics=[
            "Active public website with commercial contact presence",
            f"Aligns with: {data.business_model or 'B2B buyer profile'}",
        ],
        pain_points=pains[:6],
        buying_signals=[
            "Hiring for growth or operational roles",
            "Outdated or missing digital conversion workflows on public website",
            "Expanding into new geographic markets",
        ],
        exclusion_criteria=[
            "Inactive or parked domains",
            "Non-commercial personal blogs",
            "Direct competitors offering identical products",
        ],
        notes=(
            f"Deterministic ICP synthesized from approved business analysis for {data.project_name}. "
            "Review and refine categories, geos, and exclusions before running Lead Discovery."
        ),
        generation_mode=reason,
    )


class ICPGenerationAgent:
    """Produces a structured, editable ICP grounded in the approved business analysis."""

    async def run(
        self,
        data: ICPGenerationInput,
        *,
        ai_provider: BaseAIProvider | None = None,
    ) -> ICPGenerationOutput:
        if ai_provider is None:
            return _build_heuristic_icp(data, reason="heuristic_no_ai_key")

        prompt = (
            f"Create an actionable, specific Ideal Customer Profile (ICP) for outbound B2B lead discovery.\n"
            f"Project: {data.project_name}\n"
            f"Business Model: {data.business_model}\n"
            f"Summary: {data.summary}\n"
            f"Target Audience: {data.target_audience}\n"
            f"Products/Services: {', '.join(data.products_services)}\n"
            f"Problems Solved: {', '.join(data.problems_solved)}\n"
            f"Industries Served: {', '.join(data.industries_served)}\n"
            f"Customer Segments: {', '.join(data.customer_segments)}\n"
            f"Preferred Geos: {', '.join(data.geo_hints) or 'Unspecified'}\n"
            f"Preferred Sizes: {', '.join(data.size_hints) or 'Unspecified'}\n"
            f"Additional User Guidance: {data.custom_guidance or 'None'}\n"
        )

        schema = {
            "type": "object",
            "properties": {
                "target_industries": {"type": "array", "items": {"type": "string"}},
                "target_company_types": {"type": "array", "items": {"type": "string"}},
                "company_sizes": {"type": "array", "items": {"type": "string"}},
                "geographic_locations": {"type": "array", "items": {"type": "string"}},
                "business_categories": {"type": "array", "items": {"type": "string"}},
                "decision_maker_roles": {"type": "array", "items": {"type": "string"}},
                "business_characteristics": {"type": "array", "items": {"type": "string"}},
                "pain_points": {"type": "array", "items": {"type": "string"}},
                "buying_signals": {"type": "array", "items": {"type": "string"}},
                "exclusion_criteria": {"type": "array", "items": {"type": "string"}},
                "notes": {"type": "string"},
            },
            "required": [
                "target_industries",
                "target_company_types",
                "company_sizes",
                "geographic_locations",
                "business_categories",
                "decision_maker_roles",
                "business_characteristics",
                "pain_points",
                "buying_signals",
                "exclusion_criteria",
                "notes",
            ],
        }

        try:
            res = await ai_provider.generate(
                AIRequest(
                    prompt=prompt,
                    system_instruction=(
                        "You are an enterprise GTM strategist. Produce concrete, searchable ICP "
                        "attributes suitable for legitimate B2B discovery filters."
                    ),
                    json_schema=schema,
                    temperature=0.2,
                    max_tokens=1800,
                )
            )
            p = res.parsed_json or {}
            return ICPGenerationOutput(
                target_industries=[str(x) for x in p.get("target_industries", [])],
                target_company_types=[str(x) for x in p.get("target_company_types", [])],
                company_sizes=[str(x) for x in p.get("company_sizes", [])],
                geographic_locations=[str(x) for x in p.get("geographic_locations", [])],
                business_categories=[str(x) for x in p.get("business_categories", [])],
                decision_maker_roles=[str(x) for x in p.get("decision_maker_roles", [])],
                business_characteristics=[str(x) for x in p.get("business_characteristics", [])],
                pain_points=[str(x) for x in p.get("pain_points", [])],
                buying_signals=[str(x) for x in p.get("buying_signals", [])],
                exclusion_criteria=[str(x) for x in p.get("exclusion_criteria", [])],
                notes=str(p.get("notes") or ""),
                generation_mode=f"ai:{res.provider}/{res.model}",
            )
        except AIProviderError:
            return _build_heuristic_icp(data, reason="heuristic_ai_fallback")
