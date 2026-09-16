"""
AnalystAction model — architecture.md Section 7.

Audit trail for analyst confirm/reject decisions.
Every decision is recorded and auditable (Section 5.8).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class AnalystAction(Base):
    __tablename__ = "analyst_actions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cases.id"), nullable=False
    )
    analyst_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("analysts.id"), nullable=False
    )
    action: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # confirm | reject
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    case: Mapped["Case"] = relationship(back_populates="analyst_actions")  # noqa: F821
    analyst: Mapped["Analyst"] = relationship(back_populates="actions")  # noqa: F821

    def __repr__(self) -> str:
        return f"<AnalystAction(id={self.id}, action={self.action})>"
