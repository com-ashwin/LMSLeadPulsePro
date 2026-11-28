"""India DPDP Act 2023 compliance: retention policy, purge sweeps, right-to-erasure & portable export."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.crm_campaigns import RetentionPolicy
from app.models.leads import Contact, Lead
from app.models.platform import AuditLog
from app.models.project import Project
from app.models.user import User
from app.services.compliance import add_suppression_entry


def get_or_create_retention_policy(db: Session, project: Project) -> RetentionPolicy:
    policy = (
        db.execute(select(RetentionPolicy).where(RetentionPolicy.project_id == project.id))
        .scalars()
        .first()
    )
    if policy is None:
        policy = RetentionPolicy(project_id=project.id)
        db.add(policy)
        db.flush()
    return policy


def run_retention_sweep(db: Session, project: Project, policy: RetentionPolicy) -> dict[str, int]:
    """Purge aged non-converted leads and aged audit events past configured retention windows."""
    now = datetime.now(timezone.utc)
    lead_cutoff = now - timedelta(days=max(7, policy.lead_retention_days))
    audit_cutoff = now - timedelta(days=max(30, policy.audit_retention_days))

    stale_leads = (
        db.execute(
            select(Lead).where(
                Lead.project_id == project.id,
                Lead.created_at < lead_cutoff,
                Lead.pipeline_stage.notin_(["converted", "interested", "meeting_scheduled"]),
            )
        )
        .scalars()
        .all()
    )
    purged_leads = len(stale_leads)
    for lead in stale_leads:
        db.delete(lead)

    stale_logs = (
        db.execute(
            select(AuditLog).where(
                AuditLog.project_id == project.id,
                AuditLog.created_at < audit_cutoff,
            )
        )
        .scalars()
        .all()
    )
    purged_logs = len(stale_logs)
    for entry in stale_logs:
        db.delete(entry)

    policy.last_purge_at = now
    db.flush()
    return {"purged_leads": purged_leads, "purged_audit_logs": purged_logs}


def erase_lead_pii(
    db: Session,
    *,
    project: Project,
    lead: Lead,
    suppress_future_emails: bool = True,
) -> dict[str, int]:
    """
    Execute DPDP Right-to-Erasure on a lead: optionally suppress discovered emails so the
    lead is never re-emailed accidentally, then delete the lead and all cascaded PII records.
    """
    suppressed = 0
    if suppress_future_emails:
        emails = (
            db.execute(
                select(Contact.value).where(
                    Contact.lead_id == lead.id, Contact.contact_type == "email"
                )
            )
            .scalars()
            .all()
        )
        for addr in emails:
            add_suppression_entry(
                db,
                project_id=project.id,
                email=addr,
                reason="dpdp_erasure",
                source="compliance_api",
            )
            suppressed += 1

    db.delete(lead)
    db.flush()
    return {"erased": 1, "suppressed_emails": suppressed}


def build_user_data_portability_bundle(db: Session, user: User) -> dict:
    """Right-of-Access JSON export for the authenticated user's profile & owned workspaces."""
    owned = db.execute(select(Project).where(Project.owner_id == user.id)).scalars().all()
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "standard": "India DPDP Act 2023 Data Principal Export",
        "account": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "created_at": user.created_at.isoformat(),
        },
        "workspaces": [
            {
                "id": p.id,
                "name": p.name,
                "industry": p.industry,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
            }
            for p in owned
        ],
    }
