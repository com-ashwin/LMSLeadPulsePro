"""Phase 3 schema: discovery_runs, leads, decision_makers, contacts, evidence_records, lead_scores.

Revision ID: 0003_phase3_leads
Revises: 0002_phase2_intel_icp
Create Date: 2026-11-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_phase3_leads"
down_revision = "0002_phase2_intel_icp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discovery_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("icp_id", sa.String(length=36), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("query_params", sa.JSON(), nullable=False),
        sa.Column("target_count", sa.Integer(), nullable=False),
        sa.Column("found_count", sa.Integer(), nullable=False),
        sa.Column("deduped_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["icp_id"], ["icps.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_discovery_runs_project_id"), "discovery_runs", ["project_id"], unique=False)

    op.create_table(
        "leads",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("discovery_run_id", sa.String(length=36), nullable=True),
        sa.Column("dedupe_key", sa.String(length=128), nullable=False),
        sa.Column("company_name", sa.String(length=240), nullable=False),
        sa.Column("website_url", sa.String(length=500), nullable=True),
        sa.Column("domain", sa.String(length=255), nullable=True),
        sa.Column("industry", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=160), nullable=False),
        sa.Column("location_full", sa.String(length=400), nullable=False),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("country", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("company_size", sa.String(length=64), nullable=True),
        sa.Column("source_provider", sa.String(length=64), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("raw_metadata", sa.JSON(), nullable=False),
        sa.Column("pipeline_stage", sa.String(length=48), nullable=False),
        sa.Column("enrichment_status", sa.String(length=32), nullable=False),
        sa.Column("enrichment_warnings", sa.JSON(), nullable=False),
        sa.Column("enriched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["discovery_run_id"], ["discovery_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "dedupe_key", name="uq_project_lead_dedupe"),
    )
    op.create_index(op.f("ix_leads_dedupe_key"), "leads", ["dedupe_key"], unique=False)
    op.create_index(op.f("ix_leads_domain"), "leads", ["domain"], unique=False)
    op.create_index(op.f("ix_leads_pipeline_stage"), "leads", ["pipeline_stage"], unique=False)
    op.create_index(op.f("ix_leads_project_id"), "leads", ["project_id"], unique=False)

    op.create_table(
        "decision_makers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("role_title", sa.String(length=160), nullable=False),
        sa.Column("profile_url", sa.String(length=500), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("verified_fact", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_decision_makers_lead_id"), "decision_makers", ["lead_id"], unique=False)
    op.create_index(op.f("ix_decision_makers_project_id"), "decision_makers", ["project_id"], unique=False)

    op.create_table(
        "contacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("decision_maker_id", sa.String(length=36), nullable=True),
        sa.Column("contact_type", sa.String(length=24), nullable=False),
        sa.Column("value", sa.String(length=320), nullable=False),
        sa.Column("label", sa.String(length=48), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("mx_valid", sa.Boolean(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["decision_maker_id"], ["decision_makers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id", "contact_type", "value", name="uq_lead_contact"),
    )
    op.create_index(op.f("ix_contacts_lead_id"), "contacts", ["lead_id"], unique=False)
    op.create_index(op.f("ix_contacts_project_id"), "contacts", ["project_id"], unique=False)

    op.create_table(
        "evidence_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=True),
        sa.Column("fact_type", sa.String(length=64), nullable=False),
        sa.Column("fact_classification", sa.String(length=32), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_evidence_records_lead_id"), "evidence_records", ["lead_id"], unique=False)
    op.create_index(op.f("ix_evidence_records_project_id"), "evidence_records", ["project_id"], unique=False)

    op.create_table(
        "lead_scores",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("priority", sa.String(length=24), nullable=False),
        sa.Column("criteria_breakdown", sa.JSON(), nullable=False),
        sa.Column("weights_snapshot", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("potential_opportunity", sa.Text(), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id"),
    )
    op.create_index(op.f("ix_lead_scores_project_id"), "lead_scores", ["project_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_lead_scores_project_id"), table_name="lead_scores")
    op.drop_table("lead_scores")
    op.drop_index(op.f("ix_evidence_records_project_id"), table_name="evidence_records")
    op.drop_index(op.f("ix_evidence_records_lead_id"), table_name="evidence_records")
    op.drop_table("evidence_records")
    op.drop_index(op.f("ix_contacts_project_id"), table_name="contacts")
    op.drop_index(op.f("ix_contacts_lead_id"), table_name="contacts")
    op.drop_table("contacts")
    op.drop_index(op.f("ix_decision_makers_project_id"), table_name="decision_makers")
    op.drop_index(op.f("ix_decision_makers_lead_id"), table_name="decision_makers")
    op.drop_table("decision_makers")
    op.drop_index(op.f("ix_leads_project_id"), table_name="leads")
    op.drop_index(op.f("ix_leads_pipeline_stage"), table_name="leads")
    op.drop_index(op.f("ix_leads_domain"), table_name="leads")
    op.drop_index(op.f("ix_leads_dedupe_key"), table_name="leads")
    op.drop_table("leads")
    op.drop_index(op.f("ix_discovery_runs_project_id"), table_name="discovery_runs")
    op.drop_table("discovery_runs")
