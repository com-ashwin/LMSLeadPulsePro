"""SQLAlchemy model registry for Alembic and application imports."""

from app.models.crm_campaigns import (
    CAMPAIGN_STATUSES,
    CRM_PIPELINE_STAGES,
    Campaign,
    CampaignMessage,
    FollowUpReminder,
    LeadNote,
    RetentionPolicy,
    SuppressionEntry,
)
from app.models.intelligence import IdealCustomerProfile, WebsiteAnalysis
from app.models.leads import (
    Contact,
    DecisionMaker,
    DiscoveryRun,
    EvidenceRecord,
    Lead,
    LeadScore,
)
from app.models.opportunities import Opportunity, Pitch
from app.models.platform import AuditLog, BackgroundJob, IntegrationConfig
from app.models.project import DEFAULT_SCORING_WEIGHTS, Project, ProjectMember
from app.models.user import User

__all__ = [
    "User",
    "Project",
    "ProjectMember",
    "DEFAULT_SCORING_WEIGHTS",
    "IntegrationConfig",
    "BackgroundJob",
    "AuditLog",
    "WebsiteAnalysis",
    "IdealCustomerProfile",
    "DiscoveryRun",
    "Lead",
    "Contact",
    "DecisionMaker",
    "EvidenceRecord",
    "LeadScore",
    "Opportunity",
    "Pitch",
    "LeadNote",
    "FollowUpReminder",
    "Campaign",
    "CampaignMessage",
    "SuppressionEntry",
    "RetentionPolicy",
    "CRM_PIPELINE_STAGES",
    "CAMPAIGN_STATUSES",
]
