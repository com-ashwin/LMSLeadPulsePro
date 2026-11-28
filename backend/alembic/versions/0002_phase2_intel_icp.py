"""Phase 2 schema: website_analyses and icps tables.

Revision ID: 0002_phase2_intel_icp
Revises: 0001_phase1_initial
Create Date: 2026-11-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_phase2_intel_icp"
down_revision = "0001_phase1_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "website_analyses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("source_mode", sa.String(length=32), nullable=False),
        sa.Column("target_url", sa.String(length=500), nullable=True),
        sa.Column("pages_crawled", sa.JSON(), nullable=False),
        sa.Column("crawl_warnings", sa.JSON(), nullable=False),
        sa.Column("extracted_text_preview", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("business_model", sa.Text(), nullable=False),
        sa.Column("target_audience", sa.Text(), nullable=False),
        sa.Column("core_functionalities", sa.JSON(), nullable=False),
        sa.Column("products_services", sa.JSON(), nullable=False),
        sa.Column("value_propositions", sa.JSON(), nullable=False),
        sa.Column("problems_solved", sa.JSON(), nullable=False),
        sa.Column("industries_served", sa.JSON(), nullable=False),
        sa.Column("keywords", sa.JSON(), nullable=False),
        sa.Column("customer_segments", sa.JSON(), nullable=False),
        sa.Column("generation_mode", sa.String(length=64), nullable=False),
        sa.Column("is_approved", sa.Boolean(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_website_analyses_project_id"), "website_analyses", ["project_id"], unique=False
    )

    op.create_table(
        "icps",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("target_industries", sa.JSON(), nullable=False),
        sa.Column("target_company_types", sa.JSON(), nullable=False),
        sa.Column("company_sizes", sa.JSON(), nullable=False),
        sa.Column("geographic_locations", sa.JSON(), nullable=False),
        sa.Column("business_categories", sa.JSON(), nullable=False),
        sa.Column("decision_maker_roles", sa.JSON(), nullable=False),
        sa.Column("business_characteristics", sa.JSON(), nullable=False),
        sa.Column("pain_points", sa.JSON(), nullable=False),
        sa.Column("buying_signals", sa.JSON(), nullable=False),
        sa.Column("exclusion_criteria", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("generation_mode", sa.String(length=64), nullable=False),
        sa.Column("is_approved", sa.Boolean(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["website_analyses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_icps_project_id"), "icps", ["project_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_icps_project_id"), table_name="icps")
    op.drop_table("icps")
    op.drop_index(op.f("ix_website_analyses_project_id"), table_name="website_analyses")
    op.drop_table("website_analyses")
