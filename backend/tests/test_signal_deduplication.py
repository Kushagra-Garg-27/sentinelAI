"""
Unit tests for specialist agent signal deduplication utilities.
"""

from sentinel.utils.signals import deduplicate_signals, get_signal_dedup_key


def test_deduplicate_signals_identical_duplicates():
    raw = [
        {"type": "authority_impersonation", "confidence": 0.95, "excerpt": "Victim was placed under digital arrest..."},
        {"type": "urgency_fear", "confidence": 0.76, "excerpt": "Immediate payment demanded"},
        {"type": "typology", "confidence": 0.94, "metadata": {"typology_label": "digital_arrest"}},
        # Exact duplicates
        {"type": "authority_impersonation", "confidence": 0.95, "excerpt": "Victim was placed under digital arrest..."},
        {"type": "urgency_fear", "confidence": 0.76, "excerpt": "Immediate payment demanded"},
        {"type": "typology", "confidence": 0.94, "metadata": {"typology_label": "digital_arrest"}},
    ]

    deduped = deduplicate_signals(raw)
    assert len(deduped) == 3
    assert deduped[0]["type"] == "authority_impersonation"
    assert deduped[1]["type"] == "urgency_fear"
    assert deduped[2]["type"] == "typology"


def test_deduplicate_signals_watchlist_and_entities():
    raw = [
        {
            "type": "watchlist_match",
            "confidence": 1.0,
            "metadata": {"entity_type": "phone", "entity_value": "9810011223", "entity_id": "e1"},
        },
        {
            "type": "watchlist_match",
            "confidence": 1.0,
            "metadata": {"entity_type": "upi", "entity_value": "mule@upi", "entity_id": "e2"},
        },
        # Duplicate of phone watchlist match
        {
            "type": "watchlist_match",
            "confidence": 1.0,
            "metadata": {"entity_type": "phone", "entity_value": "9810011223", "entity_id": "e1"},
        },
        # Entity link for same phone (should NOT be removed, different type!)
        {
            "type": "entity_link",
            "confidence": 1.0,
            "metadata": {"entity_type": "phone", "entity_value": "9810011223", "entity_id": "e1"},
        },
    ]

    deduped = deduplicate_signals(raw)
    assert len(deduped) == 3
    types = [(s["type"], s["metadata"]["entity_type"], s["metadata"]["entity_value"]) for s in deduped]
    assert ("watchlist_match", "phone", "9810011223") in types
    assert ("watchlist_match", "upi", "mule@upi") in types
    assert ("entity_link", "phone", "9810011223") in types


def test_deduplicate_signals_higher_confidence_kept():
    raw = [
        {"type": "authority_impersonation", "confidence": 0.60, "excerpt": "I am police officer"},
        {"type": "authority_impersonation", "confidence": 0.95, "excerpt": "I am police officer"},
    ]

    deduped = deduplicate_signals(raw)
    assert len(deduped) == 1
    assert deduped[0]["confidence"] == 0.95


def test_deduplicate_empty_and_malformed():
    assert deduplicate_signals([]) == []
    assert deduplicate_signals(None) == []
    assert deduplicate_signals(["not a dict", None, {}]) == []
