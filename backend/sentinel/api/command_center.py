"""
Command Center endpoint — unified data feed for the analyst homepage.

Returns the global syndicate network, priority cases, activity feed,
delta-since-last-visit stats, entity hotspots, and triage pipeline in one call.
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, case as sql_case
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from sentinel.api.auth import get_current_analyst
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.cluster import Cluster
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry
from sentinel.utils.signals import deduplicate_signals

logger = logging.getLogger("sentinel.api.command_center")
router = APIRouter(prefix="/command-center", tags=["Command Center"])


async def _build_global_network(db: AsyncSession) -> dict[str, Any]:
    """Build the full global entity graph topology across all cases."""
    # Fetch all links with eager-loaded entities
    links_result = await db.execute(
        select(CaseEntityLink).options(selectinload(CaseEntityLink.entity))
    )
    all_links = list(links_result.scalars().all())

    if not all_links:
        return {"nodes": [], "edges": [], "cluster_count": 0}

    # Fetch all cases for status/risk info
    cases_result = await db.execute(select(Case))
    all_cases = {str(c.id): c for c in cases_result.scalars().all()}

    nodes_map: dict[str, dict] = {}
    edges: list[dict] = []
    cluster_ids: set[str] = set()

    for link in all_links:
        case_id_str = str(link.case_id)
        entity_id_str = str(link.entity_id)
        entity_node_id = f"entity_{entity_id_str}"

        # Add case node
        if case_id_str not in nodes_map:
            case_obj = all_cases.get(case_id_str)
            cluster_id = str(case_obj.cluster_id) if case_obj and case_obj.cluster_id else None
            if cluster_id:
                cluster_ids.add(cluster_id)
            nodes_map[case_id_str] = {
                "id": case_id_str,
                "type": "case",
                "label": f"Case #{case_id_str[:8]}",
                "status": case_obj.status if case_obj else "unknown",
                "risk_score": case_obj.risk_score if case_obj else None,
                "priority_tier": case_obj.priority_tier if case_obj else None,
                "cluster_id": cluster_id,
            }

        # Add entity node
        if entity_node_id not in nodes_map and link.entity:
            ent = link.entity
            nodes_map[entity_node_id] = {
                "id": entity_node_id,
                "type": ent.type,
                "label": f"{ent.type.upper()}: {ent.value}",
                "value": ent.value,
                "on_watchlist": ent.on_watchlist,
                "entity_type": ent.type,
            }

        # Add edge
        edges.append({
            "source": case_id_str,
            "target": entity_node_id,
            "relation": "references",
        })

    return {
        "nodes": list(nodes_map.values()),
        "edges": edges,
        "cluster_count": len(cluster_ids),
    }


async def _get_priority_cases(db: AsyncSession, limit: int = 3) -> list[dict[str, Any]]:
    """Fetch highest-risk submitted cases with signals for priority investigation."""
    stmt = (
        select(Case)
        .where(Case.status == "submitted", Case.risk_score.isnot(None))
        .order_by(Case.risk_score.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    cases = list(result.scalars().all())

    priority_cases = []
    for c in cases:
        # Extract the top signals for "why is this dangerous"
        signal_reasons: list[dict[str, str]] = []
        seen_reasons: set[str] = set()
        clean_signals = deduplicate_signals(c.signals)
        if clean_signals:
            for sig in clean_signals:
                if isinstance(sig, dict):
                    sig_type = sig.get("type", "")
                    excerpt = sig.get("excerpt", "")
                    confidence = sig.get("confidence", 0)
                    label = _signal_type_to_label(sig_type)
                    reason_key = f"{sig_type}:{label}"
                    if label and reason_key not in seen_reasons:
                        seen_reasons.add(reason_key)
                        signal_reasons.append({
                            "type": sig_type,
                            "label": label,
                            "confidence": confidence,
                            "excerpt": excerpt[:120] if excerpt else "",
                        })

        priority_cases.append({
            "id": str(c.id),
            "risk_score": c.risk_score,
            "priority_tier": c.priority_tier,
            "status": c.status,
            "cluster_id": str(c.cluster_id) if c.cluster_id else None,
            "complaint_preview": (
                (c.complaint_text[:120] + "...") if c.complaint_text and len(c.complaint_text) > 120
                else c.complaint_text
            ),
            "signal_reasons": signal_reasons[:5],
            "submitted_at": c.submitted_at.isoformat() if c.submitted_at else None,
        })

    return priority_cases


def _signal_type_to_label(sig_type: str) -> str | None:
    """Convert a signal type key to a human-readable label."""
    mapping = {
        "authority_impersonation": "Authority impersonation detected",
        "urgency_fear": "Urgency / fear language detected",
        "typology": "Fraud typology classified",
        "watchlist_match": "Watchlist entity match",
        "entity_link": "Shared entity with other cases",
        "cross_case_link": "Cross-case syndicate link",
        "graph_link": "Syndicate entity link",
    }
    return mapping.get(sig_type, sig_type.replace("_", " ").title() if sig_type else None)


async def _get_activity_feed(db: AsyncSession, limit: int = 10) -> list[dict[str, Any]]:
    """Build an activity feed from recent cases and their signals."""
    stmt = (
        select(Case)
        .where(Case.risk_score.isnot(None))
        .order_by(Case.submitted_at.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    cases = list(result.scalars().all())

    feed_items: list[dict[str, Any]] = []
    for c in cases:
        # Primary event: case scored
        severity = "critical" if (c.priority_tier or "").upper() in ("CRITICAL", "HIGH") else (
            "medium" if (c.priority_tier or "").upper() == "MEDIUM" else "low"
        )
        feed_items.append({
            "event_type": "CASE_SCORED",
            "label": f"Case #{str(c.id)[:8]} scored {c.risk_score}",
            "detail": f"{c.priority_tier or 'LOW'} priority",
            "severity": severity,
            "timestamp": c.submitted_at.isoformat() if c.submitted_at else None,
            "case_id": str(c.id),
        })

        # Signal-derived events
        if c.signals:
            for sig in c.signals:
                if not isinstance(sig, dict):
                    continue
                sig_type = sig.get("type", "")
                if sig_type == "entity_link" and sig.get("confidence", 0) > 0:
                    meta = sig.get("metadata", {})
                    entity_type = meta.get("entity_type", "entity")
                    cluster_size = meta.get("cluster_size", 0)
                    linked_count = len(meta.get("linked_case_ids", []))
                    if linked_count > 0:
                        feed_items.append({
                            "event_type": "ENTITY_LINK",
                            "label": f"{entity_type.upper()} linked to {linked_count + 1} cases",
                            "detail": f"Cluster of {cluster_size}" if cluster_size > 1 else "New connection",
                            "severity": "critical" if cluster_size >= 3 else "medium",
                            "timestamp": c.submitted_at.isoformat() if c.submitted_at else None,
                            "case_id": str(c.id),
                        })
                elif sig_type == "authority_impersonation" and sig.get("confidence", 0) > 0.5:
                    feed_items.append({
                        "event_type": "AUTHORITY_IMPERSONATION",
                        "label": f"Authority impersonation in Case #{str(c.id)[:8]}",
                        "detail": sig.get("excerpt", "")[:80],
                        "severity": "critical",
                        "timestamp": c.submitted_at.isoformat() if c.submitted_at else None,
                        "case_id": str(c.id),
                    })

    # Sort by timestamp desc, limit
    feed_items.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
    return feed_items[:limit]


async def _get_since_last_visit(db: AsyncSession, since: datetime | None) -> dict[str, Any]:
    """Compute what changed since the analyst's last visit."""
    if not since:
        return {"is_first_visit": True}

    # New cases since
    new_cases_res = await db.execute(
        select(func.count(Case.id)).where(Case.submitted_at >= since)
    )
    new_cases = new_cases_res.scalar_one() or 0

    # New clusters since
    new_clusters_res = await db.execute(
        select(func.count(Cluster.id)).where(Cluster.created_at >= since)
    )
    new_clusters = new_clusters_res.scalar_one() or 0

    # Cases escalated to HIGH/CRITICAL since (approximated: cases with high risk submitted since)
    escalated_res = await db.execute(
        select(func.count(Case.id)).where(
            Case.submitted_at >= since,
            Case.priority_tier.in_(["HIGH", "CRITICAL"]),
        )
    )
    escalated = escalated_res.scalar_one() or 0

    # New watchlist entries (approximation: entities added to watchlist)
    new_watchlist_res = await db.execute(
        select(func.count(WatchlistEntry.entity_id)).where(
            WatchlistEntry.added_at >= since
        )
    )
    new_watchlist = new_watchlist_res.scalar_one() or 0

    return {
        "is_first_visit": False,
        "since": since.isoformat(),
        "new_cases": new_cases,
        "new_clusters": new_clusters,
        "escalated_critical": escalated,
        "new_watchlist_entries": new_watchlist,
    }


async def _get_entity_hotspots(db: AsyncSession, limit: int = 5) -> list[dict[str, Any]]:
    """Top N most-shared entities across cases."""
    stmt = (
        select(
            CaseEntityLink.entity_id,
            func.count(CaseEntityLink.case_id).label("case_count"),
        )
        .group_by(CaseEntityLink.entity_id)
        .order_by(func.count(CaseEntityLink.case_id).desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    hotspot_rows = result.all()

    hotspots = []
    for entity_id, case_count in hotspot_rows:
        ent_res = await db.execute(select(Entity).where(Entity.id == entity_id))
        entity = ent_res.scalar_one_or_none()
        if entity:
            hotspots.append({
                "entity_id": str(entity.id),
                "type": entity.type,
                "value": entity.value,
                "case_count": case_count,
                "on_watchlist": entity.on_watchlist,
            })

    return hotspots


async def _get_triage_pipeline(db: AsyncSession) -> dict[str, int]:
    """Case counts by status for the triage pipeline visualization."""
    stmt = select(Case.status, func.count(Case.id)).group_by(Case.status)
    result = await db.execute(stmt)

    pipeline = {"submitted": 0, "confirmed": 0, "rejected": 0}
    for status_val, count in result.all():
        if status_val in pipeline:
            pipeline[status_val] = count

    pipeline["total"] = sum(pipeline.values())
    return pipeline


@router.get("")
async def get_command_center(
    since: str | None = Query(
        None,
        description="ISO timestamp of last visit for delta computation",
    ),
    db: AsyncSession = Depends(get_db),
    current_analyst: Analyst = Depends(get_current_analyst),
) -> dict[str, Any]:
    """
    Unified command center data feed.

    Returns everything the analyst homepage needs in a single request:
    global network, priority cases, activity feed, delta stats,
    entity hotspots, and triage pipeline.
    """
    # Parse since timestamp
    since_dt: datetime | None = None
    if since:
        try:
            since_dt = datetime.fromisoformat(since)
        except (ValueError, TypeError):
            since_dt = None

    # Fetch all data concurrently-ish (async but sequential for SQLite)
    network = await _build_global_network(db)
    priority_cases = await _get_priority_cases(db)
    activity_feed = await _get_activity_feed(db)
    since_last_visit = await _get_since_last_visit(db, since_dt)
    entity_hotspots = await _get_entity_hotspots(db)
    triage_pipeline = await _get_triage_pipeline(db)

    # Summary stats
    total_cases_res = await db.execute(select(func.count(Case.id)))
    total_cases = total_cases_res.scalar_one() or 0

    cluster_count_res = await db.execute(select(func.count(Cluster.id)))
    cluster_count = cluster_count_res.scalar_one() or 0

    wl_res = await db.execute(select(func.count(WatchlistEntry.entity_id)))
    watchlist_count = wl_res.scalar_one() or 0

    high_critical_res = await db.execute(
        select(func.count(Case.id)).where(
            Case.priority_tier.in_(["HIGH", "CRITICAL"])
        )
    )
    high_critical_count = high_critical_res.scalar_one() or 0

    return {
        "network": network,
        "priority_cases": priority_cases,
        "activity_feed": activity_feed,
        "since_last_visit": since_last_visit,
        "entity_hotspots": entity_hotspots,
        "triage_pipeline": triage_pipeline,
        "summary": {
            "total_cases": total_cases,
            "cluster_count": cluster_count,
            "watchlist_count": watchlist_count,
            "high_critical_count": high_critical_count,
        },
    }
