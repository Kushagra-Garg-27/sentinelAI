"""Add pipeline_metadata column to cases table.

Revision ID: 002_add_pipeline_metadata
Revises: 001_initial_schema
Create Date: 2026-09-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "002_add_pipeline_metadata"
down_revision: str | None = "001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "cases",
        sa.Column(
            "pipeline_metadata",
            sa.JSON().with_variant(JSONB(), "postgresql"),
            nullable=True,
            server_default="{}",
        ),
    )


def downgrade() -> None:
    op.drop_column("cases", "pipeline_metadata")
