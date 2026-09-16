"""
Threat Fusion module — architecture.md Section 5.5.

Combines structured outputs from Voice, Fraud, and Graph Intelligence.
- Calculates risk score via transparent, auditable formula (NOT the LLM).
- Assigns priority tier (HIGH, MEDIUM, LOW).
- Generates evidence-grounded explanation citing structured signals.
"""

from typing import Any

from sentinel.agents.threat_fusion.explainer import (
    generate_explanation_fallback,
    generate_threat_explanation,
)
from sentinel.agents.threat_fusion.scorer import calculate_risk_score
from sentinel.models.case import Case


async def fuse_threat_intelligence(
    case: Case,
    accumulated_signals: list[dict[str, Any]],
) -> tuple[int, str, str]:
    """
    Perform Threat Fusion across all intelligence streams:
    1. Deterministic score & priority calculation.
    2. Context-grounded explanation generation.

    Returns:
        tuple of (risk_score: int, priority_tier: str, explanation: str)
    """
    transaction_dict = case.transaction_data if isinstance(case.transaction_data, dict) else None

    # Step 1: Transparent auditable formula
    risk_score, priority_tier = calculate_risk_score(
        signals=accumulated_signals,
        transaction_data=transaction_dict,
    )

    # Step 2: Context-grounded plain-language explanation citing signals
    case_context = {
        "id": str(case.id),
        "status": case.status,
    }
    explanation = await generate_threat_explanation(
        signals=accumulated_signals,
        risk_score=risk_score,
        priority_tier=priority_tier,
        transaction_data=transaction_dict,
        case_context=case_context,
    )

    return risk_score, priority_tier, explanation


__all__ = [
    "calculate_risk_score",
    "generate_threat_explanation",
    "generate_explanation_fallback",
    "fuse_threat_intelligence",
]
