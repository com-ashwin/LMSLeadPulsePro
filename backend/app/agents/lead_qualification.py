"""Lead Qualification Agent wrapping deterministic scoring & DB persistence."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.intelligence import IdealCustomerProfile
from app.models.leads import Contact, DecisionMaker, Lead, LeadScore
from app.models.opportunities import Opportunity
from app.models.project import Project
from app.services.scoring import compute_lead_score


class LeadQualificationAgent:
    """Scores leads 0-100 against the project's approved ICP and configurable weights."""

    def score_lead(self, db: Session, project: Project, lead: Lead, icp: IdealCustomerProfile | None) -> LeadScore:
        contacts = db.execute(select(Contact).where(Contact.lead_id == lead.id)).scalars().all()
        dms = db.execute(select(DecisionMaker).where(DecisionMaker.lead_id == lead.id)).scalars().all()
        opps = db.execute(
            select(Opportunity).where(
                Opportunity.lead_id == lead.id,
                Opportunity.is_dismissed.is_(False),
            )
        ).scalars().all()
        observed_opps = sum(1 for o in opps if o.fact_classification == "observed_fact")

        computed = compute_lead_score(
            lead,
            icp=icp,
            contacts=contacts,
            decision_makers=dms,
            raw_weights=project.scoring_weights,
            opportunities_count=len(opps),
            observed_fact_opps=observed_opps,
        )

        existing = db.execute(select(LeadScore).where(LeadScore.lead_id == lead.id)).scalars().first()
        if existing is None:
            db.add(computed)
            result = computed
        else:
            existing.overall_score = computed.overall_score
            existing.priority = computed.priority
            existing.criteria_breakdown = computed.criteria_breakdown
            existing.weights_snapshot = computed.weights_snapshot
            existing.explanation = computed.explanation
            existing.potential_opportunity = computed.potential_opportunity
            existing.scored_at = computed.scored_at
            result = existing

        if computed.priority in {"high", "medium"} and lead.pipeline_stage == "discovered":
            lead.pipeline_stage = "qualified"

        db.flush()
        return result
