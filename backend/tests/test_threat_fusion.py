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


@pytest.mark.asyncio
async def test_explainer_llm_prompt_budget_top5_and_empty_state(monkeypatch: pytest.MonkeyPatch):
    """Item 8.3: Fusion passes top 5 signals + allowed entities (no score/tier/blobs), num_predict=400, plain text."""
    import json
    from types import SimpleNamespace

    import httpx

    from sentinel.agents.threat_fusion import explainer as explainer_mod
    from sentinel.agents.threat_fusion import fuse_threat_intelligence_with_meta
    from sentinel.services import llm as llm_mod

    llm_mod.reset_ollama_status_cache()
    active_settings = SimpleNamespace(
        ollama_base_url="http://mock-ollama:11434",
        llm_model_name="qwen2.5:3b",
        llm_enabled=True,
        llm_seed=42,
        llm_disable_thinking=False,
        llm_timeout_seconds=10,
        llm_keep_alive="30m",
        llm_num_ctx=4096,
        llm_max_concurrency=1,
        llm_num_predict_fusion=400,
    )
    monkeypatch.setattr(llm_mod, "get_settings", lambda: active_settings)
    monkeypatch.setattr(explainer_mod, "get_settings", lambda: active_settings)

    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b"}]})
        if request.url.path == "/api/generate":
            body = json.loads(request.content.decode("utf-8"))
            captured_payloads.append(body)
            prompt_text = body.get("prompt", "")
            if "Top Contributing Signal: NONE" in prompt_text:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            {
                                "summary": "No contributing signals were found. No prior case connections found."
                            }
                        )
                    },
                )
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        {
                            "summary": (
                                "Watchlist Hit detected linking mule@oksbi with repeated impersonation reports.\n"
                                "Immediate analyst review recommended for INR 150,000 transaction."
                            )
                        }
                    )
                },
            )
        return httpx.Response(404)

    original_async_client = httpx.AsyncClient

    def _patched_client(**kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original_async_client(**kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", _patched_client)

    many_signals = [
        {
            "type": "watchlist_match",
            "confidence": 1.0,
            "metadata": {"entity": "mule@oksbi", "prior_cases_count": 3},
        },
        {
            "type": "authority_impersonation",
            "confidence": 0.9,
            "excerpt": "Fake CBI warning",
        },
        {
            "type": "urgency_fear",
            "confidence": 0.85,
            "excerpt": "Transfer right now",
        },
        {
            "type": "typology",
            "confidence": 0.8,
            "metadata": {"typology_label": "digital_arrest"},
        },
        {
            "type": "entity_link",
            "confidence": 0.75,
            "metadata": {"entity_value": "9810011223", "linked_case_ids": ["a", "b"], "cluster_size": 3},
        },
        {
            "type": "typology",
            "confidence": 0.1,
            "metadata": {"typology_label": "other_fraud", "sentinel_marker": "LOWEST_SIGNAL_EXCLUDED"},
        },
    ]
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="UNIQUE_RAW_COMPLAINT_BLOB_DO_NOT_SEND",
        transcript="UNIQUE_RAW_TRANSCRIPT_BLOB_DO_NOT_SEND",
        transaction_data={"amount": 150000, "upi_id": "mule@oksbi"},
    )
    score, tier, expl, src, grounding = await fuse_threat_intelligence_with_meta(
        case=case,
        accumulated_signals=many_signals,
        extracted_entities=[{"type": "upi", "value": "mule@oksbi"}],
    )
    assert src == "llm"
    assert grounding["passed"] is True
    assert grounding["top_signal_not_named"] is False
    assert len(expl.split()) <= 90
    assert len([ln for ln in expl.splitlines() if ln.strip()]) <= 4
    assert "###" not in expl

    sent = captured_payloads[0]
    assert (sent.get("options") or {}).get("num_predict") == 400
    assert "summary" in ((sent.get("format") or {}).get("properties") or {})
    prompt = sent["prompt"]
    assert "UNIQUE_RAW_COMPLAINT_BLOB_DO_NOT_SEND" not in prompt
    assert "UNIQUE_RAW_TRANSCRIPT_BLOB_DO_NOT_SEND" not in prompt
    assert f"{score}/100" not in prompt
    assert f"Priority Tier: {tier}" not in prompt
    assert "mule@oksbi" in prompt
    assert "6." not in prompt  # At most 5 signals passed

    # Zero-signal case emits empty-state sentence cleanly
    empty_case = Case(id=uuid.uuid4(), status="submitted", complaint_text="Normal query.")
    _s2, _t2, empty_expl, empty_src, empty_ground = await fuse_threat_intelligence_with_meta(
        case=empty_case,
        accumulated_signals=[],
        extracted_entities=[],
    )
    assert empty_src == "llm"
    assert empty_ground["passed"] is True
    assert "no contributing signals" in empty_expl.lower()
    assert "no prior case connections" in empty_expl.lower()


@pytest.mark.asyncio
async def test_fr016_top_signal_guaranteed_over_200_dataset_cases_with_omitting_llm(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Item 9.3: Even when LLM omits top contributing signal on >=200 dataset cases, names_top_signal_rate == 100%."""
    import json

    import httpx

    from sentinel.agents.threat_fusion.scorer import (
        explanation_names_top_signal,
        get_signal_contributions,
    )
    from sentinel.config import get_settings
    from sentinel.services import analysis_service
    from sentinel.services import llm as llm_mod
    from sentinel.services.dataset_loader import read_batch_cases

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_enabled", True)
    llm_mod.reset_ollama_status_cache()

    def handler_omitting_top_signal(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": settings.llm_model_name}]})
        if request.url.path == "/api/generate":
            body = json.loads(request.content.decode("utf-8"))
            props = ((body.get("format") or {}).get("properties") or {})
            if "signals" in props:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            {
                                "signals": [
                                    {
                                        "type": "authority_impersonation",
                                        "confidence": 0.9,
                                        "excerpt": "police warning",
                                    }
                                ]
                            }
                        )
                    },
                )
            if "typology_label" in props:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            {
                                "typology_label": "digital_arrest",
                                "confidence": 0.9,
                                "rationale": "Impersonation claim",
                            }
                        )
                    },
                )
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        {"summary": "Caller contacted the victim regarding an urgent matter requiring attention."}
                    )
                },
            )
        return httpx.Response(404)

    real_client = httpx.AsyncClient

    def patched_client(**kwargs):
        kwargs["transport"] = httpx.MockTransport(handler_omitting_top_signal)
        return real_client(**kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", patched_client)

    items = (
        read_batch_cases(1)[:50]
        + read_batch_cases(2)[:100]
        + read_batch_cases(4)[:50]
        + read_batch_cases(5)[:25]
    )
    assert len(items) == 225

    case_ids: list[uuid.UUID] = []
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
    named_cases = 0
    for cid in case_ids:
        analyzed = await analysis_service.analyze_case(cid, db_session)
        contribs = get_signal_contributions(analyzed.signals or [])
        meta = analyzed.pipeline_metadata or {}
        grounding = meta.get("explanation_grounding") or {}
        if contribs:
            contrib_cases += 1
            assert meta["explanation_source"] == "llm+top_signal_appended"
            assert grounding["passed"] is True
            assert grounding["top_signal_not_named"] is True
            if explanation_names_top_signal(analyzed.explanation or "", contribs[0]):
                named_cases += 1

    assert contrib_cases >= 200
    assert named_cases == contrib_cases

