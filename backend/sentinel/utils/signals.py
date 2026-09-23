"""
SentinelAI — Intelligence Signal Utilities.

Provides robust deduplication and normalization for signals emitted across
Voice, Fraud, Graph, and Threat Fusion intelligence stages.
"""

from typing import Any


def get_signal_dedup_key(sig: dict[str, Any]) -> str:
    """
    Generate a canonical uniqueness key for a specialist agent signal.
    """
    if not isinstance(sig, dict):
        return ""

    sig_type = str(sig.get("type", "")).strip().lower()
    if not sig_type:
        return ""

    meta = sig.get("metadata") or {}
    if not isinstance(meta, dict):
        meta = {}

    # 1. Typology signals: exactly one per case / typology label
    if sig_type == "typology":
        label = meta.get("typology_label") or meta.get("typology") or sig.get("label") or ""
        return f"typology:{label.strip().lower()}"

    # 2. Watchlist matches: key on entity type + entity value or entity id
    if sig_type == "watchlist_match":
        val = meta.get("entity_value") or meta.get("entity_id") or ""
        if val:
            etype = meta.get("entity_type", "")
            return f"watchlist_match:{etype}:{str(val).strip().lower()}"
        return f"watchlist_match:{str(sig.get('excerpt', '')).strip().lower()}"

    # 3. Entity links (cross-case links): key on entity type + entity value or entity id
    if sig_type in ("entity_link", "cross_case_link", "graph_link"):
        val = meta.get("entity_value") or meta.get("entity_id") or ""
        if val:
            etype = meta.get("entity_type", "")
            return f"entity_link:{etype}:{str(val).strip().lower()}"
        return f"entity_link:{str(sig.get('excerpt', '')).strip().lower()}"

    # 4. Voice / Linguistic signals (authority_impersonation, urgency_fear) or general signals:
    # Keyed by type + excerpt string
    excerpt = str(sig.get("excerpt", "")).strip().lower()
    return f"{sig_type}:{excerpt}"


def deduplicate_signals(signals: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """
    Deduplicate specialist agent signals.
    Preserves stage order while eliminating duplicate signals
    and retaining the highest-confidence occurrence.
    """
    if not signals:
        return []

    seen: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    for sig in signals:
        if not isinstance(sig, dict):
            continue
        key = get_signal_dedup_key(sig)
        if not key:
            continue

        if key not in seen:
            seen[key] = sig
            order.append(key)
        else:
            # If current instance has higher confidence, update the stored signal
            existing_conf = float(seen[key].get("confidence", 0) or 0)
            current_conf = float(sig.get("confidence", 0) or 0)
            if current_conf > existing_conf:
                seen[key] = sig

    return [seen[k] for k in order]
