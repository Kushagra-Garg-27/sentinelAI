"""
Fraud Intelligence — Deterministic Watchlist Lookup.

Performs SQL query matching case identifiers against analyst-confirmed watchlist entries
(architecture.md Section 5.3, FR-009).
This is a deterministic PostgreSQL query — NOT an AI agent (rules.md Section 5.6).
"""

import logging
import re
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry

logger = logging.getLogger("sentinel.fraud.watchlist")


async def check_watchlist(
    case: Case,
    db: AsyncSession,
) -> list[dict[str, Any]]:
    """
    Search database for any entities associated with this case (from transaction_data or text)
    that are currently on the confirmed fraud watchlist.

    Returns list of watchlist match signal dictionaries.
    """
    candidate_values: set[str] = set()

    # 1. Extract candidates from transaction_data
    if case.transaction_data and isinstance(case.transaction_data, dict):
        for val in case.transaction_data.values():
            if val and isinstance(val, str) and len(val.strip()) > 3:
                candidate_values.add(val.strip().lower())

    # 2. Extract potential candidates via simple regex from complaint/transcript
    text_content = f"{case.complaint_text or ''} {case.transcript or ''}"
    if text_content:
        # UPI IDs (e.g. user@bank)
        upi_matches = re.findall(r"[\w.-]+@[\w.-]+", text_content)
        for u in upi_matches:
            candidate_values.add(u.strip().lower())

        # Phone numbers (10 digits, optionally with +91)
        phone_matches = re.findall(r"(?:\+91[\-\s]?)?[6789]\d{9}\b", text_content)
        for p in phone_matches:
            clean_p = re.sub(r"[\-\s]", "", p)
            candidate_values.add(clean_p)

    if not candidate_values:
        return []

    # 3. Query entities table where value is in candidate_values and on_watchlist is True
    matches = []
    matched_entity_ids: set[uuid.UUID] = set()
    stmt = (
        select(Entity, WatchlistEntry)
        .outerjoin(WatchlistEntry, WatchlistEntry.entity_id == Entity.id)
        .where(Entity.on_watchlist.is_(True))
    )
    result = await db.execute(stmt)
    rows = result.all()

    for entity, wl_entry in rows:
        if entity.id in matched_entity_ids:
            continue
        ent_val_clean = entity.value.strip().lower()
        if ent_val_clean in candidate_values or any(ent_val_clean in cand for cand in candidate_values):
            matched_entity_ids.add(entity.id)
            prior_case_id_str = str(wl_entry.confirmed_by_case_id) if wl_entry and wl_entry.confirmed_by_case_id else None
            matches.append({
                "type": "watchlist_match",
                "confidence": 1.0,  # Watchlist matches are deterministic ground truth
                "excerpt": f"Matched confirmed fraud entity on watchlist: [{entity.type.upper()}] '{entity.value}'",
                "metadata": {
                    "entity_id": str(entity.id),
                    "entity_type": entity.type,
                    "entity_value": entity.value,
                    "confirmed_by_case_id": prior_case_id_str,
                    "added_at": wl_entry.added_at.isoformat() if wl_entry and wl_entry.added_at else None,
                },
            })

    if matches:
        logger.info(f"Case #{str(case.id)[:8]} matched {len(matches)} confirmed watchlist entities!")
    return matches
