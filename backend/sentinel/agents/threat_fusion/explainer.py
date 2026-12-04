"""
Threat Fusion — Explanation Generation.

Generates evidence-grounded plain-language intelligence explanations using Qwen3-8B
(or deterministic structured fallback when Ollama is offline).
Constrained strictly to cite structured input signals (architecture.md Section 5.5, Section 9).
"""

import logging
from typing import Any

import httpx
from pydantic import BaseModel, Field

from sentinel.agents.threat_fusion.scorer import get_signal_contributions
from sentinel.config import get_settings
from sentinel.services.llm import (
    clear_last_llm_failure_reason,
    generate_completion,
)

logger = logging.getLogger("sentinel.threat_fusion.explainer")

_EMPTY_STATE_TEXT = "No contributing signals were found. No prior case connections found."


class FusionExplanationLLMResponse(BaseModel):
    """Structured JSON schema passed to Ollama for Threat Fusion explanation."""

    summary: str = Field(min_length=20)


EXPLAINER_SYSTEM_PROMPT = """You are SentinelAI Threat Fusion Explainer.
Output strictly valid JSON matching {"summary": "..."}.
Inside "summary", write a concise forensic analyst summary in plain text:
1. Plain text only (no markdown headings, no ###, no bold **, no bullets).
2. Maximum 90 words total across 1 to 4 short lines.
3. Line 1 MUST state what fraud behavior or risk indicator was detected and name the Top Contributing Signal verbatim in words.
4. Do NOT state, quote, or mention any risk score or priority tier.
5. Cite ONLY phone numbers, UPI IDs, bank accounts, amounts, and brief evidence explicitly listed in Allowed Entities, Transaction Summary, or Top Signals.
6. If Top Contributing Signal is NONE, set "summary" to exact text:
No contributing signals were found. No prior case connections found."""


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


def _signal_sort_key(signal: dict[str, Any]) -> tuple[float, float]:
    contribs = get_signal_contributions([signal])
    pts = float(contribs[0]["points"]) if contribs else 0.0
    conf = float(signal.get("confidence", 0.0)) if isinstance(signal, dict) else 0.0
    return (pts, conf)


def _format_signal_summary(signal: dict[str, Any]) -> str:
    contribs = get_signal_contributions([signal])
    label = contribs[0]["label"] if contribs else str(signal.get("type") or "signal")
    conf = float(signal.get("confidence", 0.0))
    meta = signal.get("metadata") if isinstance(signal.get("metadata"), dict) else {}
    parts = [f"{label} (type={signal.get('type')}, conf={conf:.2f})"]
    if meta.get("typology_label"):
        parts.append(f"typology={meta['typology_label']}")
    entity_val = meta.get("entity_value") or meta.get("entity")
    if entity_val:
        parts.append(f"entity={entity_val}")
    if meta.get("cluster_size"):
        parts.append(f"cluster_size={meta['cluster_size']}")
    linked = meta.get("linked_case_ids")
    if isinstance(linked, list) and linked:
        parts.append(f"linked_cases={len(linked)}")
    excerpt = str(signal.get("excerpt") or "").strip()
    if excerpt:
        short_excerpt = excerpt[:120] + ("..." if len(excerpt) > 120 else "")
        parts.append(f'evidence="{short_excerpt}"')
    return "; ".join(parts)


def _build_allowed_entities_list(
    top_signals: list[dict[str, Any]],
    transaction_data: dict[str, Any] | None,
    case_context: dict[str, Any] | None,
) -> list[str]:
    seen: set[str] = set()
    items: list[str] = []

    def _add(label: str, val: Any) -> None:
        if val is None:
            return
        sval = str(val).strip()
        if not sval:
            return
        entry = f"{label} {sval}"
        if entry.lower() not in seen:
            seen.add(entry.lower())
            items.append(entry)

    if case_context and isinstance(case_context.get("entities"), list):
        for ent in case_context["entities"]:
            if isinstance(ent, dict):
                _add(str(ent.get("type") or "entity"), ent.get("value"))
            else:
                _add(str(getattr(ent, "type", "entity")), getattr(ent, "value", None))

    for sig in top_signals:
        meta = sig.get("metadata") if isinstance(sig, dict) else None
        if isinstance(meta, dict):
            _add(str(meta.get("entity_type") or "entity"), meta.get("entity_value") or meta.get("entity"))

    if isinstance(transaction_data, dict):
        for key in ("upi_id", "beneficiary_upi", "payee_upi", "phone", "phone_number", "account_number", "bank_account"):
            if transaction_data.get(key):
                _add(key, transaction_data[key])
    return items


def _build_fusion_prompt(
    signals: list[dict[str, Any]],
    transaction_data: dict[str, Any] | None,
    case_context: dict[str, Any] | None,
) -> str:
    contribs = get_signal_contributions(signals)
    top_label = contribs[0]["label"] if contribs else "NONE"
    ranked_signals = sorted(
        [s for s in (signals or []) if isinstance(s, dict)],
        key=_signal_sort_key,
        reverse=True,
    )[:5]

    allowed_entities = _build_allowed_entities_list(ranked_signals, transaction_data, case_context)
    entities_line = ", ".join(allowed_entities) if allowed_entities else "None"

    tx_parts: list[str] = []
    if isinstance(transaction_data, dict):
        amt = transaction_data.get("amount")
        if amt is not None:
            tx_parts.append(f"amount=INR {amt}")
    tx_line = ", ".join(tx_parts) if tx_parts else "None"

    if ranked_signals:
        sig_lines = "\n".join(
            f"{idx}. {_format_signal_summary(sig)}"
            for idx, sig in enumerate(ranked_signals, start=1)
        )
    else:
        sig_lines = "None"

    case_id = case_context.get("id", "N/A") if case_context else "N/A"
    if top_label == "NONE":
        directive = f'Top Contributing Signal is NONE. Output summary: "{_EMPTY_STATE_TEXT}"'
    else:
        directive = (
            f'Summarize in 2 to 4 short plain-text lines (<=90 words total), no headings, '
            f'starting Line 1 by describing what was detected and naming "{top_label}" verbatim without stating score or tier.'
        )

    return (
        f"Case: {case_id}\n"
        f"Top Contributing Signal: {top_label}\n"
        f"Transaction Summary: {tx_line}\n"
        f"Allowed Entities: {entities_line}\n"
        f"Top Signals (max 5):\n{sig_lines}\n"
        f"{directive}"
    )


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
    prompt = _build_fusion_prompt(
        signals=signals,
        transaction_data=transaction_data,
        case_context=case_context,
    )

    try:
        clear_last_llm_failure_reason()
        completion = await generate_completion(
            prompt=prompt,
            system_prompt=EXPLAINER_SYSTEM_PROMPT,
            require_json=True,
            schema_model=FusionExplanationLLMResponse,
            num_predict=getattr(get_settings(), "llm_num_predict_fusion", 400),
        )
        extracted_text = (
            str(completion.get("summary") or "").strip()
            if isinstance(completion, dict)
            else (completion.strip() if isinstance(completion, str) else "")
        )
        if len(extracted_text) >= 20:
            return extracted_text, "llm"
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
