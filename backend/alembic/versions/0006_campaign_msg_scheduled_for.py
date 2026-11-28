"""Add scheduled_for timestamp to campaign_messages for multi-step follow-up sequencing."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_campaign_msg_scheduled_for"
down_revision: Union[str, Sequence[str], None] = "0005_phase5_6_crm_dpdp"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = {c["name"] for c in insp.get_columns("campaign_messages")}
    if "scheduled_for" not in cols:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("campaign_messages") as batch_op:
                batch_op.add_column(sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True))
        else:
            op.add_column("campaign_messages", sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = {c["name"] for c in insp.get_columns("campaign_messages")}
    if "scheduled_for" in cols:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("campaign_messages") as batch_op:
                batch_op.drop_column("scheduled_for")
        else:
            op.drop_column("campaign_messages", "scheduled_for")
