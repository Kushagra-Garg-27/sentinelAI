"""
Seed synthetic demo acceptance scenario through the service layer (Item 4.6).

Usage:
    python -m sentinel.scripts.seed_demo_scenario
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.database import async_session_factory, init_db
from sentinel.models import Case
from sentinel.services.analysis_service import analyze_case
from sentinel.services.case_service import ingest_case

SCENARIO_FILE = Path(__file__).resolve().parent.parent / "data" / "demo_scenario.json"


async def load_and_run_demo_scenario(db: AsyncSession) -> list[dict[str, Any]]:
    """Ingest and analyze all cases from demo_scenario.json via the service layer."""
    payload = json.loads(SCENARIO_FILE.read_text(encoding="utf-8"))
    seeded_entries: list[tuple[Any, dict[str, Any]]] = []
    for entry in payload.get("cases", []):
        case = await ingest_case(
            db=db,
            complaint_text=entry.get("complaint_text"),
            transaction_data=entry.get("transaction_data"),
        )
        analyzed = await analyze_case(case.id, db)
        seeded_entries.append((analyzed.id, entry))

    # Re-fetch after all cases finish so earlier ring members reflect post-link cluster_id/score
    ids = [cid for cid, _ in seeded_entries]
    refreshed = {
        c.id: c
        for c in (await db.execute(select(Case).where(Case.id.in_(ids)))).scalars().all()
    }
    results: list[dict[str, Any]] = []
    for cid, entry in seeded_entries:
        c = refreshed[cid]
        results.append(
            {
                "case_key": entry["case_key"],
                "scenario_role": entry["scenario_role"],
                "id": str(c.id),
                "risk_score": c.risk_score,
                "priority_tier": c.priority_tier,
                "cluster_id": str(c.cluster_id) if c.cluster_id else None,
            }
        )
    return results


async def _main() -> None:
    await init_db()
    async with async_session_factory() as db:
        summary = await load_and_run_demo_scenario(db)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(_main())
