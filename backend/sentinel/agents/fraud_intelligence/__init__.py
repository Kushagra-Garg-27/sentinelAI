"""
Fraud Intelligence module — architecture.md Section 5.3.

Responsibilities:
- Classify fraud typology using Qwen3-8B against fixed taxonomy (FR-008).
- Perform deterministic watchlist lookup query via SQL (FR-009).
- Return structured signals for Threat Fusion.
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.fraud_intelligence.typology import classify_typology
from sentinel.agents.fraud_intelligence.watchlist import check_watchlist
from sentinel.models.case import Case


async def analyze_fraud(
    case: Case,
    db: AsyncSession,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """
    Execute Fraud Intelligence analysis for a Case.

    Returns:
        tuple of (typology_info, fraud_signals)
    """
    # 1. Gather text for typology classification
    text_content = f"{case.complaint_text or ''}\n{case.transcript or ''}"
    if case.transaction_data:
        text_content += f"\nTransactions: {case.transaction_data}"

    typology_info = await classify_typology(text_content.strip())

    # Build structured signals
    signals: list[dict[str, Any]] = []
    typo_source = typology_info.get("source", "heuristic_fallback")
    typo_model = typology_info.get("model")

    # Add typology signal
    signals.append({
        "type": "typology",
        "confidence": typology_info.get("confidence", 0.70),
        "excerpt": f"Classified as '{typology_info.get('typology_label')}': {typology_info.get('rationale')}",
        "source": typo_source,
        "model": typo_model,
        "metadata": {
            "typology_label": typology_info.get("typology_label"),
            "engine": typology_info.get("engine", "heuristic_fallback"),
        },
    })

    # 3. Check deterministic watchlist matches
    watchlist_signals = await check_watchlist(case, db)
    signals.extend(watchlist_signals)

    return typology_info, signals


__all__ = ["analyze_fraud", "check_watchlist", "classify_typology"]
