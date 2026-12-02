"""
Fraud Intelligence — Deterministic Watchlist Lookup.

Performs exact SQL JOIN query matching case-linked entities against analyst-confirmed
watchlist entries (architecture.md Section 5.3, FR-009).
This is a deterministic SQL query — NOT an AI agent (rules.md Section 5.6).
"""

import logging
import uuid
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence.entity_extractor import extract_entities_from_case
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry

logger = logging.getLogger("sentinel.fraud.watchlist")


async def check_watchlist(
    case: Case,
    db: AsyncSession,
) -> list[dict[str, Any]]:
    """
    Search database for any entities linked to this case that are currently on
    the confirmed fraud watchlist using exact (type, value) SQL equality.

    Returns list of watchlist match signal dictionaries.
    """
    state_info = sa_inspect(case)
    if state_info.transient:
        # Standalone unsaved unit-test Case: extract normalized pairs and run exact SQL equality
        extracted = extract_entities_from_case(
            complaint_text=case.complaint_text,
            transcript=case.transcript,
            transaction_data=case.transaction_data,
        )
        if not extracted:
            return []
        stmt = (
            select(Entity, WatchlistEntry)
            .join(WatchlistEntry, WatchlistEntry.entity_id == Entity.id)
            .where(
                or_(
                    *[
                        and_(Entity.type == item["type"], Entity.value == item["value"])
                        for item in extracted
                    ]
                )
            )
            .order_by(Entity.type, Entity.value)
        )
    else:
        # Pipeline path: entity_extraction has populated case_entity_links for case.id
        stmt = (
            select(Entity, WatchlistEntry)
            .join(CaseEntityLink, CaseEntityLink.entity_id == Entity.id)
            .join(WatchlistEntry, WatchlistEntry.entity_id == Entity.id)
            .where(CaseEntityLink.case_id == case.id)
            .order_by(Entity.type, Entity.value)
        )

    rows = (await db.execute(stmt)).all()
    if not rows:
        return []

    matches: list[dict[str, Any]] = []
    matched_entity_ids: set[uuid.UUID] = set()

    for entity, wl_entry in rows:
        if entity.id in matched_entity_ids:
            continue
        matched_entity_ids.add(entity.id)

        prior_stmt = (
            select(CaseEntityLink.case_id)
            .where(
                CaseEntityLink.entity_id == entity.id,
                CaseEntityLink.case_id != case.id,
            )
            .distinct()
        )
        linked_prior_ids = (await db.execute(prior_stmt)).scalars().all()

        prior_case_ids: list[str] = []
        seen_ids: set[str] = set()
        confirmed_by_str = (
            str(wl_entry.confirmed_by_case_id)
            if wl_entry.confirmed_by_case_id and wl_entry.confirmed_by_case_id != case.id
            else None
        )
        if confirmed_by_str:
            prior_case_ids.append(confirmed_by_str)
            seen_ids.add(confirmed_by_str)
        for cid in sorted(str(c) for c in linked_prior_ids):
            if cid not in seen_ids:
                prior_case_ids.append(cid)
                seen_ids.add(cid)

        matches.append({
            "type": "watchlist_match",
            "confidence": 1.0,  # Watchlist matches are deterministic ground truth
            "excerpt": f"Matched confirmed fraud entity on watchlist: [{entity.type.upper()}] '{entity.value}'",
            "source": "deterministic",
            "model": None,
            "metadata": {
                "entity_id": str(entity.id),
                "entity_type": entity.type,
                "entity_value": entity.value,
                "entity": entity.value,
                "confirmed_by_case_id": confirmed_by_str,
                "prior_case_id": confirmed_by_str or (prior_case_ids[0] if prior_case_ids else None),
                "prior_case_ids": prior_case_ids,
                "prior_cases_count": len(prior_case_ids),
                "added_at": wl_entry.added_at.isoformat() if wl_entry.added_at else None,
            },
        })

    if matches:
        logger.info("Case #%s matched %d confirmed watchlist entities.", str(case.id)[:8], len(matches))
    return matches
