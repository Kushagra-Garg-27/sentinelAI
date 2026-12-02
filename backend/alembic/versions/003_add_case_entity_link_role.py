"""Add role column with CHECK constraint to case_entity_links table.

Revision ID: 003_add_case_entity_link_role
Revises: 002_add_pipeline_metadata
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "003_add_case_entity_link_role"
down_revision: str | None = "002_add_pipeline_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("case_entity_links") as batch_op:
        batch_op.add_column(
            sa.Column(
                "role",
                sa.String(length=16),
                nullable=False,
                server_default="unknown",
            )
        )
        batch_op.create_check_constraint(
            "ck_case_entity_links_role",
            "role IN ('suspect', 'victim', 'unknown')",
        )


def downgrade() -> None:
    with op.batch_alter_table("case_entity_links") as batch_op:
        batch_op.drop_constraint("ck_case_entity_links_role", type_="check")
        batch_op.drop_column("role")
