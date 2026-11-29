"""Phase 3 REST API endpoints: Lead Discovery, Enrichment, Verification, and Scoring."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.agents.contact_enrichment import ContactEnrichmentAgent
from app.agents.contact_verification import ContactVerificationAgent
from app.agents.lead_discovery import LeadDiscoveryAgent, LeadDiscoveryInput
from app.agents.lead_qualification import LeadQualificationAgent
from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.core.security import decrypt_secret, mask_secret
from app.models.intelligence import IdealCustomerProfile
from app.models.leads import Contact, DiscoveryRun, Lead, LeadScore
from app.models.platform import BackgroundJob, IntegrationConfig
from app.models.project import Project
from app.models.user import User
from app.providers.discovery.base import DISCOVERY_PROVIDER_CATALOG, DiscoveryProviderError
from app.providers.discovery.factory import resolve_discovery_provider
from app.schemas.intelligence import ICPResponse
from app.schemas.leads import (
    BatchEnrichRequest,
    BatchEnrichResponse,
    ContactResponse,
    DiscoveryOverviewResponse,
    DiscoveryProviderCatalogItem,
    DiscoveryRunCreateRequest,
    DiscoveryRunResponse,
    LeadListResponse,
    LeadResponse,
    ScoringWeightsUpdateRequest,
)
from app.services.audit import record_audit_event

router = APIRouter()


def _get_approved_icp(db: Session, project_id: str) -> IdealCustomerProfile | None:
    return (
        db.execute(
            select(IdealCustomerProfile)
            .where(
                IdealCustomerProfile.project_id == project_id,
                IdealCustomerProfile.is_approved.is_(True),
            )
            .order_by(IdealCustomerProfile.version.desc())
        )
        .scalars()
        .first()
    )


def _load_lead_full(db: Session, project_id: str, lead_id: str) -> Lead:
    stmt = (
        select(Lead)
        .options(
            selectinload(Lead.contacts),
            selectinload(Lead.decision_makers),
            selectinload(Lead.evidence_records),
            selectinload(Lead.score),
        )
        .where(Lead.id == lead_id, Lead.project_id == project_id)
    )
    lead = db.execute(stmt).scalars().first()
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    return lead


@router.get("/discovery/providers", response_model=list[DiscoveryProviderCatalogItem])
def list_discovery_providers() -> list[DiscoveryProviderCatalogItem]:
    return [DiscoveryProviderCatalogItem(**item) for item in DISCOVERY_PROVIDER_CATALOG]


@router.get("/projects/{project_id}/discovery/overview", response_model=DiscoveryOverviewResponse)
def get_discovery_overview(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> DiscoveryOverviewResponse:
    """Single-roundtrip endpoint bundling discovery catalog, custom adapters, latest ICP, runs, and key flags."""
    project, _role = project_access
    icp = (
        db.execute(
            select(IdealCustomerProfile)
            .where(IdealCustomerProfile.project_id == project.id)
            .order_by(IdealCustomerProfile.is_approved.desc(), IdealCustomerProfile.version.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    runs = (
        db.execute(
            select(DiscoveryRun)
            .where(DiscoveryRun.project_id == project.id)
            .order_by(DiscoveryRun.created_at.desc())
            .limit(15)
        )
        .scalars()
        .all()
    )
    disc_rows = (
        db.execute(
            select(IntegrationConfig)
            .where(
                IntegrationConfig.project_id == project.id,
                IntegrationConfig.category == "discovery",
            )
            .order_by(IntegrationConfig.is_default.desc(), IntegrationConfig.created_at.asc())
        )
        .scalars()
        .all()
    )

    built_in = [DiscoveryProviderCatalogItem(**item) for item in DISCOVERY_PROVIDER_CATALOG]
    built_in_ids = {item.id for item in built_in}
    disc_integrations: list[dict] = []
    for row in disc_rows:
        plain = ""
        if row.encrypted_api_key:
            try:
                plain = decrypt_secret(row.encrypted_api_key)
            except Exception:
                plain = ""
        cfg_json = row.config_json or {}
        disc_integrations.append(
            {
                "id": row.id,
                "provider": row.provider,
                "category": row.category,
                "display_name": row.display_name,
                "has_api_key": bool(row.encrypted_api_key),
                "masked_api_key": mask_secret(plain),
                "is_active": row.is_active,
                "is_default": bool(row.is_default),
                "config_json": cfg_json,
            }
        )
        if row.provider not in built_in_ids and row.is_active:
            built_in.append(
                DiscoveryProviderCatalogItem(
                    id=row.provider,
                    name=row.display_name or row.provider,
                    mode="cloud_paid",
                    requires_api_key=bool(row.encrypted_api_key),
                    note=f"Custom Discovery API configured in project vault ({cfg_json.get('base_url') or 'Key-only vault entry'}).",
                )
            )
            built_in_ids.add(row.provider)

    return DiscoveryOverviewResponse(
        providers=built_in,
        icp=ICPResponse.model_validate(icp) if icp else None,
        runs=[DiscoveryRunResponse.model_validate(r) for r in runs],
        discovery_integrations=disc_integrations,
    )


@router.post(
    "/projects/{project_id}/discovery/runs",
    response_model=DiscoveryRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_discovery_run(
    payload: DiscoveryRunCreateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscoveryRunResponse:
    icp = _get_approved_icp(db, project.id)
    if icp is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approve an Ideal Customer Profile before running Lead Discovery.",
        )

    try:
        provider = resolve_discovery_provider(db, project.id, payload.provider)
    except DiscoveryProviderError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    agent = LeadDiscoveryAgent()
    try:
        run_row, created_leads = await agent.run(
            db,
            project_id=project.id,
            icp=icp,
            provider=provider,
            params=LeadDiscoveryInput(**payload.model_dump()),
        )
    except DiscoveryProviderError as exc:
        db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    scorer = LeadQualificationAgent()
    for lead in created_leads:
        scorer.score_lead(db, project, lead, icp)

    now = datetime.now(timezone.utc)
    db.add(
        BackgroundJob(
            project_id=project.id,
            created_by_user_id=user.id,
            job_type="discovery.run",
            status="succeeded",
            payload_json={"provider": payload.provider, "target_count": payload.target_count},
            result_json={"found": run_row.found_count, "deduped": run_row.deduped_count},
            progress_pct=100,
            progress_message="Completed",
            attempts=1,
            started_at=now,
            finished_at=now,
        )
    )
    record_audit_event(
        db,
        action="discovery.run_completed",
        resource_type="discovery_run",
        resource_id=run_row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"provider": payload.provider, "found": run_row.found_count},
    )
    db.commit()
    db.refresh(run_row)
    return DiscoveryRunResponse.model_validate(run_row)


@router.get("/projects/{project_id}/discovery/runs", response_model=list[DiscoveryRunResponse])
def list_discovery_runs(
    limit: int = Query(default=15, ge=1, le=50),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[DiscoveryRunResponse]:
    project, _role = project_access
    runs = (
        db.execute(
            select(DiscoveryRun)
            .where(DiscoveryRun.project_id == project.id)
            .order_by(DiscoveryRun.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [DiscoveryRunResponse.model_validate(r) for r in runs]


@router.get("/projects/{project_id}/leads", response_model=LeadListResponse)
def list_project_leads(
    search: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    sort_by: str = Query(default="score_desc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> LeadListResponse:
    project, _role = project_access
    stmt = (
        select(Lead)
        .options(
            selectinload(Lead.contacts),
            selectinload(Lead.decision_makers),
            selectinload(Lead.evidence_records),
            selectinload(Lead.score),
        )
        .where(Lead.project_id == project.id)
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Lead.company_name.ilike(term),
                Lead.domain.ilike(term),
                Lead.industry.ilike(term),
                Lead.location_full.ilike(term),
            )
        )
    if stage and stage != "all":
        stmt = stmt.where(Lead.pipeline_stage == stage)
    if priority and priority != "all":
        stmt = stmt.join(LeadScore, LeadScore.lead_id == Lead.id).where(LeadScore.priority == priority)

    all_matching = db.execute(stmt.order_by(Lead.created_at.desc())).scalars().all()
    if sort_by == "score_asc":
        all_matching.sort(key=lambda item: (item.score.overall_score if item.score else 999.0, item.created_at))
    elif sort_by == "company_asc":
        all_matching.sort(key=lambda item: item.company_name.lower())
    elif sort_by == "newest":
        all_matching.sort(key=lambda item: item.created_at, reverse=True)
    else:
        all_matching.sort(
            key=lambda item: (item.score.overall_score if item.score else -1.0, item.created_at),
            reverse=True,
        )
    page = all_matching[offset : offset + limit]
    return LeadListResponse(
        items=[LeadResponse.model_validate(item) for item in page],
        total=len(all_matching),
    )


@router.get("/projects/{project_id}/leads/{lead_id}", response_model=LeadResponse)
def get_lead_detail(
    lead_id: str,
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> LeadResponse:
    project, _role = project_access
    lead = _load_lead_full(db, project.id, lead_id)
    return LeadResponse.model_validate(lead)


@router.post("/projects/{project_id}/leads/{lead_id}/enrich", response_model=LeadResponse)
async def enrich_single_lead(
    lead_id: str,
    verify_contacts: bool = Query(default=True),
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadResponse:
    lead = _load_lead_full(db, project.id, lead_id)
    enricher = ContactEnrichmentAgent()
    await enricher.enrich_lead(db, lead)

    if verify_contacts:
        verifier = ContactVerificationAgent()
        contacts = db.execute(select(Contact).where(Contact.lead_id == lead.id)).scalars().all()
        for c in contacts:
            await verifier.verify_contact(db, c, check_dns=True)

    icp = _get_approved_icp(db, project.id)
    LeadQualificationAgent().score_lead(db, project, lead, icp)

    record_audit_event(
        db,
        action="lead.enriched",
        resource_type="lead",
        resource_id=lead.id,
        project_id=project.id,
        user_id=user.id,
    )
    db.commit()
    return LeadResponse.model_validate(_load_lead_full(db, project.id, lead.id))


@router.post("/projects/{project_id}/leads/batch-enrich", response_model=BatchEnrichResponse)
async def batch_enrich_leads(
    payload: BatchEnrichRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BatchEnrichResponse:
    stmt = select(Lead).where(Lead.project_id == project.id)
    if payload.lead_ids:
        stmt = stmt.where(Lead.id.in_(payload.lead_ids))
    else:
        stmt = stmt.where(Lead.enrichment_status == "pending")
    leads = db.execute(stmt.limit(payload.limit)).scalars().all()

    enricher = ContactEnrichmentAgent()
    verifier = ContactVerificationAgent()
    scorer = LeadQualificationAgent()
    icp = _get_approved_icp(db, project.id)

    verified_count = 0
    warnings_count = 0
    for lead in leads:
        warns = await enricher.enrich_lead(db, lead)
        warnings_count += len(warns)
        if payload.verify_contacts:
            contacts = db.execute(select(Contact).where(Contact.lead_id == lead.id)).scalars().all()
            for c in contacts:
                await verifier.verify_contact(db, c, check_dns=True)
                verified_count += 1
        scorer.score_lead(db, project, lead, icp)

    record_audit_event(
        db,
        action="lead.batch_enriched",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"processed": len(leads), "contacts_verified": verified_count},
    )
    db.commit()
    return BatchEnrichResponse(
        processed=len(leads),
        contacts_verified=verified_count,
        warnings_count=warnings_count,
    )


@router.post("/projects/{project_id}/contacts/{contact_id}/verify", response_model=ContactResponse)
async def verify_single_contact(
    contact_id: str,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> ContactResponse:
    contact = db.get(Contact, contact_id)
    if contact is None or contact.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found.")

    verifier = ContactVerificationAgent()
    await verifier.verify_contact(db, contact, check_dns=True)
    db.commit()
    db.refresh(contact)
    return ContactResponse.model_validate(contact)


@router.put("/projects/{project_id}/scoring-weights", response_model=dict[str, int])
def update_scoring_weights(
    payload: ScoringWeightsUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    weights = payload.model_dump()
    if sum(weights.values()) <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one scoring criterion weight must be greater than zero.",
        )
    project.scoring_weights = weights
    icp = _get_approved_icp(db, project.id)
    scorer = LeadQualificationAgent()
    leads = db.execute(select(Lead).where(Lead.project_id == project.id)).scalars().all()
    for lead in leads:
        scorer.score_lead(db, project, lead, icp)

    record_audit_event(
        db,
        action="scoring.weights_updated",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"weights": weights, "recalculated_leads": len(leads)},
    )
    db.commit()
    return weights


@router.post("/projects/{project_id}/leads/recalculate-scores", response_model=dict[str, int])
def recalculate_all_scores(
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    icp = _get_approved_icp(db, project.id)
    scorer = LeadQualificationAgent()
    leads = db.execute(select(Lead).where(Lead.project_id == project.id)).scalars().all()
    for lead in leads:
        scorer.score_lead(db, project, lead, icp)
    db.commit()
    return {"recalculated": len(leads)}
