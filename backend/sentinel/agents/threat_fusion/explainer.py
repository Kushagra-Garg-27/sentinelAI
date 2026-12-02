"""
Threat Fusion — Explanation Generation.

Generates evidence-grounded plain-language intelligence explanations using Qwen3-8B
(or deterministic structured fallback when Ollama is offline).
Constrained strictly to cite structured input signals (architecture.md Section 5.5, Section 9).
"""

import logging
from typing import Any

import httpx

from sentinel.agents.threat_fusion.scorer import get_signal_contributions
from sentinel.config import get_settings
from sentinel.services.llm import (
    clear_last_llm_failure_reason,
    generate_completion,
)

logger = logging.getLogger("sentinel.threat_fusion.explainer")


EXPLAINER_SYSTEM_PROMPT = """You are SentinelAI Threat Fusion Intelligence Engine.
Your duty is to generate an objective, evidence-grounded fraud intelligence assessment for law enforcement and bank fraud analysts.
CRITICAL CONSTRAINTS:
1. Ground every statement strictly in the provided structured signals and evidence excerpts.
2. Cite specific signal types, confidence scores, and verbatim quotes where available.
3. Explicitly justify the assigned Risk Score and Priority Tier.
4. Note any gaps or conflicting signals (e.g. unverified audio, missing entity metadata).
5. Recommend concrete next steps for human analysts (e.g. bank freezing, watchlist confirmation, CDR analysis).
6. Do NOT hallucinate names, organizations, or facts not present in the provided signals.
Output plain markdown text with clear headings:
### Executive Summary
### Key Evidence & Signal Attribution
### Analyst Recommendations"""


def generate_explanation_fallback(
    signals: list[dict[str, Any]],
    risk_score: int,
    priority_tier: str,
    transaction_data: dict[str, Any] | None = None,
) -> str:
    """
    Deterministic synthesis generating a high-fidelity intelligence report
    when the local LLM server is offline.
    """
    typology_sig = next((s for s in signals if s.get("type") == "typology"), None)
    auth_sig = next((s for s in signals if s.get("type") == "authority_impersonation"), None)
    urgency_sig = next((s for s in signals if s.get("type") == "urgency_fear"), None)
    watchlist_sigs = [s for s in signals if s.get("type") == "watchlist_match"]
    link_sigs = [
        s
        for s in signals
        if s.get("type") == "entity_link"
        and float(s.get("confidence", 0.0)) > 0.0
        and (s.get("metadata") or {}).get("linked_case_ids")
    ]
    contribs = get_signal_contributions(signals)

    typology_label = typology_sig.get("metadata", {}).get("typology_label", "unclassified") if typology_sig else "unclassified"
    typology_conf = typology_sig.get("confidence", 0.0) if typology_sig else 0.0

    lines = []
    lines.append("### Executive Summary")
    if priority_tier == "HIGH":
        lines.append(
            f"**Critical Threat Detected (Risk Score: {risk_score}/100 — Priority: HIGH)**. "
            f"Evidence indicates a high-probability **{typology_label.replace('_', ' ').title()}** operation "
            f"(classification confidence: {typology_conf:.0%}). "
            "Immediate protective intervention is warranted based on corroborated indicators across intelligence streams."
        )
    elif priority_tier == "MEDIUM":
        lines.append(
            f"**Moderate Threat Detected (Risk Score: {risk_score}/100 — Priority: MEDIUM)**. "
            f"Evidence displays characteristics of **{typology_label.replace('_', ' ').title()}** "
            f"(classification confidence: {typology_conf:.0%}). "
            "Further manual analyst verification is advised before escalation."
        )
    else:
        if contribs:
            top_lbl = contribs[0]["label"]
            lines.append(
                f"**Low Threat / Baseline Incident (Risk Score: {risk_score}/100 — Priority: LOW)**. "
                f"Primary contributing indicator is **{top_lbl}** (typology: **{typology_label.replace('_', ' ').title()}**, "
                f"confidence: {typology_conf:.0%}). Monitoring or routine review is advised."
            )
        else:
            lines.append(
                f"**Low Threat / Baseline Incident (Risk Score: {risk_score}/100 — Priority: LOW)**. "
                "No contributing signals were found and no prior-case connections were found. "
                "Interaction appears routine or lacks actionable fraud indicators."
            )

    lines.append("\n### Key Evidence & Signal Attribution")
    evidence_points: list[str] = []

    # Emit bullets prioritized by positive score contribution so the top signal is always prominent
    emitted_types: set[str] = set()
    for contrib in contribs:
        stype = contrib["signal_type"]
        if stype in emitted_types:
            continue
        emitted_types.add(stype)

        if stype == "authority_impersonation" and auth_sig:
            excerpt = auth_sig.get("excerpt", "").strip()
            conf = auth_sig.get("confidence", 0.0)
            terms = auth_sig.get("metadata", {}).get("matched_terms", [])
            terms_str = f" (terms: {', '.join(terms)})" if terms else ""
            evidence_points.append(
                f"- **Authority Impersonation** (Confidence: {conf:.0%}): Caller/perpetrator simulated law enforcement or judicial authority{terms_str}. "
                f'Evidence citation: *"{excerpt}"*'
            )
        elif stype == "urgency_fear" and urgency_sig:
            excerpt = urgency_sig.get("excerpt", "").strip()
            conf = urgency_sig.get("confidence", 0.0)
            terms = urgency_sig.get("metadata", {}).get("matched_terms", [])
            terms_str = f" (terms: {', '.join(terms)})" if terms else ""
            evidence_points.append(
                f"- **Coercive Urgency & Isolation** (Confidence: {conf:.0%}): Coercive tactics and psychological isolation detected{terms_str}. "
                f'Evidence citation: *"{excerpt}"*'
            )
        elif stype == "watchlist_match" and watchlist_sigs:
            for ws in watchlist_sigs:
                ent = ws.get("metadata", {}).get("entity", "Unknown")
                etype = ws.get("metadata", {}).get("entity_type", "entity")
                priors = ws.get("metadata", {}).get("prior_cases_count", 1)
                evidence_points.append(
                    f"- **Watchlist Hit**: Entity `{ent}` ({etype}) is a confirmed fraudulent identifier linked to {priors} prior case(s)."
                )
        elif stype == "entity_link" and link_sigs:
            for ls in link_sigs:
                ent = ls.get("metadata", {}).get("entity_value", "Unknown")
                etype = ls.get("metadata", {}).get("entity_type", "entity")
                linked_cases = ls.get("metadata", {}).get("linked_case_ids", [])
                cluster_size = ls.get("metadata", {}).get("cluster_size", len(linked_cases) + 1)
                evidence_points.append(
                    f"- **Cross-Case Entity Linkage**: Entity `{ent}` ({etype}) links this incident to {len(linked_cases)} other active case(s) "
                    f"(Cluster community size: {cluster_size} cases). This strongly indicates coordinated multi-victim syndicate activity."
                )
        elif stype == "typology" and typology_sig:
            readable = typology_label.replace("_", " ").title()
            evidence_points.append(
                f"- **Typology Indicator — {readable}** (Confidence: {typology_conf:.0%}): "
                f"Behavioural features align with `{typology_label}`."
            )

    if transaction_data and isinstance(transaction_data, dict):
        amt = transaction_data.get("amount")
        bene = transaction_data.get("beneficiary_upi") or transaction_data.get("account_number")
        if amt:
            evidence_points.append(
                f"- **Financial Transaction**: Suspicious transfer attempt of ₹{amt:,.2f}"
                + (f" directed to `{bene}`." if bene else ".")
            )

    if not contribs:
        evidence_points.append(
            "- No contributing signals were found and no prior-case connections were found."
        )
    elif not link_sigs:
        evidence_points.append("- Prior-Case Connections: No prior-case connections were found.")

    lines.extend(evidence_points)

    lines.append("\n### Analyst Recommendations")
    recommendations = []
    if priority_tier == "HIGH":
        recommendations.append("1. **Emergency Account Freezing**: Coordinate with beneficiary bank nodal officers to restrict outbound transfers from linked UPI/bank accounts.")
        recommendations.append("2. **Watchlist Confirmation**: Confirm the unverified entities to automatically flag future inbound occurrences across the platform.")
        recommendations.append("3. **Cross-Case Syndicate Dossier**: Consolidate linked cases into a single investigative cluster for joint Cyber Cell inquiry.")
    elif priority_tier == "MEDIUM":
        recommendations.append("1. **Complainant Statement Verification**: Review call recordings and verify whether audio matches known synthetic or coercive scripts.")
        recommendations.append("2. **Target Account KYC Check**: Query bank/payment gateway for recent high-velocity inflows on the cited identifier.")
    else:
        recommendations.append("1. **Routine Closure or Re-indexing**: Archive evidence and re-index if additional transaction proof is submitted.")

    lines.extend(recommendations)
    return "\n".join(lines)


async def generate_threat_explanation_with_source(
    signals: list[dict[str, Any]],
    risk_score: int,
    priority_tier: str,
    transaction_data: dict[str, Any] | None = None,
    case_context: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """
    Generate an evidence-grounded threat explanation and report source.

    Returns:
        tuple of (explanation_text, explanation_source) where source is
        "llm" or "deterministic_template".
    """
    prompt = f"""Generate an intelligence assessment for Case {case_context.get('id', 'N/A') if case_context else 'N/A'}.

EVALUATION SUMMARY:
- Deterministic Risk Score: {risk_score}/100
- Priority Tier: {priority_tier}
- Transaction Details: {transaction_data or 'None provided'}

ACCUMULATED STRUCTURED SIGNALS:
{signals}

Write the assessment adhering strictly to the provided signals. Do not invent any details not provided."""

    try:
        clear_last_llm_failure_reason()
        completion = await generate_completion(
            prompt=prompt,
            system_prompt=EXPLAINER_SYSTEM_PROMPT,
            require_json=False,
            num_predict=getattr(get_settings(), "llm_num_predict_fusion", 400),
        )
        if completion and isinstance(completion, str) and len(completion.strip()) > 50:
            return completion.strip(), "llm"
    except (httpx.HTTPError, OSError, ValueError, RuntimeError) as exc:
        logger.warning("Error calling LLM for threat explanation: %s", exc)

    fallback = generate_explanation_fallback(
        signals=signals,
        risk_score=risk_score,
        priority_tier=priority_tier,
        transaction_data=transaction_data,
    )
    return fallback, "deterministic_template"


async def generate_threat_explanation(
    signals: list[dict[str, Any]],
    risk_score: int,
    priority_tier: str,
    transaction_data: dict[str, Any] | None = None,
    case_context: dict[str, Any] | None = None,
) -> str:
    """
    Generate an evidence-grounded threat explanation.
    Uses configured LLM if available, otherwise falls back to deterministic synthesis.
    """
    text, _ = await generate_threat_explanation_with_source(
        signals=signals,
        risk_score=risk_score,
        priority_tier=priority_tier,
        transaction_data=transaction_data,
        case_context=case_context,
    )
    return text
