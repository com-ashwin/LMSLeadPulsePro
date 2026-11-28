"""Phase 5 API: 10-Stage Lead CRM (Notes/Reminders), Suppression, Public Unsubscribe & Campaigns."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.models.crm_campaigns import (
    Campaign,
    CampaignMessage,
    FollowUpReminder,
    LeadNote,
    SuppressionEntry,
)
from app.models.leads import Lead
from app.models.opportunities import Pitch
from app.models.project import Project, ProjectMember
from app.models.user import User
from app.providers.email import EmailDeliveryError, EmailPayload, resolve_email_provider
from app.schemas.leads import LeadResponse
from app.schemas.phase5_6 import (
    CampaignCreateRequest,
    CampaignExecuteResponse,
    CampaignMessageStatusUpdateRequest,
    CampaignResponse,
    CampaignUpdateRequest,
    LeadCRMUpdateRequest,
    LeadNoteCreateRequest,
    LeadNoteResponse,
    ProjectMemberOption,
    ReminderCreateRequest,
    ReminderResponse,
    ReminderUpdateRequest,
    SuppressionCreateRequest,
    SuppressionResponse,
)
from app.services.audit import record_audit_event
from app.services.compliance import (
    add_suppression_entry,
    append_compliance_footer,
    compute_campaign_approval_hash,
    generate_unsubscribe_token,
    is_email_suppressed,
    verify_unsubscribe_token,
)

router = APIRouter()


def _load_lead(db: Session, project_id: str, lead_id: str) -> Lead:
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


def _load_campaign(db: Session, project_id: str, campaign_id: str) -> Campaign:
    camp = (
        db.execute(
            select(Campaign)
            .where(Campaign.id == campaign_id, Campaign.project_id == project_id)
            .options(selectinload(Campaign.messages))
        )
        .scalars()
        .first()
    )
    if camp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found.")
    return camp


# ---------------------------------------------------------------------------
# 10-Stage Lead CRM, Notes & Follow-Up Reminders
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/members", response_model=list[ProjectMemberOption])
def list_project_members(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[ProjectMemberOption]:
    """List workspace members eligible for multi-user CRM lead assignment."""
    project, _ = project_access
    owner = db.get(User, project.owner_id)
    members_by_uid: dict[str, ProjectMemberOption] = {}
    if owner is not None:
        members_by_uid[owner.id] = ProjectMemberOption(
            user_id=owner.id,
            full_name=owner.full_name,
            email=owner.email,
            role="owner",
        )
    rows = db.execute(
        select(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .where(ProjectMember.project_id == project.id)
    ).all()
    for pm, u in rows:
        members_by_uid[u.id] = ProjectMemberOption(
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            role=pm.role,
        )
    return list(members_by_uid.values())


@router.patch("/projects/{project_id}/leads/{lead_id}/crm", response_model=LeadResponse)
def update_lead_crm(
    lead_id: str,
    payload: LeadCRMUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadResponse:
    lead = _load_lead(db, project.id, lead_id)

    if payload.pipeline_stage and payload.pipeline_stage != lead.pipeline_stage:
        prev_stage = lead.pipeline_stage
        lead.pipeline_stage = payload.pipeline_stage
        db.add(
            LeadNote(
                project_id=project.id,
                lead_id=lead.id,
                author_user_id=user.id,
                note_type="status_change",
                content=f"Pipeline stage updated from '{prev_stage}' to '{payload.pipeline_stage}'.",
            )
        )

    if payload.tags is not None:
        lead.tags = sorted({t.strip() for t in payload.tags if t.strip()})[:15]

    if "assigned_to_user_id" in payload.model_fields_set:
        lead.assigned_to_user_id = payload.assigned_to_user_id

    record_audit_event(
        db,
        action="lead.crm_updated",
        resource_type="lead",
        resource_id=lead.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"stage": lead.pipeline_stage},
    )
    db.commit()
    lead = _load_lead(db, project.id, lead_id)
    return LeadResponse.model_validate(lead)


@router.get("/projects/{project_id}/leads/{lead_id}/notes", response_model=list[LeadNoteResponse])
def list_lead_notes(
    lead_id: str,
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[LeadNoteResponse]:
    project, _ = project_access
    _load_lead(db, project.id, lead_id)
    rows = (
        db.execute(
            select(LeadNote)
            .where(LeadNote.project_id == project.id, LeadNote.lead_id == lead_id)
            .order_by(LeadNote.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [LeadNoteResponse.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/leads/{lead_id}/notes",
    response_model=LeadNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_lead_note(
    lead_id: str,
    payload: LeadNoteCreateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LeadNoteResponse:
    lead = _load_lead(db, project.id, lead_id)
    note = LeadNote(
        project_id=project.id,
        lead_id=lead.id,
        author_user_id=user.id,
        note_type=payload.note_type,
        content=payload.content.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return LeadNoteResponse.model_validate(note)


@router.get("/projects/{project_id}/reminders", response_model=list[ReminderResponse])
def list_project_reminders(
    lead_id: str | None = Query(default=None),
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[ReminderResponse]:
    project, _ = project_access
    stmt = select(FollowUpReminder).where(FollowUpReminder.project_id == project.id)
    if lead_id:
        stmt = stmt.where(FollowUpReminder.lead_id == lead_id)
    rows = db.execute(stmt.order_by(FollowUpReminder.is_completed.asc(), FollowUpReminder.due_at.asc())).scalars().all()
    return [ReminderResponse.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/reminders",
    response_model=ReminderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reminder(
    payload: ReminderCreateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    lead = _load_lead(db, project.id, payload.lead_id)
    rem = FollowUpReminder(
        project_id=project.id,
        lead_id=lead.id,
        assigned_to_user_id=user.id,
        title=payload.title.strip(),
        due_at=payload.due_at,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    return ReminderResponse.model_validate(rem)


@router.patch("/projects/{project_id}/reminders/{reminder_id}", response_model=ReminderResponse)
def update_reminder(
    reminder_id: str,
    payload: ReminderUpdateRequest,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    rem = (
        db.execute(
            select(FollowUpReminder).where(
                FollowUpReminder.id == reminder_id, FollowUpReminder.project_id == project.id
            )
        )
        .scalars()
        .first()
    )
    if rem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    if payload.title is not None:
        rem.title = payload.title.strip()
    if payload.due_at is not None:
        rem.due_at = payload.due_at
    if payload.is_completed is not None:
        rem.is_completed = payload.is_completed
        rem.completed_at = datetime.now(timezone.utc) if payload.is_completed else None
    db.commit()
    db.refresh(rem)
    return ReminderResponse.model_validate(rem)


@router.delete("/projects/{project_id}/reminders/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reminder(
    reminder_id: str,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> None:
    rem = (
        db.execute(
            select(FollowUpReminder).where(
                FollowUpReminder.id == reminder_id, FollowUpReminder.project_id == project.id
            )
        )
        .scalars()
        .first()
    )
    if rem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    db.delete(rem)
    db.commit()


# ---------------------------------------------------------------------------
# Suppression List & Public Signed One-Click Unsubscribe
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/suppression", response_model=list[SuppressionResponse])
def list_suppressions(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[SuppressionResponse]:
    project, _ = project_access
    rows = (
        db.execute(
            select(SuppressionEntry)
            .where(or_(SuppressionEntry.project_id == project.id, SuppressionEntry.project_id.is_(None)))
            .order_by(SuppressionEntry.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [SuppressionResponse.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/suppression",
    response_model=SuppressionResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_suppression(
    payload: SuppressionCreateRequest,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> SuppressionResponse:
    target_pid = project.id if payload.scope == "project" else None
    entry = add_suppression_entry(
        db, project_id=target_pid, email=payload.email, reason=payload.reason, source="manual_admin"
    )
    db.commit()
    db.refresh(entry)
    return SuppressionResponse.model_validate(entry)


@router.delete("/projects/{project_id}/suppression/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_suppression(
    entry_id: str,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> None:
    entry = (
        db.execute(
            select(SuppressionEntry).where(
                SuppressionEntry.id == entry_id, SuppressionEntry.project_id == project.id
            )
        )
        .scalars()
        .first()
    )
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suppression entry not found.")
    db.delete(entry)
    db.commit()


@router.get("/public/unsubscribe", response_class=HTMLResponse)
def public_one_click_unsubscribe(token: str = Query(...), db: Session = Depends(get_db)) -> HTMLResponse:
    """Signed one-click unsubscribe landing page recording opt-out cleanly in DB."""
    verified = verify_unsubscribe_token(token)
    if verified is None:
        return HTMLResponse(
            "<html><body style='font-family:sans-serif;padding:40px'><h2>Invalid or expired unsubscribe link.</h2></body></html>",
            status_code=400,
        )
    email, project_id = verified
    add_suppression_entry(
        db,
        project_id=project_id,
        email=email,
        reason="unsubscribe",
        source="one_click_link",
    )
    db.commit()
    return HTMLResponse(
        f"<html><body style='font-family:sans-serif;background:#FAF9F6;color:#1C1B18;padding:48px;max-width:560px;margin:auto'>"
        f"<h2>You are unsubscribed</h2>"
        f"<p><strong>{email}</strong> has been added to the suppression list and will receive no further campaign messages.</p>"
        f"</body></html>",
        status_code=200,
    )


# ---------------------------------------------------------------------------
# Outreach Campaigns with Content-Hash-Bound Explicit Approval Gate
# ---------------------------------------------------------------------------


def _render_template(tpl: str, lead: Lead, project: Project) -> str:
    return (
        tpl.replace("{{company_name}}", lead.company_name)
        .replace("{{domain}}", lead.domain or "")
        .replace("{{location}}", lead.location_full or "")
        .replace("{{industry}}", lead.industry or "")
        .replace("{{project_name}}", project.name)
    )


@router.get("/projects/{project_id}/campaigns", response_model=list[CampaignResponse])
def list_campaigns(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> list[CampaignResponse]:
    project, _ = project_access
    rows = (
        db.execute(
            select(Campaign)
            .where(Campaign.project_id == project.id)
            .options(selectinload(Campaign.messages))
            .order_by(Campaign.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [CampaignResponse.model_validate(r) for r in rows]


@router.post(
    "/projects/{project_id}/campaigns",
    response_model=CampaignResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_campaign(
    payload: CampaignCreateRequest,
    request: Request,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    stmt = (
        select(Lead)
        .where(Lead.project_id == project.id)
        .options(selectinload(Lead.contacts), selectinload(Lead.pitches))
    )
    if payload.lead_ids:
        stmt = stmt.where(Lead.id.in_(payload.lead_ids))
    leads = db.execute(stmt.order_by(Lead.created_at.desc())).scalars().all()

    steps = list(payload.sequence_steps_json or [{"step": 1, "delay_days": 0, "label": "Initial Outreach"}])
    if payload.follow_up_delay_days and len(steps) < 2:
        steps.append(
            {
                "step": 2,
                "delay_days": payload.follow_up_delay_days,
                "label": f"Follow-up (+{payload.follow_up_delay_days}d)",
            }
        )

    campaign = Campaign(
        project_id=project.id,
        name=payload.name.strip(),
        channel=payload.channel,
        delivery_provider=payload.delivery_provider,
        status="draft",
        from_name=payload.from_name.strip() or project.name,
        from_email=payload.from_email.strip() or user.email,
        reply_to_email=payload.reply_to_email.strip() or payload.from_email.strip() or user.email,
        physical_postal_address=payload.physical_postal_address.strip(),
        daily_send_limit=payload.daily_send_limit,
        hourly_send_limit=payload.hourly_send_limit,
        sequence_steps_json=steps,
        notes=payload.notes.strip(),
    )
    db.add(campaign)
    db.flush()

    base_url = str(request.base_url).rstrip("/")
    postal = campaign.physical_postal_address or "Business Correspondence Address Pending Before Send"
    now = datetime.now(timezone.utc)

    for lead in leads:
        emails = [c for c in lead.contacts if c.contact_type == "email"]
        if not emails and payload.channel == "email":
            continue
        recipient = emails[0].value if emails else ""
        # Prefer approved pitch first, else latest draft pitch, else rendered fallback
        approved = [p for p in lead.pitches if p.status == "approved"]
        chosen_pitch: Pitch | None = approved[0] if (approved and payload.use_approved_pitches) else (lead.pitches[0] if lead.pitches else None)

        subj = chosen_pitch.subject_line if (chosen_pitch and chosen_pitch.subject_line) else _render_template(payload.fallback_subject, lead, project)
        body_raw = chosen_pitch.body if chosen_pitch else _render_template(payload.fallback_body, lead, project)

        unsub_token = generate_unsubscribe_token(recipient or lead.id, project.id)
        unsub_url = f"{base_url}/api/v1/public/unsubscribe?token={unsub_token}"
        rendered = append_compliance_footer(body_raw, physical_address=postal, unsubscribe_url=unsub_url) if payload.channel == "email" else body_raw

        initial_msg_status = "skipped_suppressed" if (recipient and is_email_suppressed(db, project.id, recipient)) else "queued"
        db.add(
            CampaignMessage(
                project_id=project.id,
                campaign_id=campaign.id,
                lead_id=lead.id,
                pitch_id=chosen_pitch.id if chosen_pitch else None,
                step_number=1,
                recipient_email=recipient,
                subject_line=subj[:300],
                body_rendered=rendered,
                unsubscribe_token=unsub_token,
                status=initial_msg_status,
            )
        )

        if payload.follow_up_delay_days:
            fu_subj_tpl = payload.follow_up_subject.strip() or f"Re: {subj}"
            fu_body_tpl = (
                payload.follow_up_body.strip()
                or "Following up briefly on my earlier note regarding {{company_name}}. Happy to share a 2-minute summary if useful."
            )
            fu_subj = _render_template(fu_subj_tpl, lead, project)
            fu_body_raw = _render_template(fu_body_tpl, lead, project)
            fu_rendered = (
                append_compliance_footer(fu_body_raw, physical_address=postal, unsubscribe_url=unsub_url)
                if payload.channel == "email"
                else fu_body_raw
            )
            db.add(
                CampaignMessage(
                    project_id=project.id,
                    campaign_id=campaign.id,
                    lead_id=lead.id,
                    pitch_id=None,
                    step_number=2,
                    recipient_email=recipient,
                    subject_line=fu_subj[:300],
                    body_rendered=fu_rendered,
                    unsubscribe_token=unsub_token,
                    scheduled_for=now + timedelta(days=payload.follow_up_delay_days),
                    status=initial_msg_status,
                )
            )

    record_audit_event(
        db,
        action="campaign.created",
        resource_type="campaign",
        resource_id=campaign.id,
        project_id=project.id,
        user_id=user.id,
    )
    db.commit()
    return CampaignResponse.model_validate(_load_campaign(db, project.id, campaign.id))


@router.patch("/projects/{project_id}/campaigns/{campaign_id}", response_model=CampaignResponse)
def update_campaign(
    campaign_id: str,
    payload: CampaignUpdateRequest,
    request: Request,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    camp = _load_campaign(db, project.id, campaign_id)
    for field_name in (
        "name",
        "delivery_provider",
        "from_name",
        "from_email",
        "reply_to_email",
        "physical_postal_address",
        "daily_send_limit",
        "hourly_send_limit",
        "notes",
    ):
        val = getattr(payload, field_name)
        if val is not None:
            setattr(camp, field_name, val.strip() if isinstance(val, str) else val)

    if payload.physical_postal_address is not None and camp.channel == "email":
        base_url = str(request.base_url).rstrip("/")
        postal = camp.physical_postal_address.strip() or "Business Correspondence Address Pending Before Send"
        for msg in camp.messages:
            if msg.status in {"queued", "skipped_suppressed"}:
                unsub_url = f"{base_url}/api/v1/public/unsubscribe?token={msg.unsubscribe_token}"
                msg.body_rendered = append_compliance_footer(
                    msg.body_rendered, physical_address=postal, unsubscribe_url=unsub_url, replace=True
                )

    # Editing a previously approved campaign strictly invalidates its approval hash!
    camp.approval_content_hash = None
    camp.approved_at = None
    camp.approved_by_user_id = None
    if camp.status in {"scheduled", "pending_approval", "paused"}:
        camp.status = "draft"

    db.commit()
    return CampaignResponse.model_validate(_load_campaign(db, project.id, campaign_id))


@router.post("/projects/{project_id}/campaigns/{campaign_id}/request-approval", response_model=CampaignResponse)
def request_campaign_approval(
    campaign_id: str,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    camp = _load_campaign(db, project.id, campaign_id)
    if not camp.messages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one recipient lead before submitting campaign for approval.",
        )
    camp.status = "pending_approval"
    db.commit()
    return CampaignResponse.model_validate(_load_campaign(db, project.id, campaign_id))


@router.post("/projects/{project_id}/campaigns/{campaign_id}/approve", response_model=CampaignResponse)
def approve_campaign(
    campaign_id: str,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    camp = _load_campaign(db, project.id, campaign_id)
    if not camp.messages:
        raise HTTPException(status_code=400, detail="Campaign has zero queued messages.")
    if camp.channel == "email" and not camp.physical_postal_address.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Physical postal address is required by anti-spam rules before approving email campaigns.",
        )

    camp.approval_content_hash = compute_campaign_approval_hash(camp, list(camp.messages))
    camp.approved_at = datetime.now(timezone.utc)
    camp.approved_by_user_id = user.id
    camp.status = "scheduled"
    record_audit_event(
        db,
        action="campaign.approved",
        resource_type="campaign",
        resource_id=camp.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"approval_hash": camp.approval_content_hash},
    )
    db.commit()
    return CampaignResponse.model_validate(_load_campaign(db, project.id, campaign_id))


@router.post("/projects/{project_id}/campaigns/{campaign_id}/pause", response_model=CampaignResponse)
def pause_campaign(
    campaign_id: str,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    camp = _load_campaign(db, project.id, campaign_id)
    camp.status = "paused"
    db.commit()
    return CampaignResponse.model_validate(_load_campaign(db, project.id, campaign_id))


@router.post("/projects/{project_id}/campaigns/{campaign_id}/execute", response_model=CampaignExecuteResponse)
async def execute_campaign(
    campaign_id: str,
    request: Request,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CampaignExecuteResponse:
    """
    Execute an approved campaign obeying content-hash integrity, suppression, and hourly/daily caps.
    """
    camp = _load_campaign(db, project.id, campaign_id)
    if camp.status not in {"scheduled", "running"} or not camp.approval_content_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Campaign requires explicit approval before execution.",
        )

    current_hash = compute_campaign_approval_hash(camp, list(camp.messages))
    if current_hash != camp.approval_content_hash:
        camp.status = "draft"
        camp.approval_content_hash = None
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Campaign content modified after approval; re-approval is required.",
        )

    try:
        delivery_adapter = resolve_email_provider(db, project.id, camp.delivery_provider)
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)
    sent_last_hour = db.execute(
        select(func.count())
        .select_from(CampaignMessage)
        .where(
            CampaignMessage.project_id == project.id,
            CampaignMessage.sent_at.is_not(None),
            CampaignMessage.sent_at >= hour_ago,
        )
    ).scalar_one()
    sent_last_day = db.execute(
        select(func.count())
        .select_from(CampaignMessage)
        .where(
            CampaignMessage.project_id == project.id,
            CampaignMessage.sent_at.is_not(None),
            CampaignMessage.sent_at >= day_ago,
        )
    ).scalar_one()

    camp.status = "running"
    camp.started_at = camp.started_at or now
    base_url = str(request.base_url).rstrip("/")

    sent_count = 0
    skipped_suppressed = 0
    failed_count = 0
    future_scheduled = 0
    warnings: list[str] = []

    replied_lead_ids = {m.lead_id for m in camp.messages if m.status == "replied"}

    for msg in camp.messages:
        if msg.status != "queued":
            if msg.status == "skipped_suppressed":
                skipped_suppressed += 1
            continue

        lead = db.get(Lead, msg.lead_id)
        if msg.step_number > 1 and (
            msg.lead_id in replied_lead_ids
            or (lead and lead.pipeline_stage in {"interested", "meeting_scheduled", "converted", "lost"})
        ):
            msg.status = "skipped_suppressed"
            skipped_suppressed += 1
            continue

        if msg.scheduled_for is not None:
            sched = msg.scheduled_for if msg.scheduled_for.tzinfo else msg.scheduled_for.replace(tzinfo=timezone.utc)
            if sched > now:
                future_scheduled += 1
                continue

        if msg.recipient_email and is_email_suppressed(db, project.id, msg.recipient_email):
            msg.status = "skipped_suppressed"
            skipped_suppressed += 1
            continue

        if sent_last_hour + sent_count >= camp.hourly_send_limit:
            warnings.append(f"Reached hourly send cap ({camp.hourly_send_limit}). Remaining messages stay queued.")
            break
        if sent_last_day + sent_count >= camp.daily_send_limit:
            warnings.append(f"Reached daily send cap ({camp.daily_send_limit}). Remaining messages stay queued.")
            break

        unsub_url = f"{base_url}/api/v1/public/unsubscribe?token={msg.unsubscribe_token}"
        try:
            res = await delivery_adapter.send(
                EmailPayload(
                    to_email=msg.recipient_email,
                    from_email=camp.from_email,
                    from_name=camp.from_name,
                    reply_to=camp.reply_to_email,
                    subject=msg.subject_line,
                    body_text=msg.body_rendered,
                    unsubscribe_url=unsub_url,
                )
            )
            msg.status = "sent"
            msg.sent_at = datetime.now(timezone.utc)
            msg.provider_message_id = res.provider_message_id
            sent_count += 1

            if lead and lead.pipeline_stage in {"discovered", "qualified", "contact_identified", "pitch_generated"}:
                lead.pipeline_stage = "contacted"
        except Exception as exc:
            msg.status = "failed"
            msg.error_message = str(exc)[:300]
            failed_count += 1

    if future_scheduled > 0:
        warnings.append(f"{future_scheduled} follow-up step message(s) remain scheduled for their delay window.")

    queued_left = any(m.status == "queued" for m in camp.messages)
    if not queued_left:
        camp.status = "failed" if (sent_count == 0 and failed_count > 0) else "completed"
        camp.completed_at = datetime.now(timezone.utc)
    elif future_scheduled > 0 and not any(
        m.status == "queued"
        and (
            m.scheduled_for is None
            or (m.scheduled_for if m.scheduled_for.tzinfo else m.scheduled_for.replace(tzinfo=timezone.utc)) <= now
        )
        for m in camp.messages
    ):
        camp.status = "scheduled"
    else:
        camp.status = "paused"

    record_audit_event(
        db,
        action="campaign.executed",
        resource_type="campaign",
        resource_id=camp.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"sent": sent_count, "suppressed": skipped_suppressed, "failed": failed_count},
    )
    db.commit()
    return CampaignExecuteResponse(
        campaign_id=camp.id,
        status=camp.status,
        sent_count=sent_count,
        skipped_suppressed=skipped_suppressed,
        failed_count=failed_count,
        warnings=warnings,
    )


@router.post("/projects/{project_id}/campaigns/messages/{message_id}/status", response_model=CampaignResponse)
def update_campaign_message_status(
    message_id: str,
    payload: CampaignMessageStatusUpdateRequest,
    project: Project = Depends(require_project_admin),
    db: Session = Depends(get_db),
) -> CampaignResponse:
    """Track reply, bounce, or downstream CRM conversion status directly from campaign log."""
    msg = (
        db.execute(
            select(CampaignMessage).where(
                CampaignMessage.id == message_id, CampaignMessage.project_id == project.id
            )
        )
        .scalars()
        .first()
    )
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign message not found.")

    now = datetime.now(timezone.utc)
    lead = db.get(Lead, msg.lead_id)
    if payload.status == "bounced":
        msg.status = "bounced"
        msg.bounced_at = now
        if msg.recipient_email:
            add_suppression_entry(
                db, project_id=project.id, email=msg.recipient_email, reason="bounce", source="bounce_handler"
            )
    elif payload.status in {"replied", "interested", "meeting_scheduled", "converted"}:
        msg.status = "replied"
        msg.replied_at = msg.replied_at or now
        if lead:
            lead.pipeline_stage = "interested" if payload.status == "replied" else payload.status
    else:
        msg.status = payload.status
        if payload.status in {"sent", "delivered"} and msg.sent_at is None:
            msg.sent_at = now
            if lead and lead.pipeline_stage in {"discovered", "qualified", "contact_identified", "pitch_generated"}:
                lead.pipeline_stage = "contacted"

    db.commit()
    return CampaignResponse.model_validate(_load_campaign(db, project.id, msg.campaign_id))
