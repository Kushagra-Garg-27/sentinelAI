"""Add audio_sha256 and primary_utr columns with indexes to cases table.

Revision ID: 004_add_duplicate_detection_columns
Revises: 003_add_case_entity_link_role
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "004_duplicate_detection"
down_revision: str | None = "003_add_case_entity_link_role"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("cases") as batch_op:
        batch_op.add_column(sa.Column("audio_sha256", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("primary_utr", sa.String(length=64), nullable=True))
        batch_op.create_index("ix_cases_audio_sha256", ["audio_sha256"], unique=False)
        batch_op.create_index("ix_cases_primary_utr", ["primary_utr"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("cases") as batch_op:
        batch_op.drop_index("ix_cases_primary_utr")
        batch_op.drop_index("ix_cases_audio_sha256")
        batch_op.drop_column("primary_utr")
        batch_op.drop_column("audio_sha256")
