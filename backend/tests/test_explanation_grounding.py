"""
Explanation Grounding Guard Tests (Item 4.3):
- Valid explanation passes
- Invented phone / invented amount / wrong score -> hard violation & deterministic fallback
- Masked identifier (98*****223, sy***@ybl, ********1012) is not flagged
- Quote mismatch (>=4 words) -> soft warning only (still passes)
- Deterministic template passes its own validator for >= 50 dataset cases in heuristic mode
"""

import json
import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.threat_fusion.grounding import validate_explanation
from sentinel.config import get_settings
from sentinel.models.case import Case
from sentinel.services import analysis_service
from sentinel.services import llm as llm_mod
from sentinel.services.dataset_loader import read_batch_cases


def _base_structured() -> dict:
    return {
        "entities": [
            {"type": "phone", "value": "9810011223"},
            {"type": "upi", "value": "scammer@ybl"},
            {"type": "bank_account", "value": "987654321012"},
        ],
        "transaction_data": {"amount": 250000, "upi_id": "scammer@ybl"},
        "complaint_text": "Caller threatened immediate arrest unless money was transferred quickly.",
        "transcript": "Do not disconnect the Skype call or we will freeze your account today.",
        "signals": [
            {
                "type": "authority_impersonation",
                "confidence": 0.9,
                "excerpt": "Caller threatened immediate arrest unless money",
            }
        ],
        "risk_score": 85,
        "priority_tier": "HIGH",
    }


def test_valid_explanation_passes_grounding():
    res = validate_explanation(
        'Risk Score: 85/100 (Priority: HIGH). Caller from +91-9810011223 demanded ₹2,50,000.00 to scammer@ybl. '
        'Citation: "Caller threatened immediate arrest unless money".',
        _base_structured(),
    )
    assert res["passed"] is True
    assert res["violations"] == []
    assert res["soft_warnings"] == []


def test_masked_identifiers_are_not_flagged():
    res = validate_explanation(
        "Linked identifiers 98*****223, sy***@ybl, and ********1012 remain under review (Risk Score: 85/100 — Priority: HIGH).",
        _base_structured(),
    )
    assert res["passed"] is True
    assert res["violations"] == []


def test_quote_mismatch_triggers_soft_warning_only():
    res = validate_explanation(
        'Risk Score: 85/100 (Priority: HIGH). Witness reported "this exact four word paraphrase is missing".',
        _base_structured(),
    )
    assert res["passed"] is True
    assert res["violations"] == []
    assert len(res["soft_warnings"]) == 1
    assert res["soft_warnings"][0]["kind"] == "unverified_quote"


@pytest.mark.parametrize(
    ("bad_text", "expected_kind"),
    [
        ("Suspicious caller 9998887776 contacted the victim.", "ungrounded_phone"),
        ("Victim transferred Rs 99,999 immediately.", "ungrounded_amount"),
        ("Overall Risk Score: 42/100 applies here.", "score_mismatch"),
        ("Assigned priority tier: LOW despite signals.", "tier_mismatch"),
        ("Funds sent to invented.mule@oksbi.", "ungrounded_upi"),
        ("Account 12345678901234 received funds.", "ungrounded_account"),
    ],
)
def test_hard_violations_fail_grounding(bad_text: str, expected_kind: str):
    res = validate_explanation(bad_text, _base_structured())
    assert res["passed"] is False
    assert any(v["kind"] == expected_kind for v in res["violations"])


@pytest.mark.asyncio
async def test_ungrounded_llm_explanation_triggers_template_fallback(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """When LLM explanation invents a phone/amount/score, Fusion falls back to template and marks degraded."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    llm_mod.reset_ollama_status_cache()

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="CBI officer threatened digital arrest and demanded transfer to mule@ybl.",
        transaction_data={"amount": 50000, "upi_id": "mule@ybl"},
    )
    db_session.add(case)
    await db_session.commit()

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            body = json.loads(request.content.decode("utf-8"))
            fmt = body.get("format")
            if isinstance(fmt, dict) and "signals" in (fmt.get("properties") or {}):
                return httpx.Response(200, json={"response": json.dumps({"signals": []})})
            if isinstance(fmt, dict) and "typology_label" in (fmt.get("properties") or {}):
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            {
                                "typology_label": "digital_arrest",
                                "confidence": 0.9,
                                "rationale": "CBI digital arrest",
                            }
                        )
                    },
                )
            # Hallucinated phone + invented amount + wrong score
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        {
                            "summary": (
                                "### Executive Summary\nRisk Score: 12/100 (Priority: LOW). "
                                "Caller +91-9123456789 demanded ₹9,99,000 immediately."
                            )
                        }
                    )
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def patched_async_client(*args, **kwargs):
        kwargs.setdefault("transport", transport)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", patched_async_client)

    analyzed = await analysis_service.analyze_case(case.id, db_session)
    meta = analyzed.pipeline_metadata or {}
    modules = meta.get("modules") or {}
    grounding = meta.get("explanation_grounding") or {}

    assert meta["explanation_source"] == "deterministic_template"
    assert modules["threat_fusion"]["status"] == "degraded"
    assert modules["threat_fusion"]["reason"] == "ungrounded_llm_output"
    assert grounding["passed"] is False
    assert len(grounding["violations"]) >= 3
    assert all(set(v.keys()) == {"kind", "value"} for v in grounding["violations"])
    assert analyzed.risk_score != 12
    assert "+91-9123456789" not in (analyzed.explanation or "")


@pytest.mark.asyncio
async def test_deterministic_template_passes_grounding_across_55_dataset_cases(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Deterministic fallback template passes validate_explanation on >= 50 dataset cases."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", False)

    sample_items = read_batch_cases(1)[:50] + read_batch_cases(5)[:5]
    assert len(sample_items) == 55

    case_ids: list[uuid.UUID] = []
    for item in sample_items:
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

    failures: list[tuple[str, list]] = []
    for cid in case_ids:
        analyzed = await analysis_service.analyze_case(cid, db_session)
        grounding = (analyzed.pipeline_metadata or {}).get("explanation_grounding") or {}
        if not grounding.get("passed"):
            failures.append((str(cid), grounding.get("violations") or []))

    assert not failures, f"Template grounding failed on dataset cases: {failures[:5]}"


@pytest.mark.asyncio
async def test_llm_explanation_omitting_top_signal_records_soft_warning_without_fallback(
    monkeypatch: pytest.MonkeyPatch,
):
    """FR-016: omitting top contributing signal records soft warning without deterministic fallback."""
    from sentinel.agents.threat_fusion import fuse_threat_intelligence_with_meta

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_enabled", True)

    async def fake_generate_completion(*_args, **_kwargs):
        # Mentions correct score and tier, no fabricated identifiers, omits Watchlist Hit
        return (
            "Risk Score: 69/100 (MEDIUM priority). Caller simulated judicial officials "
            "during the phone call."
        )

    monkeypatch.setattr(
        "sentinel.agents.threat_fusion.explainer.generate_completion",
        fake_generate_completion,
    )

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Caller threatened arrest.",
    )
    signals = [
        {
            "type": "watchlist_match",
            "confidence": 1.0,
            "metadata": {"entity": "mule@okhdfcbank", "prior_cases_count": 2},
        },
        {
            "type": "authority_impersonation",
            "confidence": 0.8,
            "excerpt": "CBI officer",
        },
    ]

    _score, _tier, explanation, source, grounding = await fuse_threat_intelligence_with_meta(
        case=case,
        accumulated_signals=signals,
    )
    assert source == "llm+top_signal_appended"
    assert "69/100" in explanation
    assert "Watchlist Hit" in explanation
    assert "mule@okhdfcbank" in explanation
    assert grounding["passed"] is True
    assert grounding["top_signal_not_named"] is True
    assert any(w["kind"] == "top_signal_not_named" for w in grounding["soft_warnings"])


@pytest.mark.parametrize(
    ("explained_upi", "should_pass"),
    [
        ("isolated.case99@oksbi", True),
        ("case99@oksbi", True),
        ("other.person@oksbi", False),
    ],
)
def test_grounding_allows_affix_substrings_and_rejects_invented_upi(
    explained_upi: str,
    should_pass: bool,
):
    """Exact match and suffix/prefix substrings of known entities are grounded; invented UPIs fail."""
    structured = {
        "entities": [{"type": "upi", "value": "isolated.case99@oksbi"}],
        "complaint_text": "Victim sent money to isolated.case99@oksbi.",
        "transcript": "",
        "signals": [],
        "risk_score": 50,
        "priority_tier": "MEDIUM",
    }
    res = validate_explanation(
        f"Risk Score: 50/100 (Priority: MEDIUM). Beneficiary referenced {explained_upi}.",
        structured,
    )
    assert res["passed"] is should_pass
    if not should_pass:
        assert any(v["kind"] == "ungrounded_upi" for v in res["violations"])

