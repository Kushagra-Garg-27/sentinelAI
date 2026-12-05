"""
Case and Entity Pydantic schemas.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator


class EntityPublic(BaseModel):
    """Public representation of an extracted entity."""
    id: uuid.UUID
    type: str  # phone | upi | bank_account
    value: str
    on_watchlist: bool = False

    model_config = {"from_attributes": True}


class SignalItem(BaseModel):
    """Structured signal object emitted by analysis modules."""
    type: str  # authority_impersonation | urgency_fear | typology | entity_match
    confidence: float = Field(ge=0.0, le=1.0)
    excerpt: str | None = None
    source: str | None = None
    model: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CasePublic(BaseModel):
    """Public representation of a Case."""
    id: uuid.UUID
    status: str
    submitted_at: datetime
    audio_file_ref: str | None = None
    screenshot_file_ref: str | None = None
    transcript: str | None = None
    complaint_text: str | None = None
    transaction_data: dict[str, Any] | list[Any] | None = None
    signals: list[dict[str, Any]] = Field(default_factory=list)
    risk_score: int | None = None
    priority_tier: str | None = None
    explanation: str | None = None
    pipeline_metadata: dict[str, Any] | None = None
    degraded: bool = False
    partial_analysis: bool = False
    cluster_id: uuid.UUID | None = None
    duplicate: bool = False
    merged_fields: list[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def _derive_degraded_flags(self) -> "CasePublic":
        meta = self.pipeline_metadata or {}
        if isinstance(meta, dict):
            if "partial_analysis" in meta:
                self.partial_analysis = bool(meta["partial_analysis"])
            if "degraded" in meta:
                self.degraded = bool(meta["degraded"])
            if self.partial_analysis:
                self.degraded = True
        return self


class AnalystActionPublic(BaseModel):
    id: uuid.UUID
    action: str
    created_at: datetime
    analyst_name: str | None = None
    analyst_role: str | None = None

    model_config = {"from_attributes": True}


class CaseDetail(CasePublic):
    """Detailed case view including linked entities and analyst actions."""
    entities: list[EntityPublic] = Field(default_factory=list)
    actions: list[AnalystActionPublic] = Field(default_factory=list)


class CaseListResponse(BaseModel):
    """Paginated list of cases."""
    total: int
    cases: list[CasePublic]


class CaseDecisionRequest(BaseModel):
    """Analyst confirm or reject action."""
    action: str = Field(pattern="^(confirm|reject)$")


class CaseDecisionResponse(CasePublic):
    """Decision response including synchronous peer re-score and background refresh IDs."""
    rescored_case_ids: list[uuid.UUID] = Field(default_factory=list)
    explanation_refresh_pending_case_ids: list[uuid.UUID] = Field(default_factory=list)
    rescore_failed_case_ids: list[uuid.UUID] = Field(default_factory=list)
