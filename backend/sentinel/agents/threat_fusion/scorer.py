"""
Threat Fusion — Mathematical Risk Scorer and Priority Tier Assignment.

Calculates a transparent, auditable 0-100 risk score based on structured signals
from Voice, Fraud, and Graph Intelligence (architecture.md Section 5.5, FR-015, FR-018).
"""

from typing import Any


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
