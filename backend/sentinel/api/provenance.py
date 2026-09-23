"""
SentinelAI — Evidence Provenance API Endpoints.

Provides algorithmic lineage, chain-of-custody logs, and step-by-step
intelligence accumulation timelines.
"""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.api.auth import get_current_analyst
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.services.case_service import get_case_by_id
from sentinel.services.provenance_service import generate_provenance_timeline

logger = logging.getLogger("sentinel.api.provenance")
router = APIRouter()


@router.get("/cases/{case_id}/provenance")
async def get_case_provenance(
    case_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Retrieve the complete evidence provenance timeline and score buildup
    lineage for a case.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    timeline = generate_provenance_timeline(case)
    return timeline
