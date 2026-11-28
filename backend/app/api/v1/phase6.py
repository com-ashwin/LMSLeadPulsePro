"""Phase 6 API: Full Analytics Dashboard Engine & India DPDP Act 2023 Compliance Controls."""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.models.crm_campaigns import (
    CRM_PIPELINE_STAGES,
    Campaign,
)
from app.models.leads import Lead
from app.models.opportunities import Opportunity, Pitch
from app.models.project import Project, ProjectMember
from app.models.user import User
from app.schemas.phase5_6 import (
    AnalyticsDashboardResponse,
    RetentionPolicyResponse,
    RetentionPolicyUpdateRequest,
)
from app.services.audit import record_audit_event
from app.services.dpdp import (
    build_user_data_portability_bundle,
    erase_lead_pii,
    get_or_create_retention_policy,
    run_retention_sweep,
)

router = APIRouter()


@router.get("/projects/{project_id}/analytics/dashboard", response_model=AnalyticsDashboardResponse)
def get_analytics_dashboard(
    industry: str | None = Query(default=None),
    location: str | None = Query(default=None),
    campaign_id: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsDashboardResponse:
    project, _ = project_access

    member_pids = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    total_projects = db.execute(
        select(func.count())
        .select_from(Project)
        .where(or_(Project.owner_id == user.id, Project.id.in_(member_pids)))
    ).scalar_one()

    lead_stmt = (
        select(Lead)
        .where(Lead.project_id == project.id)
        .options(selectinload(Lead.contacts), selectinload(Lead.score))
    )
    if industry and industry != "all":
        lead_stmt = lead_stmt.where(Lead.industry.ilike(f"%{industry.strip()}%"))
    if location and location != "all":
        lead_stmt = lead_stmt.where(Lead.location_full.ilike(f"%{location.strip()}%"))
    if date_from:
        lead_stmt = lead_stmt.where(Lead.created_at >= date_from)
    if date_to:
        lead_stmt = lead_stmt.where(Lead.created_at <= date_to)

    leads = db.execute(lead_stmt).scalars().all()
    lead_ids = {lead.id for lead in leads}

    verified_contacts = sum(
        1
        for lead in leads
        for contact in lead.contacts
        if contact.verification_status in {"domain_checked", "provider_verified", "delivery_confirmed"}
    )
    qualified_leads = sum(
        1 for lead in leads if lead.score and lead.score.priority in {"high", "medium"}
    )
    high_priority = sum(1 for lead in leads if lead.score and lead.score.priority == "high")

    opp_stmt = select(Opportunity).where(
        Opportunity.project_id == project.id, Opportunity.is_dismissed.is_(False)
    )
    if lead_ids:
        opp_stmt = opp_stmt.where(Opportunity.lead_id.in_(lead_ids))
    opportunities_detected = len(db.execute(opp_stmt).scalars().all()) if lead_ids else 0

    pitch_stmt = select(Pitch).where(Pitch.project_id == project.id)
    if lead_ids:
        pitch_stmt = pitch_stmt.where(Pitch.lead_id.in_(lead_ids))
    pitches_generated = len(db.execute(pitch_stmt).scalars().all()) if lead_ids else 0

    camp_stmt = (
        select(Campaign)
        .where(Campaign.project_id == project.id)
        .options(selectinload(Campaign.messages))
    )
    if campaign_id and campaign_id != "all":
        camp_stmt = camp_stmt.where(Campaign.id == campaign_id)
    campaigns = db.execute(camp_stmt).scalars().all()

    active_campaigns = sum(
        1 for c in campaigns if c.status in {"scheduled", "running", "pending_approval"}
    )
    all_msgs = [m for c in campaigns for m in c.messages]
    emails_sent = sum(1 for m in all_msgs if m.status in {"sent", "delivered", "replied", "bounced"})
    emails_delivered = sum(1 for m in all_msgs if m.status in {"sent", "delivered", "replied"})
    emails_bounced = sum(1 for m in all_msgs if m.status == "bounced")
    replies_received = sum(1 for m in all_msgs if m.status == "replied")

    delivery_rate = round((emails_delivered / emails_sent) * 100.0, 1) if emails_sent else 0.0
    bounce_rate = round((emails_bounced / emails_sent) * 100.0, 1) if emails_sent else 0.0
    reply_rate = round((replies_received / emails_sent) * 100.0, 1) if emails_sent else 0.0

    stage_counts = Counter(lead.pipeline_stage for lead in leads)
    pipeline_funnel = [
        {"stage": stage, "label": stage.replace("_", " ").title(), "count": stage_counts.get(stage, 0)}
        for stage in CRM_PIPELINE_STAGES
    ]

    score_buckets = {"0-24": 0, "25-49": 0, "50-69": 0, "70-89": 0, "90-100": 0}
    for lead in leads:
        sc = lead.score.overall_score if lead.score else 0.0
        if sc < 25:
            score_buckets["0-24"] += 1
        elif sc < 50:
            score_buckets["25-49"] += 1
        elif sc < 70:
            score_buckets["50-69"] += 1
        elif sc < 90:
            score_buckets["70-89"] += 1
        else:
            score_buckets["90-100"] += 1

    score_distribution = [{"bucket": k, "count": v} for k, v in score_buckets.items()]

    ind_counts = Counter((lead.industry or "Unspecified") for lead in leads)
    loc_counts = Counter((lead.city or lead.location_full or "Unspecified") for lead in leads)

    campaign_perf = [
        {
            "id": c.id,
            "name": c.name,
            "status": c.status,
            "provider": c.delivery_provider,
            "queued": sum(1 for m in c.messages if m.status == "queued"),
            "sent": sum(1 for m in c.messages if m.status in {"sent", "delivered", "replied", "bounced"}),
            "replied": sum(1 for m in c.messages if m.status == "replied"),
            "bounced": sum(1 for m in c.messages if m.status == "bounced"),
        }
        for c in campaigns
    ]

    return AnalyticsDashboardResponse(
        project_id=project.id,
        total_projects=total_projects,
        leads_discovered=len(leads),
        qualified_leads=qualified_leads,
        high_priority_prospects=high_priority,
        verified_contacts=verified_contacts,
        opportunities_detected=opportunities_detected,
        pitches_generated=pitches_generated,
        active_campaigns=active_campaigns,
        emails_sent=emails_sent,
        emails_delivered=emails_delivered,
        emails_bounced=emails_bounced,
        delivery_rate_pct=delivery_rate,
        bounce_rate_pct=bounce_rate,
        replies_received=replies_received,
        reply_rate_pct=reply_rate,
        interested_prospects=stage_counts.get("interested", 0),
        meetings_scheduled=stage_counts.get("meeting_scheduled", 0),
        conversions=stage_counts.get("converted", 0),
        lost_opportunities=stage_counts.get("lost", 0),
        pipeline_funnel=pipeline_funnel,
        score_distribution=score_distribution,
        industry_breakdown=[{"name": k, "count": v} for k, v in ind_counts.most_common(8)],
        location_breakdown=[{"name": k, "count": v} for k, v in loc_counts.most_common(8)],
        campaign_performance=campaign_perf,
    )


# ---------------------------------------------------------------------------
# India DPDP Act 2023 Retention, Purge Sweep & Right-to-Erasure Controls
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/compliance/retention", response_model=RetentionPolicyResponse)
def get_retention_settings(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> RetentionPolicyResponse:
    project, _ = project_access
    policy = get_or_create_retention_policy(db, project)
    db.commit()
    db.refresh(policy)
    return RetentionPolicyResponse.model_validate(policy)


@router.put("/projects/{project_id}/compliance/retention", response_model=RetentionPolicyResponse)
def update_retention_settings(
    payload: RetentionPolicyUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RetentionPolicyResponse:
    policy = get_or_create_retention_policy(db, project)
    policy.lead_retention_days = payload.lead_retention_days
    policy.audit_retention_days = payload.audit_retention_days
    policy.auto_purge_enabled = payload.auto_purge_enabled
    policy.dpdp_grievance_email = payload.dpdp_grievance_email.strip()

    record_audit_event(
        db,
        action="compliance.retention_updated",
        resource_type="retention_policy",
        resource_id=policy.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"lead_days": policy.lead_retention_days},
    )
    db.commit()
    db.refresh(policy)
    return RetentionPolicyResponse.model_validate(policy)


@router.post("/projects/{project_id}/compliance/retention-sweep")
def trigger_retention_sweep(
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    policy = get_or_create_retention_policy(db, project)
    summary = run_retention_sweep(db, project, policy)
    record_audit_event(
        db,
        action="compliance.retention_sweep",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        user_id=user.id,
        metadata=summary,
    )
    db.commit()
    return summary


@router.post("/projects/{project_id}/compliance/erase-lead/{lead_id}")
def erase_lead_dpdp(
    lead_id: str,
    suppress_future_emails: bool = Query(default=True),
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    lead = (
        db.execute(select(Lead).where(Lead.id == lead_id, Lead.project_id == project.id))
        .scalars()
        .first()
    )
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")
    result = erase_lead_pii(db, project=project, lead=lead, suppress_future_emails=suppress_future_emails)
    record_audit_event(
        db,
        action="compliance.lead_erased",
        resource_type="lead",
        resource_id=lead_id,
        project_id=project.id,
        user_id=user.id,
        metadata=result,
    )
    db.commit()
    return result


@router.get("/auth/me/data-export")
def export_my_dpdp_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return build_user_data_portability_bundle(db, user)
