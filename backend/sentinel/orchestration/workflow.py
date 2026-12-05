"""
SentinelAI — LangGraph State Machine Workflow.

Implements the multi-agent cognitive architecture for cybercrime analysis:
START -> voice_intelligence -> entity_extraction -> fraud_intelligence -> graph_intelligence -> threat_fusion -> END
"""

import logging
import time
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from sentinel.agents.fraud_intelligence import analyze_fraud
from sentinel.agents.graph_intelligence import (
    analyze_graph,
    extract_ifsc_codes,
    link_case_entities,
)
from sentinel.agents.graph_intelligence.entity_extractor import get_last_extraction_meta
from sentinel.agents.threat_fusion import fuse_threat_intelligence_with_meta
from sentinel.agents.voice_intelligence import analyze_voice_with_meta
from sentinel.orchestration.state import SentinelState
from sentinel.services.llm import (
    get_last_llm_call_trace,
    get_last_llm_failure_reason,
    get_last_llm_metrics,
    get_last_llm_prompt_truncated,
)
from sentinel.utils.signals import deduplicate_signals

logger = logging.getLogger("sentinel.orchestration.workflow")


async def voice_analysis_node(
    state: SentinelState, config: RunnableConfig
) -> dict[str, Any]:
    """Execute Voice Intelligence agent: speech-to-text and acoustic/linguistic cue extraction."""
    t0 = time.perf_counter()
    configurable = config.get("configurable", {})
    case = configurable["case"]

    logger.info("[LangGraph] Executing Voice Intelligence Node for Case %s", state.get("case_id"))
    errors = list(state.get("errors") or [])
    try:
        new_transcript, voice_signals, voice_status = await analyze_voice_with_meta(case)
        voice_trace = get_last_llm_call_trace()
        if voice_trace is not None:
            voice_status["llm_trace"] = voice_trace
        if new_transcript and not case.transcript:
            case.transcript = new_transcript
    except Exception as exc:  # noqa: BLE001 - isolate Voice node failure for partial analysis degradation
        logger.error("[LangGraph] Voice node error: %s", exc)
        new_transcript, voice_signals = None, []
        voice_status = {"status": "failed", "reason": f"voice_error: {type(exc).__name__}", "partial_analysis": True}
        errors.append(f"voice_intelligence: {exc}")

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    voice_status["duration_ms"] = duration_ms
    timings = dict(state.get("stage_timings_ms") or {})
    timings["voice_intelligence"] = duration_ms

    modules = dict(state.get("module_statuses") or {})
    modules["voice_intelligence"] = voice_status

    partial = bool(state.get("partial_analysis")) or voice_status.get("status") == "failed"
    degraded = bool(state.get("degraded")) or voice_status.get("status") in {"failed", "degraded"}

    completed = list(state.get("completed_stages") or [])
    completed.append("voice_intelligence")

    return {
        "transcript": case.transcript or new_transcript,
        "voice_signals": voice_signals,
        "stage_timings_ms": timings,
        "completed_stages": completed,
        "module_statuses": modules,
        "partial_analysis": partial,
        "degraded": degraded,
        "errors": errors,
    }


async def entity_extraction_node(
    state: SentinelState, config: RunnableConfig
) -> dict[str, Any]:
    """Extract normalized entities from evidence and idempotently upsert entities & case links."""
    t0 = time.perf_counter()
    configurable = config.get("configurable", {})
    case = configurable["case"]
    db = configurable["db"]

    logger.info("[LangGraph] Executing Entity Extraction Node for Case %s", state.get("case_id"))
    extracted_entities: list[dict[str, Any]] = []
    ifsc_codes: list[str] = []
    errors = list(state.get("errors") or [])
    mod_status: dict[str, Any] = {"status": "ok", "reason": None, "partial_analysis": False}
    try:
        entities = await link_case_entities(case, db, ocr_text=state.get("ocr_text"))
        extraction_meta = get_last_extraction_meta()
        mod_status["normalized_runs"] = extraction_meta.get("normalized_runs", 0)
        ifsc_codes = extract_ifsc_codes(
            complaint_text=case.complaint_text,
            transcript=case.transcript,
            transaction_data=case.transaction_data,
            ocr_text=state.get("ocr_text"),
        )
        extracted_entities = [
            {"id": str(e.id), "type": e.type, "value": e.value, "on_watchlist": e.on_watchlist}
            for e in entities
        ]
    except Exception as exc:  # noqa: BLE001 - isolate Entity extraction node failure for partial analysis degradation
        logger.error("[LangGraph] Entity extraction node error: %s", exc)
        mod_status = {"status": "failed", "reason": f"entity_error: {type(exc).__name__}", "partial_analysis": True}
        errors.append(f"entity_extraction: {exc}")

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    mod_status["duration_ms"] = duration_ms
    timings = dict(state.get("stage_timings_ms") or {})
    timings["entity_extraction"] = duration_ms

    modules = dict(state.get("module_statuses") or {})
    modules["entity_extraction"] = mod_status

    partial = bool(state.get("partial_analysis")) or mod_status["status"] == "failed"
    degraded = bool(state.get("degraded")) or mod_status["status"] in {"failed", "degraded"}

    completed = list(state.get("completed_stages") or [])
    completed.append("entity_extraction")

    return {
        "extracted_entities": extracted_entities,
        "ifsc_codes": ifsc_codes,
        "stage_timings_ms": timings,
        "completed_stages": completed,
        "module_statuses": modules,
        "partial_analysis": partial,
        "degraded": degraded,
        "errors": errors,
    }


async def fraud_analysis_node(
    state: SentinelState, config: RunnableConfig
) -> dict[str, Any]:
    """Execute Fraud Intelligence agent: typology classification and watchlist correlation."""
    t0 = time.perf_counter()
    configurable = config.get("configurable", {})
    case = configurable["case"]
    db = configurable["db"]

    logger.info("[LangGraph] Executing Fraud Intelligence Node for Case %s", state.get("case_id"))
    errors = list(state.get("errors") or [])
    mod_status: dict[str, Any]
    try:
        typology_info, fraud_signals = await analyze_fraud(case, db)
        if typology_info.get("source") == "llm":
            mod_status = {"status": "ok", "reason": None, "partial_analysis": False}
        else:
            mod_status = {
                "status": "degraded",
                "reason": typology_info.get("fallback_reason") or "llm_offline_heuristic_fallback",
                "partial_analysis": False,
            }
        if typology_info.get("input_truncated"):
            mod_status["input_truncated"] = True
            mod_status["original_chars"] = typology_info.get("original_chars")
            mod_status["used_chars"] = typology_info.get("used_chars")
        if typology_info.get("llm_metrics") is not None:
            mod_status["llm"] = typology_info["llm_metrics"]
        fraud_trace = get_last_llm_call_trace()
        if fraud_trace is not None:
            mod_status["llm_trace"] = fraud_trace
    except Exception as exc:  # noqa: BLE001 - isolate Fraud node failure for partial analysis degradation
        logger.error("[LangGraph] Fraud node error: %s", exc)
        typology_info, fraud_signals = {}, []
        mod_status = {"status": "failed", "reason": f"fraud_error: {type(exc).__name__}", "partial_analysis": True}
        errors.append(f"fraud_intelligence: {exc}")

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    mod_status["duration_ms"] = duration_ms
    timings = dict(state.get("stage_timings_ms") or {})
    timings["fraud_intelligence"] = duration_ms

    modules = dict(state.get("module_statuses") or {})
    modules["fraud_intelligence"] = mod_status

    partial = bool(state.get("partial_analysis")) or mod_status["status"] == "failed"
    degraded = bool(state.get("degraded")) or mod_status["status"] in {"failed", "degraded"}

    completed = list(state.get("completed_stages") or [])
    completed.append("fraud_intelligence")

    return {
        "typology_info": typology_info,
        "fraud_signals": fraud_signals,
        "stage_timings_ms": timings,
        "completed_stages": completed,
        "module_statuses": modules,
        "partial_analysis": partial,
        "degraded": degraded,
        "errors": errors,
    }


async def graph_analysis_node(
    state: SentinelState, config: RunnableConfig
) -> dict[str, Any]:
    """Execute Graph Intelligence agent: cross-case entity linkage and Louvain ring clustering."""
    t0 = time.perf_counter()
    configurable = config.get("configurable", {})
    case = configurable["case"]
    db = configurable["db"]

    logger.info("[LangGraph] Executing Graph Intelligence Node for Case %s", state.get("case_id"))
    errors = list(state.get("errors") or [])
    mod_status: dict[str, Any] = {"status": "ok", "reason": None, "partial_analysis": False}
    try:
        cluster_id, graph_signals, graph_topology = await analyze_graph(
            case, db, skip_extraction=True
        )
        if cluster_id:
            case.cluster_id = cluster_id
    except Exception as exc:  # noqa: BLE001 - isolate Graph node failure for partial analysis degradation
        logger.error("[LangGraph] Graph node error: %s", exc)
        cluster_id, graph_signals, graph_topology = None, [], {}
        mod_status = {"status": "failed", "reason": f"graph_error: {type(exc).__name__}", "partial_analysis": True}
        errors.append(f"graph_intelligence: {exc}")

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    mod_status["duration_ms"] = duration_ms
    timings = dict(state.get("stage_timings_ms") or {})
    timings["graph_intelligence"] = duration_ms

    modules = dict(state.get("module_statuses") or {})
    modules["graph_intelligence"] = mod_status

    partial = bool(state.get("partial_analysis")) or mod_status["status"] == "failed"
    degraded = bool(state.get("degraded")) or mod_status["status"] in {"failed", "degraded"}

    completed = list(state.get("completed_stages") or [])
    completed.append("graph_intelligence")

    return {
        "cluster_id": str(cluster_id) if cluster_id else None,
        "graph_signals": graph_signals,
        "graph_topology": graph_topology,
        "stage_timings_ms": timings,
        "completed_stages": completed,
        "module_statuses": modules,
        "partial_analysis": partial,
        "degraded": degraded,
        "errors": errors,
    }


async def threat_fusion_node(
    state: SentinelState, config: RunnableConfig
) -> dict[str, Any]:
    """Execute Threat Fusion agent: mathematical scoring and grounded narrative explanation."""
    t0 = time.perf_counter()
    configurable = config.get("configurable", {})
    case = configurable["case"]

    logger.info("[LangGraph] Executing Threat Fusion Node for Case %s", state.get("case_id"))

    voice_sig = state.get("voice_signals") or []
    fraud_sig = state.get("fraud_signals") or []
    graph_sig = state.get("graph_signals") or []
    accumulated = deduplicate_signals(voice_sig + fraud_sig + graph_sig)
    errors = list(state.get("errors") or [])

    try:
        risk_score, priority_tier, explanation, explanation_source, explanation_grounding = (
            await fuse_threat_intelligence_with_meta(
                case=case,
                accumulated_signals=accumulated,
                extracted_entities=state.get("extracted_entities"),
                ocr_text=state.get("ocr_text"),
            )
        )
        if explanation_source in {"llm", "llm+top_signal_appended"}:
            mod_status: dict[str, Any] = {
                "status": "ok",
                "reason": None,
                "partial_analysis": False,
                "explanation_source": explanation_source,
            }
        else:
            fail_reason = get_last_llm_failure_reason()
            if explanation_grounding and not explanation_grounding.get("passed"):
                reason = "ungrounded_llm_output"
            elif fail_reason in {"llm_timeout", "llm_output_truncated"}:
                reason = fail_reason
            else:
                reason = "llm_offline_template_fallback"
            mod_status = {
                "status": "degraded",
                "reason": reason,
                "partial_analysis": False,
                "explanation_source": "deterministic_template",
            }
        if get_last_llm_prompt_truncated():
            mod_status["input_truncated"] = True
        fusion_llm_meta = get_last_llm_metrics()
        if fusion_llm_meta is not None:
            mod_status["llm"] = fusion_llm_meta
        fusion_trace = get_last_llm_call_trace()
        if fusion_trace is not None:
            mod_status["llm_trace"] = fusion_trace
    except Exception as exc:  # noqa: BLE001 - isolate Threat Fusion node failure for partial analysis degradation
        logger.error("[LangGraph] Threat fusion node error: %s", exc)
        risk_score, priority_tier, explanation = 50, "MEDIUM", f"Analysis partial: {exc}"
        explanation_source = "deterministic_template"
        explanation_grounding = {"passed": False, "violations": [], "soft_warning_count": 0}
        mod_status = {
            "status": "failed",
            "reason": f"threat_fusion_error: {type(exc).__name__}",
            "partial_analysis": True,
            "explanation_source": "deterministic_template",
        }
        errors.append(f"threat_fusion: {exc}")

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    mod_status["duration_ms"] = duration_ms
    timings = dict(state.get("stage_timings_ms") or {})
    timings["threat_fusion"] = duration_ms

    modules = dict(state.get("module_statuses") or {})
    modules["threat_fusion"] = mod_status

    partial = bool(state.get("partial_analysis")) or mod_status["status"] == "failed"
    degraded = bool(state.get("degraded")) or mod_status["status"] in {"failed", "degraded"}

    completed = list(state.get("completed_stages") or [])
    completed.append("threat_fusion")

    return {
        "accumulated_signals": accumulated,
        "risk_score": risk_score,
        "priority_tier": priority_tier,
        "explanation": explanation,
        "explanation_source": explanation_source,
        "explanation_grounding": explanation_grounding,
        "stage_timings_ms": timings,
        "completed_stages": completed,
        "module_statuses": modules,
        "partial_analysis": partial,
        "degraded": degraded,
        "errors": errors,
    }


def create_sentinel_workflow() -> Any:
    """
    Construct and compile the LangGraph StateGraph pipeline.
    Graph Topology:
      START -> voice_intelligence -> entity_extraction -> fraud_intelligence -> graph_intelligence -> threat_fusion -> END
    """
    builder = StateGraph(SentinelState)

    builder.add_node("voice_intelligence", voice_analysis_node)
    builder.add_node("entity_extraction", entity_extraction_node)
    builder.add_node("fraud_intelligence", fraud_analysis_node)
    builder.add_node("graph_intelligence", graph_analysis_node)
    builder.add_node("threat_fusion", threat_fusion_node)

    builder.add_edge(START, "voice_intelligence")
    builder.add_edge("voice_intelligence", "entity_extraction")
    builder.add_edge("entity_extraction", "fraud_intelligence")
    builder.add_edge("fraud_intelligence", "graph_intelligence")
    builder.add_edge("graph_intelligence", "threat_fusion")
    builder.add_edge("threat_fusion", END)

    return builder.compile()


# Global compiled workflow instance
compiled_sentinel_workflow = create_sentinel_workflow()
