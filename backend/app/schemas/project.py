"""Pydantic schemas for multi-project management."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    website_url: str | None = Field(default=None, max_length=500)
    business_description: str = Field(default="", max_length=10000)
    product_details: str = Field(default="", max_length=10000)
    industry: str = Field(default="", max_length=120)
    niche: str = Field(default="", max_length=160)
    geo_targets: list[str] = Field(default_factory=list)
    target_company_sizes: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    discovery_settings: dict[str, Any] | None = None
    scoring_weights: dict[str, int] | None = None


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    status: Literal["active", "archived"] | None = None
    website_url: str | None = Field(default=None, max_length=500)
    business_description: str | None = Field(default=None, max_length=10000)
    product_details: str | None = Field(default=None, max_length=10000)
    industry: str | None = Field(default=None, max_length=120)
    niche: str | None = Field(default=None, max_length=160)
    geo_targets: list[str] | None = None
    target_company_sizes: list[str] | None = None
    target_industries: list[str] | None = None
    discovery_settings: dict[str, Any] | None = None
    scoring_weights: dict[str, int] | None = None
    opportunity_settings: dict[str, Any] | None = None
    pitch_templates: list[dict[str, Any]] | None = None
    icp_profile: dict[str, Any] | None = None


class ProjectResponse(BaseModel):
    id: str
    owner_id: str
    name: str
    status: str
    website_url: str | None
    business_description: str
    product_details: str
    industry: str
    niche: str
    geo_targets: list[str]
    target_company_sizes: list[str]
    target_industries: list[str]
    discovery_settings: dict[str, Any]
    scoring_weights: dict[str, int]
    opportunity_settings: dict[str, Any]
    pitch_templates: list[dict[str, Any]]
    icp_profile: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
