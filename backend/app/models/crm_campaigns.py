"""Phase 5 & Phase 6 models: 10-Stage CRM, Notes, Reminders, Campaigns, Suppression & DPDP Retention."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

CRM_PIPELINE_STAGES: tuple[str, ...] = (
    "discovered",
    "qualified",
    "contact_identified",
    "pitch_generated",
    "contacted",
    "follow_up_required",
    "interested",
    "meeting_scheduled",
    "converted",
    "lost",
)

CAMPAIGN_STATUSES: tuple[str, ...] = (
    "draft",
    "pending_approval",
    "scheduled",
    "running",
    "paused",
    "completed",
    "failed",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LeadNote(Base):
    """CRM communication note, manual call/email log, or stage transition audit event."""

    __tablename__ = "lead_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note_type: Mapped[str] = mapped_column(
        String(32), default="note", nullable=False
    )  # note | call | email | meeting | status_change
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    lead = relationship("Lead", back_populates="notes")


class FollowUpReminder(Base):
    """Follow-up task reminder tied to a lead inside a project CRM."""

    __tablename__ = "follow_up_reminders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assigned_to_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    lead = relationship("Lead", back_populates="reminders")


class Campaign(Base):
    """Outreach campaign with content-hash-bound approval gate, caps, and multi-step sequences."""

    __tablename__ = "campaigns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), default="email", nullable=False)  # email | manual
    delivery_provider: Mapped[str] = mapped_column(
        String(32), default="manual", nullable=False
    )  # gmail_oauth | outlook_oauth | smtp | manual
    # 7 explicit statuses: draft | pending_approval | scheduled | running | paused | completed | failed
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True, nullable=False)

    from_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    from_email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    reply_to_email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    physical_postal_address: Mapped[str] = mapped_column(String(400), default="", nullable=False)

    daily_send_limit: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    hourly_send_limit: Mapped[int] = mapped_column(Integer, default=15, nullable=False)

    # Bound SHA-256 of rendered recipients + messages + postal address; any edit invalidates approval.
    approval_content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sequence_steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="campaigns")
    messages = relationship("CampaignMessage", back_populates="campaign", cascade="all, delete-orphan")


class CampaignMessage(Base):
    """Per-lead rendered outreach delivery item with duplicate, reply, and bounce tracking."""

    __tablename__ = "campaign_messages"
    __table_args__ = (
        UniqueConstraint("campaign_id", "lead_id", "step_number", name="uq_campaign_lead_step"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    campaign_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("campaigns.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    pitch_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("pitches.id", ondelete="SET NULL"), nullable=True
    )

    step_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    subject_line: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    body_rendered: Mapped[str] = mapped_column(Text, default="", nullable=False)
    unsubscribe_token: Mapped[str] = mapped_column(String(256), default="", nullable=False)

    # queued | sent | delivered | bounced | replied | skipped_suppressed | failed
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True, nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(240), nullable=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    bounced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    campaign = relationship("Campaign", back_populates="messages")
    lead = relationship("Lead")


class SuppressionEntry(Base):
    """Project-level or global do-not-contact suppression list (unsubscribe, bounce, complaint)."""

    __tablename__ = "suppression_entries"
    __table_args__ = (
        UniqueConstraint("project_id", "email", name="uq_suppression_project_email"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=True
    )
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(
        String(48), default="unsubscribe", nullable=False
    )  # unsubscribe | bounce | complaint | manual
    source: Mapped[str] = mapped_column(String(120), default="user", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class RetentionPolicy(Base):
    """India DPDP Act 2023 & anti-spam retention policy per project workspace."""

    __tablename__ = "retention_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    lead_retention_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False)
    audit_retention_days: Mapped[int] = mapped_column(Integer, default=730, nullable=False)
    auto_purge_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dpdp_grievance_email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    last_purge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="retention_policy")
