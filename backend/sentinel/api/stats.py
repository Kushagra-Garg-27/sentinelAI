"""
Dashboard statistics and aggregation endpoints.

Provides GET /stats for analyst KPI metrics, risk distributions, and typology breakdowns.
"""

from collections import Counter
from typing import Any
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.fraud_intelligence.typology import FIXED_TYPOLOGIES
from sentinel.api.auth import get_current_analyst
from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.models.case import Case
from sentinel.models.cluster import Cluster
from sentinel.models.watchlist_entry import WatchlistEntry

router = APIRouter(prefix="/stats", tags=["Dashboard Statistics"])


@router.get("")
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_analyst: Analyst = Depends(get_current_analyst),
) -> dict[str, Any]:
    """
    Return comprehensive aggregated metrics for the dashboard:
    - Total cases, counts by status and priority tier
    - Typology distribution from extracted signals
    - Risk score histogram buckets
    - Watchlist and cluster counts
    - Recent case activity feed
    """
    # Total cases
    total_cases_res = await db.execute(select(func.count(Case.id)))
    total_cases = total_cases_res.scalar_one() or 0

    # Status distribution
    status_res = await db.execute(
        select(Case.status, func.count(Case.id)).group_by(Case.status)
    )
    by_status = {"submitted": 0, "confirmed": 0, "rejected": 0}
    for st, count in status_res.all():
        if st:
            by_status[st] = count

    # Priority distribution
    priority_res = await db.execute(
        select(Case.priority_tier, func.count(Case.id)).group_by(Case.priority_tier)
    )
    by_priority = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for pt, count in priority_res.all():
        if pt:
            by_priority[pt.upper()] = count

    # Watchlist count
    wl_res = await db.execute(select(func.count(WatchlistEntry.entity_id)))
    watchlist_count = wl_res.scalar_one() or 0

    # Cluster count
    cl_res = await db.execute(select(func.count(Cluster.id)))
    cluster_count = cl_res.scalar_one() or 0

    # Fetch all cases for risk score histogram, typology distribution, and recent activity
    cases_res = await db.execute(
        select(Case).order_by(Case.submitted_at.desc())
    )
    cases = cases_res.scalars().all()

    # Risk histogram buckets
    hist_buckets = {
        "0-19": 0,
        "20-39": 0,
        "40-59": 0,
        "60-79": 0,
        "80-100": 0,
    }
    typology_counter: Counter = Counter()

    for c in cases:
        # Risk score bucket
        if c.risk_score is not None:
            score = max(0, min(100, c.risk_score))
            if score < 20:
                hist_buckets["0-19"] += 1
            elif score < 40:
                hist_buckets["20-39"] += 1
            elif score < 60:
                hist_buckets["40-59"] += 1
            elif score < 80:
                hist_buckets["60-79"] += 1
            else:
                hist_buckets["80-100"] += 1

        # Typology analysis
        case_typology_found = False
        if c.signals:
            for sig in c.signals:
                if isinstance(sig, dict) and sig.get("type") == "typology":
                    meta = sig.get("metadata") or {}
                    typology_name = meta.get("typology_label") or meta.get("typology")
                    if typology_name:
                        typology_counter[typology_name] += 1
                        case_typology_found = True
                        break
        if not case_typology_found and c.complaint_text:
            text_lower = c.complaint_text.lower()
            if "arrest" in text_lower or "cbi" in text_lower or "police" in text_lower:
                typology_counter["digital_arrest"] += 1
            elif "courier" in text_lower or "fedex" in text_lower or "customs" in text_lower:
                typology_counter["customs_courier_scam"] += 1
            elif "stock" in text_lower or "sebi" in text_lower or "invest" in text_lower:
                typology_counter["investment_sebi_fraud"] += 1
            elif "video" in text_lower or "blackmail" in text_lower or "nude" in text_lower:
                typology_counter["sextortion"] += 1
            elif "job" in text_lower or "telegram task" in text_lower or "work from home" in text_lower:
                typology_counter["job_fraud"] += 1

    # Ensure standard canonical typologies have entries even if 0
    typology_distribution = {}
    for typ in FIXED_TYPOLOGIES:
        typology_distribution[typ] = typology_counter.get(typ, 0)
    for typ, count in typology_counter.items():
        if typ not in typology_distribution:
            typology_distribution[typ] = count

    # Recent cases (top 5)
    recent_cases = [
        {
            "id": str(c.id),
            "status": c.status,
            "risk_score": c.risk_score,
            "priority_tier": c.priority_tier,
            "submitted_at": c.submitted_at.isoformat() if c.submitted_at else None,
            "complaint_preview": (
                (c.complaint_text[:90] + "...") if c.complaint_text and len(c.complaint_text) > 90
                else c.complaint_text
            ),
        }
        for c in cases[:5]
    ]

    return {
        "total_cases": total_cases,
        "by_status": by_status,
        "by_priority": by_priority,
        "watchlist_count": watchlist_count,
        "cluster_count": cluster_count,
        "risk_score_histogram": [
            {"range": r, "count": count} for r, count in hist_buckets.items()
        ],
        "typology_distribution": [
            {"name": name.replace("_", " ").title(), "key": name, "count": count}
            for name, count in typology_distribution.items()
        ],
        "recent_cases": recent_cases,
    }
