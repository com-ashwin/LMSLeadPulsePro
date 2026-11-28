"""Project and project-membership models providing strict logical data isolation."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


DEFAULT_SCORING_WEIGHTS: dict[str, int] = {
    "icp_match": 20,
    "industry_relevance": 15,
    "business_compatibility": 15,
    "opportunity_strength": 20,
    "company_size_compatibility": 10,
    "geographic_compatibility": 10,
    "contact_availability": 5,
    "data_confidence": 5,
}


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)

    # Business profile & targeting
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    business_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    product_details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    industry: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    niche: Mapped[str] = mapped_column(String(160), default="", nullable=False)

    geo_targets: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_company_sizes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_industries: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    # Modular project configuration JSON blocks
    discovery_settings: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {"target_count": 20, "default_provider": "openstreetmap"},
        nullable=False,
    )
    scoring_weights: Mapped[dict[str, int]] = mapped_column(
        JSON, default=lambda: dict(DEFAULT_SCORING_WEIGHTS), nullable=False
    )
    opportunity_settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    pitch_templates: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    icp_profile: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    settings_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner = relationship("User", back_populates="owned_projects")
    members = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan")
    integrations = relationship(
        "IntegrationConfig", back_populates="project", cascade="all, delete-orphan"
    )
    jobs = relationship("BackgroundJob", back_populates="project", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="project", cascade="all, delete-orphan")
    website_analyses = relationship(
        "WebsiteAnalysis", back_populates="project", cascade="all, delete-orphan"
    )
    icps = relationship(
        "IdealCustomerProfile", back_populates="project", cascade="all, delete-orphan"
    )
    discovery_runs = relationship(
        "DiscoveryRun", back_populates="project", cascade="all, delete-orphan"
    )
    leads = relationship("Lead", back_populates="project", cascade="all, delete-orphan")
    opportunities = relationship("Opportunity", back_populates="project", cascade="all, delete-orphan")
    pitches = relationship("Pitch", back_populates="project", cascade="all, delete-orphan")
    campaigns = relationship("Campaign", back_populates="project", cascade="all, delete-orphan")
    retention_policy = relationship(
        "RetentionPolicy", back_populates="project", uselist=False, cascade="all, delete-orphan"
    )


class ProjectMember(Base):
    __tablename__ = "project_members"
    __table_args__ = (UniqueConstraint("project_id", "user_id", name="uq_project_member"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(32), default="owner", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    project = relationship("Project", back_populates="members")
