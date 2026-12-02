"""
SentinelAI — LangGraph State Schema.

Defines the typed dictionary state manipulated by each agentic node
in the multi-stage cybercrime intelligence workflow.
"""

from typing import Any, Optional, TypedDict


class SentinelState(TypedDict, total=False):
    """
    Centralized LangGraph state passed through the intelligence pipeline:
    - Evidence inputs (transcript, complaint, files, transactions)
    - Intermediate signals emitted by autonomous specialist agents
    - Graph topology and cluster memberships
    - Final fused threat assessment (score, tier, narrative explanation)
    - Execution diagnostics and stage timing telemetry
    """

    # Identifiers & inputs
    case_id: str
    complaint_text: Optional[str]
    transcript: Optional[str]
    ocr_text: str | None
    audio_file_ref: Optional[str]
    screenshot_file_ref: Optional[str]
    transaction_data: Optional[dict[str, Any] | list[Any]]

    # Agent outputs & signals
    extracted_entities: list[dict[str, Any]]
    ifsc_codes: list[str]
    voice_signals: list[dict[str, Any]]
    fraud_signals: list[dict[str, Any]]
    graph_signals: list[dict[str, Any]]
    accumulated_signals: list[dict[str, Any]]

    # Intelligence enrichments
    typology_info: dict[str, Any]
    cluster_id: Optional[str]
    graph_topology: dict[str, Any]

    # Threat Fusion outputs
    risk_score: Optional[int]
    priority_tier: Optional[str]
    explanation: Optional[str]

    # Telemetry and stage tracking
    stage_timings_ms: dict[str, float]
    completed_stages: list[str]
    module_statuses: dict[str, dict[str, Any]]
    partial_analysis: bool
    degraded: bool
    explanation_source: str
    explanation_grounding: dict[str, Any]
    errors: list[str]
