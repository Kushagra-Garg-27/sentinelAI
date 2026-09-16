"""Add pipeline_metadata column to cases table.

Revision ID: 002_add_pipeline_metadata
Revises: 001_initial_schema
Create Date: 2026-09-16
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "002_add_pipeline_metadata"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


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
