"""Phase 5 & 6 schema: CRM notes/reminders, lead tags/assignment, campaigns, messages, suppression & DPDP retention."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_phase5_6_crm_dpdp"
down_revision: Union[str, Sequence[str], None] = "0004_phase4_opps_pitches"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    lead_cols = {c["name"] for c in insp.get_columns("leads")}
    lead_indexes = {idx["name"] for idx in insp.get_indexes("leads")}

    if bind.dialect.name == "sqlite":
        if "tags" not in lead_cols or "assigned_to_user_id" not in lead_cols:
            with op.batch_alter_table("leads") as batch_op:
                if "tags" not in lead_cols:
                    batch_op.add_column(sa.Column("tags", sa.JSON(), nullable=False, server_default="[]"))
                if "assigned_to_user_id" not in lead_cols:
                    batch_op.add_column(sa.Column("assigned_to_user_id", sa.String(length=36), nullable=True))
        if "ix_leads_assigned_to_user_id" not in lead_indexes:
            op.create_index("ix_leads_assigned_to_user_id", "leads", ["assigned_to_user_id"])
    else:
        if "tags" not in lead_cols:
            op.add_column("leads", sa.Column("tags", sa.JSON(), nullable=False, server_default="[]"))
        if "assigned_to_user_id" not in lead_cols:
            op.add_column("leads", sa.Column("assigned_to_user_id", sa.String(length=36), nullable=True))
        if "ix_leads_assigned_to_user_id" not in lead_indexes:
            op.create_index("ix_leads_assigned_to_user_id", "leads", ["assigned_to_user_id"])
        lead_fks = {fk.get("name") for fk in insp.get_foreign_keys("leads")}
        if "fk_leads_assigned_to_user_id" not in lead_fks:
            op.create_foreign_key(
                "fk_leads_assigned_to_user_id",
                "leads",
                "users",
                ["assigned_to_user_id"],
                ["id"],
                ondelete="SET NULL",
            )

    op.create_table(
        "lead_notes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("author_user_id", sa.String(length=36), nullable=True),
        sa.Column("note_type", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lead_notes_project_id", "lead_notes", ["project_id"])
    op.create_index("ix_lead_notes_lead_id", "lead_notes", ["lead_id"])

    op.create_table(
        "follow_up_reminders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("assigned_to_user_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_completed", sa.Boolean(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_follow_up_reminders_project_id", "follow_up_reminders", ["project_id"])
    op.create_index("ix_follow_up_reminders_lead_id", "follow_up_reminders", ["lead_id"])

    op.create_table(
        "campaigns",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("delivery_provider", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("from_name", sa.String(length=160), nullable=False),
        sa.Column("from_email", sa.String(length=320), nullable=False),
        sa.Column("reply_to_email", sa.String(length=320), nullable=False),
        sa.Column("physical_postal_address", sa.String(length=400), nullable=False),
        sa.Column("daily_send_limit", sa.Integer(), nullable=False),
        sa.Column("hourly_send_limit", sa.Integer(), nullable=False),
        sa.Column("approval_content_hash", sa.String(length=64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sequence_steps_json", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_campaigns_project_id", "campaigns", ["project_id"])
    op.create_index("ix_campaigns_status", "campaigns", ["status"])

    op.create_table(
        "campaign_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("campaign_id", sa.String(length=36), nullable=False),
        sa.Column("lead_id", sa.String(length=36), nullable=False),
        sa.Column("pitch_id", sa.String(length=36), nullable=True),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("recipient_email", sa.String(length=320), nullable=False),
        sa.Column("subject_line", sa.String(length=300), nullable=False),
        sa.Column("body_rendered", sa.Text(), nullable=False),
        sa.Column("unsubscribe_token", sa.String(length=256), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_message_id", sa.String(length=240), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bounced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pitch_id"], ["pitches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "lead_id", "step_number", name="uq_campaign_lead_step"),
    )
    op.create_index("ix_campaign_messages_project_id", "campaign_messages", ["project_id"])
    op.create_index("ix_campaign_messages_campaign_id", "campaign_messages", ["campaign_id"])
    op.create_index("ix_campaign_messages_lead_id", "campaign_messages", ["lead_id"])
    op.create_index("ix_campaign_messages_status", "campaign_messages", ["status"])

    op.create_table(
        "suppression_entries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("reason", sa.String(length=48), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "email", name="uq_suppression_project_email"),
    )
    op.create_index("ix_suppression_entries_project_id", "suppression_entries", ["project_id"])
    op.create_index("ix_suppression_entries_email", "suppression_entries", ["email"])

    op.create_table(
        "retention_policies",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("lead_retention_days", sa.Integer(), nullable=False),
        sa.Column("audit_retention_days", sa.Integer(), nullable=False),
        sa.Column("auto_purge_enabled", sa.Boolean(), nullable=False),
        sa.Column("dpdp_grievance_email", sa.String(length=320), nullable=False),
        sa.Column("last_purge_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id"),
    )


def downgrade() -> None:
    op.drop_table("retention_policies")
    op.drop_table("suppression_entries")
    op.drop_table("campaign_messages")
    op.drop_table("campaigns")
    op.drop_table("follow_up_reminders")
    op.drop_table("lead_notes")
    op.drop_constraint("fk_leads_assigned_to_user_id", "leads", type_="foreignkey")
    op.drop_index("ix_leads_assigned_to_user_id", table_name="leads")
    op.drop_column("leads", "assigned_to_user_id")
    op.drop_column("leads", "tags")
