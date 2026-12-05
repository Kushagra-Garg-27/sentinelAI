"""
Pydantic schemas for Fraud Watchlist API.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WatchlistEntryPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entity_id: uuid.UUID
    type: str
    value: str
    added_at: datetime
    confirmed_by_case_id: uuid.UUID | None = None
    total_linked_cases: int = 0


class WatchlistCreateRequest(BaseModel):
    type: str = Field(..., description="phone | upi | bank_account")
    value: str = Field(..., description="Identifier value (e.g. 9810011223, scam@ybl)")
    notes: str | None = None


class WatchlistListResponse(BaseModel):
    total: int
    entries: list[WatchlistEntryPublic]
