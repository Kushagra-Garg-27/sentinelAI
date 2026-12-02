"""
Threat Fusion — Mathematical Risk Scorer and Priority Tier Assignment.

Calculates a transparent, auditable 0-100 risk score based on structured signals
from Voice, Fraud, and Graph Intelligence (architecture.md Section 5.5, FR-015, FR-018).
"""

from typing import Any


def get_signal_contributions(signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return positive risk-score contributions per signal sorted descending by points."""
    contributions: list[dict[str, Any]] = []
    for sig in signals or []:
        if not isinstance(sig, dict):
            continue
        stype = str(sig.get("type") or "")
        conf = float(sig.get("confidence", 0.7))
        meta = sig.get("metadata") if isinstance(sig.get("metadata"), dict) else {}

        if stype == "authority_impersonation":
            contributions.append({
                "signal_type": "authority_impersonation",
                "points": 30.0 * conf,
                "label": "Authority Impersonation",
                "entity": None,
                "aliases": ("authority impersonation", "authority_impersonation"),
            })
        elif stype == "urgency_fear":
            contributions.append({
                "signal_type": "urgency_fear",
                "points": 25.0 * conf,
                "label": "Coercive Urgency & Isolation",
                "entity": None,
                "aliases": (
                    "coercive urgency & isolation",
                    "urgency & isolation",
                    "coercive urgency",
                    "urgency_fear",
                ),
            })
        elif stype == "typology":
            label = str(meta.get("typology_label") or "").strip().lower()
            if label == "digital_arrest":
                pts = 25.0 * conf
            elif label in {"customs_courier_scam", "investment_sebi_fraud", "sextortion"}:
                pts = 20.0 * conf
            elif label in {"legitimate", "other_fraud", ""}:
                pts = 0.0
            else:
                pts = 15.0 * conf
            if pts > 0:
                readable = label.replace("_", " ")
                contributions.append({
                    "signal_type": "typology",
                    "points": pts,
                    "label": readable.title(),
                    "entity": None,
                    "aliases": (readable, label),
                })
        elif stype == "watchlist_match":
            entity_val = meta.get("entity") or meta.get("entity_value")
            aliases = ["watchlist hit", "watchlist_match", "watchlist"]
            if entity_val:
                aliases.append(str(entity_val).lower())
            contributions.append({
                "signal_type": "watchlist_match",
                "points": 40.0 * conf,
                "label": "Watchlist Hit",
                "entity": str(entity_val) if entity_val else None,
                "aliases": tuple(aliases),
            })
        elif stype == "entity_link" and conf > 0.0 and meta.get("linked_case_ids"):
            cluster_size = meta.get("cluster_size", 0)
            pts = 25.0 if cluster_size >= 3 else 15.0
            entity_val = meta.get("entity_value") or meta.get("entity")
            aliases = ["cross-case entity linkage", "entity_link", "entity linkage"]
            if entity_val:
                aliases.append(str(entity_val).lower())
            contributions.append({
                "signal_type": "entity_link",
                "points": pts,
                "label": "Cross-Case Entity Linkage",
                "entity": str(entity_val) if entity_val else None,
                "aliases": tuple(aliases),
            })

    contributions.sort(key=lambda c: c["points"], reverse=True)
    return contributions


def explanation_names_top_signal(
    explanation: str,
    top_contribution: dict[str, Any],
) -> bool:
    """Return True if explanation names the top contributing signal label or entity value."""
    if not explanation or not top_contribution:
        return False
    low = explanation.lower()
    entity_val = top_contribution.get("entity")
    if entity_val and str(entity_val).lower() in low:
        return True
    for alias in top_contribution.get("aliases") or ():
        if alias and str(alias).lower() in low:
            return True
    return False


def calculate_risk_score(
    signals: list[dict[str, Any]],
    transaction_data: dict[str, Any] | None = None,
) -> tuple[int, str]:
    """
    Calculate an auditable risk score (0–100) and priority tier.

    Components:
    - Linguistic Voice Signals:
        - authority_impersonation: up to +30 pts
        - urgency_fear: up to +25 pts
    - Typology Classification:
        - digital_arrest: up to +25 pts
        - customs_courier_scam / investment / sextortion: up to +20 pts
        - legitimate: -60 pts (penalty)
    - Watchlist Match:
        - confirmed entity on watchlist: +40 pts (critical boost)
    - Graph Cross-Case Linking:
        - shared entity with prior cases: +15 to +25 pts
    - Financial Scale:
        - amount >= ₹1,00,000: +5 pts

    Returns:
        tuple of (risk_score: int, priority_tier: str)
    """
    if not signals:
        return 0, "LOW"

    score = 0.0
    has_fraud_indicators = False

    for sig in signals:
        stype = sig.get("type")
        conf = float(sig.get("confidence", 0.7))
        meta = sig.get("metadata", {})

        if stype == "authority_impersonation":
            score += 30.0 * conf
            has_fraud_indicators = True

        elif stype == "urgency_fear":
            score += 25.0 * conf
            has_fraud_indicators = True

        elif stype == "typology":
            label = meta.get("typology_label", "")
            if label == "digital_arrest":
                score += 25.0 * conf
                has_fraud_indicators = True
            elif label in ["customs_courier_scam", "investment_sebi_fraud", "sextortion"]:
                score += 20.0 * conf
                has_fraud_indicators = True
            elif label == "legitimate":
                score -= 60.0 * conf
            elif label != "other_fraud":
                score += 15.0 * conf
                has_fraud_indicators = True

        elif stype == "watchlist_match":
            score += 40.0 * conf
            has_fraud_indicators = True

        elif stype == "entity_link":
            if conf > 0.0 and meta.get("linked_case_ids"):
                cluster_size = meta.get("cluster_size", 0)
                if cluster_size >= 3:
                    score += 25.0  # Organized multi-case fraud ring
                else:
                    score += 15.0
                has_fraud_indicators = True

    # Financial transaction factor
    if transaction_data and isinstance(transaction_data, dict):
        amt = transaction_data.get("amount")
        if amt and isinstance(amt, (int, float)) and amt >= 100000:
            score += 5.0

    # If any positive indicator was detected, add a baseline of 5 pts
    if has_fraud_indicators and score > 0:
        score += 5.0

    # Clamp between 0 and 100
    final_score = int(max(0, min(100, round(score))))

    # Map priority tier (FR-018)
    if final_score >= 75:
        priority_tier = "HIGH"
    elif final_score >= 45:
        priority_tier = "MEDIUM"
    else:
        priority_tier = "LOW"

    return final_score, priority_tier
