"""Phase 4 API endpoints: Opportunity Intelligence, Multi-Tone AI Pitch Studio & Exports."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.agents.lead_qualification import LeadQualificationAgent
from app.agents.opportunity_intelligence import OpportunityIntelligenceAgent
from app.agents.pitch_generation import (
    PITCH_FORMATS,
    PITCH_TONES,
    PitchGenerationAgent,
    verify_no_fabrication,
)
from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.models.intelligence import IdealCustomerProfile, WebsiteAnalysis
from app.models.leads import EvidenceRecord, Lead
from app.models.opportunities import Opportunity, Pitch
from app.models.project import Project
from app.models.user import User
from app.providers.ai.base import AIProviderError, BaseAIProvider
from app.providers.ai.factory import resolve_project_ai_provider
from app.schemas.phase4 import (
    AnalyzeOpportunityRequest,
    BatchAnalyzeOpportunitiesRequest,
    BatchAnalyzeOpportunitiesResponse,
    ExportRequest,
    OpportunityResponse,
    OpportunityUpdateRequest,
    PitchCatalogResponse,
    PitchGenerateRequest,
    PitchResponse,
    PitchUpdateRequest,
)
from app.services.audit import record_audit_event
from app.services.exporter import (
    export_csv_bytes,
    export_json_bytes,
    export_pdf_bytes,
    export_xlsx_bytes,
)
from app.services.signals import inspect_website_signals

router = APIRouter()

_opp_agent = OpportunityIntelligenceAgent()
_pitch_agent = PitchGenerationAgent()
_qual_agent = LeadQualificationAgent()


def _try_resolve_ai(db: Session, project_id: str, use_ai: bool) -> BaseAIProvider | None:
    if not use_ai:
        return None
    try:
        return resolve_project_ai_provider(db, project_id)
    except AIProviderError:
        return None


def _get_latest_analysis(db: Session, project_id: str) -> WebsiteAnalysis | None:
    approved = (
        db.execute(
            select(WebsiteAnalysis)
            .where(WebsiteAnalysis.project_id == project_id, WebsiteAnalysis.is_approved.is_(True))
            .order_by(WebsiteAnalysis.approved_at.desc())
        )
        .scalars()
        .first()
    )
    if approved:
        return approved
    return (
        db.execute(
            select(WebsiteAnalysis)
            .where(WebsiteAnalysis.project_id == project_id)
            .order_by(WebsiteAnalysis.created_at.desc())
        )
        .scalars()
        .first()
    )


def _get_latest_icp(db: Session, project_id: str) -> IdealCustomerProfile | None:
    return (
        db.execute(
            select(IdealCustomerProfile)
            .where(IdealCustomerProfile.project_id == project_id)
            .order_by(IdealCustomerProfile.is_approved.desc(), IdealCustomerProfile.version.desc())
        )
        .scalars()
        .first()
    )


def _get_project_lead(db: Session, project_id: str, lead_id: str) -> Lead:
    lead = (
        db.execute(
            select(Lead)
            .where(Lead.id == lead_id, Lead.project_id == project_id)
            .options(
                selectinload(Lead.contacts),
                selectinload(Lead.decision_makers),
                selectinload(Lead.evidence_records),
                selectinload(Lead.score),
            )
        )
        .scalars()
        .first()
    )
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return lead


@router.get("/pitches/catalog", response_model=PitchCatalogResponse)
def get_pitch_catalog() -> PitchCatalogResponse:
    """Return available 8 pitch tones and 7 formats."""
    return PitchCatalogResponse(tones=PITCH_TONES, formats=PITCH_FORMATS)


@router.post(
    "/projects/{project_id}/leads/{lead_id}/analyze-opportunities",
    response_model=list[OpportunityResponse],
)
async def analyze_lead_opportunities(
    lead_id: str,
    payload: AnalyzeOpportunityRequest = AnalyzeOpportunityRequest(),
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OpportunityResponse]:
    """Passively inspect lead website signals and persist cited Opportunity records."""
    lead = _get_project_lead(db, project.id, lead_id)
    analysis = _get_latest_analysis(db, project.id)
    icp = _get_latest_icp(db, project.id)
    ai_provider = _try_resolve_ai(db, project.id, payload.use_ai)

    signals = await inspect_website_signals(lead.website_url, max_pages=payload.max_pages)
    new_opps = await _opp_agent.generate_opportunities(
        project=project,
        analysis=analysis,
        lead=lead,
        signal_report=signals,
        ai_provider=ai_provider,
    )

    # Clear prior non-dismissed opportunities of identical types to avoid duplicates on re-analysis
    existing_opps = (
        db.execute(
            select(Opportunity).where(
                Opportunity.project_id == project.id,
                Opportunity.lead_id == lead.id,
                Opportunity.is_dismissed.is_(False),
            )
        )
        .scalars()
        .all()
    )
    existing_by_type = {o.opportunity_type: o for o in existing_opps}

    saved: list[Opportunity] = []
    for opp in new_opps:
        if opp.opportunity_type in existing_by_type:
            target = existing_by_type[opp.opportunity_type]
            target.title = opp.title
            target.observed_evidence = opp.observed_evidence
            target.source_url = opp.source_url
            target.explanation = opp.explanation
            target.confidence_level = opp.confidence_level
            target.fact_classification = opp.fact_classification
            target.how_product_helps = opp.how_product_helps
            target.suggested_approach = opp.suggested_approach
            target.recommended_pitch_angle = opp.recommended_pitch_angle
            target.generation_mode = opp.generation_mode
            saved.append(target)
        else:
            db.add(opp)
            saved.append(opp)
            db.add(
                EvidenceRecord(
                    project_id=project.id,
                    lead_id=lead.id,
                    entity_type="opportunity",
                    fact_type=opp.opportunity_type,
                    fact_classification=opp.fact_classification,
                    source_url=opp.source_url,
                    snippet=opp.observed_evidence[:400],
                )
            )

    db.flush()
    _qual_agent.score_lead(db, project, lead, icp)

    record_audit_event(
        db,
        action="lead.opportunities_analyzed",
        resource_type="lead",
        resource_id=lead.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"opportunities_count": len(saved), "warnings": len(signals.warnings)},
    )
    db.commit()
    for item in saved:
        db.refresh(item)
    return [OpportunityResponse.model_validate(item) for item in saved]


@router.post(
    "/projects/{project_id}/opportunities/batch-analyze",
    response_model=BatchAnalyzeOpportunitiesResponse,
)
async def batch_analyze_opportunities(
    payload: BatchAnalyzeOpportunitiesRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BatchAnalyzeOpportunitiesResponse:
    """Run passive opportunity intelligence across top/selected leads in this project."""
    stmt = select(Lead).where(Lead.project_id == project.id)
    if payload.lead_ids:
        stmt = stmt.where(Lead.id.in_(payload.lead_ids))
    leads = db.execute(stmt.order_by(Lead.created_at.desc()).limit(payload.limit)).scalars().all()

    analysis = _get_latest_analysis(db, project.id)
    icp = _get_latest_icp(db, project.id)
    ai_provider = _try_resolve_ai(db, project.id, payload.use_ai)

    processed = 0
    created_total = 0
    warnings_total = 0

    for lead in leads:
        signals = await inspect_website_signals(lead.website_url, max_pages=2)
        warnings_total += len(signals.warnings)
        generated = await _opp_agent.generate_opportunities(
            project=project,
            analysis=analysis,
            lead=lead,
            signal_report=signals,
            ai_provider=ai_provider,
        )
        existing_types = {
            o.opportunity_type
            for o in db.execute(
                select(Opportunity).where(
                    Opportunity.project_id == project.id, Opportunity.lead_id == lead.id
                )
            )
            .scalars()
            .all()
        }
        for opp in generated:
            if opp.opportunity_type not in existing_types:
                db.add(opp)
                created_total += 1
        db.flush()
        _qual_agent.score_lead(db, project, lead, icp)
        processed += 1

    record_audit_event(
        db,
        action="project.opportunities_batch_analyzed",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"processed": processed, "opportunities_created": created_total},
    )
    db.commit()
    return BatchAnalyzeOpportunitiesResponse(
        processed=processed,
        opportunities_created=created_total,
        warnings_count=warnings_total,
    )


@router.get("/projects/{project_id}/opportunities", response_model=list[OpportunityResponse])
def list_project_opportunities(
    lead_id: str | None = Query(default=None),
    include_dismissed: bool = Query(default=False),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[OpportunityResponse]:
    project, _role = project_access
    stmt = select(Opportunity).where(Opportunity.project_id == project.id)
    if lead_id:
        stmt = stmt.where(Opportunity.lead_id == lead_id)
    if not include_dismissed:
        stmt = stmt.where(Opportunity.is_dismissed.is_(False))
    rows = db.execute(stmt.order_by(Opportunity.created_at.desc())).scalars().all()
    return [OpportunityResponse.model_validate(r) for r in rows]


@router.patch(
    "/projects/{project_id}/opportunities/{opportunity_id}",
    response_model=OpportunityResponse,
)
def update_opportunity(
    opportunity_id: str,
    payload: OpportunityUpdateRequest,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> OpportunityResponse:
    opp = (
        db.execute(
            select(Opportunity).where(
                Opportunity.id == opportunity_id, Opportunity.project_id == project.id
            )
        )
        .scalars()
        .first()
    )
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found.")

    for field_name in (
        "explanation",
        "how_product_helps",
        "suggested_approach",
        "recommended_pitch_angle",
        "is_dismissed",
    ):
        val = getattr(payload, field_name)
        if val is not None:
            setattr(opp, field_name, val)

    db.commit()
    db.refresh(opp)
    return OpportunityResponse.model_validate(opp)


@router.post(
    "/projects/{project_id}/leads/{lead_id}/pitches/generate",
    response_model=PitchResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_lead_pitch(
    lead_id: str,
    payload: PitchGenerateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PitchResponse:
    """Generate a personalized pitch strictly grounded in observed lead & opportunity facts."""
    lead = _get_project_lead(db, project.id, lead_id)
    analysis = _get_latest_analysis(db, project.id)
    ai_provider = _try_resolve_ai(db, project.id, payload.use_ai)

    opportunity: Opportunity | None = None
    if payload.opportunity_id:
        opportunity = (
            db.execute(
                select(Opportunity).where(
                    Opportunity.id == payload.opportunity_id,
                    Opportunity.project_id == project.id,
                    Opportunity.lead_id == lead.id,
                )
            )
            .scalars()
            .first()
        )
    else:
        opportunity = (
            db.execute(
                select(Opportunity)
                .where(
                    Opportunity.project_id == project.id,
                    Opportunity.lead_id == lead.id,
                    Opportunity.is_dismissed.is_(False),
                )
                .order_by(Opportunity.created_at.desc())
            )
            .scalars()
            .first()
        )

    pitch = await _pitch_agent.generate_pitch(
        project=project,
        analysis=analysis,
        lead=lead,
        opportunity=opportunity,
        evidence_records=list(lead.evidence_records),
        tone=payload.tone,
        pitch_format=payload.pitch_format,
        custom_tone_instruction=payload.custom_tone_instruction,
        additional_context=payload.additional_context,
        ai_provider=ai_provider,
    )
    db.add(pitch)

    if lead.pipeline_stage in {"discovered", "qualified", "enriched"}:
        lead.pipeline_stage = "pitch_generated"

    db.flush()
    record_audit_event(
        db,
        action="pitch.generated",
        resource_type="pitch",
        resource_id=pitch.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"lead_id": lead.id, "tone": pitch.tone, "format": pitch.pitch_format},
    )
    db.commit()
    db.refresh(pitch)
    return PitchResponse.model_validate(pitch)


@router.get("/projects/{project_id}/pitches", response_model=list[PitchResponse])
def list_project_pitches(
    lead_id: str | None = Query(default=None),
    tone: str | None = Query(default=None),
    pitch_format: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[PitchResponse]:
    project, _role = project_access
    stmt = select(Pitch).where(Pitch.project_id == project.id)
    if lead_id:
        stmt = stmt.where(Pitch.lead_id == lead_id)
    if tone and tone != "all":
        stmt = stmt.where(Pitch.tone == tone)
    if pitch_format and pitch_format != "all":
        stmt = stmt.where(Pitch.pitch_format == pitch_format)
    if status_filter and status_filter != "all":
        stmt = stmt.where(Pitch.status == status_filter)
    rows = db.execute(stmt.order_by(Pitch.created_at.desc())).scalars().all()
    return [PitchResponse.model_validate(r) for r in rows]


@router.patch("/projects/{project_id}/pitches/{pitch_id}", response_model=PitchResponse)
def update_pitch(
    pitch_id: str,
    payload: PitchUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PitchResponse:
    pitch = (
        db.execute(select(Pitch).where(Pitch.id == pitch_id, Pitch.project_id == project.id))
        .scalars()
        .first()
    )
    if pitch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pitch not found.")

    if payload.subject_line is not None:
        pitch.subject_line = payload.subject_line
    if payload.body is not None:
        pitch.body = payload.body
    if payload.call_to_action is not None:
        pitch.call_to_action = payload.call_to_action

    # Re-run no-fabrication guard on edited content
    fact_ok, warnings = verify_no_fabrication(
        subject_line=pitch.subject_line,
        body=pitch.body,
        pitch_format=pitch.pitch_format,
        has_evidence=bool(pitch.cited_evidence_ids or pitch.opportunity_id),
    )
    pitch.fact_check_passed = fact_ok
    pitch.fact_check_warnings = warnings

    if payload.approve:
        pitch.status = "approved"
        pitch.approved_at = datetime.now(timezone.utc)
        record_audit_event(
            db,
            action="pitch.approved",
            resource_type="pitch",
            resource_id=pitch.id,
            project_id=project.id,
            user_id=user.id,
            metadata={"lead_id": pitch.lead_id},
        )
    elif payload.status is not None:
        pitch.status = payload.status
        if payload.status == "approved" and pitch.approved_at is None:
            pitch.approved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(pitch)
    return PitchResponse.model_validate(pitch)


@router.delete("/projects/{project_id}/pitches/{pitch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pitch(
    pitch_id: str,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> None:
    pitch = (
        db.execute(select(Pitch).where(Pitch.id == pitch_id, Pitch.project_id == project.id))
        .scalars()
        .first()
    )
    if pitch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pitch not found.")
    db.delete(pitch)
    db.commit()


@router.post("/projects/{project_id}/exports")
def export_project_leads(
    payload: ExportRequest,
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export all, filtered, or selected leads (with contacts, opportunities & pitches) to CSV/XLSX/PDF/JSON."""
    project, _role = project_access
    stmt = (
        select(Lead)
        .where(Lead.project_id == project.id)
        .options(
            selectinload(Lead.contacts),
            selectinload(Lead.score),
        )
    )
    if payload.lead_ids:
        stmt = stmt.where(Lead.id.in_(payload.lead_ids))
    if payload.stage and payload.stage != "all":
        stmt = stmt.where(Lead.pipeline_stage == payload.stage)
    if payload.search and payload.search.strip():
        pat = f"%{payload.search.strip()}%"
        stmt = stmt.where(
            or_(
                Lead.company_name.ilike(pat),
                Lead.domain.ilike(pat),
                Lead.location_full.ilike(pat),
                Lead.industry.ilike(pat),
            )
        )

    leads = db.execute(stmt.order_by(Lead.created_at.desc())).scalars().all()
    if payload.priority and payload.priority != "all":
        leads = [item for item in leads if (item.score.priority if item.score else "low") == payload.priority]

    lead_ids = [item.id for item in leads]
    opps_by_lead: dict[str, list[Opportunity]] = {}
    pitches_by_lead: dict[str, list[Pitch]] = {}
    if lead_ids:
        for opp in (
            db.execute(
                select(Opportunity).where(
                    Opportunity.project_id == project.id, Opportunity.lead_id.in_(lead_ids)
                )
            )
            .scalars()
            .all()
        ):
            opps_by_lead.setdefault(opp.lead_id, []).append(opp)
        for pitch in (
            db.execute(
                select(Pitch)
                .where(Pitch.project_id == project.id, Pitch.lead_id.in_(lead_ids))
                .order_by(Pitch.created_at.desc())
            )
            .scalars()
            .all()
        ):
            pitches_by_lead.setdefault(pitch.lead_id, []).append(pitch)

    slug = re.sub(r"[^a-z0-9]+", "-", project.name.lower()).strip("-") or "workspace"
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")

    if payload.format == "csv":
        data = export_csv_bytes(project, leads, opps_by_lead, pitches_by_lead)
        media_type = "text/csv; charset=utf-8"
        ext = "csv"
    elif payload.format == "xlsx":
        data = export_xlsx_bytes(project, leads, opps_by_lead, pitches_by_lead)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    elif payload.format == "pdf":
        data = export_pdf_bytes(project, leads, opps_by_lead, pitches_by_lead)
        media_type = "application/pdf"
        ext = "pdf"
    else:
        data = export_json_bytes(project, leads, opps_by_lead, pitches_by_lead)
        media_type = "application/json; charset=utf-8"
        ext = "json"

    record_audit_event(
        db,
        action="project.exported",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"format": ext, "lead_count": len(leads)},
    )
    db.commit()

    return Response(
        content=data,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="leadpulse-{slug}-{ts}.{ext}"',
        },
    )
