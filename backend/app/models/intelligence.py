"""Phase 2 models: WebsiteAnalysis and IdealCustomerProfile."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WebsiteAnalysis(Base):
    __tablename__ = "website_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_mode: Mapped[str] = mapped_column(String(32), default="url", nullable=False)
    target_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    pages_crawled: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    crawl_warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    extracted_text_preview: Mapped[str] = mapped_column(Text, default="", nullable=False)

    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    business_model: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, default="", nullable=False)

    core_functionalities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    products_services: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    value_propositions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    problems_solved: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    industries_served: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    customer_segments: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    generation_mode: Mapped[str] = mapped_column(String(64), default="heuristic", nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="website_analyses")
    icps = relationship("IdealCustomerProfile", back_populates="analysis")


class IdealCustomerProfile(Base):
    __tablename__ = "icps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    analysis_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("website_analyses.id", ondelete="SET NULL"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    target_industries: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_company_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    company_sizes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    geographic_locations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    business_categories: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    decision_maker_roles: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    business_characteristics: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    pain_points: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    buying_signals: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    exclusion_criteria: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(64), default="heuristic", nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="icps")
    analysis = relationship("WebsiteAnalysis", back_populates="icps")
