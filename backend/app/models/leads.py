"""Phase 3 models: DiscoveryRun, Lead, Contact, DecisionMaker, EvidenceRecord, and LeadScore."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    icp_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("icps.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    query_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    target_count: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    found_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deduped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project = relationship("Project", back_populates="discovery_runs")
    leads = relationship("Lead", back_populates="discovery_run")


class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (UniqueConstraint("project_id", "dedupe_key", name="uq_project_lead_dedupe"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    discovery_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("discovery_runs.id", ondelete="SET NULL"), nullable=True
    )
    dedupe_key: Mapped[str] = mapped_column(String(128), index=True, nullable=False)

    company_name: Mapped[str] = mapped_column(String(240), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    industry: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    location_full: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    country: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    company_size: Mapped[str | None] = mapped_column(String(64), nullable=True)

    source_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    pipeline_stage: Mapped[str] = mapped_column(String(48), default="discovered", index=True, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    assigned_to_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    enrichment_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    enrichment_warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    enriched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="leads")
    discovery_run = relationship("DiscoveryRun", back_populates="leads")
    contacts = relationship("Contact", back_populates="lead", cascade="all, delete-orphan")
    decision_makers = relationship("DecisionMaker", back_populates="lead", cascade="all, delete-orphan")
    evidence_records = relationship("EvidenceRecord", back_populates="lead", cascade="all, delete-orphan")
    score = relationship("LeadScore", back_populates="lead", uselist=False, cascade="all, delete-orphan")
    opportunities = relationship("Opportunity", back_populates="lead", cascade="all, delete-orphan")
    pitches = relationship("Pitch", back_populates="lead", cascade="all, delete-orphan")
    notes = relationship("LeadNote", back_populates="lead", cascade="all, delete-orphan")
    reminders = relationship("FollowUpReminder", back_populates="lead", cascade="all, delete-orphan")


class DecisionMaker(Base):
    __tablename__ = "decision_makers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_title: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    profile_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    confidence: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    verified_fact: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    lead = relationship("Lead", back_populates="decision_makers")


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("lead_id", "contact_type", "value", name="uq_lead_contact"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    decision_maker_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("decision_makers.id", ondelete="SET NULL"), nullable=True
    )
    contact_type: Mapped[str] = mapped_column(String(24), nullable=False)  # email | phone | social
    value: Mapped[str] = mapped_column(String(320), nullable=False)
    label: Mapped[str] = mapped_column(String(48), default="unknown", nullable=False)
    # 6 explicit statuses: discovered | syntax_checked | domain_checked | provider_verified | delivery_confirmed | unknown
    verification_status: Mapped[str] = mapped_column(String(32), default="discovered", nullable=False)
    mx_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider_name: Mapped[str] = mapped_column(String(64), default="website_crawler", nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    lead = relationship("Lead", back_populates="contacts")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(32), default="lead", nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    fact_type: Mapped[str] = mapped_column(String(64), nullable=False)
    fact_classification: Mapped[str] = mapped_column(String(32), default="observed_fact", nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    lead = relationship("Lead", back_populates="evidence_records")


class LeadScore(Base):
    __tablename__ = "lead_scores"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lead_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("leads.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="low", nullable=False)
    criteria_breakdown: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    weights_snapshot: Mapped[dict[str, int]] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    potential_opportunity: Mapped[str] = mapped_column(Text, default="", nullable=False)
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    lead = relationship("Lead", back_populates="score")
