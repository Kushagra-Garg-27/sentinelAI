"""
Cluster model — architecture.md Section 7.

Groups related fraud cases identified by Louvain community detection.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class Cluster(Base):
    __tablename__ = "clusters"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    cases: Mapped[list["Case"]] = relationship(back_populates="cluster")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Cluster(id={self.id}, created_at={self.created_at})>"
