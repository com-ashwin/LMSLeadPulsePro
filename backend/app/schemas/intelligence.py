"""Pydantic schemas for Website Intelligence & Ideal Customer Profile endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AnalyzeBusinessRequest(BaseModel):
    website_url: str | None = Field(default=None, max_length=500)
    business_description: str | None = Field(default=None, max_length=10000)
    product_details: str | None = Field(default=None, max_length=10000)
    max_pages: int = Field(default=6, ge=1, le=8)
    use_ai: bool = True


class WebsiteAnalysisUpdateRequest(BaseModel):
    summary: str | None = None
    business_model: str | None = None
    target_audience: str | None = None
    core_functionalities: list[str] | None = None
    products_services: list[str] | None = None
    value_propositions: list[str] | None = None
    problems_solved: list[str] | None = None
    industries_served: list[str] | None = None
    keywords: list[str] | None = None
    customer_segments: list[str] | None = None
    approve: bool | None = None


class WebsiteAnalysisResponse(BaseModel):
    id: str
    project_id: str
    source_mode: str
    target_url: str | None
    pages_crawled: list[dict[str, Any]]
    crawl_warnings: list[str]
    extracted_text_preview: str
    summary: str
    business_model: str
    target_audience: str
    core_functionalities: list[str]
    products_services: list[str]
    value_propositions: list[str]
    problems_solved: list[str]
    industries_served: list[str]
    keywords: list[str]
    customer_segments: list[str]
    generation_mode: str
    is_approved: bool
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class GenerateICPRequest(BaseModel):
    analysis_id: str | None = None
    custom_guidance: str = Field(default="", max_length=2000)
    use_ai: bool = True


class ICPUpdateRequest(BaseModel):
    target_industries: list[str] | None = None
    target_company_types: list[str] | None = None
    company_sizes: list[str] | None = None
    geographic_locations: list[str] | None = None
    business_categories: list[str] | None = None
    decision_maker_roles: list[str] | None = None
    business_characteristics: list[str] | None = None
    pain_points: list[str] | None = None
    buying_signals: list[str] | None = None
    exclusion_criteria: list[str] | None = None
    notes: str | None = None
    approve: bool | None = None


class ICPResponse(BaseModel):
    id: str
    project_id: str
    analysis_id: str | None
    version: int
    target_industries: list[str]
    target_company_types: list[str]
    company_sizes: list[str]
    geographic_locations: list[str]
    business_categories: list[str]
    decision_maker_roles: list[str]
    business_characteristics: list[str]
    pain_points: list[str]
    buying_signals: list[str]
    exclusion_criteria: list[str]
    notes: str
    generation_mode: str
    is_approved: bool
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IntelligenceOverviewResponse(BaseModel):
    analysis: WebsiteAnalysisResponse | None = None
    icp: ICPResponse | None = None
