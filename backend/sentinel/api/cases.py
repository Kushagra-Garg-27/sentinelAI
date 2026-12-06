"""
Case management and evidence submission endpoints.

Implements POST /cases, GET /cases, GET /cases/:id, GET /cases/:id/graph,
and POST /cases/:id/decision (architecture.md Section 8).
"""

import logging
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from sentinel.agents.graph_intelligence.graph_builder import compute_clusters_and_cross_links
from sentinel.api.auth import get_current_analyst
from sentinel.config import get_settings
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.models.analyst_action import AnalystAction
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.watchlist_entry import WatchlistEntry
from sentinel.schemas.case import (
    AnalystActionPublic,
    CaseDecisionRequest,
    CaseDecisionResponse,
    CaseDetail,
    CaseListResponse,
    CasePublic,
    EntityPublic,
)
from sentinel.services.analysis_service import (
    _in_flight_case_ids,
    analyze_case,
    rescore_peer_case_deterministic,
    schedule_background_analysis,
    schedule_background_explanation_refresh,
)
from sentinel.services.case_service import get_case_by_id, ingest_or_merge_case, list_cases

logger = logging.getLogger("sentinel.api.cases")
router = APIRouter()



@router.post("", response_model=CasePublic, status_code=status.HTTP_201_CREATED)
async def submit_case(
    response: Response,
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
    Duplicate audio_sha256 or primary_utr merges into the existing case with HTTP 200.
    """
    case, is_duplicate, merged_fields = await ingest_or_merge_case(
        db=db,
        complaint_text=complaint_text,
        transaction_data=transaction_data,
        audio_file=audio_file,
        screenshot_file=screenshot_file,
    )
    if is_duplicate:
        response.status_code = status.HTTP_200_OK
    payload = CasePublic.model_validate(case).model_dump()
    payload["duplicate"] = is_duplicate
    payload["merged_fields"] = merged_fields
    return CasePublic(**payload)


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


async def _write_watchlist_entries(
    db: AsyncSession,
    case: Case,
) -> list[uuid.UUID]:
    """Promote all entities linked to a confirmed case onto the watchlist within the current transaction."""
    watchlisted_entity_ids: list[uuid.UUID] = []
    if case.entity_links:
        for link in case.entity_links:
            if link.entity:
                link.entity.on_watchlist = True
                watchlisted_entity_ids.append(link.entity.id)
                stmt = select(WatchlistEntry).where(
                    WatchlistEntry.entity_id == link.entity.id
                )
                existing_entry = (await db.execute(stmt)).scalar_one_or_none()
                if not existing_entry:
                    db.add(
                        WatchlistEntry(
                            entity_id=link.entity.id,
                            confirmed_by_case_id=case.id,
                        )
                    )
    await db.flush()
    return watchlisted_entity_ids


@router.post("/{case_id}/decision", response_model=CaseDecisionResponse)
async def submit_case_decision(
    case_id: uuid.UUID,
    decision: CaseDecisionRequest,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CaseDecisionResponse:
    """
    Confirm or reject an alert atomically under row-level locking.
    Returns HTTP 409 Conflict if already confirmed or rejected.
    If confirmed, all linked entities are added/reinforced on the fraud watchlist in Transaction 1,
    the lock is released immediately, connected peers are deterministically re-scored without LLM calls,
    and LLM explanation refreshes are scheduled in the background.
    """
    stmt = (
        select(Case)
        .options(
            selectinload(Case.entity_links).selectinload(CaseEntityLink.entity),
            selectinload(Case.analyst_actions).selectinload(AnalystAction.analyst),
        )
        .where(Case.id == case_id)
        .with_for_update()
    )
    case = (await db.execute(stmt)).scalar_one_or_none()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    if case.status in ("confirmed", "rejected", "closed"):
        latest_action = (
            max(case.analyst_actions, key=lambda a: a.created_at)
            if case.analyst_actions
            else None
        )
        decided_by = (
            latest_action.analyst.name
            if latest_action and latest_action.analyst
            else None
        )
        decided_at = (
            latest_action.created_at.isoformat()
            if latest_action and latest_action.created_at
            else None
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": f"Case is already '{case.status}' and cannot be modified.",
                "existing_outcome": case.status,
                "decided_by": decided_by,
                "decided_at": decided_at,
            },
        )

    watchlisted_entity_ids: list[uuid.UUID] = []
    try:
        action_record = AnalystAction(
            case_id=case.id,
            analyst_id=current_analyst.id,
            action=decision.action,
        )
        db.add(action_record)

        if decision.action == "confirm":
            case.status = "confirmed"
            watchlisted_entity_ids = await _write_watchlist_entries(db, case)
        else:
            case.status = "rejected"

        await db.commit()
        await db.refresh(case)
    except Exception:
        await db.rollback()
        raise

    rescored_case_ids: list[uuid.UUID] = []
    pending_refresh_ids: list[uuid.UUID] = []
    rescore_failed_case_ids: list[uuid.UUID] = []

    # Trigger deterministic re-scoring of connected cases in the graph (PRD Section 25, FR-014)
    if decision.action == "confirm" and watchlisted_entity_ids:
        connected_case_stmt = (
            select(CaseEntityLink.case_id)
            .where(
                CaseEntityLink.entity_id.in_(watchlisted_entity_ids),
                CaseEntityLink.case_id != case.id,
            )
            .distinct()
        )
        connected_case_ids = list((await db.execute(connected_case_stmt)).scalars().all())
        for conn_id in connected_case_ids:
            try:
                conn_case = await get_case_by_id(db, conn_id)
                if conn_case and conn_case.status not in ["closed", "rejected"]:
                    logger.info(
                        "Deterministically re-scoring connected case #%s after watchlist update.",
                        str(conn_id)[:8],
                    )
                    _, needs_refresh = await rescore_peer_case_deterministic(conn_id, db)
                    rescored_case_ids.append(conn_id)
                    if needs_refresh:
                        pending_refresh_ids.append(conn_id)
            except Exception as exc:  # noqa: BLE001 - isolate peer re-score failure from committed decision
                await db.rollback()
                rescore_failed_case_ids.append(conn_id)
                logger.warning(
                    "Failed to re-score connected case #%s: %s",
                    str(conn_id)[:8],
                    type(exc).__name__,
                )

        if pending_refresh_ids:
            async_bind = getattr(db, "bind", None)
            session_factory = (
                async_sessionmaker(async_bind, class_=AsyncSession, expire_on_commit=False)
                if isinstance(async_bind, AsyncEngine)
                else None
            )
            schedule_background_explanation_refresh(
                pending_refresh_ids,
                session_factory=session_factory,
            )

        await db.refresh(case)

    base = CasePublic.model_validate(case).model_dump()
    return CaseDecisionResponse(
        **base,
        rescored_case_ids=rescored_case_ids,
        explanation_refresh_pending_case_ids=pending_refresh_ids,
        rescore_failed_case_ids=rescore_failed_case_ids,
    )


@router.post("/{case_id}/analyze", response_model=CaseDetail)
async def analyze_case_endpoint(
    case_id: uuid.UUID,
    background: bool = Query(default=False),
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> CaseDetail | JSONResponse:
    """
    Run Voice, Fraud, Graph Intelligence and Threat Fusion on a submitted case.
    When background=true, marks status='processing', launches async task, and returns 202.
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    if case_id in _in_flight_case_ids:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="already_processing",
        )

    if background:
        _in_flight_case_ids.add(case_id)
        case.status = "processing"
        await db.commit()

        async_bind = getattr(db, "bind", None)
        session_factory = (
            async_sessionmaker(async_bind, class_=AsyncSession, expire_on_commit=False)
            if isinstance(async_bind, AsyncEngine)
            else None
        )
        schedule_background_analysis(case_id, session_factory=session_factory)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={"id": str(case.id), "status": "processing"},
        )

    _in_flight_case_ids.add(case_id)
    try:
        case = await analyze_case(case_id, db)
    finally:
        _in_flight_case_ids.discard(case_id)

    refreshed = await get_case_by_id(db, case_id)
    if refreshed is not None:
        case = refreshed

    entities = []
    if case.entity_links:
        for link in case.entity_links:
            if link.entity:
                entities.append(EntityPublic.model_validate(link.entity))

    case_data = CasePublic.model_validate(case).model_dump()
    return CaseDetail(**case_data, entities=entities)


@router.get("/{case_id}/evidence/{file_kind}")
async def download_case_evidence(
    case_id: uuid.UUID,
    file_kind: str,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """
    Serve an uploaded audio or screenshot evidence file safely for an authenticated analyst.
    Restricts file resolution strictly within configured upload_dir.
    """
    if file_kind not in {"audio", "screenshot"}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unsupported evidence type.",
        )

    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    raw_ref = case.audio_file_ref if file_kind == "audio" else case.screenshot_file_ref
    if not raw_ref:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {file_kind} attachment found for this case.",
        )

    upload_root = get_settings().upload_path.resolve()
    candidate = Path(raw_ref)
    if not candidate.is_absolute():
        candidate = (Path.cwd() / candidate)
    resolved = candidate.resolve()

    try:
        resolved.relative_to(upload_root)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Evidence path is outside configured upload storage.",
        )

    if not resolved.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence file is not available on disk.",
        )

    return FileResponse(path=resolved, filename=resolved.name)
