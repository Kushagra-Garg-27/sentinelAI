"""
SentinelAI — Fraud Pattern Fingerprint API Endpoints.

Provides behavioral feature vectors, radar chart metrics, Modus Operandi tags,
and cross-case behavioral similarity detection.
"""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.fraud_intelligence.fingerprint import generate_case_fingerprint
from sentinel.api.auth import get_current_analyst
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.services.case_service import get_case_by_id

logger = logging.getLogger("sentinel.api.fingerprints")
router = APIRouter()


@router.get("/cases/{case_id}/fingerprint")
async def get_case_fingerprint(
    case_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Retrieve behavioral feature vector, radar dimensions, Modus Operandi pattern hash,
    and top behavioral lookalike cases across the database.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    fingerprint = await generate_case_fingerprint(case, db=db)
    return fingerprint
