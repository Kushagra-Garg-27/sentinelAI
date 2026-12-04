"""
Tests for Item 2.3 — Structured LLM outputs via Pydantic JSON schema,
deterministic options (temperature=0, seed), Qwen3 think suppression & tag stripping,
single retry then fallback, and health/ready llm fields.
"""

import json
from types import SimpleNamespace

import httpx
import pytest

from sentinel.agents.fraud_intelligence import typology as typology_mod
from sentinel.agents.voice_intelligence.signal_detector import VoiceSignalsLLMResponse
from sentinel.config import Settings
from sentinel.services import llm as llm_mod


def _make_settings(**overrides) -> SimpleNamespace:
    defaults = {
        "ollama_base_url": "http://mock-ollama:11434",
        "llm_model_name": "qwen2.5:3b",
        "llm_seed": 42,
        "llm_disable_thinking": False,
        "llm_timeout_seconds": 10,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_settings_llm_disable_thinking_defaults():
    """qwen3* models default llm_disable_thinking=True; qwen2.5* defaults False."""
    s_qwen3 = Settings(environment="dev", llm_model_name="qwen3:8b")
    assert s_qwen3.llm_disable_thinking is True
    assert s_qwen3.llm_seed == 42

    s_qwen25 = Settings(environment="dev", llm_model_name="qwen2.5:3b")
    assert s_qwen25.llm_disable_thinking is False


@pytest.mark.asyncio
async def test_structured_schema_valid_json_and_options(monkeypatch: pytest.MonkeyPatch):
    """Valid JSON response validates via schema_model and sends model_json_schema + options."""
    llm_mod.reset_ollama_status_cache()
    monkeypatch.setattr(llm_mod, "get_settings", lambda: _make_settings())

    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            body = json.loads(request.content.decode("utf-8"))
            captured_payloads.append(body)
            return httpx.Response(
                200,
                json={
                    "response": json.dumps({
                        "typology_label": "digital_arrest",
                        "confidence": 0.91,
                        "rationale": "Caller posed as CBI officer on video call.",
                    })
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    result = await llm_mod.generate_completion(
        prompt="Classify this case.",
        schema_model=typology_mod.TypologyLLMResponse,
        transport=transport,
    )

    assert len(captured_payloads) == 1
    sent = captured_payloads[0]
    assert sent["format"] == typology_mod.TypologyLLMResponse.model_json_schema()
    assert sent["options"] == {"temperature": 0, "seed": 42, "num_ctx": 4096}
    assert "think" not in sent
    assert result == {
        "typology_label": "digital_arrest",
        "confidence": 0.91,
        "rationale": "Caller posed as CBI officer on video call.",
    }


@pytest.mark.asyncio
async def test_qwen3_sends_think_false_and_strips_think_tags(monkeypatch: pytest.MonkeyPatch):
    """Qwen3 models send think=False and <think>...</think> blocks are stripped before JSON parse."""
    llm_mod.reset_ollama_status_cache()
    qwen3_settings = _make_settings(llm_model_name="qwen3:8b", llm_disable_thinking=True)
    monkeypatch.setattr(llm_mod, "get_settings", lambda: qwen3_settings)

    captured_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            captured_payloads.append(json.loads(request.content.decode("utf-8")))
            raw = (
                "<think>Let me analyze the transcript step by step.</think>\n"
                '{"signals": [{"type": "authority_impersonation", "confidence": 0.88, '
                '"excerpt": "This is CBI Mumbai calling."}]}'
            )
            return httpx.Response(200, json={"response": raw})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    result = await llm_mod.generate_completion(
        prompt="Analyze signals.",
        schema_model=VoiceSignalsLLMResponse,
        transport=transport,
    )

    assert len(captured_payloads) == 1
    assert captured_payloads[0]["think"] is False
    assert result == {
        "signals": [
            {
                "type": "authority_impersonation",
                "confidence": 0.88,
                "excerpt": "This is CBI Mumbai calling.",
            }
        ]
    }


@pytest.mark.asyncio
async def test_invalid_json_retries_once_then_falls_back(monkeypatch: pytest.MonkeyPatch):
    """Malformed JSON triggers one retry; if both fail, falls back cleanly without crashing."""
    llm_mod.reset_ollama_status_cache()
    monkeypatch.setattr(llm_mod, "get_settings", lambda: _make_settings())
    monkeypatch.setattr(typology_mod, "get_settings", lambda: _make_settings())

    generate_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal generate_calls
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            generate_calls += 1
            return httpx.Response(200, json={"response": "NOT VALID JSON AT ALL {"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    original_async_client = llm_mod.httpx.AsyncClient

    def _patched_client(**kwargs):
        kwargs["transport"] = transport
        return original_async_client(**kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", _patched_client)

    typology_result = await typology_mod.classify_typology(
        "CBI officer held victim under digital arrest on Skype video call."
    )

    assert generate_calls == 2
    assert typology_result["source"] == "heuristic_fallback"
    assert typology_result["typology_label"] == "digital_arrest"


@pytest.mark.asyncio
async def test_schema_validation_rejects_out_of_range_confidence(monkeypatch: pytest.MonkeyPatch):
    """Out-of-range confidence (1.5) triggers schema retry; single retry recovering succeeds."""
    llm_mod.reset_ollama_status_cache()
    monkeypatch.setattr(llm_mod, "get_settings", lambda: _make_settings())

    attempt_num = 0

    def handler_reject_then_accept(request: httpx.Request) -> httpx.Response:
        nonlocal attempt_num
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            attempt_num += 1
            if attempt_num == 1:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps({
                            "typology_label": "customs_courier_scam",
                            "confidence": 1.5,
                            "rationale": "FedEx contraband demand.",
                        })
                    },
                )
            return httpx.Response(
                200,
                json={
                    "response": json.dumps({
                        "typology_label": "customs_courier_scam",
                        "confidence": 0.87,
                        "rationale": "FedEx contraband demand.",
                    })
                },
            )
        return httpx.Response(404)

    res = await llm_mod.generate_completion(
        prompt="Classify.",
        schema_model=typology_mod.TypologyLLMResponse,
        transport=httpx.MockTransport(handler_reject_then_accept),
    )
    assert attempt_num == 2
    assert res["typology_label"] == "customs_courier_scam"
    assert res["confidence"] == 0.87

    # Always returning confidence=1.5 fails after 2 attempts and returns None
    llm_mod.reset_ollama_status_cache()
    persistent_attempts = 0

    def handler_always_invalid(request: httpx.Request) -> httpx.Response:
        nonlocal persistent_attempts
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            persistent_attempts += 1
            return httpx.Response(
                200,
                json={
                    "response": json.dumps({
                        "typology_label": "customs_courier_scam",
                        "confidence": 1.5,
                        "rationale": "Bad range.",
                    })
                },
            )
        return httpx.Response(404)

    res_none = await llm_mod.generate_completion(
        prompt="Classify.",
        schema_model=typology_mod.TypologyLLMResponse,
        transport=httpx.MockTransport(handler_always_invalid),
    )
    assert persistent_attempts == 2
    assert res_none is None


@pytest.mark.asyncio
async def test_voice_empty_schema_valid_llm_response_stays_llm_ok(monkeypatch: pytest.MonkeyPatch):
    """Schema-valid empty LLM output [] returns ([], 'llm') and status 'ok', even if heuristic keywords match."""
    import uuid

    from sentinel.agents.voice_intelligence import analyze_voice_with_meta, signal_detector
    from sentinel.models.case import Case

    llm_mod.reset_ollama_status_cache()
    active_settings = _make_settings(
        llm_enabled=True,
        llm_max_input_chars=6000,
        llm_num_predict_voice=400,
    )
    monkeypatch.setattr(llm_mod, "get_settings", lambda: active_settings)
    monkeypatch.setattr(signal_detector, "get_settings", lambda: active_settings)

    def handler_empty(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b"}]})
        if request.url.path == "/api/generate":
            return httpx.Response(200, json={"response": json.dumps({"signals": []})})
        return httpx.Response(404)

    original_async_client = httpx.AsyncClient

    def _patched_client(**kwargs):
        kwargs["transport"] = httpx.MockTransport(handler_empty)
        return original_async_client(**kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", _patched_client)

    benign_text = "I called customer care to make a routine inquiry about my statement."
    case = Case(id=uuid.uuid4(), status="submitted", complaint_text=benign_text)
    _transcript, signals, voice_meta = await analyze_voice_with_meta(case)
    assert signals == []
    assert voice_meta["status"] == "ok"
    assert voice_meta["reason"] is None

    # Contrast: invalid output twice still falls back and marks degraded
    llm_mod.reset_ollama_status_cache()

    def handler_invalid(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:3b"}]})
        if request.url.path == "/api/generate":
            return httpx.Response(200, json={"response": "not valid json"})
        return httpx.Response(404)

    def _patched_invalid_client(**kwargs):
        kwargs["transport"] = httpx.MockTransport(handler_invalid)
        return original_async_client(**kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", _patched_invalid_client)
    _t2, fb_signals, fb_meta = await analyze_voice_with_meta(case)
    assert len(fb_signals) >= 1
    assert fb_meta["status"] == "degraded"
