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
