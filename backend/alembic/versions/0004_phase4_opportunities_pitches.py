"""Phase 4 schema: opportunities and pitches tables."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_phase4_opps_pitches"
down_revision: Union[str, Sequence[str], None] = "0003_phase3_leads"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "opportunities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("opportunity_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("observed_evidence", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("confidence_level", sa.String(length=24), nullable=False),
        sa.Column("fact_classification", sa.String(length=32), nullable=False),
        sa.Column("how_product_helps", sa.Text(), nullable=False),
        sa.Column("suggested_approach", sa.Text(), nullable=False),
        sa.Column("recommended_pitch_angle", sa.Text(), nullable=False),
        sa.Column("generation_mode", sa.String(length=64), nullable=False),
        sa.Column("is_dismissed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_opportunities_project_id", "opportunities", ["project_id"])
    op.create_index("ix_opportunities_lead_id", "opportunities", ["lead_id"])

    op.create_table(
        "pitches",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("opportunity_id", sa.String(length=36), nullable=True),
        sa.Column("tone", sa.String(length=48), nullable=False),
        sa.Column("custom_tone_instruction", sa.String(length=300), nullable=True),
        sa.Column("pitch_format", sa.String(length=48), nullable=False),
        sa.Column("subject_line", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("call_to_action", sa.String(length=300), nullable=False),
        sa.Column("key_points", sa.JSON(), nullable=False),
        sa.Column("cited_evidence_ids", sa.JSON(), nullable=False),
        sa.Column("cited_source_urls", sa.JSON(), nullable=False),
        sa.Column("fact_check_passed", sa.Boolean(), nullable=False),
        sa.Column("fact_check_warnings", sa.JSON(), nullable=False),
        sa.Column("generation_mode", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pitches_project_id", "pitches", ["project_id"])
    op.create_index("ix_pitches_lead_id", "pitches", ["lead_id"])
    op.create_index("ix_pitches_opportunity_id", "pitches", ["opportunity_id"])
    op.create_index("ix_pitches_status", "pitches", ["status"])


def downgrade() -> None:
    op.drop_table("pitches")
    op.drop_table("opportunities")
