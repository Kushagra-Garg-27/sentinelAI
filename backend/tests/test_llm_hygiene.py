"""
LLM Call Hygiene Tests (Item 4.2):
- Single settings.llm_timeout_seconds default = 180 (no llm_request_timeout)
- keep_alive and options.num_ctx sent in every Ollama request
- Long transcript/complaint truncated at END with […truncated…] marker + metadata flag
- Short input passed untouched without input_truncated flag
- prompt_eval_count >= 0.98 * num_ctx also triggers input_truncated=True
"""

import json
import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.config import Settings, get_settings
from sentinel.models.case import Case
from sentinel.services import analysis_service
from sentinel.services import llm as llm_mod


def test_settings_llm_hygiene_defaults():
    """Timeout is collapsed to llm_timeout_seconds=180; keep_alive/num_ctx/max_input defaults exist."""
    s = Settings(environment="dev")
    assert s.llm_timeout_seconds == 180
    assert s.llm_keep_alive == "30m"
    assert s.llm_num_ctx == 4096
    assert s.llm_max_input_chars == 6000
    assert not hasattr(s, "llm_request_timeout")


def test_settings_decision_defaults():
    """Authorized Step 9 decision defaults: llm_model_name='qwen3:4b', latency_target_seconds=120."""
    s = Settings(_env_file=None, environment="dev")
    assert s.llm_model_name == "qwen3:4b"
    assert s.latency_target_seconds == 120
    assert s.llm_disable_thinking is True


@pytest.mark.asyncio
async def test_ollama_payload_includes_keep_alive_and_num_ctx(
    monkeypatch: pytest.MonkeyPatch,
):
    """keep_alive and options.num_ctx are sent on every Ollama /api/generate request."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    llm_mod.reset_ollama_status_cache()

    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            captured.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"response": "OK summary"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    res = await llm_mod.generate_completion(
        prompt="Summarize this short case.",
        require_json=False,
        transport=transport,
    )
    assert res == "OK summary"
    assert len(captured) == 1
    assert captured[0]["keep_alive"] == "30m"
    assert captured[0]["options"]["num_ctx"] == 4096


@pytest.mark.asyncio
async def test_long_input_truncated_with_marker_and_metadata(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Long complaint/transcript (> llm_max_input_chars) truncates at END with marker and flags modules.<m>."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    monkeypatch.setattr(active_settings, "llm_max_input_chars", 200)
    llm_mod.reset_ollama_status_cache()

    long_text = "CBI officer digital arrest warrant. " + ("A" * 500) + " TAIL_MARKER_END"
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text=long_text,
    )
    db_session.add(case)
    await db_session.commit()

    seen_prompts: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            body = json.loads(request.content.decode("utf-8"))
            seen_prompts.append(body.get("prompt", ""))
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
                                "rationale": "CBI officer warrant",
                            }
                        )
                    },
                )
            return httpx.Response(
                200,
                json={"response": "### Executive Summary\nDigital arrest risk 55/100 tier MEDIUM."},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def patched_async_client(*args, **kwargs):
        kwargs.setdefault("transport", transport)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", patched_async_client)

    analyzed = await analysis_service.analyze_case(case.id, db_session)
    modules = (analyzed.pipeline_metadata or {}).get("modules") or {}

    assert len(seen_prompts) >= 2
    assert all(llm_mod.TRUNCATION_MARKER in p for p in seen_prompts[:2])
    assert all("TAIL_MARKER_END" not in p for p in seen_prompts[:2])

    for stage in ("voice_intelligence", "fraud_intelligence"):
        assert modules[stage]["input_truncated"] is True
        assert modules[stage]["original_chars"] == len(long_text.strip())
        assert modules[stage]["used_chars"] == 200


@pytest.mark.asyncio
async def test_short_input_untouched_and_high_prompt_eval_flagged(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Short input passes untouched; prompt_eval_count >= 0.98 * num_ctx sets input_truncated=True."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    monkeypatch.setattr(active_settings, "llm_max_input_chars", 6000)
    monkeypatch.setattr(active_settings, "llm_num_ctx", 1000)
    llm_mod.reset_ollama_status_cache()

    short_text = "Short complaint: suspect asked for urgent transfer."
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text=short_text,
    )
    db_session.add(case)
    await db_session.commit()

    seen_prompts: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        if request.url.path == "/api/generate":
            body = json.loads(request.content.decode("utf-8"))
            seen_prompts.append(body.get("prompt", ""))
            fmt = body.get("format")
            if isinstance(fmt, dict) and "signals" in (fmt.get("properties") or {}):
                # Normal prompt_eval_count -> untouched, not truncated
                return httpx.Response(
                    200,
                    json={"response": json.dumps({"signals": []}), "prompt_eval_count": 200},
                )
            if isinstance(fmt, dict) and "typology_label" in (fmt.get("properties") or {}):
                # >= 0.98 * 1000 -> must set input_truncated=True even though chars < max_input_chars
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            {
                                "typology_label": "other_fraud",
                                "confidence": 0.7,
                                "rationale": "Urgent transfer demand",
                            }
                        ),
                        "prompt_eval_count": 985,
                    },
                )
            return httpx.Response(
                200,
                json={
                    "response": "### Executive Summary\nUrgent transfer demand.",
                    "prompt_eval_count": 100,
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
    modules = (analyzed.pipeline_metadata or {}).get("modules") or {}

    assert all(llm_mod.TRUNCATION_MARKER not in p for p in seen_prompts)
    assert all(short_text in p for p in seen_prompts[:2])
    assert not modules["voice_intelligence"].get("input_truncated")
    assert modules["fraud_intelligence"]["input_truncated"] is True


def test_settings_num_predict_defaults():
    """Verify default per-module num_predict token budgets (Item 5.5)."""
    s = Settings(environment="dev")
    assert s.llm_num_predict_voice == 400
    assert s.llm_num_predict_typology == 200
    assert s.llm_num_predict_fusion == 400


@pytest.mark.asyncio
async def test_done_reason_length_no_retry_degraded_and_records_llm_metrics(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """done_reason=='length' skips retry, degrades module with llm_output_truncated, and records telemetry."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    llm_mod.reset_ollama_status_cache()

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Fake CBI officer threatens immediate digital arrest transfer.",
    )
    db_session.add(case)
    await db_session.commit()

    gen_calls = 0
    seen_num_predict: list[int | None] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal gen_calls
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": active_settings.llm_model_name}]})
        if request.url.path == "/api/generate":
            gen_calls += 1
            body = json.loads(request.content.decode("utf-8"))
            seen_num_predict.append((body.get("options") or {}).get("num_predict"))
            fmt = body.get("format")
            # Truncate Voice (no retry) and Fraud (no retry), succeed Fusion with valid telemetry
            props = (fmt.get("properties") or {}) if isinstance(fmt, dict) else {}
            if "signals" in props or "typology_label" in props:
                return httpx.Response(
                    200,
                    json={
                        "response": '{"partial": ',
                        "done_reason": "length",
                        "eval_count": 120,
                        "prompt_eval_count": 300,
                        "eval_duration": 2_000_000_000,
                    },
                )
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        {
                            "summary": (
                                "Digital Arrest indicators present across caller evidence and entity records."
                            )
                        }
                    ),
                    "done_reason": "stop",
                    "eval_count": 50,
                    "prompt_eval_count": 200,
                    "eval_duration": 1_000_000_000,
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
    modules = (analyzed.pipeline_metadata or {}).get("modules") or {}

    # Exactly 1 /api/generate call per module (0 retries on done_reason=='length')
    assert gen_calls == 3
    assert seen_num_predict == [400, 200, 400]

    for stage in ("voice_intelligence", "fraud_intelligence"):
        assert modules[stage]["status"] == "degraded"
        assert modules[stage]["reason"] == "llm_output_truncated"
        assert modules[stage]["llm"] == {
            "eval_count": 120,
            "prompt_eval_count": 300,
            "eval_duration_ms": 2000.0,
            "tokens_per_second": 60.0,
        }

    assert modules["threat_fusion"]["llm"] == {
        "eval_count": 50,
        "prompt_eval_count": 200,
        "eval_duration_ms": 1000.0,
        "tokens_per_second": 50.0,
    }


@pytest.mark.asyncio
async def test_health_ready_model_available_true_and_model_not_pulled(
    client,
    monkeypatch: pytest.MonkeyPatch,
):
    """GET /health/ready reports model_available=True when pulled and model_not_pulled when absent."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    monkeypatch.setattr(active_settings, "llm_model_name", "qwen2.5:3b")

    real_async_client = httpx.AsyncClient

    # Case 1: Ollama reachable AND model tag absent -> reason 'model_not_pulled'
    llm_mod.reset_ollama_status_cache()
    missing_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"models": [{"name": "llama3:8b"}]})
    )

    def client_missing(*args, **kwargs):
        kwargs.setdefault("transport", missing_transport)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", client_missing)
    res_missing = await client.get("/health/ready")
    assert res_missing.status_code == 200
    body_missing = res_missing.json()
    assert body_missing["status"] == "degraded"
    assert body_missing["components"]["llm"]["reachable"] is True
    assert body_missing["components"]["llm"]["model_available"] is False
    assert body_missing["components"]["llm"]["reason"] == "model_not_pulled"
    assert body_missing["components"]["llm"]["status"] == "offline_heuristic_fallback"

    # Case 2: Ollama reachable AND model tag present -> model_available=True, status='up'
    llm_mod.reset_ollama_status_cache()
    present_transport = httpx.MockTransport(
        lambda _req: httpx.Response(200, json={"models": [{"name": "qwen2.5:3b"}]})
    )

    def client_present(*args, **kwargs):
        kwargs.setdefault("transport", present_transport)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", client_present)
    res_present = await client.get("/health/ready")
    assert res_present.status_code == 200
    body_present = res_present.json()
    assert body_present["status"] == "healthy"
    assert body_present["components"]["llm"]["reachable"] is True
    assert body_present["components"]["llm"]["model_available"] is True
    assert body_present["components"]["llm"]["reason"] is None
    assert body_present["components"]["llm"]["status"] == "up"


@pytest.mark.asyncio
async def test_hermetic_ollama_default_port_unreachable(monkeypatch: pytest.MonkeyPatch):
    """Tests must never accidentally call a live host Ollama daemon even with llm_enabled=True."""
    settings = get_settings()
    assert settings.ollama_base_url == "http://127.0.0.1:9"
    monkeypatch.setattr(settings, "llm_enabled", True)
    llm_mod.reset_ollama_status_cache()
    reachable, model_available = await llm_mod.check_ollama_health()
    assert (reachable, model_available) == (False, False)

