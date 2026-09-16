"""
WatchlistEntry model — architecture.md Section 7.

Analyst-confirmed fraud entities. Entries are created through the
human-in-the-loop feedback loop (POST /cases/:id/decision → confirm).

The watchlist is a cross-cutting PostgreSQL capability, not an AI agent (Section 5.6).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class WatchlistEntry(Base):
    __tablename__ = "watchlist_entries"

    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("entities.id"), primary_key=True
    )
    confirmed_by_case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("cases.id"), nullable=True
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    entity: Mapped["Entity"] = relationship(back_populates="watchlist_entry")  # noqa: F821
    confirmed_by_case: Mapped["Case | None"] = relationship()  # noqa: F821

    def __repr__(self) -> str:
        return f"<WatchlistEntry(entity_id={self.entity_id}, added_at={self.added_at})>"
