"""Lead Discovery Agent: turns approved ICP + filters into deduplicated persisted leads."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.base import AgentContractModel
from app.models.intelligence import IdealCustomerProfile
from app.models.leads import Contact, DecisionMaker, DiscoveryRun, EvidenceRecord, Lead
from app.providers.discovery.base import (
    BaseDiscoveryProvider,
    DiscoveryQuery,
    compute_dedupe_key,
    extract_domain,
)


class LeadDiscoveryInput(AgentContractModel):
    provider: str = "openstreetmap"
    industry: str | None = None
    location: str | None = None
    business_category: str | None = None
    company_size: str | None = None
    keywords: list[str] = []
    target_count: int = 20
    csv_rows: list[dict] = []


class LeadDiscoveryAgent:
    """Orchestrates discovery against an approved ICP with strict deduplication and provenance."""

    async def run(
        self,
        db: Session,
        *,
        project_id: str,
        icp: IdealCustomerProfile,
        provider: BaseDiscoveryProvider,
        params: LeadDiscoveryInput,
    ) -> tuple[DiscoveryRun, list[Lead]]:
        resolved_industry = (params.industry or (icp.target_industries[0] if icp.target_industries else "")).strip()
        resolved_location = (params.location or (icp.geographic_locations[0] if icp.geographic_locations else "")).strip()
        resolved_category = (
            params.business_category or (icp.business_categories[0] if icp.business_categories else resolved_industry)
        ).strip()
        resolved_keywords = params.keywords or icp.business_categories[:4]

        query = DiscoveryQuery(
            industry=resolved_industry,
            location=resolved_location,
            business_category=resolved_category,
            company_size=params.company_size or "",
            keywords=resolved_keywords,
            target_count=params.target_count,
            csv_rows=params.csv_rows,
        )

        run_row = DiscoveryRun(
            project_id=project_id,
            icp_id=icp.id,
            provider=provider.provider_id,
            query_params=query.model_dump(exclude={"csv_rows"}),
            target_count=params.target_count,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        db.add(run_row)
        db.flush()

        try:
            batch = await provider.discover(query)
        except Exception as exc:
            run_row.status = "failed"
            run_row.error_message = str(exc)
            run_row.finished_at = datetime.now(timezone.utc)
            db.flush()
            raise

        existing_keys = set(
            db.execute(select(Lead.dedupe_key).where(Lead.project_id == project_id)).scalars().all()
        )
        created_leads: list[Lead] = []
        deduped = 0

        for biz in batch.businesses:
            domain = biz.domain or extract_domain(biz.website_url)
            dedupe_key = compute_dedupe_key(biz.company_name, domain, biz.location_full)
            if dedupe_key in existing_keys:
                deduped += 1
                continue
            existing_keys.add(dedupe_key)

            lead = Lead(
                project_id=project_id,
                discovery_run_id=run_row.id,
                dedupe_key=dedupe_key,
                company_name=biz.company_name[:240],
                website_url=biz.website_url,
                domain=domain,
                industry=biz.industry[:160],
                category=biz.category[:160],
                location_full=biz.location_full[:400],
                city=biz.city[:120],
                state=biz.state[:120],
                country=biz.country[:120],
                description=biz.description,
                company_size=biz.company_size,
                source_provider=biz.source_provider,
                source_url=biz.source_url,
                raw_metadata=biz.raw_metadata,
                pipeline_stage="discovered",
                enrichment_status="pending",
            )
            db.add(lead)
            db.flush()

            # Initial source evidence
            db.add(
                EvidenceRecord(
                    project_id=project_id,
                    lead_id=lead.id,
                    entity_type="lead",
                    entity_id=lead.id,
                    fact_type="discovery_record",
                    fact_classification="observed_fact",
                    source_url=biz.source_url,
                    snippet=f"Discovered via {biz.source_provider}: {biz.company_name} ({biz.location_full or 'no address'}).",
                )
            )

            for dm in biz.decision_makers:
                db.add(
                    DecisionMaker(
                        project_id=project_id,
                        lead_id=lead.id,
                        full_name=dm.full_name[:160],
                        role_title=dm.role_title[:160],
                        profile_url=dm.profile_url,
                        source_url=dm.source_url or biz.source_url,
                        confidence="medium",
                        verified_fact=True,
                    )
                )

            for c in biz.contacts:
                val = c.value.strip()
                if not val:
                    continue
                db.add(
                    Contact(
                        project_id=project_id,
                        lead_id=lead.id,
                        contact_type=c.contact_type,
                        value=val[:320],
                        label=c.label,
                        verification_status="discovered",
                        source_url=c.source_url or biz.source_url,
                        provider_name=biz.source_provider,
                    )
                )

            created_leads.append(lead)

        run_row.found_count = len(created_leads)
        run_row.deduped_count = deduped
        run_row.warnings = batch.warnings
        run_row.status = "completed"
        run_row.finished_at = datetime.now(timezone.utc)
        db.flush()
        return run_row, created_leads
