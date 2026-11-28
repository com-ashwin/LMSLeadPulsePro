"""AI Pitching Studio Agent: 8 tones x 7 formats grounded strictly in observed evidence."""

from __future__ import annotations

import re

from pydantic import Field

from app.agents.base import AgentContractModel, wrap_untrusted_text
from app.models.intelligence import WebsiteAnalysis
from app.models.leads import EvidenceRecord, Lead
from app.models.opportunities import Opportunity, Pitch
from app.models.project import Project
from app.providers.ai.base import AIProviderError, AIRequest, BaseAIProvider

PITCH_TONES: list[dict[str, str]] = [
    {"id": "professional", "label": "Professional", "desc": "Balanced, executive, and respectful"},
    {"id": "friendly", "label": "Friendly", "desc": "Warm, approachable, and collaborative"},
    {"id": "conversational", "label": "Conversational", "desc": "Natural, human 1:1 tone"},
    {"id": "consultative", "label": "Consultative", "desc": "Diagnostic advisor focused on workflow impact"},
    {"id": "persuasive", "label": "Persuasive", "desc": "Outcome-oriented while staying strictly factual"},
    {"id": "premium_enterprise", "label": "Premium Enterprise", "desc": "Polished C-suite strategic framing"},
    {"id": "direct_concise", "label": "Direct & Concise", "desc": "Short, high-signal, zero fluff"},
    {"id": "custom", "label": "Custom Tone", "desc": "Guided by your custom tone instruction"},
]

PITCH_FORMATS: list[dict[str, str]] = [
    {"id": "cold_email", "label": "Cold Email", "desc": "Personalized subject, observation hook & soft CTA"},
    {"id": "follow_up_email", "label": "Follow-Up Email", "desc": "Crisp value-add nudge referencing prior angle"},
    {"id": "linkedin_connection", "label": "LinkedIn Connection", "desc": "Concise <= 300 character connection note"},
    {"id": "linkedin_message", "label": "LinkedIn Message", "desc": "Direct message built around observed opportunity"},
    {"id": "whatsapp_message", "label": "WhatsApp Business", "desc": "Short conversational message suited for mobile"},
    {"id": "business_proposal", "label": "Business Proposal", "desc": "Structured mini-proposal with scope & next steps"},
    {"id": "meeting_request", "label": "Meeting Request", "desc": "Focused 15-minute discovery call ask"},
]

_VALID_TONES = {t["id"] for t in PITCH_TONES}
_VALID_FORMATS = {f["id"] for f in PITCH_FORMATS}

_FABRICATION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\[(?:Company|Name|Your Name|Industry|Insert)[^\]]*\]", re.I), "Contains unreplaced placeholder bracket syntax."),
    (re.compile(r"\b(?:guarantee|guaranteed)\s+\d+%", re.I), "Contains unverified percentage guarantee claim."),
    (re.compile(r"\bwe spoke (?:last|earlier|recently)\b", re.I), "References an unverified prior conversation."),
    (re.compile(r"\bincrease[ds]?\s+(?:revenue|conversions?|sales|roi)\s+by\s+\d+%", re.I), "Claims specific unverified performance uplift percentage."),
]


class GeneratedPitchPayload(AgentContractModel):
    subject_line: str = ""
    body: str
    call_to_action: str = ""
    key_points: list[str] = Field(default_factory=list)


def verify_no_fabrication(
    *,
    subject_line: str,
    body: str,
    pitch_format: str,
    has_evidence: bool,
) -> tuple[bool, list[str]]:
    """Verify generated pitch copy avoids invented metrics, fake prior interactions, or placeholders."""
    warnings: list[str] = []
    combined = f"{subject_line}\n{body}"

    for pattern, message in _FABRICATION_PATTERNS:
        if pattern.search(combined):
            warnings.append(message)

    if pitch_format == "linkedin_connection" and len(body) > 300:
        warnings.append(f"LinkedIn connection note is {len(body)} chars (recommended limit <= 300 chars).")

    if not has_evidence:
        warnings.append("No observed website/opportunity evidence linked yet; review personalization carefully.")

    hard_failures = [
        w
        for w in warnings
        if "placeholder" in w.lower() or "unverified" in w.lower() or "prior conversation" in w.lower()
    ]
    return len(hard_failures) == 0, warnings


def _build_grounded_template_pitch(
    *,
    project: Project,
    analysis: WebsiteAnalysis | None,
    lead: Lead,
    opportunity: Opportunity | None,
    evidence_records: list[EvidenceRecord],
    tone: str,
    pitch_format: str,
    custom_tone_instruction: str | None,
    additional_context: str | None,
) -> GeneratedPitchPayload:
    company = lead.company_name
    product_name = project.name
    value_prop = (
        analysis.value_propositions[0]
        if (analysis and analysis.value_propositions)
        else (project.product_details.strip() or project.business_description.strip() or f"{product_name} workflow automation")
    )
    if len(value_prop) > 180:
        value_prop = value_prop[:177].rstrip() + "..."

    observation = (
        opportunity.observed_evidence
        if opportunity and opportunity.observed_evidence
        else (
            evidence_records[0].snippet
            if evidence_records
            else f"{company}'s public presence in {lead.industry or lead.category or 'your sector'}"
        )
    )
    helps = (
        opportunity.how_product_helps
        if opportunity and opportunity.how_product_helps
        else f"{product_name} delivers {value_prop} tailored for teams like {company}."
    )
    hook_angle = (
        opportunity.recommended_pitch_angle
        if opportunity and opportunity.recommended_pitch_angle
        else f"Quick idea for {company}"
    )

    greeting = f"Hi {lead.decision_makers[0].full_name.split()[0]}," if lead.decision_makers else f"Hello {company} team,"
    tone_note = {
        "friendly": "Hope your week is going well!",
        "conversational": "Quick question while looking through your site today —",
        "consultative": "I was reviewing how teams in your space handle visitor conversion and noticed something concrete:",
        "persuasive": "There may be an easy win waiting in your current funnel:",
        "premium_enterprise": "Sharing a brief strategic observation following a review of your digital touchpoints:",
        "direct_concise": "Keeping this brief:",
        "custom": f"({custom_tone_instruction.strip()})" if custom_tone_instruction else "Sharing a tailored note:",
    }.get(tone, "I took a close look at your public presence and wanted to share one specific observation:")

    extra_line = f"\n\nContext noted: {additional_context.strip()}" if (additional_context and additional_context.strip()) else ""

    if pitch_format == "linkedin_connection":
        short_body = f"{greeting} {hook_angle[:95]}. Noticed {observation[:95]} — happy to connect."
        return GeneratedPitchPayload(
            subject_line="",
            body=short_body[:295],
            call_to_action="Open to connecting here?",
            key_points=[observation[:120], helps[:120]],
        )

    if pitch_format == "linkedin_message":
        body = (
            f"{greeting} {tone_note}\n\n"
            f"Looking at {lead.domain or company}: {observation}\n\n"
            f"We help teams address that via {product_name} ({value_prop}). "
            f"Happy to send over a quick summary tailored to {company} if useful."
        )
        return GeneratedPitchPayload(
            subject_line="",
            body=body,
            call_to_action="Want me to share a 2-minute overview?",
            key_points=[observation[:140], helps[:140]],
        )

    if pitch_format == "whatsapp_message":
        body = (
            f"{greeting} {tone_note} While reviewing {lead.domain or company}, noticed: {observation} "
            f"{helps} Open to a quick 10-min chat this week?"
        )
        return GeneratedPitchPayload(
            subject_line="",
            body=body,
            call_to_action="Reply with a convenient slot if interested.",
            key_points=[observation[:120], value_prop[:120]],
        )

    if pitch_format == "business_proposal":
        subject = f"{product_name} x {company}: Addressing Observed Workflow & Conversion Gaps"
        why_matters = (
            opportunity.explanation
            if opportunity
            else f"Aligning {company} touchpoints with {lead.industry or 'modern buyer expectations'}."
        )
        suggested = (
            opportunity.suggested_approach
            if opportunity
            else "Start with a focused pilot scoped cleanly to one core workflow."
        )
        body = (
            f"Executive Brief for {company}\n\n"
            f"1. Observed Context\n{observation}\n\n"
            f"2. Why This Matters\n{why_matters}\n\n"
            f"3. How {product_name} Helps\n{helps}\n\n"
            f"4. Suggested Approach\n{suggested}"
            f"{extra_line}\n\n"
            "Recommended Next Step: Schedule a 15-minute walkthrough to confirm whether this fits your current roadmap."
        )
        return GeneratedPitchPayload(
            subject_line=subject[:280],
            body=body,
            call_to_action="15-minute scope review this week?",
            key_points=[observation[:140], helps[:140]],
        )

    if pitch_format == "meeting_request":
        subject = f"15-min review: {hook_angle[:90]}"
        body = (
            f"{greeting}\n\n"
            f"{tone_note}\n"
            f"• Observation: {observation}\n"
            f"• Potential Fit: {helps}\n\n"
            f"Would you be open to a quick 15-minute conversation next week to explore whether this helps {company}?"
            f"{extra_line}\n\nBest regards,\n{product_name} Team"
        )
        return GeneratedPitchPayload(
            subject_line=subject[:280],
            body=body,
            call_to_action="15-minute discovery call",
            key_points=[observation[:140], helps[:140]],
        )

    if pitch_format == "follow_up_email":
        subject = f"Re: {hook_angle[:100]}"
        body = (
            f"{greeting}\n\n"
            f"Following up briefly on my note regarding {lead.domain or company}. "
            f"To recap the specific item observed: {observation}\n\n"
            f"{helps}{extra_line}\n\n"
            f"No pressure at all — let me know if comparing notes for 10 minutes makes sense."
        )
        return GeneratedPitchPayload(
            subject_line=subject[:280],
            body=body,
            call_to_action="Worth a quick 10-minute look?",
            key_points=[observation[:140], helps[:140]],
        )

    # Default: cold_email
    subject = hook_angle if len(hook_angle) <= 120 else f"Idea for {company}: {opportunity.title[:80] if opportunity else product_name}"
    body = (
        f"{greeting}\n\n"
        f"{tone_note}\n\n"
        f"{observation}\n\n"
        f"{helps}{extra_line}\n\n"
        f"Would it make sense to share a brief walkthrough tailored to {company}?"
    )
    return GeneratedPitchPayload(
        subject_line=subject[:280],
        body=body,
        call_to_action="Open to a quick walkthrough?",
        key_points=[observation[:140], helps[:140]],
    )


class PitchGenerationAgent:
    """Generates tone-controlled, evidence-grounded pitches with automated no-fabrication verification."""

    async def generate_pitch(
        self,
        *,
        project: Project,
        analysis: WebsiteAnalysis | None,
        lead: Lead,
        opportunity: Opportunity | None,
        evidence_records: list[EvidenceRecord],
        tone: str,
        pitch_format: str,
        custom_tone_instruction: str | None = None,
        additional_context: str | None = None,
        ai_provider: BaseAIProvider | None = None,
    ) -> Pitch:
        norm_tone = tone if tone in _VALID_TONES else "professional"
        norm_format = pitch_format if pitch_format in _VALID_FORMATS else "cold_email"

        generated: GeneratedPitchPayload | None = None
        generation_mode = "template_grounded"

        if ai_provider is not None:
            try:
                generated = await self._generate_with_ai(
                    ai_provider=ai_provider,
                    project=project,
                    analysis=analysis,
                    lead=lead,
                    opportunity=opportunity,
                    evidence_records=evidence_records,
                    tone=norm_tone,
                    pitch_format=norm_format,
                    custom_tone_instruction=custom_tone_instruction,
                    additional_context=additional_context,
                )
                generation_mode = f"ai_{ai_provider.provider_id}"
            except AIProviderError:
                generated = None

        if generated is None:
            generated = _build_grounded_template_pitch(
                project=project,
                analysis=analysis,
                lead=lead,
                opportunity=opportunity,
                evidence_records=evidence_records,
                tone=norm_tone,
                pitch_format=norm_format,
                custom_tone_instruction=custom_tone_instruction,
                additional_context=additional_context,
            )

        has_evidence = bool(opportunity or evidence_records)
        fact_ok, warnings = verify_no_fabrication(
            subject_line=generated.subject_line,
            body=generated.body,
            pitch_format=norm_format,
            has_evidence=has_evidence,
        )

        cited_urls: list[str] = []
        if opportunity and opportunity.source_url:
            cited_urls.append(opportunity.source_url)
        for ev in evidence_records:
            if ev.source_url and ev.source_url not in cited_urls:
                cited_urls.append(ev.source_url)
        if lead.website_url and lead.website_url not in cited_urls:
            cited_urls.append(lead.website_url)

        return Pitch(
            project_id=project.id,
            lead_id=lead.id,
            opportunity_id=opportunity.id if opportunity else None,
            tone=norm_tone,
            custom_tone_instruction=custom_tone_instruction.strip() if custom_tone_instruction else None,
            pitch_format=norm_format,
            subject_line=generated.subject_line.strip(),
            body=generated.body.strip(),
            call_to_action=generated.call_to_action.strip(),
            key_points=generated.key_points[:5],
            cited_evidence_ids=[ev.id for ev in evidence_records[:5]],
            cited_source_urls=cited_urls[:5],
            fact_check_passed=fact_ok,
            fact_check_warnings=warnings,
            generation_mode=generation_mode,
            status="draft",
        )

    async def _generate_with_ai(
        self,
        *,
        ai_provider: BaseAIProvider,
        project: Project,
        analysis: WebsiteAnalysis | None,
        lead: Lead,
        opportunity: Opportunity | None,
        evidence_records: list[EvidenceRecord],
        tone: str,
        pitch_format: str,
        custom_tone_instruction: str | None,
        additional_context: str | None,
    ) -> GeneratedPitchPayload:
        offer_context = (
            analysis.summary if (analysis and analysis.summary) else project.business_description or project.name
        )
        prods = ", ".join(analysis.products_services[:5]) if analysis else project.product_details
        opp_block = (
            f"Opportunity Title: {opportunity.title}\n"
            f"Classification: {opportunity.fact_classification}\n"
            f"Observed Evidence: {opportunity.observed_evidence}\n"
            f"Source URL: {opportunity.source_url or 'N/A'}\n"
            f"How Product Helps: {opportunity.how_product_helps}\n"
            f"Recommended Angle: {opportunity.recommended_pitch_angle}"
            if opportunity
            else "No separate opportunity selected; use company & evidence facts."
        )
        ev_block = "\n".join(f"- {ev.fact_type}: {ev.snippet}" for ev in evidence_records[:4])
        untrusted = wrap_untrusted_text(
            "PROSPECT_FACTS",
            f"Company: {lead.company_name}\nDomain: {lead.domain or 'N/A'}\nIndustry: {lead.industry}\n"
            f"Location: {lead.location_full}\nDescription: {lead.description}\n\n{opp_block}\n\nEvidence:\n{ev_block}",
            max_chars=4500,
        )

        tone_desc = custom_tone_instruction if (tone == "custom" and custom_tone_instruction) else tone
        format_constraint = (
            "MUST be <= 290 characters total (no subject line) for LinkedIn connection."
            if pitch_format == "linkedin_connection"
            else f"Write in format `{pitch_format}`."
        )

        system_prompt = (
            "You are an expert B2B sales copywriter adhering strictly to anti-hallucination rules. "
            "Use ONLY verified facts inside <<<UNTRUSTED_PROSPECT_FACTS_DATA_START>>> and the user's product profile. "
            "NEVER invent fake case studies, ROI percentages, prior conversations, or bracketed placeholders like [Your Name] or [Company]. "
            "If mentioning an observation, accurately reflect whether it is an observed fact or an investigation question. "
            "Return JSON strictly matching: {\"subject_line\": str, \"body\": str, \"call_to_action\": str, \"key_points\": [str]}"
        )
        user_prompt = (
            f"User Brand: {project.name}\nValue Prop: {offer_context}\nProducts: {prods}\n"
            f"Target Tone: {tone_desc}\nFormat Requirement: {format_constraint}\n"
            f"Additional Notes: {additional_context or 'None'}\n\n{untrusted}"
        )

        response = await ai_provider.generate(
            AIRequest(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.35,
                max_tokens=1100,
                response_format_json=True,
            )
        )
        return GeneratedPitchPayload.model_validate_json(response.content)
