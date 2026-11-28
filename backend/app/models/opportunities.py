"""Phase 4 SQLAlchemy models: Opportunity Intelligence & Personalized Pitches."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Opportunity(Base):
    """Evidence-backed sales opportunity detected from passive prospect website/business inspection."""

    __tablename__ = "opportunities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )

    opportunity_type: Mapped[str] = mapped_column(String(64), default="workflow_gap", nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    observed_evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Strict fact vs hypothesis separation
    confidence_level: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    fact_classification: Mapped[str] = mapped_column(
        String(32), default="observed_fact", nullable=False
    )  # observed_fact | hypothesis | unknown

    how_product_helps: Mapped[str] = mapped_column(Text, default="", nullable=False)
    suggested_approach: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommended_pitch_angle: Mapped[str] = mapped_column(Text, default="", nullable=False)

    generation_mode: Mapped[str] = mapped_column(
        String(64), default="deterministic_signals", nullable=False
    )
    is_dismissed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="opportunities")
    lead = relationship("Lead", back_populates="opportunities")
    pitches = relationship("Pitch", back_populates="opportunity")


class Pitch(Base):
    """Multi-tone, multi-format personalized outreach pitch grounded in observed evidence."""

    __tablename__ = "pitches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    opportunity_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("opportunities.id", ondelete="SET NULL"), index=True, nullable=True
    )

    tone: Mapped[str] = mapped_column(String(48), default="professional", nullable=False)
    custom_tone_instruction: Mapped[str | None] = mapped_column(String(300), nullable=True)
    pitch_format: Mapped[str] = mapped_column(String(48), default="cold_email", nullable=False)

    subject_line: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    call_to_action: Mapped[str] = mapped_column(String(300), default="", nullable=False)

    key_points: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    cited_evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    cited_source_urls: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    fact_check_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fact_check_warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    generation_mode: Mapped[str] = mapped_column(
        String(64), default="template_grounded", nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(32), default="draft", index=True, nullable=False
    )  # draft | approved | archived
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="pitches")
    lead = relationship("Lead", back_populates="pitches")
    opportunity = relationship("Opportunity", back_populates="pitches")
