"""
Analyst model — architecture.md Section 7.

Represents system users (analyst).
password_hash and email are minimal additions required by POST /auth/login (Section 8).
"""

import uuid

from sqlalchemy import String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sentinel.database import Base


class Analyst(Base):
    __tablename__ = "analysts"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(
        Text, nullable=False, default="analyst"
    )  # analyst

    # Relationships
    actions: Mapped[list["AnalystAction"]] = relationship(  # noqa: F821
        back_populates="analyst"
    )

    def __repr__(self) -> str:
        return f"<Analyst(id={self.id}, name={self.name}, role={self.role})>"
