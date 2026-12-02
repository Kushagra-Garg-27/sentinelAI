"""
CaseEntityLink model — architecture.md Section 7.

Many-to-many junction between cases and entities.
"""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class CaseEntityLink(Base):
    __tablename__ = "case_entity_links"

    case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("cases.id"), primary_key=True
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("entities.id"), primary_key=True
    )
    role: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="unknown",
        server_default="unknown",
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('suspect', 'victim', 'unknown')",
            name="ck_case_entity_links_role",
        ),
    )

    # Relationships
    case: Mapped["Case"] = relationship(back_populates="entity_links")  # noqa: F821
    entity: Mapped["Entity"] = relationship(back_populates="case_links")  # noqa: F821

    def __repr__(self) -> str:
        return f"<CaseEntityLink(case_id={self.case_id}, entity_id={self.entity_id}, role={self.role})>"
