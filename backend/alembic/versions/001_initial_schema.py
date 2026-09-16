"""Initial schema — architecture.md Section 7.

Revision ID: 001_initial_schema
Revises: None
Create Date: 2026-09-11

Creates all 7 core tables defined in the finalized architecture:
- analysts (with password_hash and email additions for auth)
- clusters
- cases
- entities
- case_entity_links
- watchlist_entries
- analyst_actions
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID, JSONB, TIMESTAMP

# revision identifiers
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── analysts ──────────────────────────────────────────
    op.create_table(
        "analysts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False, server_default="analyst"),
    )

    # ── clusters ──────────────────────────────────────────
    op.create_table(
        "clusters",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── cases ─────────────────────────────────────────────
    op.create_table(
        "cases",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("status", sa.Text(), nullable=False, server_default="submitted"),
        sa.Column("submitted_at", TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("audio_file_ref", sa.Text(), nullable=True),
        sa.Column("screenshot_file_ref", sa.Text(), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("complaint_text", sa.Text(), nullable=True),
        sa.Column("transaction_data", JSONB(), nullable=True),
        sa.Column("signals", JSONB(), nullable=False, server_default="[]"),
        sa.Column("risk_score", sa.Integer(), nullable=True),
        sa.Column("priority_tier", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("cluster_id", UUID(as_uuid=True), sa.ForeignKey("clusters.id"), nullable=True),
    )

    # ── entities ──────────────────────────────────────────
    op.create_table(
        "entities",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("first_seen_case_id", UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=True),
        sa.Column("on_watchlist", sa.Boolean(), nullable=False, server_default="false"),
        sa.UniqueConstraint("type", "value", name="uq_entity_type_value"),
    )

    # ── case_entity_links ─────────────────────────────────
    op.create_table(
        "case_entity_links",
        sa.Column("case_id", UUID(as_uuid=True), sa.ForeignKey("cases.id"), primary_key=True),
        sa.Column("entity_id", UUID(as_uuid=True), sa.ForeignKey("entities.id"), primary_key=True),
    )

    # ── watchlist_entries ─────────────────────────────────
    op.create_table(
        "watchlist_entries",
        sa.Column("entity_id", UUID(as_uuid=True), sa.ForeignKey("entities.id"), primary_key=True),
        sa.Column("confirmed_by_case_id", UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=True),
        sa.Column("added_at", TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── analyst_actions ───────────────────────────────────
    op.create_table(
        "analyst_actions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("case_id", UUID(as_uuid=True), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("analyst_id", UUID(as_uuid=True), sa.ForeignKey("analysts.id"), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("created_at", TIMESTAMP(timezone=True), nullable=False, server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("analyst_actions")
    op.drop_table("watchlist_entries")
    op.drop_table("case_entity_links")
    op.drop_table("entities")
    op.drop_table("cases")
    op.drop_table("clusters")
    op.drop_table("analysts")
