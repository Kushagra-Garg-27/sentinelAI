"""
SentinelAI — Comprehensive Case Analysis Orchestration Service.

Executes the 4-module intelligence pipeline via LangGraph State Machine:
1. Voice Intelligence (Whisper ASR + linguistic signal extraction)
2. Fraud Intelligence (typology classification + deterministic watchlist matching)
3. Graph Intelligence (entity extraction, cross-case linking, Louvain community clustering, geo enrichment)
4. Threat Fusion (auditable mathematical risk score + Qwen3-8B evidence-grounded explanation)
(architecture.md Section 4, Section 5).
"""

import logging
import time
import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.orchestration.state import SentinelState
from sentinel.orchestration.workflow import compiled_sentinel_workflow
from sentinel.services.case_service import get_case_by_id
from sentinel.utils.signals import deduplicate_signals

logger = logging.getLogger("sentinel.analysis_service")


async def analyze_case(
    case_id: uuid.UUID,
    db: AsyncSession,
) -> Case:
    """
    Run complete 4-module intelligence pipeline on a Case via LangGraph StateGraph:
    - Transcribes audio and extracts linguistic coercion/impersonation signals
    - Identifies scam typology and matches against confirmed fraud watchlist
    - Extracts normalized entities, links across historical cases, clusters into rings
    - Computes auditable risk score (0-100), priority tier, and evidence-grounded explanation
    - Stores pipeline execution diagnostics and stage durations in pipeline_metadata
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    logger.info(f"Initiating LangGraph intelligence pipeline for Case #{str(case.id)[:8]}...")
    pipeline_t0 = time.perf_counter()

    initial_state: SentinelState = {
        "case_id": str(case.id),
        "complaint_text": case.complaint_text,
        "transcript": case.transcript,
        "audio_file_ref": case.audio_file_ref,
        "screenshot_file_ref": case.screenshot_file_ref,
        "transaction_data": case.transaction_data,
        "voice_signals": [],
        "fraud_signals": [],
        "graph_signals": [],
        "accumulated_signals": [],
        "typology_info": {},
        "cluster_id": str(case.cluster_id) if case.cluster_id else None,
        "graph_topology": {},
        "risk_score": case.risk_score,
        "priority_tier": case.priority_tier,
        "explanation": case.explanation,
        "stage_timings_ms": {},
        "completed_stages": [],
        "errors": [],
    }

    config = {
        "configurable": {
            "case": case,
            "db": db,
        }
    }

    # Execute compiled LangGraph StateGraph
    final_state: SentinelState = await compiled_sentinel_workflow.ainvoke(
        initial_state, config=config
    )

    total_duration_ms = round((time.perf_counter() - pipeline_t0) * 1000.0, 2)

    # Persist outputs onto Case model
    if final_state.get("transcript") and not case.transcript:
        case.transcript = final_state["transcript"]

    case.signals = deduplicate_signals(final_state.get("accumulated_signals") or [])
    case.risk_score = final_state.get("risk_score")
    case.priority_tier = final_state.get("priority_tier")
    case.explanation = final_state.get("explanation")

    raw_cluster_id = final_state.get("cluster_id")
    if raw_cluster_id:
        case.cluster_id = uuid.UUID(raw_cluster_id) if isinstance(raw_cluster_id, str) else raw_cluster_id

    # Pipeline execution metadata
    case.pipeline_metadata = {
        "orchestrator": "LangGraph StateGraph v1.2",
        "total_duration_ms": total_duration_ms,
        "stage_timings_ms": final_state.get("stage_timings_ms", {}),
        "completed_stages": final_state.get("completed_stages", []),
        "signal_count": len(case.signals),
    }

    await db.commit()
    await db.refresh(case)

    logger.info(
        f"Completed LangGraph pipeline for Case #{str(case.id)[:8]} in {total_duration_ms}ms: "
        f"Score={case.risk_score}/100, Tier={case.priority_tier}, "
        f"Cluster={case.cluster_id}, "
        f"Total Signals={len(case.signals)}."
    )
    return case
