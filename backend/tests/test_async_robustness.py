"""
Async Robustness Tests (Item 3.5):
(a) Offloaded Whisper/OCR never stalls the FastAPI event loop (/health < 300ms)
(b) Bounded LLM concurrency semaphore keeps in-flight Ollama calls <= llm_max_concurrency
(c) Startup recovery processes incomplete cases in background and records recovered_at
(d) httpx.TimeoutException marks LLM stages degraded with reason="llm_timeout" and still reaches Threat Fusion
"""

import asyncio
import json
import time
import uuid

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from sentinel import main as main_mod
from sentinel.agents.voice_intelligence import transcriber
from sentinel.config import get_settings
from sentinel.database import Base
from sentinel.models.case import Case
from sentinel.services import analysis_service
from sentinel.services import llm as llm_mod
from tests.conftest import TestingSessionLocal, test_engine


@pytest.mark.asyncio
async def test_slow_transcriber_does_not_block_health_endpoint(
    client: AsyncClient,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    """(a) 1s sleeping transcriber in worker thread allows /health to respond in < 300ms."""
    audio_path = tmp_path / "slow.wav"
    audio_path.write_bytes(b"RIFF-audio-bytes")

    class SlowWhisperModel:
        def transcribe(self, path: str, language=None):
            time.sleep(1.0)
            return {"text": "Police officer demanding immediate transfer"}

    monkeypatch.setattr(transcriber, "get_whisper_model", lambda: SlowWhisperModel())

    transcribe_task = asyncio.create_task(
        transcriber.transcribe_audio_with_status(audio_path)
    )
    await asyncio.sleep(0.05)

    t0 = time.perf_counter()
    res = await client.get("/health")
    elapsed = time.perf_counter() - t0

    assert res.status_code == 200
    assert elapsed < 0.3, f"/health took {elapsed:.3f}s while transcriber ran"

    transcript, reason = await transcribe_task
    assert transcript == "Police officer demanding immediate transfer"
    assert reason is None


@pytest.mark.asyncio
async def test_llm_concurrency_semaphore_bounds_inflight_requests(
    db_session: AsyncSession,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    """(b) 5 concurrent analyses with mock transport never exceed llm_max_concurrency=1."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    monkeypatch.setattr(active_settings, "llm_max_concurrency", 1)
    monkeypatch.setattr(active_settings, "llm_timeout_seconds", 10)
    llm_mod.reset_ollama_status_cache()

    local_engine = None
    session_factory = TestingSessionLocal
    if test_engine.dialect.name == "sqlite":
        local_engine = create_async_engine(
            f"sqlite+aiosqlite:///{tmp_path / 'concurrent.db'}",
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        async with local_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        session_factory = async_sessionmaker(
            local_engine, class_=AsyncSession, expire_on_commit=False
        )

    case_ids: list[uuid.UUID] = []
    async with session_factory() as seed_db:
        for idx in range(5):
            c = Case(
                id=uuid.uuid4(),
                status="submitted",
                complaint_text=f"Case {idx}: CBI digital arrest transfer immediately to safe{idx}@ybl",
            )
            seed_db.add(c)
            case_ids.append(c.id)
        await seed_db.commit()

    in_flight = 0
    max_in_flight = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, max_in_flight
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": active_settings.llm_model_name}]})
        if request.url.path == "/api/generate":
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
            try:
                await asyncio.sleep(0.02)
                body = json.loads(request.content.decode("utf-8"))
                fmt = body.get("format")
                if isinstance(fmt, dict) and "signals" in (fmt.get("properties") or {}):
                    payload = {"response": json.dumps({"signals": []})}
                elif isinstance(fmt, dict) and "typology_label" in (fmt.get("properties") or {}):
                    payload = {
                        "response": json.dumps(
                            {
                                "typology_label": "digital_arrest",
                                "confidence": 0.9,
                                "rationale": "CBI digital arrest claim",
                            }
                        )
                    }
                else:
                    payload = {
                        "response": json.dumps(
                            {
                                "summary": "Digital Arrest detected involving coordinated impersonation requiring analyst review."
                            }
                        )
                    }
                return httpx.Response(200, json=payload)
            finally:
                in_flight -= 1
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    def patched_async_client(*args, **kwargs):
        kwargs.setdefault("transport", transport)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", patched_async_client)

    async def run_one(cid: uuid.UUID) -> Case:
        async with session_factory() as session:
            return await analysis_service.analyze_case(cid, session)

    try:
        results = await asyncio.gather(*(run_one(cid) for cid in case_ids))
        assert len(results) == 5
        assert all(r.risk_score is not None for r in results)
        assert max_in_flight == 1, f"Observed max concurrent Ollama calls = {max_in_flight}"
    finally:
        if local_engine is not None:
            await local_engine.dispose()


@pytest.mark.asyncio
async def test_startup_recovery_processes_incomplete_cases(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """(c) Startup lifespan recovers incomplete 'processing' case and stamps recovered_at."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", False)

    incomplete = Case(
        id=uuid.uuid4(),
        status="processing",
        complaint_text="CBI officer digital arrest warrant transfer immediately",
        pipeline_metadata={"completed_stages": ["voice_intelligence"]},
    )
    already_done = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Routine inquiry",
        risk_score=10,
        priority_tier="LOW",
        pipeline_metadata={"completed_stages": ["voice_intelligence", "threat_fusion"]},
    )
    db_session.add_all([incomplete, already_done])
    await db_session.commit()
    incomplete_id = incomplete.id
    done_id = already_done.id

    async def noop_init_db():
        return None

    monkeypatch.setattr(main_mod, "init_db", noop_init_db)
    monkeypatch.setattr(analysis_service, "async_session_factory", TestingSessionLocal)

    async with main_mod.lifespan(main_mod.app):
        await asyncio.wait_for(main_mod.app.state.recovery_task, timeout=10.0)

    db_session.expire_all()
    recovered_case = (
        await db_session.execute(select(Case).where(Case.id == incomplete_id))
    ).scalar_one()
    untouched_case = (
        await db_session.execute(select(Case).where(Case.id == done_id))
    ).scalar_one()

    assert recovered_case.risk_score is not None
    assert "threat_fusion" in (recovered_case.pipeline_metadata or {}).get("completed_stages", [])
    assert (recovered_case.pipeline_metadata or {}).get("recovered_at") is not None
    assert "recovered_at" not in (untouched_case.pipeline_metadata or {})


@pytest.mark.asyncio
async def test_llm_timeout_marks_modules_degraded_and_reaches_fusion(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """(d) httpx.TimeoutException marks modules degraded with reason='llm_timeout' while still reaching fusion."""
    get_settings.cache_clear()
    active_settings = get_settings()
    monkeypatch.setattr(active_settings, "llm_enabled", True)
    monkeypatch.setattr(active_settings, "llm_timeout_seconds", 1)
    llm_mod.reset_ollama_status_cache()

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Police CBI warrant do not disconnect transfer now to scam@ybl",
    )
    db_session.add(case)
    await db_session.commit()

    async def timeout_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": active_settings.llm_model_name}]})
        if request.url.path == "/api/generate":
            raise httpx.ReadTimeout("Simulated Ollama timeout", request=request)
        return httpx.Response(404)

    transport = httpx.MockTransport(timeout_handler)
    real_async_client = httpx.AsyncClient

    def patched_async_client(*args, **kwargs):
        kwargs.setdefault("transport", transport)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", patched_async_client)

    analyzed = await analysis_service.analyze_case(case.id, db_session)
    meta = analyzed.pipeline_metadata or {}
    modules = meta.get("modules") or {}

    assert analyzed.risk_score is not None
    assert analyzed.priority_tier in ("LOW", "MEDIUM", "HIGH")
    assert "threat_fusion" in (meta.get("completed_stages") or [])
    assert meta.get("degraded") is True

    for stage_name in ("voice_intelligence", "fraud_intelligence", "threat_fusion"):
        assert modules[stage_name]["status"] == "degraded"
        assert modules[stage_name]["reason"] == "llm_timeout"
