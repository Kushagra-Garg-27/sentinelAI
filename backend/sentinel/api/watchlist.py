"""
Fraud Watchlist API endpoints (architecture.md Section 5.6, Section 8, FR-014).

Provides:
- GET /watchlist: List confirmed watchlist entries with entity provenance and linked case counts.
- POST /watchlist: Manually enroll an entity on the fraud watchlist (Analyst).
- DELETE /watchlist/{entity_id}: Remove an entity from the fraud watchlist (Analyst).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from sentinel.agents.graph_intelligence.entity_extractor import (
    normalize_account,
    normalize_phone,
    normalize_upi,
)
from sentinel.api.auth import get_current_analyst
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry
from sentinel.schemas.watchlist import (
    WatchlistCreateRequest,
    WatchlistEntryPublic,
    WatchlistListResponse,
)

router = APIRouter()


@router.get("", response_model=WatchlistListResponse)
async def list_watchlist_entries(
    entity_type: Annotated[str | None, Query(description="Filter by type: phone, upi, bank_account")] = None,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> WatchlistListResponse:
    """
    List all active confirmed fraudulent identifiers on the SentinelAI Watchlist.
    Accessible to Analysts.
    """
    stmt = (
        select(WatchlistEntry)
        .join(Entity, WatchlistEntry.entity_id == Entity.id)
        .options(selectinload(WatchlistEntry.entity))
        .order_by(WatchlistEntry.added_at.desc())
    )

    if entity_type:
        stmt = stmt.where(Entity.type == entity_type)

    result = await db.execute(stmt)
    entries = list(result.scalars().all())

    # Calculate linked cases count for each entity
    entry_list: list[WatchlistEntryPublic] = []
    for wl in entries:
        count_stmt = select(func.count()).select_from(CaseEntityLink).where(CaseEntityLink.entity_id == wl.entity_id)
        count_res = await db.execute(count_stmt)
        total_cases = count_res.scalar() or 0

        entry_list.append(
            WatchlistEntryPublic(
                entity_id=wl.entity_id,
                type=wl.entity.type,
                value=wl.entity.value,
                added_at=wl.added_at,
                confirmed_by_case_id=wl.confirmed_by_case_id,
                total_linked_cases=total_cases,
            )
        )

    return WatchlistListResponse(total=len(entry_list), entries=entry_list)


@router.post("", response_model=WatchlistEntryPublic, status_code=status.HTTP_201_CREATED)
async def add_watchlist_entry(
    payload: WatchlistCreateRequest,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> WatchlistEntryPublic:
    """
    Manually add an identifier to the fraud watchlist.
    Accessible to all authenticated analysts.
    """
    raw_type = payload.type.strip().lower()
    if raw_type not in ["phone", "upi", "bank_account"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid entity type '{raw_type}'. Allowed types: phone, upi, bank_account.",
        )

    # Normalize value based on type
    if raw_type == "phone":
        norm_value = normalize_phone(payload.value)
        if len(norm_value) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid phone number format '{payload.value}'.",
            )
    elif raw_type == "upi":
        norm_value = normalize_upi(payload.value)
        if "@" not in norm_value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid UPI address '{payload.value}'. Must contain '@'.",
            )
    else:
        norm_value = normalize_account(payload.value)

    # Check if entity exists
    entity_stmt = select(Entity).where(Entity.type == raw_type, Entity.value == norm_value)
    entity = (await db.execute(entity_stmt)).scalar_one_or_none()

    if not entity:
        entity = Entity(
            id=uuid.uuid4(),
            type=raw_type,
            value=norm_value,
            on_watchlist=True,
        )
        db.add(entity)
        await db.flush()
    else:
        entity.on_watchlist = True
        await db.flush()

    # Check if watchlist entry already exists
    wl_stmt = select(WatchlistEntry).where(WatchlistEntry.entity_id == entity.id)
    wl_entry = (await db.execute(wl_stmt)).scalar_one_or_none()

    if not wl_entry:
        wl_entry = WatchlistEntry(
            entity_id=entity.id,
            confirmed_by_case_id=None,
        )
        db.add(wl_entry)
        await db.flush()

    await db.commit()
    await db.refresh(wl_entry)

    # Get linked cases count
    count_stmt = select(func.count()).select_from(CaseEntityLink).where(CaseEntityLink.entity_id == entity.id)
    count_res = await db.execute(count_stmt)
    total_cases = count_res.scalar() or 0

    return WatchlistEntryPublic(
        entity_id=wl_entry.entity_id,
        type=entity.type,
        value=entity.value,
        added_at=wl_entry.added_at,
        confirmed_by_case_id=wl_entry.confirmed_by_case_id,
        total_linked_cases=total_cases,
    )


@router.delete("/{entity_id}")
async def remove_watchlist_entry(
    entity_id: uuid.UUID,
    current_analyst: Analyst = Depends(get_current_analyst),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Remove an identifier from the fraud watchlist.
    Accessible to all authenticated analysts.
    """
    wl_stmt = select(WatchlistEntry).where(WatchlistEntry.entity_id == entity_id)
    wl_entry = (await db.execute(wl_stmt)).scalar_one_or_none()

    if not wl_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Watchlist entry for entity ID {entity_id} not found.",
        )

    # Update entity on_watchlist flag
    ent_stmt = select(Entity).where(Entity.id == entity_id)
    entity = (await db.execute(ent_stmt)).scalar_one_or_none()
    if entity:
        entity.on_watchlist = False

    await db.delete(wl_entry)
    await db.commit()

    return {
        "message": "Entity successfully removed from fraud watchlist.",
        "entity_id": str(entity_id),
    }
