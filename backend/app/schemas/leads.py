"""Pydantic schemas for Phase 3 Lead Discovery, Enrichment, Verification & Scoring."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.intelligence import ICPResponse


class DiscoveryProviderCatalogItem(BaseModel):
    id: str
    name: str
    mode: str
    requires_api_key: bool
    note: str


class DiscoveryRunCreateRequest(BaseModel):
    provider: str = "openstreetmap"
    industry: str | None = None
    location: str | None = None
    business_category: str | None = None
    company_size: str | None = None
    keywords: list[str] = Field(default_factory=list)
    target_count: int = Field(default=20, ge=1, le=100)
    csv_rows: list[dict[str, Any]] = Field(default_factory=list)


class DiscoveryOverviewResponse(BaseModel):
    providers: list[DiscoveryProviderCatalogItem]
    icp: ICPResponse | None = None
    runs: list["DiscoveryRunResponse"]
    discovery_integrations: list[dict[str, Any]]


class DiscoveryRunResponse(BaseModel):
    id: str
    project_id: str
    icp_id: str | None
    provider: str
    query_params: dict[str, Any]
    target_count: int
    found_count: int
    deduped_count: int
    status: str
    warnings: list[str]
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ContactResponse(BaseModel):
    id: str
    lead_id: str
    contact_type: str
    value: str
    label: str
    verification_status: str
    mx_valid: bool | None
    source_url: str | None
    provider_name: str
    verified_at: datetime | None
    metadata_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class DecisionMakerResponse(BaseModel):
    id: str
    lead_id: str
    full_name: str
    role_title: str
    profile_url: str | None
    source_url: str | None
    confidence: str
    verified_fact: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class EvidenceRecordResponse(BaseModel):
    id: str
    lead_id: str
    entity_type: str
    fact_type: str
    fact_classification: str
    source_url: str | None
    snippet: str
    observed_at: datetime

    model_config = {"from_attributes": True}


class LeadScoreResponse(BaseModel):
    id: str
    lead_id: str
    overall_score: float
    priority: str
    criteria_breakdown: list[dict[str, Any]]
    weights_snapshot: dict[str, int]
    explanation: str
    potential_opportunity: str
    scored_at: datetime

    model_config = {"from_attributes": True}


class LeadResponse(BaseModel):
    id: str
    project_id: str
    discovery_run_id: str | None
    company_name: str
    website_url: str | None
    domain: str | None
    industry: str
    category: str
    location_full: str
    city: str
    state: str
    country: str
    description: str
    company_size: str | None
    source_provider: str
    source_url: str | None
    pipeline_stage: str
    tags: list[str] = Field(default_factory=list)
    assigned_to_user_id: str | None = None
    enrichment_status: str
    enrichment_warnings: list[str]
    enriched_at: datetime | None
    created_at: datetime
    contacts: list[ContactResponse] = []
    decision_makers: list[DecisionMakerResponse] = []
    evidence_records: list[EvidenceRecordResponse] = []
    score: LeadScoreResponse | None = None

    model_config = {"from_attributes": True}


class LeadListResponse(BaseModel):
    items: list[LeadResponse]
    total: int


class BatchEnrichRequest(BaseModel):
    lead_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=50)
    verify_contacts: bool = True


class BatchEnrichResponse(BaseModel):
    processed: int
    contacts_verified: int
    warnings_count: int


class ScoringWeightsUpdateRequest(BaseModel):
    icp_match: int = Field(ge=0, le=100)
    industry_relevance: int = Field(ge=0, le=100)
    business_compatibility: int = Field(ge=0, le=100)
    opportunity_strength: int = Field(ge=0, le=100)
    company_size_compatibility: int = Field(ge=0, le=100)
    geographic_compatibility: int = Field(ge=0, le=100)
    contact_availability: int = Field(ge=0, le=100)
    data_confidence: int = Field(ge=0, le=100)
