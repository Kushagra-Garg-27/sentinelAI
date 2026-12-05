"""
PRD §18 Edge Cases Tests (Item 3.4):
- Decision conflict (409) & row-level locking
- Atomic rollback on watchlist write failure
- Duplicate evidence detection & merge by audio_sha256 and primary_utr
"""

import asyncio
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.api import cases as cases_api
from sentinel.database import get_db
from sentinel.main import app
from sentinel.models.analyst import Analyst
from sentinel.models.analyst_action import AnalystAction
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry
from sentinel.schemas.case import CaseDecisionRequest, CasePublic
from sentinel.services import analysis_service, case_service
from tests.conftest import TestingSessionLocal, test_engine


def test_extract_primary_utr_variants():
    assert case_service._extract_primary_utr(None) is None
    assert case_service._extract_primary_utr({}) is None
    assert case_service._extract_primary_utr({"utr": "  UTR123456  "}) == "UTR123456"
    assert (
        case_service._extract_primary_utr(
            [{"amount": 5000, "meta": {"UTR_Number": "AXIS987654"}}]
        )
        == "AXIS987654"
    )


@pytest.mark.asyncio
async def test_second_decision_returns_409_conflict(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
):
    """(a) 2nd decision returns 409 {existing_outcome, decided_by, decided_at}, 1 AnalystAction, no watchlist change."""
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Fraud suspect phone +919876543210",
    )
    entity = Entity(
        id=uuid.uuid4(),
        type="phone",
        value="+919876543210",
        on_watchlist=False,
    )
    db_session.add_all([case, entity])
    await db_session.flush()
    db_session.add(CaseEntityLink(case_id=case.id, entity_id=entity.id))
    await db_session.commit()

    first_res = await client.post(
        f"/cases/{case.id}/decision",
        headers=auth_headers,
        json={"action": "confirm"},
    )
    assert first_res.status_code == 200
    assert first_res.json()["status"] == "confirmed"

    second_res = await client.post(
        f"/cases/{case.id}/decision",
        headers=auth_headers,
        json={"action": "reject"},
    )
    assert second_res.status_code == 409
    detail = second_res.json()["detail"]
    assert detail["existing_outcome"] == "confirmed"
    assert detail["decided_by"] == "Test Analyst"
    assert detail["decided_at"] is not None

    action_count = (
        await db_session.execute(
            select(func.count()).select_from(AnalystAction).where(AnalystAction.case_id == case.id)
        )
    ).scalar_one()
    assert action_count == 1

    wl_count = (
        await db_session.execute(
            select(func.count()).select_from(WatchlistEntry).where(WatchlistEntry.entity_id == entity.id)
        )
    ).scalar_one()
    assert wl_count == 1


@pytest.mark.asyncio
async def test_decision_atomic_rollback_on_watchlist_failure(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """(b) Watchlist write failure rolls back AnalystAction, Case status, and WatchlistEntry."""
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Rollback test fraud complaint",
    )
    entity = Entity(
        id=uuid.uuid4(),
        type="upi",
        value="rollback@ybl",
        on_watchlist=False,
    )
    db_session.add_all([case, entity])
    await db_session.flush()
    db_session.add(CaseEntityLink(case_id=case.id, entity_id=entity.id))
    await db_session.commit()
    case_id = case.id
    entity_id = entity.id

    async def failing_watchlist_writer(db, target_case):
        raise RuntimeError("Simulated watchlist write failure")

    monkeypatch.setattr(cases_api, "_write_watchlist_entries", failing_watchlist_writer)

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test") as no_raise_client:
            res = await no_raise_client.post(
                f"/cases/{case_id}/decision",
                headers=auth_headers,
                json={"action": "confirm"},
            )
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 500

    db_session.expire_all()
    refreshed_case = (
        await db_session.execute(select(Case).where(Case.id == case_id))
    ).scalar_one()
    assert refreshed_case.status == "submitted"

    action_count = (
        await db_session.execute(
            select(func.count()).select_from(AnalystAction).where(AnalystAction.case_id == case_id)
        )
    ).scalar_one()
    assert action_count == 0

    wl_count = (
        await db_session.execute(
            select(func.count()).select_from(WatchlistEntry).where(WatchlistEntry.entity_id == entity_id)
        )
    ).scalar_one()
    assert wl_count == 0

    refreshed_entity = (
        await db_session.execute(select(Entity).where(Entity.id == entity_id))
    ).scalar_one()
    assert refreshed_entity.on_watchlist is False


@pytest.mark.asyncio
async def test_concurrent_decisions_postgres_row_lock(db_session: AsyncSession):
    """(c) Postgres-only 2-session concurrent submit_case_decision: one succeeds, one raises 409."""
    if test_engine.dialect.name == "sqlite":
        pytest.skip("Row-level SELECT ... FOR UPDATE concurrency test requires PostgreSQL")

    analyst = (await db_session.execute(select(Analyst))).scalar_one()
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Concurrent decision race condition test",
    )
    db_session.add(case)
    await db_session.commit()

    async def run_decision(action: str):
        async with TestingSessionLocal() as session:
            return await cases_api.submit_case_decision(
                case_id=case.id,
                decision=CaseDecisionRequest(action=action),
                current_analyst=analyst,
                db=session,
            )

    results = await asyncio.gather(
        run_decision("confirm"),
        run_decision("reject"),
        return_exceptions=True,
    )

    successes = [r for r in results if isinstance(r, CasePublic)]
    conflicts = [
        r for r in results if isinstance(r, HTTPException) and r.status_code == 409
    ]
    assert len(successes) == 1, f"Expected 1 success, got {results}"
    assert len(conflicts) == 1, f"Expected 1 409 Conflict, got {results}"
    assert conflicts[0].detail["existing_outcome"] == successes[0].status


@pytest.mark.asyncio
async def test_duplicate_audio_returns_200_and_single_case(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    """(d) Submitting identical audio bytes twice creates 1 Case; 2nd returns 200 duplicate=True."""
    monkeypatch.setattr(case_service.settings, "upload_dir", str(tmp_path))
    audio_bytes = b"RIFF-fake-audio-payload-1234567890"

    res1 = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "First submission with audio"},
        files={"audio_file": ("call.wav", audio_bytes, "audio/wav")},
    )
    assert res1.status_code == 201
    body1 = res1.json()
    assert body1["duplicate"] is False

    res2 = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Second duplicate submission"},
        files={"audio_file": ("call_copy.wav", audio_bytes, "audio/wav")},
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["duplicate"] is True
    assert body2["id"] == body1["id"]
    assert body2["merged_fields"] == []

    total_cases = (
        await db_session.execute(select(func.count()).select_from(Case))
    ).scalar_one()
    assert total_cases == 1


@pytest.mark.asyncio
async def test_duplicate_utr_different_text_merges_into_single_case(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
):
    """(e) Same primary_utr with different complaint text merges into 1 Case."""
    tx_payload = '{"utr": "UTR9988776655", "amount": 25000}'

    res1 = await client.post(
        "/cases",
        headers=auth_headers,
        data={
            "complaint_text": "Victim initial report",
            "transaction_data": tx_payload,
        },
    )
    assert res1.status_code == 201
    case_id = res1.json()["id"]

    res2 = await client.post(
        "/cases",
        headers=auth_headers,
        data={
            "complaint_text": "Follow-up different wording with same UTR",
            "transaction_data": tx_payload,
        },
    )
    assert res2.status_code == 200
    assert res2.json()["duplicate"] is True
    assert res2.json()["id"] == case_id

    total_cases = (
        await db_session.execute(select(func.count()).select_from(Case))
    ).scalar_one()
    assert total_cases == 1


@pytest.mark.asyncio
async def test_same_text_without_hash_or_utr_creates_distinct_cases(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
):
    """(f) Identical complaint_text with no audio hash or UTR creates 2 separate Cases (both 201)."""
    text = "I received a scam call asking for OTP."

    res1 = await client.post("/cases", headers=auth_headers, data={"complaint_text": text})
    res2 = await client.post("/cases", headers=auth_headers, data={"complaint_text": text})

    assert res1.status_code == 201
    assert res2.status_code == 201
    assert res1.json()["id"] != res2.json()["id"]

    total_cases = (
        await db_session.execute(select(func.count()).select_from(Case))
    ).scalar_one()
    assert total_cases == 2


@pytest.mark.asyncio
async def test_duplicate_audio_with_new_screenshot_merges_and_reanalyzes_once(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    """(g) Duplicate audio + new screenshot merges lacking fields, appends merge_log, and triggers 1 re-analysis."""
    monkeypatch.setattr(case_service.settings, "upload_dir", str(tmp_path))
    monkeypatch.setattr(
        case_service,
        "extract_text_from_image_with_status",
        lambda path: ("Scammer UPI fraud@ybl", {"status": "ok"}),
    )

    async def fake_analyze_case(cid, db):
        return await db.get(Case, cid)

    spy = AsyncMock(side_effect=fake_analyze_case)
    monkeypatch.setattr(analysis_service, "analyze_case", spy)

    audio_bytes = b"RIFF-audio-merge-test-bytes-0001"
    res1 = await client.post(
        "/cases",
        headers=auth_headers,
        files={"audio_file": ("voice.wav", audio_bytes, "audio/wav")},
    )
    assert res1.status_code == 201
    case_id = res1.json()["id"]
    assert spy.await_count == 0

    res2 = await client.post(
        "/cases",
        headers=auth_headers,
        files={
            "audio_file": ("voice_dup.wav", audio_bytes, "audio/wav"),
            "screenshot_file": ("proof.png", b"\x89PNG\r\n\x1a\nfake", "image/png"),
        },
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["duplicate"] is True
    assert body2["id"] == case_id
    assert "screenshot_file_ref" in body2["merged_fields"]
    assert "complaint_text" in body2["merged_fields"]
    assert spy.await_count == 1

    db_session.expire_all()
    stored = (
        await db_session.execute(select(Case).where(Case.id == uuid.UUID(case_id)))
    ).scalar_one()
    merge_log = stored.pipeline_metadata.get("merge_log") or []
    assert len(merge_log) == 1
    assert "audio_sha256" in merge_log[0]["matched_by"]
    assert "screenshot_file_ref" in merge_log[0]["merged_fields"]


@pytest.mark.asyncio
async def test_confirm_decision_fast_path_deterministic_rescore_and_background_refresh(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Item 9.2 (a)-(c): Confirm uses zero in-request LLM calls (<2s), updates peers deterministically, refreshes via background LLM."""
    import asyncio
    import json
    import time

    import httpx

    from sentinel.config import get_settings
    from sentinel.services import llm as llm_mod

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_enabled", False)

    # Seed two connected ring cases in heuristic mode
    shared_tx = json.dumps({"upi_id": "fast.ring@okaxis", "amount": 150000})
    r1 = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Fake CBI arrest threat via fast.ring@okaxis.", "transaction_data": shared_tx},
    )
    r2 = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Another victim threatened with arrest using fast.ring@okaxis.", "transaction_data": shared_tx},
    )
    id1, id2 = r1.json()["id"], r2.json()["id"]
    await client.post(f"/cases/{id1}/analyze", headers=auth_headers)
    peer_before = (await client.post(f"/cases/{id2}/analyze", headers=auth_headers)).json()

    # Enable LLM now: any IN-REQUEST generate_completion call must fail immediately if invoked!
    monkeypatch.setattr(settings, "llm_enabled", True)
    llm_called_in_request = False

    async def fail_if_called_in_request(*_args, **_kwargs):
        nonlocal llm_called_in_request
        llm_called_in_request = True
        raise AssertionError("LLM must NOT be called synchronously inside POST /cases/{id}/decision")

    # Prevent real background task from calling network before we inspect request timing,
    # while capturing scheduled peer IDs and testing background refresh right after.
    scheduled_refresh_ids: list[uuid.UUID] = []
    real_sched = analysis_service.schedule_background_explanation_refresh

    def capture_sched(case_ids, session_factory=None):
        scheduled_refresh_ids.extend(case_ids)

    monkeypatch.setattr(llm_mod, "generate_completion", fail_if_called_in_request)
    monkeypatch.setattr(cases_api, "schedule_background_explanation_refresh", capture_sched)

    t0 = time.perf_counter()
    dec_res = await client.post(
        f"/cases/{id1}/decision",
        headers=auth_headers,
        json={"action": "confirm"},
    )
    elapsed_s = time.perf_counter() - t0

    assert dec_res.status_code == 200
    assert elapsed_s < 2.0, f"Confirm took {elapsed_s:.2f}s (must be <2s)"
    assert llm_called_in_request is False
    dec_body = dec_res.json()
    assert dec_body["status"] == "confirmed"
    assert id2 in dec_body["rescored_case_ids"]
    assert id2 in dec_body["explanation_refresh_pending_case_ids"]
    assert dec_body["rescore_failed_case_ids"] == []
    assert [uuid.UUID(id2)] == scheduled_refresh_ids

    # Watchlist visible immediately & peer score >= prior with watchlist_match + pending flag
    wl_res = await client.get("/watchlist", headers=auth_headers)
    assert any(e["value"] == "fast.ring@okaxis" for e in wl_res.json()["entries"])

    peer_after = (await client.get(f"/cases/{id2}", headers=auth_headers)).json()
    assert int(peer_after["risk_score"]) >= int(peer_before["risk_score"])
    assert any(s.get("type") == "watchlist_match" for s in peer_after["signals"])
    assert peer_after["pipeline_metadata"]["explanation_source"] == "deterministic_template"
    assert peer_after["pipeline_metadata"]["explanation_refresh_pending"] is True

    # Now test (c): background explanation refresh updates explanation_source='llm' & clears pending flag
    llm_mod.reset_ollama_status_cache()
    monkeypatch.undo()
    monkeypatch.setattr(settings, "llm_enabled", True)

    def bg_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": settings.llm_model_name}]})
        if request.url.path == "/api/generate":
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        {
                            "summary": (
                                "Watchlist Hit detected linking fast.ring@okaxis across coordinated extortion cases."
                            )
                        }
                    ),
                    "done_reason": "stop",
                    "eval_count": 25,
                },
            )
        return httpx.Response(404)

    real_client = httpx.AsyncClient

    def patched_client(**kwargs):
        kwargs["transport"] = httpx.MockTransport(bg_handler)
        return real_client(**kwargs)

    monkeypatch.setattr(llm_mod.httpx, "AsyncClient", patched_client)
    task = real_sched([uuid.UUID(id2)], session_factory=TestingSessionLocal)
    assert task is not None
    await asyncio.wait_for(task, timeout=10.0)

    peer_refreshed = (await client.get(f"/cases/{id2}", headers=auth_headers)).json()
    assert peer_refreshed["pipeline_metadata"]["explanation_source"].startswith("llm")
    assert peer_refreshed["pipeline_metadata"]["explanation_refresh_pending"] is False
    assert "fast.ring@okaxis" in (peer_refreshed["explanation"] or "")


@pytest.mark.asyncio
async def test_confirm_decision_commits_when_peer_rescore_fails(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Item 9.2 (d): Peer re-score exception never rolls back committed decision and records rescore_failed_case_ids."""
    import json

    from sentinel.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "llm_enabled", False)
    shared_tx = json.dumps({"upi_id": "peerfail@oksbi", "amount": 50000})
    r1 = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Victim sent funds to peerfail@oksbi.", "transaction_data": shared_tx},
    )
    r2 = await client.post(
        "/cases",
        headers=auth_headers,
        data={"complaint_text": "Peer case also mentions peerfail@oksbi.", "transaction_data": shared_tx},
    )
    id1, id2 = r1.json()["id"], r2.json()["id"]
    await client.post(f"/cases/{id1}/analyze", headers=auth_headers)
    await client.post(f"/cases/{id2}/analyze", headers=auth_headers)

    async def boom_rescore(_cid, _db):
        raise RuntimeError("Simulated peer failure")

    monkeypatch.setattr(cases_api, "rescore_peer_case_deterministic", boom_rescore)
    res = await client.post(
        f"/cases/{id1}/decision",
        headers=auth_headers,
        json={"action": "confirm"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "confirmed"
    assert id2 in body["rescore_failed_case_ids"]
    assert body["rescored_case_ids"] == []
    # Confirmed decision and watchlist still committed
    wl_res = await client.get("/watchlist", headers=auth_headers)
    assert any(e["value"] == "peerfail@oksbi" for e in wl_res.json()["entries"])
