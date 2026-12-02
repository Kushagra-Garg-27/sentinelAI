"""
Case model — architecture.md Section 7.

Central record for submitted evidence and analysis results.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="submitted"
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # ── Evidence fields ───────────────────────────────────
    audio_file_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    screenshot_file_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    complaint_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_utr: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    transaction_data: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )

    # ── Analysis results ──────────────────────────────────
    signals: Mapped[list] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
        server_default="[]",
    )
    risk_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority_tier: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    pipeline_metadata: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
        default=dict,
        server_default="{}",
    )

    # ── Cluster relationship ──────────────────────────────
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("clusters.id"), nullable=True
    )

    # Relationships
    cluster: Mapped["Cluster | None"] = relationship(back_populates="cases")  # noqa: F821
    entity_links: Mapped[list["CaseEntityLink"]] = relationship(  # noqa: F821
        back_populates="case"
    )
    analyst_actions: Mapped[list["AnalystAction"]] = relationship(  # noqa: F821
        back_populates="case"
    )

    def __repr__(self) -> str:
        return f"<Case(id={self.id}, status={self.status})>"
