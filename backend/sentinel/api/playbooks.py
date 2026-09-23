"""
SentinelAI — Investigation Playbooks API Endpoints.

Provides typology SOP retrieval, checklist step management, and
statutory notice generation.
"""

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.api.auth import get_current_analyst
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.playbooks.catalog import PLAYBOOK_CATALOG
from sentinel.playbooks.service import get_playbook_for_case, toggle_playbook_step
from sentinel.services.case_service import get_case_by_id

logger = logging.getLogger("sentinel.api.playbooks")
router = APIRouter()


class ToggleStepRequest(BaseModel):
    step_id: str = Field(..., min_length=1, description="ID of the playbook action or checklist item to toggle")


@router.get("/cases/{case_id}/playbook")
async def get_case_playbook(
    case_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Retrieve the tailored investigation playbook for a case, including
    statutory references, action progress, and formatted legal notices.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    return get_playbook_for_case(case)


@router.post("/cases/{case_id}/playbook/toggle-step")
async def toggle_step(
    case_id: uuid.UUID,
    payload: ToggleStepRequest,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    Toggle an investigation action or evidence checklist item for a case.
    Persists progress to case metadata.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    updated_playbook = await toggle_playbook_step(case, payload.step_id, db)
    return updated_playbook


@router.get("/playbooks")
async def list_playbooks(
    current_analyst: Analyst = Depends(get_current_analyst),
) -> dict[str, Any]:
    """
    List all standard operating procedures and investigation playbooks
    in the SentinelAI catalog.
    """
    return {
        "total": len(PLAYBOOK_CATALOG),
        "playbooks": list(PLAYBOOK_CATALOG.values()),
    }
