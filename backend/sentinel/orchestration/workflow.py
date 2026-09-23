"""
SentinelAI — LangGraph State Machine Workflow.

Implements the multi-agent cognitive architecture for cybercrime analysis:
START -> Voice Intelligence -> Fraud Intelligence -> Graph Intelligence -> Threat Fusion -> END
"""

import logging
import time
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from sentinel.agents.fraud_intelligence import analyze_fraud
from sentinel.agents.graph_intelligence import analyze_graph
from sentinel.agents.threat_fusion import fuse_threat_intelligence
from sentinel.agents.voice_intelligence import analyze_voice
from sentinel.orchestration.state import SentinelState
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
    try:
        new_transcript, voice_signals = await analyze_voice(case)
        if new_transcript and not case.transcript:
            case.transcript = new_transcript
    except Exception as exc:
        logger.error("[LangGraph] Voice node error: %s", exc)
        new_transcript, voice_signals = None, []

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings = dict(state.get("stage_timings_ms") or {})
    timings["voice_intelligence"] = duration_ms

    completed = list(state.get("completed_stages") or [])
    completed.append("voice_intelligence")

    return {
        "transcript": case.transcript or new_transcript,
        "voice_signals": voice_signals,
        "stage_timings_ms": timings,
        "completed_stages": completed,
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
    try:
        typology_info, fraud_signals = await analyze_fraud(case, db)
    except Exception as exc:
        logger.error("[LangGraph] Fraud node error: %s", exc)
        typology_info, fraud_signals = {}, []

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings = dict(state.get("stage_timings_ms") or {})
    timings["fraud_intelligence"] = duration_ms

    completed = list(state.get("completed_stages") or [])
    completed.append("fraud_intelligence")

    return {
        "typology_info": typology_info,
        "fraud_signals": fraud_signals,
        "stage_timings_ms": timings,
        "completed_stages": completed,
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
    try:
        cluster_id, graph_signals, graph_topology = await analyze_graph(case, db)
        if cluster_id:
            case.cluster_id = cluster_id
    except Exception as exc:
        logger.error("[LangGraph] Graph node error: %s", exc)
        cluster_id, graph_signals, graph_topology = None, [], {}

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings = dict(state.get("stage_timings_ms") or {})
    timings["graph_intelligence"] = duration_ms

    completed = list(state.get("completed_stages") or [])
    completed.append("graph_intelligence")

    return {
        "cluster_id": str(cluster_id) if cluster_id else None,
        "graph_signals": graph_signals,
        "graph_topology": graph_topology,
        "stage_timings_ms": timings,
        "completed_stages": completed,
    }


async def threat_fusion_node(
    state: SentinelState, config: RunnableConfig
) -> dict[str, Any]:
    """Execute Threat Fusion agent: mathematical scoring and grounded narrative explanation."""
    t0 = time.perf_counter()
    configurable = config.get("configurable", {})
    case = configurable["case"]

    logger.info("[LangGraph] Executing Threat Fusion Node for Case %s", state.get("case_id"))

    # Aggregate all fresh signals emitted across intelligence stages
    voice_sig = state.get("voice_signals") or []
    fraud_sig = state.get("fraud_signals") or []
    graph_sig = state.get("graph_signals") or []
    accumulated = deduplicate_signals(voice_sig + fraud_sig + graph_sig)

    try:
        risk_score, priority_tier, explanation = await fuse_threat_intelligence(
            case=case,
            accumulated_signals=accumulated,
        )
    except Exception as exc:
        logger.error("[LangGraph] Threat fusion node error: %s", exc)
        risk_score, priority_tier, explanation = 50, "MEDIUM", f"Analysis partial: {exc}"

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    timings = dict(state.get("stage_timings_ms") or {})
    timings["threat_fusion"] = duration_ms

    completed = list(state.get("completed_stages") or [])
    completed.append("threat_fusion")

    return {
        "accumulated_signals": accumulated,
        "risk_score": risk_score,
        "priority_tier": priority_tier,
        "explanation": explanation,
        "stage_timings_ms": timings,
        "completed_stages": completed,
    }


def create_sentinel_workflow() -> Any:
    """
    Construct and compile the LangGraph StateGraph pipeline.
    Graph Topology:
      START -> voice_analysis -> fraud_analysis -> graph_analysis -> threat_fusion -> END
    """
    builder = StateGraph(SentinelState)

    builder.add_node("voice_analysis", voice_analysis_node)
    builder.add_node("fraud_analysis", fraud_analysis_node)
    builder.add_node("graph_analysis", graph_analysis_node)
    builder.add_node("threat_fusion", threat_fusion_node)

    builder.add_edge(START, "voice_analysis")
    builder.add_edge("voice_analysis", "fraud_analysis")
    builder.add_edge("fraud_analysis", "graph_analysis")
    builder.add_edge("graph_analysis", "threat_fusion")
    builder.add_edge("threat_fusion", END)

    return builder.compile()


# Global compiled workflow instance
compiled_sentinel_workflow = create_sentinel_workflow()
