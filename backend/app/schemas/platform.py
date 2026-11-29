"""Pydantic schemas for integrations, jobs, audit logs, and project analytics."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AIProviderCatalogItem(BaseModel):
    id: str
    name: str
    mode: Literal["cloud", "local_optional"]
    requires_api_key: bool
    default_model: str
    suggested_models: list[str]
    default_base_url: str | None = None
    free_tier_note: str
    docs_url: str


class IntegrationUpsertRequest(BaseModel):
    category: Literal["ai", "discovery", "verification", "email"] = "ai"
    display_name: str = Field(default="", max_length=120)
    api_key: str | None = Field(default=None, max_length=2000)
    config_json: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True
    is_default: bool = False
    config_id: str | None = None


class IntegrationResponse(BaseModel):
    id: str
    project_id: str
    provider: str
    category: str
    display_name: str
    has_api_key: bool
    masked_api_key: str
    config_json: dict[str, Any]
    is_active: bool
    is_default: bool = False
    last_tested_at: datetime | None
    last_test_status: str | None
    last_test_message: str | None
    updated_at: datetime


class AITestConnectionRequest(BaseModel):
    provider: str
    config_id: str | None = None
    model: str | None = None
    api_key: str | None = None
    base_url: str | None = None


class AITestConnectionResponse(BaseModel):
    ok: bool
    provider: str
    model: str
    latency_ms: int
    message: str
    sample_output: str | None = None


class SMTPTestRequest(BaseModel):
    config_id: str | None = None
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=587, ge=1, le=65535)
    username: str = ""
    password: str | None = None
    security: Literal["starttls", "ssl", "none"] = "starttls"


class SMTPTestResponse(BaseModel):
    ok: bool
    latency_ms: int
    message: str


class BackgroundJobResponse(BaseModel):
    id: str
    project_id: str | None
    job_type: str
    status: str
    progress_pct: int
    progress_message: str
    result_json: dict[str, Any] | None
    error_message: str | None
    attempts: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    model_config = {"from_attributes": True}


class AuditLogResponse(BaseModel):
    id: str
    project_id: str | None
    user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    metadata_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectSummaryAnalytics(BaseModel):
    project_id: str
    total_projects: int
    active_projects: int
    archived_projects: int
    configured_integrations: int
    leads_discovered: int
    qualified_leads: int
    verified_contacts: int
    opportunities_detected: int
    pitches_generated: int
    active_campaigns: int
    emails_sent: int
    replies_received: int
    meetings_scheduled: int
    conversions: int
    pipeline_stage_status: dict[str, str]
