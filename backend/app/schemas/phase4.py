"""Pydantic schemas for Phase 4 Opportunity Intelligence, Pitch Studio & Exports."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AnalyzeOpportunityRequest(BaseModel):
    use_ai: bool = True
    max_pages: int = Field(default=3, ge=1, le=6)


class BatchAnalyzeOpportunitiesRequest(BaseModel):
    lead_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=10, ge=1, le=30)
    use_ai: bool = True


class BatchAnalyzeOpportunitiesResponse(BaseModel):
    processed: int
    opportunities_created: int
    warnings_count: int


class OpportunityResponse(BaseModel):
    id: str
    project_id: str
    lead_id: str
    opportunity_type: str
    title: str
    observed_evidence: str
    source_url: str | None
    explanation: str
    confidence_level: str
    fact_classification: str
    how_product_helps: str
    suggested_approach: str
    recommended_pitch_angle: str
    generation_mode: str
    is_dismissed: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OpportunityUpdateRequest(BaseModel):
    explanation: str | None = None
    how_product_helps: str | None = None
    suggested_approach: str | None = None
    recommended_pitch_angle: str | None = None
    is_dismissed: bool | None = None


class PitchCatalogResponse(BaseModel):
    tones: list[dict[str, str]]
    formats: list[dict[str, str]]


class PitchGenerateRequest(BaseModel):
    tone: str = "professional"
    pitch_format: str = "cold_email"
    opportunity_id: str | None = None
    custom_tone_instruction: str | None = Field(default=None, max_length=300)
    additional_context: str | None = Field(default=None, max_length=1000)
    use_ai: bool = True


class PitchUpdateRequest(BaseModel):
    subject_line: str | None = Field(default=None, max_length=300)
    body: str | None = None
    call_to_action: str | None = Field(default=None, max_length=300)
    approve: bool | None = None
    status: Literal["draft", "approved", "archived"] | None = None


class PitchResponse(BaseModel):
    id: str
    project_id: str
    lead_id: str
    opportunity_id: str | None
    tone: str
    custom_tone_instruction: str | None
    pitch_format: str
    subject_line: str
    body: str
    call_to_action: str
    key_points: list[str]
    cited_evidence_ids: list[str]
    cited_source_urls: list[str]
    fact_check_passed: bool
    fact_check_warnings: list[str]
    generation_mode: str
    status: str
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ExportRequest(BaseModel):
    format: Literal["csv", "xlsx", "pdf", "json"] = "csv"
    lead_ids: list[str] = Field(default_factory=list)
    priority: str | None = None
    stage: str | None = None
    search: str | None = None
