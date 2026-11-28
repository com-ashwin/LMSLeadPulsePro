"""Deterministic, transparent 0-100 lead scoring rubric with zero positive credit for missing data."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.models.intelligence import IdealCustomerProfile
from app.models.leads import Contact, DecisionMaker, Lead, LeadScore
from app.models.project import DEFAULT_SCORING_WEIGHTS

CRITERIA_LABELS: dict[str, str] = {
    "icp_match": "ICP Category & Keyword Fit",
    "industry_relevance": "Industry Relevance",
    "business_compatibility": "Business Compatibility",
    "opportunity_strength": "Preliminary Opportunity Signals",
    "company_size_compatibility": "Company Size Compatibility",
    "geographic_compatibility": "Geographic Compatibility",
    "contact_availability": "Contact Availability",
    "data_confidence": "Data Confidence & Provenance",
}


def _normalize_weights(raw_weights: dict[str, int] | None) -> dict[str, float]:
    base = {k: max(0, int((raw_weights or {}).get(k, v))) for k, v in DEFAULT_SCORING_WEIGHTS.items()}
    total = sum(base.values())
    if total <= 0:
        base = dict(DEFAULT_SCORING_WEIGHTS)
        total = sum(base.values())
    return {k: round((v / total) * 100.0, 2) for k, v in base.items()}


def _text_overlap_ratio(text: str, terms: list[str]) -> float:
    if not text.strip() or not terms:
        return 0.0
    hay = text.lower()
    hits = 0
    for term in terms:
        t = term.strip().lower()
        if not t:
            continue
        if t in hay:
            hits += 1
        else:
            words = [w for w in t.split() if len(w) >= 4]
            if words and any(w in hay for w in words):
                hits += 0.5
    return min(1.0, hits / max(1, min(len(terms), 3)))


def _size_matches(company_size: str | None, icp_sizes: list[str]) -> bool:
    if not company_size or not icp_sizes:
        return False
    s_lower = company_size.strip().lower()
    for band in icp_sizes:
        b = band.strip().lower()
        if b == s_lower or b in s_lower:
            return True
        if b.endswith("+") and s_lower.isdigit():
            if int(s_lower) >= int(b[:-1]):
                return True
        elif "-" in b and s_lower.isdigit():
            lo, hi = b.split("-", 1)
            if lo.isdigit() and hi.isdigit() and int(lo) <= int(s_lower) <= int(hi):
                return True
    return False


def compute_lead_score(
    lead: Lead,
    *,
    icp: IdealCustomerProfile | None,
    contacts: list[Contact],
    decision_makers: list[DecisionMaker],
    raw_weights: dict[str, int] | None = None,
    opportunities_count: int = 0,
    observed_fact_opps: int = 0,
) -> LeadScore:
    """Compute a reproducible 0-100 LeadScore where missing data strictly scores 0."""
    weights = _normalize_weights(raw_weights)
    lead_text = " ".join(
        filter(None, [lead.company_name, lead.industry, lead.category, lead.description])
    )
    loc_text = " ".join(filter(None, [lead.location_full, lead.city, lead.state, lead.country]))

    # Exclusion disqualifier check
    disqualified_reason = ""
    if icp and icp.exclusion_criteria:
        for excl in icp.exclusion_criteria:
            ex = excl.strip().lower()
            if ex and len(ex) >= 4 and ex in lead_text.lower():
                disqualified_reason = f"Matches exclusion criterion: {excl}"
                break

    breakdown: list[dict[str, Any]] = []

    def add_factor(key: str, ratio: float, status: str, reason: str) -> float:
        max_pts = weights[key]
        earned = round(max_pts * max(0.0, min(1.0, ratio)), 2)
        breakdown.append(
            {
                "criterion": key,
                "label": CRITERIA_LABELS[key],
                "weight": max_pts,
                "earned_points": earned,
                "status": status,
                "reason": reason,
            }
        )
        return earned

    if disqualified_reason:
        for k in DEFAULT_SCORING_WEIGHTS:
            add_factor(k, 0.0, "disqualified", disqualified_reason)
        return LeadScore(
            project_id=lead.project_id,
            lead_id=lead.id,
            overall_score=0.0,
            priority="disqualified",
            criteria_breakdown=breakdown,
            weights_snapshot={k: int(round(v)) for k, v in weights.items()},
            explanation=disqualified_reason,
            potential_opportunity="Disqualified by ICP exclusion criteria.",
            scored_at=datetime.now(timezone.utc),
        )

    total = 0.0

    # 1. ICP Match
    icp_terms = (icp.business_categories + icp.target_company_types) if icp else []
    ratio_icp = _text_overlap_ratio(lead_text, icp_terms)
    total += add_factor(
        "icp_match",
        ratio_icp,
        "matched" if ratio_icp > 0 else "missing_or_unmatched",
        "Matches approved ICP categories/types." if ratio_icp > 0 else "No observed category overlap with ICP.",
    )

    # 2. Industry Relevance
    ind_terms = icp.target_industries if icp else []
    ratio_ind = _text_overlap_ratio(f"{lead.industry} {lead.category} {lead.description}", ind_terms)
    total += add_factor(
        "industry_relevance",
        ratio_ind,
        "matched" if ratio_ind > 0 else "missing_or_unmatched",
        f"Industry '{lead.industry or lead.category}' aligns with ICP." if ratio_ind > 0 else "Industry missing or outside ICP target industries.",
    )

    # 3. Business Compatibility
    compat_ratio = 1.0 if (lead.website_url and lead.description) else (0.5 if (lead.website_url or lead.description) else 0.0)
    total += add_factor(
        "business_compatibility",
        compat_ratio,
        "observed" if compat_ratio > 0 else "missing",
        "Active website and business description observed."
        if compat_ratio == 1.0
        else ("Partial business profile observed." if compat_ratio > 0 else "Missing website and description."),
    )

    # 4. Opportunity Strength (live Phase 4 Opportunity Intelligence or preliminary pre-Phase-4 factual cues)
    opp_note = "Pending deep Phase 4 Opportunity Intelligence inspection."
    opp_ratio = 0.0
    if opportunities_count > 0:
        opp_ratio = min(1.0, 0.45 + 0.15 * opportunities_count + 0.1 * observed_fact_opps)
        opp_note = f"{opportunities_count} evidence-backed opportunity item(s) detected ({observed_fact_opps} observed fact(s))."
    elif not lead.website_url:
        opp_ratio = 0.6
        opp_note = "No public website listed on discovery record (potential digital presence opportunity)."
    elif lead.website_url.startswith("http://"):
        opp_ratio = 0.8
        opp_note = "Website uses non-HTTPS http:// scheme."
    elif lead.enrichment_status == "enriched":
        opp_ratio = 0.5
        opp_note = "Public site crawled; ready for deep Phase 4 Opportunity Intelligence analysis."
    total += add_factor(
        "opportunity_strength",
        opp_ratio,
        "observed" if opp_ratio > 0 else "pending",
        opp_note,
    )

    # 5. Company Size Compatibility (0 if missing!)
    size_ok = _size_matches(lead.company_size, icp.company_sizes if icp else [])
    total += add_factor(
        "company_size_compatibility",
        1.0 if size_ok else 0.0,
        "matched" if size_ok else ("unknown" if not lead.company_size else "unmatched"),
        f"Size '{lead.company_size}' fits ICP." if size_ok else "Company size unknown or outside target band (0 pts awarded).",
    )

    # 6. Geographic Compatibility
    geo_terms = icp.geographic_locations if icp else []
    geo_ratio = _text_overlap_ratio(loc_text, geo_terms)
    total += add_factor(
        "geographic_compatibility",
        1.0 if geo_ratio > 0 else 0.0,
        "matched" if geo_ratio > 0 else "missing_or_unmatched",
        f"Location '{lead.location_full}' matches ICP geography." if geo_ratio > 0 else "Location missing or outside ICP geography.",
    )

    # 7. Contact Availability
    emails = [c for c in contacts if c.contact_type == "email"]
    phones = [c for c in contacts if c.contact_type == "phone"]
    verified_emails = [
        c for c in emails if c.verification_status in {"domain_checked", "provider_verified", "delivery_confirmed"}
    ]
    if verified_emails and (phones or decision_makers):
        c_ratio, c_msg = 1.0, "MX/provider-checked email plus phone or decision-maker observed."
    elif verified_emails:
        c_ratio, c_msg = 0.8, "MX/provider-checked public email observed."
    elif emails or phones:
        c_ratio, c_msg = 0.5, "Public email or phone discovered (unverified)."
    else:
        c_ratio, c_msg = 0.0, "No public email or phone discovered yet."
    total += add_factor("contact_availability", c_ratio, "observed" if c_ratio > 0 else "missing", c_msg)

    # 8. Data Confidence
    signals = sum(
        [
            bool(lead.website_url),
            bool(lead.location_full),
            bool(lead.source_url),
            bool(emails or phones),
            bool(decision_makers),
        ]
    )
    conf_ratio = signals / 5.0
    total += add_factor(
        "data_confidence",
        conf_ratio,
        "verified_sources" if signals >= 3 else "partial",
        f"{signals}/5 verifiable business provenance fields observed.",
    )

    overall = round(min(100.0, total), 1)
    priority = "high" if overall >= 70 else ("medium" if overall >= 45 else "low")
    top_reasons = [b["reason"] for b in breakdown if b["earned_points"] > 0][:3]
    explanation = " ".join(top_reasons) if top_reasons else "Insufficient observed data to qualify lead."

    return LeadScore(
        project_id=lead.project_id,
        lead_id=lead.id,
        overall_score=overall,
        priority=priority,
        criteria_breakdown=breakdown,
        weights_snapshot={k: int(round(v)) for k, v in weights.items()},
        explanation=explanation,
        potential_opportunity=opp_note,
        scored_at=datetime.now(timezone.utc),
    )
