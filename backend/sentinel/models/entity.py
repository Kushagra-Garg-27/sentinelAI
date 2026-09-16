"""
Entity model — architecture.md Section 7.

Extracted identifiers: phone numbers, UPI IDs, bank/account identifiers.
Entity types are constrained to: phone | upi | bank_account (Section 5.4).
"""

import uuid

from sqlalchemy import Boolean, ForeignKey, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class Entity(Base):
    __tablename__ = "entities"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    type: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # phone | upi | bank_account
    value: Mapped[str] = mapped_column(Text, nullable=False)
    first_seen_case_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("cases.id"), nullable=True
    )
    on_watchlist: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    # Table-level unique constraint
    __table_args__ = (
        UniqueConstraint("type", "value", name="uq_entity_type_value"),
    )

    # Relationships
    first_seen_case: Mapped["Case | None"] = relationship()  # noqa: F821
    case_links: Mapped[list["CaseEntityLink"]] = relationship(  # noqa: F821
        back_populates="entity"
    )
    watchlist_entry: Mapped["WatchlistEntry | None"] = relationship(  # noqa: F821
        back_populates="entity", uselist=False
    )

    def __repr__(self) -> str:
        return f"<Entity(id={self.id}, type={self.type}, value={self.value})>"
