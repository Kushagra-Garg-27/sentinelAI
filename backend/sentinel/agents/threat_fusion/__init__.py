"""
Threat Fusion module — architecture.md Section 5.5.

Combines structured outputs from Voice, Fraud, and Graph Intelligence.
- Calculates risk score via transparent, auditable formula (NOT the LLM).
- Assigns priority tier (HIGH, MEDIUM, LOW).
- Generates evidence-grounded explanation citing structured signals.
"""

import logging
from typing import Any

from sentinel.agents.threat_fusion.explainer import (
    generate_explanation_fallback,
    generate_threat_explanation,
    generate_threat_explanation_with_source,
)
from sentinel.agents.threat_fusion.grounding import validate_explanation
from sentinel.agents.threat_fusion.scorer import (
    calculate_risk_score,
    explanation_names_top_signal,
    get_signal_contributions,
)
from sentinel.models.case import Case

logger = logging.getLogger("sentinel.threat_fusion")


def finalize_threat_explanation(
    *,
    case: Case,
    accumulated_signals: list[dict[str, Any]],
    entities_for_grounding: list[Any],
    ocr_text: str | None,
    risk_score: int,
    priority_tier: str,
    explanation: str,
    explanation_source: str,
    transaction_data: dict[str, Any] | None,
) -> tuple[str, str, dict[str, Any]]:
    """
    Validate LLM explanation grounding, enforce FR-016 top-signal attribution
    by construction when passed, and fall back to deterministic template on hard violations.
    """
    structured_input = {
        "entities": entities_for_grounding,
        "transaction_data": case.transaction_data,
        "complaint_text": case.complaint_text,
        "transcript": case.transcript,
        "ocr_text": ocr_text,
        "signals": accumulated_signals,
        "risk_score": risk_score,
        "priority_tier": priority_tier,
        "explanation_source": explanation_source,
    }
    grounding = validate_explanation(explanation, structured_input)
    grounding_summary: dict[str, Any] = {
        "passed": grounding["passed"],
        "violations": [
            {"kind": v["kind"], "value": v["value"]} for v in grounding["violations"]
        ],
        "soft_warnings": [
            {"kind": w["kind"], "value": w["value"]} for w in grounding["soft_warnings"]
        ],
        "soft_warning_count": len(grounding["soft_warnings"]),
        "top_signal_not_named": any(
            w["kind"] == "top_signal_not_named" for w in grounding["soft_warnings"]
        ),
    }

    if not grounding["passed"] and explanation_source == "llm":
        logger.warning(
            "LLM explanation failed grounding check for case %s (%d violation(s)); using deterministic template.",
            str(case.id)[:8],
            len(grounding["violations"]),
        )
        explanation = generate_explanation_fallback(
            signals=accumulated_signals,
            risk_score=risk_score,
            priority_tier=priority_tier,
            transaction_data=transaction_data,
        )
        explanation_source = "deterministic_template"
    elif grounding["passed"] and explanation_source == "llm":
        contribs = get_signal_contributions(accumulated_signals)
        if contribs:
            top = contribs[0]
            has_label = explanation_names_top_signal(
                explanation,
                {"label": top["label"], "aliases": top["aliases"], "entity": None},
            )
            entity_val = top.get("entity")
            needs_entity = (
                top["signal_type"] in {"entity_link", "watchlist_match"}
                and bool(entity_val)
                and str(entity_val).lower() not in explanation.lower()
            )
            if not has_label or needs_entity:
                pts = float(top["points"])
                pts_str = f"+{round(pts)}" if pts.is_integer() else f"+{round(pts, 1)}"
                ent_suffix = f" for {entity_val}" if needs_entity else ""
                appended = f"Top contributing signal: {top['label']}{ent_suffix} ({pts_str})."
                sep = "" if explanation.endswith(("\n", " ")) else " "
                candidate_text = f"{explanation.rstrip()}{sep}{appended}"
                recheck = validate_explanation(
                    candidate_text,
                    {**structured_input, "explanation_source": "llm"},
                )
                if recheck["passed"]:
                    explanation = candidate_text
                    explanation_source = "llm+top_signal_appended"
                    grounding_summary["passed"] = True
                    grounding_summary["violations"] = []
                else:
                    explanation = generate_explanation_fallback(
                        signals=accumulated_signals,
                        risk_score=risk_score,
                        priority_tier=priority_tier,
                        transaction_data=transaction_data,
                    )
                    explanation_source = "deterministic_template"
                    grounding_summary["passed"] = False
                    grounding_summary["violations"] = [
                        {"kind": v["kind"], "value": v["value"]} for v in recheck["violations"]
                    ]

    return explanation, explanation_source, grounding_summary


async def fuse_threat_intelligence_with_meta(
    case: Case,
    accumulated_signals: list[dict[str, Any]],
    extracted_entities: list[dict[str, Any]] | None = None,
    ocr_text: str | None = None,
) -> tuple[int, str, str, str, dict[str, Any]]:
    """
    Perform Threat Fusion across all intelligence streams, validate explanation grounding,
    and return (risk_score, priority_tier, explanation, explanation_source, grounding_report).
    """
    transaction_dict = case.transaction_data if isinstance(case.transaction_data, dict) else None

    # Step 1: Transparent auditable formula
    risk_score, priority_tier = calculate_risk_score(
        signals=accumulated_signals,
        transaction_data=transaction_dict,
    )

    entities_for_grounding: list[Any] = list(extracted_entities or [])
    if not entities_for_grounding and getattr(case, "entity_links", None):
        entities_for_grounding = [
            link.entity for link in case.entity_links if getattr(link, "entity", None) is not None
        ]

    serialized_entities = [
        {
            "type": ent.get("type") if isinstance(ent, dict) else getattr(ent, "type", "entity"),
            "value": ent.get("value") if isinstance(ent, dict) else getattr(ent, "value", None),
        }
        for ent in entities_for_grounding
        if (ent.get("value") if isinstance(ent, dict) else getattr(ent, "value", None))
    ]

    # Step 2: Context-grounded plain-language explanation citing signals
    case_context = {
        "id": str(case.id),
        "status": case.status,
        "entities": serialized_entities,
    }
    explanation, explanation_source = await generate_threat_explanation_with_source(
        signals=accumulated_signals,
        risk_score=risk_score,
        priority_tier=priority_tier,
        transaction_data=transaction_dict,
        case_context=case_context,
    )

    explanation, explanation_source, grounding_summary = finalize_threat_explanation(
        case=case,
        accumulated_signals=accumulated_signals,
        entities_for_grounding=entities_for_grounding,
        ocr_text=ocr_text,
        risk_score=risk_score,
        priority_tier=priority_tier,
        explanation=explanation,
        explanation_source=explanation_source,
        transaction_data=transaction_dict,
    )

    return risk_score, priority_tier, explanation, explanation_source, grounding_summary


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
    risk_score, priority_tier, explanation, _, _ = await fuse_threat_intelligence_with_meta(
        case=case,
        accumulated_signals=accumulated_signals,
    )
    return risk_score, priority_tier, explanation


__all__ = [
    "calculate_risk_score",
    "fuse_threat_intelligence",
    "fuse_threat_intelligence_with_meta",
    "generate_explanation_fallback",
    "generate_threat_explanation",
    "generate_threat_explanation_with_source",
    "validate_explanation",
]
