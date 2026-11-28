"""Multi-project CRUD, duplicate, archive/restore, and real-metric project analytics."""

from __future__ import annotations

from copy import deepcopy

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.core.ssrf import UnsafeURLError, validate_public_http_url
from app.models.intelligence import IdealCustomerProfile, WebsiteAnalysis
from app.models.leads import Contact, Lead, LeadScore
from app.models.platform import IntegrationConfig
from app.models.project import DEFAULT_SCORING_WEIGHTS, Project, ProjectMember
from app.models.user import User
from app.schemas.platform import ProjectSummaryAnalytics
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services.audit import record_audit_event

router = APIRouter()


def _validate_optional_website(url: str | None) -> str | None:
    if url is None or not url.strip():
        return None
    try:
        # Format/SSRF syntax & blocked hostname check at save time (skip live DNS so offline drafts work)
        return validate_public_http_url(url, resolve_dns=False)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("", response_model=ProjectListResponse)
def list_projects(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectListResponse:
    member_project_ids = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    stmt = select(Project).where(
        or_(Project.owner_id == user.id, Project.id.in_(member_project_ids))
    )
    if status_filter and status_filter != "all":
        stmt = stmt.where(Project.status == status_filter)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Project.name.ilike(term),
                Project.industry.ilike(term),
                Project.niche.ilike(term),
                Project.business_description.ilike(term),
            )
        )
    stmt = stmt.order_by(Project.updated_at.desc())
    projects = db.execute(stmt).scalars().all()
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(p) for p in projects],
        total=len(projects),
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    validated_url = _validate_optional_website(payload.website_url)
    project = Project(
        owner_id=user.id,
        name=payload.name.strip(),
        status="active",
        website_url=validated_url,
        business_description=payload.business_description.strip(),
        product_details=payload.product_details.strip(),
        industry=payload.industry.strip(),
        niche=payload.niche.strip(),
        geo_targets=payload.geo_targets,
        target_company_sizes=payload.target_company_sizes,
        target_industries=payload.target_industries,
        discovery_settings=payload.discovery_settings
        or {"target_count": 20, "default_provider": "openstreetmap"},
        scoring_weights=payload.scoring_weights or dict(DEFAULT_SCORING_WEIGHTS),
    )
    db.add(project)
    db.flush()

    db.add(ProjectMember(project_id=project.id, user_id=user.id, role="owner"))
    record_audit_event(
        db,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"name": project.name},
    )
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
) -> ProjectResponse:
    project, _role = project_access
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    payload: ProjectUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    data = payload.model_dump(exclude_unset=True)
    if "website_url" in data:
        data["website_url"] = _validate_optional_website(data["website_url"])
    if "name" in data and data["name"] is not None:
        data["name"] = data["name"].strip()

    for key, value in data.items():
        setattr(project, key, value)

    record_audit_event(
        db,
        action="project.updated",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"updated_fields": sorted(data.keys())},
    )
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.post("/{project_id}/duplicate", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def duplicate_project(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    source, _role = project_access
    copy_project = Project(
        owner_id=user.id,
        name=f"{source.name} (Copy)",
        status="active",
        website_url=source.website_url,
        business_description=source.business_description,
        product_details=source.product_details,
        industry=source.industry,
        niche=source.niche,
        geo_targets=deepcopy(source.geo_targets),
        target_company_sizes=deepcopy(source.target_company_sizes),
        target_industries=deepcopy(source.target_industries),
        discovery_settings=deepcopy(source.discovery_settings),
        scoring_weights=deepcopy(source.scoring_weights),
        opportunity_settings=deepcopy(source.opportunity_settings),
        pitch_templates=deepcopy(source.pitch_templates),
        icp_profile=deepcopy(source.icp_profile),
        settings_json=deepcopy(source.settings_json),
    )
    db.add(copy_project)
    db.flush()

    db.add(ProjectMember(project_id=copy_project.id, user_id=user.id, role="owner"))
    record_audit_event(
        db,
        action="project.duplicated",
        resource_type="project",
        resource_id=copy_project.id,
        project_id=copy_project.id,
        user_id=user.id,
        metadata={"source_project_id": source.id},
    )
    db.commit()
    db.refresh(copy_project)
    return ProjectResponse.model_validate(copy_project)


@router.post("/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project.status = "archived"
    record_audit_event(
        db,
        action="project.archived",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
    )
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.post("/{project_id}/restore", response_model=ProjectResponse)
def restore_project(
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project.status = "active"
    record_audit_event(
        db,
        action="project.restored",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
    )
    db.commit()
    db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    record_audit_event(
        db,
        action="project.deleted",
        resource_type="project",
        resource_id=project.id,
        project_id=None,
        user_id=user.id,
        metadata={"deleted_project_name": project.name, "deleted_project_id": project.id},
    )
    db.delete(project)
    db.commit()


@router.get("/{project_id}/analytics/summary", response_model=ProjectSummaryAnalytics)
def get_project_summary_analytics(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectSummaryAnalytics:
    project, _role = project_access
    member_project_ids = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    accessible = select(Project).where(
        or_(Project.owner_id == user.id, Project.id.in_(member_project_ids))
    ).subquery()

    total_projects = db.execute(select(func.count()).select_from(accessible)).scalar_one()
    active_projects = db.execute(
        select(func.count()).select_from(accessible).where(accessible.c.status == "active")
    ).scalar_one()
    archived_projects = db.execute(
        select(func.count()).select_from(accessible).where(accessible.c.status == "archived")
    ).scalar_one()
    configured_integrations = db.execute(
        select(func.count())
        .select_from(IntegrationConfig)
        .where(
            IntegrationConfig.project_id == project.id,
            IntegrationConfig.is_active.is_(True),
        )
    ).scalar_one()

    has_business_input = bool(project.website_url or project.business_description.strip())
    latest_analysis = (
        db.execute(
            select(WebsiteAnalysis)
            .where(WebsiteAnalysis.project_id == project.id)
            .order_by(WebsiteAnalysis.created_at.desc())
        )
        .scalars()
        .first()
    )
    latest_icp = (
        db.execute(
            select(IdealCustomerProfile)
            .where(IdealCustomerProfile.project_id == project.id)
            .order_by(IdealCustomerProfile.version.desc())
        )
        .scalars()
        .first()
    )

    website_intel_status = (
        "completed"
        if (latest_analysis and latest_analysis.is_approved)
        else ("in_review" if latest_analysis else "pending")
    )
    icp_status = (
        "completed"
        if (latest_icp and latest_icp.is_approved)
        else ("in_review" if latest_icp else "pending")
    )

    leads_count = db.execute(
        select(func.count()).select_from(Lead).where(Lead.project_id == project.id)
    ).scalar_one()
    qualified_count = db.execute(
        select(func.count())
        .select_from(LeadScore)
        .where(
            LeadScore.project_id == project.id,
            LeadScore.priority.in_(["high", "medium"]),
        )
    ).scalar_one()
    verified_contacts_count = db.execute(
        select(func.count())
        .select_from(Contact)
        .where(
            Contact.project_id == project.id,
            Contact.verification_status.in_(
                ["domain_checked", "provider_verified", "delivery_confirmed"]
            ),
        )
    ).scalar_one()
    enriched_count = db.execute(
        select(func.count())
        .select_from(Lead)
        .where(Lead.project_id == project.id, Lead.enrichment_status == "enriched")
    ).scalar_one()

    from app.models.crm_campaigns import Campaign, CampaignMessage
    from app.models.opportunities import Opportunity, Pitch

    opportunities_count = db.execute(
        select(func.count())
        .select_from(Opportunity)
        .where(Opportunity.project_id == project.id, Opportunity.is_dismissed.is_(False))
    ).scalar_one()
    pitches_count = db.execute(
        select(func.count()).select_from(Pitch).where(Pitch.project_id == project.id)
    ).scalar_one()
    approved_pitches_count = db.execute(
        select(func.count())
        .select_from(Pitch)
        .where(Pitch.project_id == project.id, Pitch.status == "approved")
    ).scalar_one()

    total_campaigns = db.execute(
        select(func.count()).select_from(Campaign).where(Campaign.project_id == project.id)
    ).scalar_one()
    active_campaigns = db.execute(
        select(func.count())
        .select_from(Campaign)
        .where(
            Campaign.project_id == project.id,
            Campaign.status.in_(["scheduled", "running", "pending_approval"]),
        )
    ).scalar_one()
    emails_sent = db.execute(
        select(func.count())
        .select_from(CampaignMessage)
        .where(
            CampaignMessage.project_id == project.id,
            CampaignMessage.status.in_(["sent", "delivered", "replied", "bounced"]),
        )
    ).scalar_one()
    replies_received = db.execute(
        select(func.count())
        .select_from(CampaignMessage)
        .where(CampaignMessage.project_id == project.id, CampaignMessage.status == "replied")
    ).scalar_one()
    meetings_scheduled = db.execute(
        select(func.count())
        .select_from(Lead)
        .where(Lead.project_id == project.id, Lead.pipeline_stage == "meeting_scheduled")
    ).scalar_one()
    conversions = db.execute(
        select(func.count())
        .select_from(Lead)
        .where(Lead.project_id == project.id, Lead.pipeline_stage == "converted")
    ).scalar_one()

    return ProjectSummaryAnalytics(
        project_id=project.id,
        total_projects=total_projects,
        active_projects=active_projects,
        archived_projects=archived_projects,
        configured_integrations=configured_integrations,
        leads_discovered=leads_count,
        qualified_leads=qualified_count,
        verified_contacts=verified_contacts_count,
        opportunities_detected=opportunities_count,
        pitches_generated=pitches_count,
        active_campaigns=active_campaigns,
        emails_sent=emails_sent,
        replies_received=replies_received,
        meetings_scheduled=meetings_scheduled,
        conversions=conversions,
        pipeline_stage_status={
            "business_description": "completed" if has_business_input else "pending",
            "website_intelligence": website_intel_status,
            "ideal_customer_profile": icp_status,
            "lead_discovery": "completed" if leads_count > 0 else "pending",
            "lead_enrichment": "completed"
            if enriched_count > 0
            else ("pending" if leads_count > 0 else "pending"),
            "opportunity_analysis": "completed" if opportunities_count > 0 else "pending",
            "pitch_studio": "completed"
            if approved_pitches_count > 0
            else ("in_review" if pitches_count > 0 else "pending"),
            "outreach_campaigns": "completed"
            if emails_sent > 0
            else ("in_review" if total_campaigns > 0 else "pending"),
            "conversion_tracking": "completed"
            if conversions > 0 or meetings_scheduled > 0
            else ("in_review" if replies_received > 0 else "pending"),
        },
    )
