"""
SentinelAI — Comprehensive Case Analysis Orchestration Service.

Executes the 4-module intelligence pipeline via LangGraph State Machine:
1. Voice Intelligence (Whisper ASR + linguistic signal extraction)
2. Fraud Intelligence (typology classification + deterministic watchlist matching)
3. Graph Intelligence (entity extraction, cross-case linking, Louvain community clustering, geo enrichment)
4. Threat Fusion (auditable mathematical risk score + Qwen3-8B evidence-grounded explanation)
(architecture.md Section 4, Section 5).
"""

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from sentinel.agents.fraud_intelligence.watchlist import check_watchlist
from sentinel.agents.graph_intelligence import analyze_graph
from sentinel.agents.threat_fusion.explainer import (
    generate_explanation_fallback,
    generate_threat_explanation_with_source,
)
from sentinel.agents.threat_fusion.grounding import validate_explanation
from sentinel.agents.threat_fusion.scorer import calculate_risk_score
from sentinel.config import get_settings
from sentinel.database import async_session_factory
from sentinel.models.case import Case
from sentinel.orchestration.state import SentinelState
from sentinel.orchestration.workflow import compiled_sentinel_workflow
from sentinel.services.case_service import get_case_by_id
from sentinel.services.llm import (
    get_last_llm_call_trace,
    get_last_llm_failure_reason,
    get_last_llm_metrics,
)
from sentinel.services.ocr import extract_text_from_image_with_status
from sentinel.utils.signals import deduplicate_signals

logger = logging.getLogger("sentinel.analysis_service")

# Shared registry of cases actively being analyzed by manual triggers or startup recovery.
_in_flight_case_ids: set[uuid.UUID] = set()
_background_tasks: set[asyncio.Task[Any]] = set()


def is_case_in_flight(case_id: uuid.UUID) -> bool:
    """Return True if analysis is already active for case_id."""
    return case_id in _in_flight_case_ids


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

    logger.info("Initiating LangGraph intelligence pipeline for Case #%s...", str(case.id)[:8])
    pipeline_t0 = time.perf_counter()

    existing_modules = dict((case.pipeline_metadata or {}).get("modules") or {})
    ocr_text: str | None = None
    if case.screenshot_file_ref and "ocr" not in existing_modules:
        extracted_ocr, ocr_meta = await asyncio.to_thread(
            extract_text_from_image_with_status, case.screenshot_file_ref
        )
        existing_modules["ocr"] = ocr_meta
        if extracted_ocr:
            ocr_text = extracted_ocr

    initial_partial = any(
        m.get("status") == "failed" for m in existing_modules.values() if isinstance(m, dict)
    )
    initial_degraded = initial_partial or any(
        m.get("status") == "degraded" for m in existing_modules.values() if isinstance(m, dict)
    )

    initial_state: SentinelState = {
        "case_id": str(case.id),
        "complaint_text": case.complaint_text,
        "transcript": case.transcript,
        "ocr_text": ocr_text,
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
        "module_statuses": existing_modules,
        "partial_analysis": initial_partial,
        "degraded": initial_degraded,
        "explanation_source": "deterministic_template",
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

    merged_modules = {**existing_modules, **(final_state.get("module_statuses") or {})}
    partial_analysis = bool(
        final_state.get("partial_analysis")
        or any(m.get("status") == "failed" for m in merged_modules.values() if isinstance(m, dict))
    )
    degraded = bool(
        partial_analysis
        or final_state.get("degraded")
        or any(m.get("status") in {"failed", "degraded"} for m in merged_modules.values() if isinstance(m, dict))
    )

    # Pipeline execution metadata (preserve ingestion/merge/recovery history)
    prev_meta = case.pipeline_metadata if isinstance(case.pipeline_metadata, dict) else {}
    new_pipeline_metadata: dict[str, object] = {
        "orchestrator": "LangGraph StateGraph v1.2",
        "total_duration_ms": total_duration_ms,
        "stage_timings_ms": final_state.get("stage_timings_ms", {}),
        "completed_stages": final_state.get("completed_stages", []),
        "signal_count": len(case.signals),
        "modules": merged_modules,
        "partial_analysis": partial_analysis,
        "degraded": degraded,
        "explanation_source": final_state.get("explanation_source", "deterministic_template"),
        "explanation_grounding": final_state.get(
            "explanation_grounding",
            {"passed": True, "violations": [], "soft_warning_count": 0},
        ),
        "ifsc_codes": final_state.get("ifsc_codes", []),
        "errors": final_state.get("errors", []),
    }
    if "merge_log" in prev_meta:
        new_pipeline_metadata["merge_log"] = prev_meta["merge_log"]
    if "recovered_at" in prev_meta:
        new_pipeline_metadata["recovered_at"] = prev_meta["recovered_at"]
    if "transcript_source" in prev_meta:
        new_pipeline_metadata["transcript_source"] = prev_meta["transcript_source"]
    case.pipeline_metadata = new_pipeline_metadata
    if case.status == "processing":
        case.status = "submitted"

    await db.commit()
    await db.refresh(case)

    logger.info(
        f"Completed LangGraph pipeline for Case #{str(case.id)[:8]} in {total_duration_ms}ms: "
        f"Score={case.risk_score}/100, Tier={case.priority_tier}, "
        f"Cluster={case.cluster_id}, "
        f"Total Signals={len(case.signals)}."
    )
    return case


async def _run_background_analysis(
    case_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> None:
    """Execute case analysis in an isolated DB session and record class-only failure telemetry."""
    factory = session_factory or async_session_factory
    try:
        async with factory() as db:
            await analyze_case(case_id, db)
            _in_flight_case_ids.discard(case_id)
    except Exception as exc:  # noqa: BLE001 - intentional catch-all for background task boundary
        exc_type = type(exc).__name__
        logger.error("Background analysis failed for case %s: %s", str(case_id)[:8], exc_type)
        try:
            async with factory() as err_db:
                case = (
                    await err_db.execute(select(Case).where(Case.id == case_id))
                ).scalar_one_or_none()
                if case is not None:
                    meta = dict(case.pipeline_metadata or {})
                    meta["analysis_error"] = {
                        "type": exc_type,
                        "at": datetime.now(timezone.utc).isoformat(),
                    }
                    case.pipeline_metadata = meta
                    if case.status == "processing":
                        case.status = "submitted"
                    await err_db.commit()
        except SQLAlchemyError as db_exc:
            logger.error(
                "Failed to persist background error metadata for case %s: %s",
                str(case_id)[:8],
                type(db_exc).__name__,
            )
    finally:
        _in_flight_case_ids.discard(case_id)


def schedule_background_analysis(
    case_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> asyncio.Task[Any]:
    """Schedule background analysis on the event loop and track its Task reference."""
    _in_flight_case_ids.add(case_id)
    task = asyncio.create_task(
        _run_background_analysis(case_id, session_factory=session_factory)
    )
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task


async def recover_incomplete_cases(
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    batch_limit: int | None = None,
) -> int:
    """
    Recover cases left in 'submitted' or 'processing' without completed Threat Fusion.
    Shares _in_flight_case_ids with manual triggers so no case runs twice concurrently.
    Bounded by settings.recovery_batch_limit and logs counts only (no case content).
    """
    active_settings = get_settings()
    factory = session_factory or async_session_factory
    limit = max(0, int(batch_limit if batch_limit is not None else active_settings.recovery_batch_limit))
    if limit == 0:
        return 0

    try:
        async with factory() as scan_db:
            stmt = (
                select(Case)
                .where(Case.status.in_(["submitted", "processing"]))
                .order_by(Case.submitted_at.asc())
            )
            candidates = list((await scan_db.execute(stmt)).scalars().all())
    except SQLAlchemyError as exc:
        logger.warning("Startup recovery scan skipped due to error: %s", type(exc).__name__)
        return 0

    pending_ids = [
        c.id
        for c in candidates
        if "threat_fusion" not in ((c.pipeline_metadata or {}).get("completed_stages") or [])
    ][:limit]

    recovered = 0
    failed = 0
    for case_id in pending_ids:
        if case_id in _in_flight_case_ids:
            continue
        _in_flight_case_ids.add(case_id)
        try:
            async with factory() as db:
                case = await analyze_case(case_id, db)
                meta = dict(case.pipeline_metadata or {})
                meta["recovered_at"] = datetime.now(timezone.utc).isoformat()
                case.pipeline_metadata = meta
                await db.commit()
                recovered += 1
        except (HTTPException, OSError, RuntimeError, SQLAlchemyError, ValueError) as exc:
            failed += 1
            logger.warning("Startup recovery failed for 1 case: %s", type(exc).__name__)
        finally:
            _in_flight_case_ids.discard(case_id)

    logger.info(
        "Startup recovery scan complete: candidates=%d, pending=%d, recovered=%d, failed=%d",
        len(candidates),
        len(pending_ids),
        recovered,
        failed,
    )
    return recovered


_PRESERVED_LLM_SIGNAL_TYPES = frozenset(
    {"authority_impersonation", "urgency_fear", "typology"}
)


def _serialize_case_entities(case: Case) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for link in getattr(case, "entity_links", None) or []:
        ent = getattr(link, "entity", None)
        if ent is not None and getattr(ent, "value", None):
            out.append({"type": str(ent.type), "value": str(ent.value)})
    return out


async def rescore_peer_case_deterministic(
    case_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[Case, bool]:
    """
    Re-score a connected peer case after a watchlist confirmation using stored
    Voice/typology signals plus fresh deterministic watchlist & graph matching.
    Zero LLM, Whisper, or OCR calls happen here.
    Returns (updated_case, explanation_refresh_pending).
    """
    case = await get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found.",
        )

    preserved = [
        sig
        for sig in (case.signals or [])
        if isinstance(sig, dict) and sig.get("type") in _PRESERVED_LLM_SIGNAL_TYPES
    ]
    watchlist_signals = await check_watchlist(case, db)
    cluster_id, graph_signals, _topology = await analyze_graph(
        case, db, skip_extraction=True
    )
    if cluster_id:
        case.cluster_id = cluster_id

    merged_signals = deduplicate_signals(
        preserved + watchlist_signals + graph_signals
    )
    tx_data = case.transaction_data if isinstance(case.transaction_data, dict) else None
    risk_score, priority_tier = calculate_risk_score(
        signals=merged_signals,
        transaction_data=tx_data,
    )
    explanation = generate_explanation_fallback(
        signals=merged_signals,
        risk_score=risk_score,
        priority_tier=priority_tier,
        transaction_data=tx_data,
    )

    entities_for_grounding = [
        link.entity
        for link in (case.entity_links or [])
        if getattr(link, "entity", None) is not None
    ]
    grounding = validate_explanation(
        explanation,
        {
            "entities": entities_for_grounding,
            "transaction_data": case.transaction_data,
            "complaint_text": case.complaint_text,
            "transcript": case.transcript,
            "signals": merged_signals,
            "risk_score": risk_score,
            "priority_tier": priority_tier,
            "explanation_source": "deterministic_template",
        },
    )
    grounding_summary: dict[str, Any] = {
        "passed": grounding["passed"],
        "violations": [{"kind": v["kind"], "value": v["value"]} for v in grounding["violations"]],
        "soft_warnings": [{"kind": w["kind"], "value": w["value"]} for w in grounding["soft_warnings"]],
        "soft_warning_count": len(grounding["soft_warnings"]),
        "top_signal_not_named": False,
    }

    case.signals = merged_signals
    case.risk_score = risk_score
    case.priority_tier = priority_tier
    case.explanation = explanation

    refresh_pending = bool(get_settings().llm_enabled)
    prev_meta = dict(case.pipeline_metadata) if isinstance(case.pipeline_metadata, dict) else {}
    modules = dict(prev_meta.get("modules") or {})
    modules["graph_intelligence"] = {"status": "ok", "reason": None, "partial_analysis": False}
    modules["threat_fusion"] = {
        "status": "ok",
        "reason": "pending_explanation_refresh" if refresh_pending else None,
        "partial_analysis": False,
    }
    prev_meta.update(
        {
            "signal_count": len(merged_signals),
            "modules": modules,
            "explanation_source": "deterministic_template",
            "explanation_grounding": grounding_summary,
            "explanation_refresh_pending": refresh_pending,
            "partial_analysis": any(
                isinstance(m, dict) and m.get("status") == "failed" for m in modules.values()
            ),
            "degraded": any(
                isinstance(m, dict) and m.get("status") in {"failed", "degraded"}
                for m in modules.values()
            ),
        }
    )
    case.pipeline_metadata = prev_meta
    await db.commit()
    await db.refresh(case)
    return case, refresh_pending


async def _refresh_peer_explanations_worker(
    case_ids: list[uuid.UUID],
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> None:
    """Refresh peer case explanations via LLM in isolated background sessions."""
    factory = session_factory or async_session_factory
    for cid in case_ids:
        if cid in _in_flight_case_ids:
            continue
        _in_flight_case_ids.add(cid)
        try:
            async with factory() as db:
                case = await get_case_by_id(db, cid)
                if case is None:
                    continue
                meta = dict(case.pipeline_metadata) if isinstance(case.pipeline_metadata, dict) else {}
                signals = list(case.signals or [])
                risk_score = int(case.risk_score or 0)
                priority_tier = str(case.priority_tier or "LOW")
                tx_data = case.transaction_data if isinstance(case.transaction_data, dict) else None
                serialized_entities = _serialize_case_entities(case)

                explanation, expl_source = await generate_threat_explanation_with_source(
                    signals=signals,
                    risk_score=risk_score,
                    priority_tier=priority_tier,
                    transaction_data=tx_data,
                    case_context={
                        "id": str(case.id),
                        "status": case.status,
                        "entities": serialized_entities,
                    },
                )
                entities_for_grounding = [
                    link.entity
                    for link in (case.entity_links or [])
                    if getattr(link, "entity", None) is not None
                ]
                grounding = validate_explanation(
                    explanation,
                    {
                        "entities": entities_for_grounding,
                        "transaction_data": case.transaction_data,
                        "complaint_text": case.complaint_text,
                        "transcript": case.transcript,
                        "signals": signals,
                        "risk_score": risk_score,
                        "priority_tier": priority_tier,
                        "explanation_source": expl_source,
                    },
                )
                if not grounding["passed"] and expl_source.startswith("llm"):
                    explanation = generate_explanation_fallback(
                        signals=signals,
                        risk_score=risk_score,
                        priority_tier=priority_tier,
                        transaction_data=tx_data,
                    )
                    expl_source = "deterministic_template"
                    fusion_status: dict[str, Any] = {
                        "status": "degraded",
                        "reason": "ungrounded_llm_output",
                        "partial_analysis": False,
                    }
                elif expl_source.startswith("llm"):
                    fusion_status = {
                        "status": "ok",
                        "reason": None,
                        "partial_analysis": False,
                    }
                else:
                    fail_reason = get_last_llm_failure_reason()
                    fusion_status = {
                        "status": "degraded",
                        "reason": (
                            fail_reason
                            if fail_reason in {"llm_timeout", "llm_output_truncated"}
                            else "llm_offline_heuristic_fallback"
                        ),
                        "partial_analysis": False,
                    }
                llm_meta = get_last_llm_metrics()
                if llm_meta is not None:
                    fusion_status["llm"] = llm_meta
                llm_trace = get_last_llm_call_trace()
                if llm_trace is not None:
                    fusion_status["llm_trace"] = llm_trace

                modules = dict(meta.get("modules") or {})
                modules["threat_fusion"] = fusion_status
                meta["modules"] = modules
                meta["explanation_source"] = expl_source
                meta["explanation_refresh_pending"] = False
                meta["explanation_grounding"] = {
                    "passed": grounding["passed"],
                    "violations": [{"kind": v["kind"], "value": v["value"]} for v in grounding["violations"]],
                    "soft_warnings": [{"kind": w["kind"], "value": w["value"]} for w in grounding["soft_warnings"]],
                    "soft_warning_count": len(grounding["soft_warnings"]),
                    "top_signal_not_named": any(
                        w["kind"] == "top_signal_not_named" for w in grounding["soft_warnings"]
                    ),
                }
                meta["degraded"] = bool(
                    meta.get("partial_analysis")
                    or any(
                        isinstance(m, dict) and m.get("status") in {"failed", "degraded"}
                        for m in modules.values()
                    )
                )
                case.explanation = explanation
                case.pipeline_metadata = meta
                await db.commit()
        except Exception as exc:  # noqa: BLE001 - isolate background refresh failure per peer case
            logger.warning(
                "Background explanation refresh failed for case %s: %s",
                str(cid)[:8],
                type(exc).__name__,
            )
            try:
                async with factory() as err_db:
                    err_case = await get_case_by_id(err_db, cid)
                    if err_case is not None:
                        err_meta = dict(err_case.pipeline_metadata or {})
                        err_meta["explanation_refresh_pending"] = False
                        err_case.pipeline_metadata = err_meta
                        await err_db.commit()
            except SQLAlchemyError as db_exc:
                logger.warning(
                    "Failed to clear pending refresh flag for case %s: %s",
                    str(cid)[:8],
                    type(db_exc).__name__,
                )
        finally:
            _in_flight_case_ids.discard(cid)


def schedule_background_explanation_refresh(
    case_ids: list[uuid.UUID],
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> asyncio.Task[Any] | None:
    """Enqueue background LLM explanation refresh when llm_enabled is true."""
    if not case_ids or not get_settings().llm_enabled:
        return None
    task = asyncio.create_task(
        _refresh_peer_explanations_worker(list(case_ids), session_factory=session_factory)
    )
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task
