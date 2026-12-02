"""
Threat Fusion Module automated tests.

Tests transparent risk score calculations, priority tier thresholds,
and evidence-grounded explanation generation.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.threat_fusion.explainer import (
    generate_explanation_fallback,
    generate_threat_explanation,
)
from sentinel.agents.threat_fusion.scorer import calculate_risk_score
from sentinel.models.case import Case


def test_scorer_high_priority_digital_arrest():
    """Verify digital arrest with authority and urgency produces HIGH priority score >= 75."""
    signals = [
        {
            "type": "authority_impersonation",
            "confidence": 0.9,
            "excerpt": "This is Inspector Sharma from Mumbai Crime Branch",
        },
        {
            "type": "urgency_fear",
            "confidence": 0.85,
            "excerpt": "Do not disconnect or we will arrest you immediately",
        },
        {
            "type": "typology",
            "confidence": 0.95,
            "metadata": {"typology_label": "digital_arrest"},
        },
    ]
    score, tier = calculate_risk_score(signals, transaction_data={"amount": 200000})
    assert score >= 75
    assert tier == "HIGH"


def test_scorer_watchlist_critical_boost():
    """Verify confirmed watchlist match gives +40 critical boost."""
    signals = [
        {
            "type": "watchlist_match",
            "confidence": 1.0,
            "metadata": {"entity": "mule.scam@okhdfcbank", "prior_cases_count": 3},
        },
        {
            "type": "authority_impersonation",
            "confidence": 0.8,
            "excerpt": "CBI verification cell",
        },
    ]
    score, tier = calculate_risk_score(signals)
    # 40 + 24 + 5 baseline = 69 -> MEDIUM or HIGH
    assert score >= 65
    assert tier in ["MEDIUM", "HIGH"]


def test_scorer_legitimate_penalty():
    """Verify legitimate interaction penalizes score down to 0 and LOW tier."""
    signals = [
        {
            "type": "typology",
            "confidence": 0.9,
            "metadata": {"typology_label": "legitimate"},
        }
    ]
    score, tier = calculate_risk_score(signals)
    assert score == 0
    assert tier == "LOW"


def test_scorer_empty_signals():
    """Verify empty signals return 0 score and LOW priority."""
    score, tier = calculate_risk_score([])
    assert score == 0
    assert tier == "LOW"


def test_explanation_fallback_grounding():
    """Verify fallback explanation accurately cites signals and recommends analyst steps."""
    signals = [
        {
            "type": "authority_impersonation",
            "confidence": 0.92,
            "excerpt": "I am Deputy Commissioner Verma from ED",
            "metadata": {"matched_terms": ["ed", "deputy commissioner"]},
        },
        {
            "type": "urgency_fear",
            "confidence": 0.88,
            "excerpt": "Keep the Skype video call connected or facing immediate seizure",
            "metadata": {"matched_terms": ["skype", "immediate seizure"]},
        },
        {
            "type": "typology",
            "confidence": 0.95,
            "metadata": {"typology_label": "digital_arrest"},
        },
        {
            "type": "entity_link",
            "confidence": 1.0,
            "excerpt": "Shared UPI 'fraud99@okhdfcbank' links this case with 2 prior cases",
            "metadata": {
                "entity_value": "fraud99@okhdfcbank",
                "entity_type": "upi",
                "linked_case_ids": ["case-101", "case-102"],
                "cluster_size": 3,
            },
        },
    ]
    tx = {"amount": 500000, "beneficiary_upi": "fraud99@okhdfcbank"}
    explanation = generate_explanation_fallback(
        signals=signals,
        risk_score=92,
        priority_tier="HIGH",
        transaction_data=tx,
    )

    # Must contain sections
    assert "### Executive Summary" in explanation
    assert "### Key Evidence & Signal Attribution" in explanation
    assert "### Analyst Recommendations" in explanation

    # Must cite specific evidence
    assert "Digital Arrest" in explanation
    assert "Deputy Commissioner Verma from ED" in explanation
    assert "fraud99@okhdfcbank" in explanation
    assert "500,000" in explanation
    assert "Emergency Account Freezing" in explanation


@pytest.mark.asyncio
async def test_generate_threat_explanation_offline():
    """Test generate_threat_explanation executes cleanly even when Ollama is offline."""
    signals = [
        {
            "type": "typology",
            "confidence": 0.85,
            "metadata": {"typology_label": "customs_courier_scam"},
        }
    ]
    text = await generate_threat_explanation(
        signals=signals,
        risk_score=50,
        priority_tier="MEDIUM",
        case_context={"id": "test-uuid-123"},
    )
    assert len(text) > 50
    assert "Medium" in text or "MEDIUM" in text or "Customs Courier Scam" in text


def test_zero_contributing_signals_states_empty_state():
    """PRD §9 / FR-016: zero contributing signals explicitly states empty signal and graph state."""
    for sigs in (
        [],
        [{"type": "typology", "confidence": 0.6, "metadata": {"typology_label": "other_fraud"}}],
        [{"type": "typology", "confidence": 0.9, "metadata": {"typology_label": "legitimate"}}],
    ):
        text = generate_explanation_fallback(
            signals=sigs,
            risk_score=0,
            priority_tier="LOW",
        ).lower()
        assert "no contributing signals were found" in text
        assert "no prior-case connections were found" in text


@pytest.mark.asyncio
async def test_heuristic_top_contributing_signal_named_over_200_dataset_cases(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify heuristic explanations name the top contributing signal on 100% of >=200 dataset cases."""
    from sentinel.agents.threat_fusion.scorer import (
        explanation_names_top_signal,
        get_signal_contributions,
    )
    from sentinel.config import get_settings
    from sentinel.services import analysis_service
    from sentinel.services.dataset_loader import read_batch_cases

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_enabled", False)

    items = (
        read_batch_cases(1)[:50]
        + read_batch_cases(2)[:100]
        + read_batch_cases(4)[:50]
        + read_batch_cases(5)[:25]
    )
    assert len(items) == 225

    case_ids = []
    for item in items:
        cid = uuid.uuid4()
        db_session.add(
            Case(
                id=cid,
                status="submitted",
                complaint_text=item["complaint_text"],
                transcript=item["transcript"],
                transaction_data=item["transaction_data"],
            )
        )
        case_ids.append(cid)
    await db_session.commit()

    contrib_cases = 0
    top_named = 0
    for cid in case_ids:
        analyzed = await analysis_service.analyze_case(cid, db_session)
        contribs = get_signal_contributions(analyzed.signals or [])
        expl = analyzed.explanation or ""
        if contribs:
            contrib_cases += 1
            if explanation_names_top_signal(expl, contribs[0]):
                top_named += 1
        else:
            low = expl.lower()
            assert "no contributing signals were found" in low
            assert "no prior-case connections were found" in low

    assert contrib_cases > 0
    assert top_named == contrib_cases

