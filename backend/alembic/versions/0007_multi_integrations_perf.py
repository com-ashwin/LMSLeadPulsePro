"""Allow multiple IntegrationConfig profiles per provider and add query performance indexes."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_multi_integrations_perf"
down_revision: Union[str, Sequence[str], None] = "0006_campaign_msg_scheduled_for"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    ic_cols = {c["name"] for c in insp.get_columns("integration_configs")}
    ic_uniques = {u.get("name") for u in insp.get_unique_constraints("integration_configs")}
    ic_indexes = {idx.get("name") for idx in insp.get_indexes("integration_configs")}

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("integration_configs") as batch_op:
            if "uq_project_provider" in ic_uniques:
                batch_op.drop_constraint("uq_project_provider", type_="unique")
            if "is_default" not in ic_cols:
                batch_op.add_column(
                    sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false())
                )
    else:
        if "uq_project_provider" in ic_uniques:
            op.drop_constraint("uq_project_provider", "integration_configs", type_="unique")
        if "is_default" not in ic_cols:
            op.add_column(
                "integration_configs",
                sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            )

    if "ix_integration_project_provider" not in ic_indexes:
        op.create_index("ix_integration_project_provider", "integration_configs", ["project_id", "provider"])

    # Performance composite indexes for rapid page loads on NeonDB PostgreSQL & SQLite
    perf_indexes = [
        ("website_analyses", "ix_website_analyses_project_created", ["project_id", "created_at"]),
        ("icps", "ix_icps_project_version", ["project_id", "version"]),
        ("discovery_runs", "ix_discovery_runs_project_created", ["project_id", "created_at"]),
    ]
    for table, idx_name, cols in perf_indexes:
        existing = {idx.get("name") for idx in insp.get_indexes(table)}
        if idx_name not in existing:
            op.create_index(idx_name, table, cols)


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    for table, idx_name in [
        ("discovery_runs", "ix_discovery_runs_project_created"),
        ("icps", "ix_icps_project_version"),
        ("website_analyses", "ix_website_analyses_project_created"),
        ("integration_configs", "ix_integration_project_provider"),
    ]:
        existing = {idx.get("name") for idx in insp.get_indexes(table)}
        if idx_name in existing:
            op.drop_index(idx_name, table_name=table)

    ic_cols = {c["name"] for c in insp.get_columns("integration_configs")}
    if "is_default" in ic_cols:
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("integration_configs") as batch_op:
                batch_op.drop_column("is_default")
        else:
            op.drop_column("integration_configs", "is_default")
