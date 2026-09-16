"""
Case management and evidence submission endpoints.

Implements POST /cases, GET /cases, GET /cases/:id, GET /cases/:id/graph,
and POST /cases/:id/decision (architecture.md Section 8).
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence.graph_builder import compute_clusters_and_cross_links
from sentinel.api.auth import get_current_analyst, require_role
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.models.analyst_action import AnalystAction
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.watchlist_entry import WatchlistEntry
from sentinel.schemas.case import (
    AnalystActionPublic,
    CaseDecisionRequest,
    CaseDetail,
    CaseListResponse,
    CasePublic,
    EntityPublic,
)
from sentinel.services.analysis_service import analyze_case
from sentinel.services.case_service import get_case_by_id, ingest_case, list_cases

logger = logging.getLogger("sentinel.api.cases")
router = APIRouter()



@router.post("", response_model=CasePublic, status_code=status.HTTP_201_CREATED)
async def submit_case(
    complaint_text: Annotated[str | None, Form()] = None,
    transaction_data: Annotated[str | None, Form()] = None,
    audio_file: UploadFile | None = None,
    screenshot_file: UploadFile | None = None,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CasePublic:
    """
    Submit raw evidence for ingestion and normalization into a Case row.
    Accepts complaint text, transaction fields, audio recording, or screenshot image.
    """
    case = await ingest_case(
        db=db,
        complaint_text=complaint_text,
        transaction_data=transaction_data,
        audio_file=audio_file,
        screenshot_file=screenshot_file,
    )
    return CasePublic.model_validate(case)


@router.get("", response_model=CaseListResponse)
async def get_cases(
    status: Annotated[str | None, Query(description="Filter by case status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CaseListResponse:
    """
    List cases sorted by priority tier and risk score, filterable by status.
    """
    cases, total = await list_cases(db, status_filter=status, limit=limit, offset=offset)
    return CaseListResponse(
        total=total,
        cases=[CasePublic.model_validate(c) for c in cases],
    )


@router.get("/{case_id}", response_model=CaseDetail)
async def get_case(
    case_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CaseDetail:
    """
    Retrieve full case details: evidence, signals, score, explanation, linked entities, and audit history.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    # Extract linked entities
    entities = []
    if case.entity_links:
        for link in case.entity_links:
            if link.entity:
                entities.append(EntityPublic.model_validate(link.entity))

    # Extract analyst actions
    actions = []
    if case.analyst_actions:
        for act in case.analyst_actions:
            actions.append(
                AnalystActionPublic(
                    id=act.id,
                    action=act.action,
                    created_at=act.created_at,
                    analyst_name=act.analyst.name if act.analyst else None,
                    analyst_role=act.analyst.role if act.analyst else None,
                )
            )

    case_data = CasePublic.model_validate(case).model_dump()
    return CaseDetail(**case_data, entities=entities, actions=actions)


@router.get("/{case_id}/graph")
async def get_case_graph(
    case_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Linked cases, shared entities, and Louvain cluster topology for graph visualization.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    _, _, topology = await compute_clusters_and_cross_links(case, db)
    if not topology.get("nodes"):
        topology = {
            "case_id": str(case.id),
            "cluster_id": str(case.cluster_id) if case.cluster_id else None,
            "cluster_size": 1,
            "nodes": [
                {
                    "id": str(case.id),
                    "type": "case",
                    "label": f"Case #{str(case.id)[:8]}",
                    "is_current": True,
                    "status": case.status,
                }
            ],
            "edges": [],
        }
    return topology


@router.post("/{case_id}/decision", response_model=CasePublic)
async def submit_case_decision(
    case_id: uuid.UUID,
    decision: CaseDecisionRequest,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CasePublic:
    """
    Confirm or reject an alert.
    If confirmed, all linked entities are added/reinforced on the fraud watchlist.
    Records analyst action audit record.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    if case.status in ["closed", "confirmed", "rejected"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case is already in '{case.status}' status and cannot be modified.",
        )

    # Record analyst action audit record
    action_record = AnalystAction(
        case_id=case.id,
        analyst_id=current_analyst.id,
        action=decision.action,
    )
    db.add(action_record)

    # Update case status
    if decision.action == "confirm":
        case.status = "confirmed"
        watchlisted_entity_ids = []
        # Add linked entities to watchlist
        if case.entity_links:
            for link in case.entity_links:
                if link.entity:
                    link.entity.on_watchlist = True
                    watchlisted_entity_ids.append(link.entity.id)
                    # Check if watchlist entry already exists
                    stmt = select(WatchlistEntry).where(WatchlistEntry.entity_id == link.entity.id)
                    existing_entry = (await db.execute(stmt)).scalar_one_or_none()
                    if not existing_entry:
                        wl_entry = WatchlistEntry(
                            entity_id=link.entity.id,
                            confirmed_by_case_id=case.id,
                        )
                        db.add(wl_entry)

        await db.commit()
        await db.refresh(case)

        # Trigger re-scoring of connected cases in the graph (PRD Section 25, FR-014)
        if watchlisted_entity_ids:
            connected_case_stmt = (
                select(CaseEntityLink.case_id)
                .where(
                    CaseEntityLink.entity_id.in_(watchlisted_entity_ids),
                    CaseEntityLink.case_id != case.id,
                )
                .distinct()
            )
            connected_case_ids = (await db.execute(connected_case_stmt)).scalars().all()
            for conn_id in connected_case_ids:
                conn_case = await get_case_by_id(db, conn_id)
                if conn_case and conn_case.status not in ["closed", "rejected"]:
                    try:
                        logger.info(f"Re-scoring connected case #{str(conn_id)[:8]} due to confirmed watchlist update.")
                        await analyze_case(conn_id, db)
                    except Exception as e:
                        logger.warning(f"Failed to re-score connected case #{str(conn_id)[:8]}: {e}")

        await db.commit()
        await db.refresh(case)
        return CasePublic.model_validate(case)
    else:
        case.status = "rejected"
        await db.commit()
        await db.refresh(case)
        return CasePublic.model_validate(case)


@router.post("/{case_id}/analyze", response_model=CaseDetail)
async def analyze_case_endpoint(
    case_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CaseDetail:
    """
    Run Voice and Fraud Intelligence analysis on a submitted case.
    Emits structured signals for authority impersonation, urgency/fear, and typology.
    """
    case = await analyze_case(case_id, db)
    entities = []
    if case.entity_links:
        for link in case.entity_links:
            if link.entity:
                entities.append(EntityPublic.model_validate(link.entity))

    case_data = CasePublic.model_validate(case).model_dump()
    return CaseDetail(**case_data, entities=entities)
