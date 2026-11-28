"""Pydantic schemas for Phase 5 (10-Stage CRM & Outreach Campaigns) and Phase 6 (Analytics & DPDP)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

CRMStageLiteral = Literal[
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
]


class ProjectMemberOption(BaseModel):
    user_id: str
    full_name: str
    email: str
    role: str


class LeadCRMUpdateRequest(BaseModel):
    pipeline_stage: CRMStageLiteral | None = None
    tags: list[str] | None = None
    assigned_to_user_id: str | None = None


class LeadNoteCreateRequest(BaseModel):
    note_type: Literal["note", "call", "email", "meeting", "status_change"] = "note"
    content: str = Field(min_length=1, max_length=2000)


class LeadNoteResponse(BaseModel):
    id: str
    project_id: str
    lead_id: str
    author_user_id: str | None
    note_type: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ReminderCreateRequest(BaseModel):
    lead_id: str
    title: str = Field(min_length=1, max_length=240)
    due_at: datetime


class ReminderUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=240)
    due_at: datetime | None = None
    is_completed: bool | None = None


class ReminderResponse(BaseModel):
    id: str
    project_id: str
    lead_id: str
    assigned_to_user_id: str | None
    title: str
    due_at: datetime
    is_completed: bool
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SuppressionCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    reason: Literal["unsubscribe", "bounce", "complaint", "manual"] = "manual"
    scope: Literal["project", "global"] = "project"


class SuppressionResponse(BaseModel):
    id: str
    project_id: str | None
    email: str
    reason: str
    source: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CampaignCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    channel: Literal["email", "manual"] = "email"
    delivery_provider: Literal["gmail_oauth", "outlook_oauth", "smtp", "manual"] = "manual"
    from_name: str = Field(default="", max_length=160)
    from_email: str = Field(default="", max_length=320)
    reply_to_email: str = Field(default="", max_length=320)
    physical_postal_address: str = Field(default="", max_length=400)
    daily_send_limit: int = Field(default=50, ge=1, le=500)
    hourly_send_limit: int = Field(default=15, ge=1, le=100)
    lead_ids: list[str] = Field(default_factory=list)
    use_approved_pitches: bool = True
    fallback_subject: str = Field(default="Quick note for {{company_name}}", max_length=300)
    fallback_body: str = Field(
        default="Hello {{company_name}} team,\n\nI reviewed your public website and wanted to share a brief idea from {{project_name}}."
    )
    sequence_steps_json: list[dict[str, Any]] = Field(default_factory=list)
    follow_up_delay_days: int | None = Field(default=None, ge=1, le=30)
    follow_up_subject: str = Field(default="", max_length=300)
    follow_up_body: str = ""
    notes: str = ""


class CampaignUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    delivery_provider: Literal["gmail_oauth", "outlook_oauth", "smtp", "manual"] | None = None
    from_name: str | None = Field(default=None, max_length=160)
    from_email: str | None = Field(default=None, max_length=320)
    reply_to_email: str | None = Field(default=None, max_length=320)
    physical_postal_address: str | None = Field(default=None, max_length=400)
    daily_send_limit: int | None = Field(default=None, ge=1, le=500)
    hourly_send_limit: int | None = Field(default=None, ge=1, le=100)
    notes: str | None = None


class CampaignMessageResponse(BaseModel):
    id: str
    campaign_id: str
    lead_id: str
    pitch_id: str | None
    step_number: int
    recipient_email: str
    subject_line: str
    body_rendered: str
    status: str
    provider_message_id: str | None
    scheduled_for: datetime | None = None
    sent_at: datetime | None
    replied_at: datetime | None
    bounced_at: datetime | None
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CampaignResponse(BaseModel):
    id: str
    project_id: str
    name: str
    channel: str
    delivery_provider: str
    status: str
    from_name: str
    from_email: str
    reply_to_email: str
    physical_postal_address: str
    daily_send_limit: int
    hourly_send_limit: int
    approval_content_hash: str | None
    approved_at: datetime | None
    scheduled_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    sequence_steps_json: list[dict[str, Any]]
    notes: str
    created_at: datetime
    updated_at: datetime
    messages: list[CampaignMessageResponse] = []

    model_config = {"from_attributes": True}


class CampaignExecuteResponse(BaseModel):
    campaign_id: str
    status: str
    sent_count: int
    skipped_suppressed: int
    failed_count: int
    warnings: list[str] = Field(default_factory=list)


class CampaignMessageStatusUpdateRequest(BaseModel):
    status: Literal["sent", "delivered", "replied", "bounced", "interested", "meeting_scheduled", "converted"]


class RetentionPolicyUpdateRequest(BaseModel):
    lead_retention_days: int = Field(ge=7, le=3650)
    audit_retention_days: int = Field(ge=30, le=3650)
    auto_purge_enabled: bool = False
    dpdp_grievance_email: str = Field(default="", max_length=320)


class RetentionPolicyResponse(BaseModel):
    id: str
    project_id: str
    lead_retention_days: int
    audit_retention_days: int
    auto_purge_enabled: bool
    dpdp_grievance_email: str
    last_purge_at: datetime | None
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnalyticsDashboardResponse(BaseModel):
    project_id: str
    total_projects: int
    leads_discovered: int
    qualified_leads: int
    high_priority_prospects: int
    verified_contacts: int
    opportunities_detected: int
    pitches_generated: int
    active_campaigns: int
    emails_sent: int
    emails_delivered: int
    emails_bounced: int
    delivery_rate_pct: float
    bounce_rate_pct: float
    replies_received: int
    reply_rate_pct: float
    interested_prospects: int
    meetings_scheduled: int
    conversions: int
    lost_opportunities: int
    pipeline_funnel: list[dict[str, Any]]
    score_distribution: list[dict[str, Any]]
    industry_breakdown: list[dict[str, Any]]
    location_breakdown: list[dict[str, Any]]
    campaign_performance: list[dict[str, Any]]
