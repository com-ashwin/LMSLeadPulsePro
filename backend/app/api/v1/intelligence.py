"""Website Intelligence crawling, business analysis, and editable ICP API endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.icp_generator import ICPGenerationAgent, ICPGenerationInput
from app.agents.website_intelligence import (
    WebsiteIntelligenceAgent,
    WebsiteIntelligenceInput,
)
from app.api.deps import get_current_user, get_project_with_access, require_project_admin
from app.core.database import get_db
from app.core.ssrf import UnsafeURLError, validate_public_http_url
from app.models.intelligence import IdealCustomerProfile, WebsiteAnalysis
from app.models.platform import BackgroundJob
from app.models.project import Project
from app.models.user import User
from app.providers.ai.base import AIProviderError, BaseAIProvider
from app.providers.ai.factory import resolve_project_ai_provider
from app.schemas.intelligence import (
    AnalyzeBusinessRequest,
    GenerateICPRequest,
    ICPResponse,
    ICPUpdateRequest,
    IntelligenceOverviewResponse,
    WebsiteAnalysisResponse,
    WebsiteAnalysisUpdateRequest,
)
from app.services.audit import record_audit_event
from app.services.crawler import CrawlResult, crawl_website

router = APIRouter()


def _try_resolve_ai(db: Session, project_id: str, use_ai: bool) -> BaseAIProvider | None:
    if not use_ai:
        return None
    try:
        return resolve_project_ai_provider(db, project_id)
    except AIProviderError:
        return None


@router.post(
    "/projects/{project_id}/analyze-business",
    response_model=WebsiteAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
async def analyze_business(
    payload: AnalyzeBusinessRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WebsiteAnalysisResponse:
    if "website_url" in payload.model_fields_set:
        url_to_crawl = (payload.website_url or "").strip()
    else:
        url_to_crawl = (project.website_url or "").strip()
    description = (
        payload.business_description
        if payload.business_description is not None
        else project.business_description
    ).strip()
    product_details = (
        payload.product_details
        if payload.product_details is not None
        else project.product_details
    ).strip()

    if not url_to_crawl and not description:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide a website URL or a manual business description to run analysis.",
        )

    crawl_result: CrawlResult | None = None
    validated_url: str | None = None
    if url_to_crawl:
        try:
            validated_url = validate_public_http_url(url_to_crawl, resolve_dns=True)
        except UnsafeURLError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unsafe or unreachable URL: {exc}",
            ) from exc
        crawl_result = await crawl_website(validated_url, max_pages=payload.max_pages)

    source_mode = (
        "url_and_description"
        if (validated_url and description)
        else ("url" if validated_url else "manual")
    )

    ai_provider = _try_resolve_ai(db, project.id, payload.use_ai)
    agent = WebsiteIntelligenceAgent()
    intel = await agent.run(
        WebsiteIntelligenceInput(
            project_name=project.name,
            website_url=validated_url,
            manual_description=description,
            product_details=product_details,
            industry_hint=project.industry,
            niche_hint=project.niche,
            crawl_result=crawl_result,
        ),
        ai_provider=ai_provider,
    )

    pages_meta = (
        [
            {
                "url": p.url,
                "page_type": p.page_type,
                "status_code": p.status_code,
                "title": p.title,
                "word_count": p.word_count,
            }
            for p in crawl_result.pages
        ]
        if crawl_result
        else []
    )
    warnings = crawl_result.warnings if crawl_result else []
    preview = (crawl_result.combined_text[:3000] if crawl_result else description[:3000])

    analysis = WebsiteAnalysis(
        project_id=project.id,
        source_mode=source_mode,
        target_url=validated_url,
        pages_crawled=pages_meta,
        crawl_warnings=warnings,
        extracted_text_preview=preview,
        summary=intel.summary,
        business_model=intel.business_model,
        target_audience=intel.target_audience,
        core_functionalities=intel.core_functionalities,
        products_services=intel.products_services,
        value_propositions=intel.value_propositions,
        problems_solved=intel.problems_solved,
        industries_served=intel.industries_served,
        keywords=intel.keywords,
        customer_segments=intel.customer_segments,
        generation_mode=intel.generation_mode,
        is_approved=False,
    )
    db.add(analysis)

    # Persist updated input fields on project for convenience
    if "website_url" in payload.model_fields_set:
        project.website_url = validated_url
    if payload.business_description is not None:
        project.business_description = description
    if payload.product_details is not None:
        project.product_details = product_details

    now = datetime.now(timezone.utc)
    db.add(
        BackgroundJob(
            project_id=project.id,
            created_by_user_id=user.id,
            job_type="intelligence.analyze_business",
            status="succeeded",
            payload_json={"target_url": validated_url, "source_mode": source_mode},
            result_json={"pages_crawled": len(pages_meta), "generation_mode": intel.generation_mode},
            progress_pct=100,
            progress_message="Completed",
            attempts=1,
            started_at=now,
            finished_at=now,
        )
    )

    record_audit_event(
        db,
        action="business_analysis.generated",
        resource_type="website_analysis",
        resource_id=analysis.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"pages_crawled": len(pages_meta), "mode": intel.generation_mode},
    )
    db.commit()
    db.refresh(analysis)
    return WebsiteAnalysisResponse.model_validate(analysis)


@router.get("/projects/{project_id}/intelligence/overview", response_model=IntelligenceOverviewResponse)
def get_intelligence_overview(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> IntelligenceOverviewResponse:
    """Single-roundtrip endpoint returning latest WebsiteAnalysis and IdealCustomerProfile for instant page loads."""
    project, _role = project_access
    analysis = (
        db.execute(
            select(WebsiteAnalysis)
            .where(WebsiteAnalysis.project_id == project.id)
            .order_by(WebsiteAnalysis.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    icp = (
        db.execute(
            select(IdealCustomerProfile)
            .where(IdealCustomerProfile.project_id == project.id)
            .order_by(IdealCustomerProfile.version.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    return IntelligenceOverviewResponse(
        analysis=WebsiteAnalysisResponse.model_validate(analysis) if analysis else None,
        icp=ICPResponse.model_validate(icp) if icp else None,
    )


@router.get("/projects/{project_id}/analyses/latest", response_model=WebsiteAnalysisResponse | None)
def get_latest_analysis(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> WebsiteAnalysisResponse | None:
    project, _role = project_access
    row = (
        db.execute(
            select(WebsiteAnalysis)
            .where(WebsiteAnalysis.project_id == project.id)
            .order_by(WebsiteAnalysis.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    return WebsiteAnalysisResponse.model_validate(row) if row else None


@router.patch("/projects/{project_id}/analyses/{analysis_id}", response_model=WebsiteAnalysisResponse)
def update_analysis(
    analysis_id: str,
    payload: WebsiteAnalysisUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WebsiteAnalysisResponse:
    row = db.get(WebsiteAnalysis, analysis_id)
    if row is None or row.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    data = payload.model_dump(exclude_unset=True)
    approve = data.pop("approve", None)
    for k, v in data.items():
        setattr(row, k, v)

    if approve is True:
        row.is_approved = True
        row.approved_at = datetime.now(timezone.utc)
    elif approve is False:
        row.is_approved = False
        row.approved_at = None

    record_audit_event(
        db,
        action="business_analysis.updated",
        resource_type="website_analysis",
        resource_id=row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"approved": row.is_approved},
    )
    db.commit()
    db.refresh(row)
    return WebsiteAnalysisResponse.model_validate(row)


@router.post(
    "/projects/{project_id}/icp/generate",
    response_model=ICPResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_icp(
    payload: GenerateICPRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ICPResponse:
    analysis: WebsiteAnalysis | None = None
    if payload.analysis_id:
        analysis = db.get(WebsiteAnalysis, payload.analysis_id)
        if analysis is None or analysis.project_id != project.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    else:
        analysis = (
            db.execute(
                select(WebsiteAnalysis)
                .where(WebsiteAnalysis.project_id == project.id)
                .order_by(WebsiteAnalysis.created_at.desc())
            )
            .scalars()
            .first()
        )

    if analysis is None or not analysis.is_approved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approve the business analysis report before generating an Ideal Customer Profile.",
        )

    ai_provider = _try_resolve_ai(db, project.id, payload.use_ai)
    agent = ICPGenerationAgent()
    icp_out = await agent.run(
        ICPGenerationInput(
            project_name=project.name,
            summary=analysis.summary,
            business_model=analysis.business_model,
            target_audience=analysis.target_audience,
            products_services=analysis.products_services,
            value_propositions=analysis.value_propositions,
            problems_solved=analysis.problems_solved,
            industries_served=analysis.industries_served,
            keywords=analysis.keywords,
            customer_segments=analysis.customer_segments,
            geo_hints=project.geo_targets,
            size_hints=project.target_company_sizes,
            target_industry_hints=project.target_industries,
            custom_guidance=payload.custom_guidance,
        ),
        ai_provider=ai_provider,
    )

    max_ver = db.execute(
        select(func.coalesce(func.max(IdealCustomerProfile.version), 0)).where(
            IdealCustomerProfile.project_id == project.id
        )
    ).scalar_one()

    icp = IdealCustomerProfile(
        project_id=project.id,
        analysis_id=analysis.id,
        version=int(max_ver) + 1,
        target_industries=icp_out.target_industries,
        target_company_types=icp_out.target_company_types,
        company_sizes=icp_out.company_sizes,
        geographic_locations=icp_out.geographic_locations,
        business_categories=icp_out.business_categories,
        decision_maker_roles=icp_out.decision_maker_roles,
        business_characteristics=icp_out.business_characteristics,
        pain_points=icp_out.pain_points,
        buying_signals=icp_out.buying_signals,
        exclusion_criteria=icp_out.exclusion_criteria,
        notes=icp_out.notes,
        generation_mode=icp_out.generation_mode,
        is_approved=False,
    )
    db.add(icp)

    record_audit_event(
        db,
        action="icp.generated",
        resource_type="icp",
        resource_id=icp.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"version": icp.version, "mode": icp.generation_mode},
    )
    db.commit()
    db.refresh(icp)
    return ICPResponse.model_validate(icp)


@router.get("/projects/{project_id}/icp/latest", response_model=ICPResponse | None)
def get_latest_icp(
    project_access: tuple[Project, str] = Depends(get_project_with_access),
    db: Session = Depends(get_db),
) -> ICPResponse | None:
    project, _role = project_access
    row = (
        db.execute(
            select(IdealCustomerProfile)
            .where(IdealCustomerProfile.project_id == project.id)
            .order_by(IdealCustomerProfile.version.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    return ICPResponse.model_validate(row) if row else None


@router.patch("/projects/{project_id}/icps/{icp_id}", response_model=ICPResponse)
def update_icp(
    icp_id: str,
    payload: ICPUpdateRequest,
    project: Project = Depends(require_project_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ICPResponse:
    row = db.get(IdealCustomerProfile, icp_id)
    if row is None or row.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ICP not found.")

    data = payload.model_dump(exclude_unset=True)
    approve = data.pop("approve", None)
    for k, v in data.items():
        setattr(row, k, v)

    if approve is True:
        row.is_approved = True
        row.approved_at = datetime.now(timezone.utc)
        project.icp_profile = {
            "approved": True,
            "icp_id": row.id,
            "version": row.version,
            "target_industries": row.target_industries,
            "geographic_locations": row.geographic_locations,
            "business_categories": row.business_categories,
            "company_sizes": row.company_sizes,
            "decision_maker_roles": row.decision_maker_roles,
        }
        project.target_industries = row.target_industries
        project.geo_targets = row.geographic_locations
        project.target_company_sizes = row.company_sizes
    elif approve is False:
        row.is_approved = False
        row.approved_at = None
        project.icp_profile = {"approved": False, "icp_id": row.id}

    record_audit_event(
        db,
        action="icp.updated",
        resource_type="icp",
        resource_id=row.id,
        project_id=project.id,
        user_id=user.id,
        metadata={"approved": row.is_approved},
    )
    db.commit()
    db.refresh(row)
    return ICPResponse.model_validate(row)
