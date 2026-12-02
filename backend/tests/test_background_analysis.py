"""
Non-blocking Background Analysis Tests (Item 4.4):
- POST /cases/{id}/analyze?background=true returns 202 {id, status: "processing"} in <500ms while analysis sleeps 1s
- Second concurrent trigger while in-flight returns 409 {detail: "already_processing"}
- Polling GET /cases/{id} observes transition from "processing" back to "submitted" with results
- Failed background task records pipeline_metadata.analysis_error = {type, at} and leaves status="submitted"
- Startup recovery and manual triggers share _in_flight_case_ids and never analyze the same case twice
- Default POST /cases/{id}/analyze (no param) preserves synchronous 200 CaseDetail response
"""

import asyncio
import time
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.api import cases as cases_api
from sentinel.models.case import Case
from sentinel.services import analysis_service
from tests.conftest import TestingSessionLocal


@pytest.mark.asyncio
async def test_background_analyze_returns_202_fast_409_on_dup_and_completes(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """202 <500ms while fake pipeline sleeps 1s; second trigger returns 409; GET polling sees completion."""
    analysis_service._in_flight_case_ids.clear()
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="CBI officer digital arrest demand to scam@ybl",
    )
    db_session.add(case)
    await db_session.commit()
    case_id = case.id

    async def slow_fake_analyze(cid: uuid.UUID, db: AsyncSession) -> Case:
        await asyncio.sleep(0.5)
        target = (await db.execute(select(Case).where(Case.id == cid))).scalar_one()
        target.risk_score = 82
        target.priority_tier = "HIGH"
        target.explanation = "Completed asynchronously"
        target.status = "submitted"
        target.pipeline_metadata = {
            "completed_stages": ["voice_intelligence", "threat_fusion"],
            "degraded": False,
        }
        await db.commit()
        await db.refresh(target)
        return target

    monkeypatch.setattr(analysis_service, "analyze_case", slow_fake_analyze)

    t0 = time.perf_counter()
    res1 = await client.post(
        f"/cases/{case_id}/analyze",
        params={"background": "true"},
        headers=auth_headers,
    )
    elapsed = time.perf_counter() - t0

    assert res1.status_code == 202
    assert res1.json() == {"id": str(case_id), "status": "processing"}
    assert elapsed < 0.5

    # Second trigger while in-flight -> 409 already_processing
    res_dup = await client.post(
        f"/cases/{case_id}/analyze",
        params={"background": "true"},
        headers=auth_headers,
    )
    assert res_dup.status_code == 409
    assert res_dup.json()["detail"] == "already_processing"

    # Also test manual synchronous trigger while in-flight -> 409
    res_sync_dup = await client.post(
        f"/cases/{case_id}/analyze",
        headers=auth_headers,
    )
    assert res_sync_dup.status_code == 409
    assert res_sync_dup.json()["detail"] == "already_processing"

    # Poll GET /cases/{id} until status leaves "processing"
    final_data = None
    for _ in range(30):
        await asyncio.sleep(0.1)
        poll_res = await client.get(f"/cases/{case_id}", headers=auth_headers)
        assert poll_res.status_code == 200
        body = poll_res.json()
        if body["status"] != "processing":
            final_data = body
            break

    assert final_data is not None
    assert final_data["status"] == "submitted"
    assert final_data["risk_score"] == 82
    assert final_data["priority_tier"] == "HIGH"
    # Wait briefly for any post-commit refresh/finally cleanup on slower DB connections (Postgres)
    for _ in range(20):
        if not analysis_service.is_case_in_flight(case_id):
            break
        await asyncio.sleep(0.025)
    assert not analysis_service.is_case_in_flight(case_id)


@pytest.mark.asyncio
async def test_background_analyze_failure_records_analysis_error_and_resets_status(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Task exception records pipeline_metadata.analysis_error = {type, at} and restores 'submitted'."""
    analysis_service._in_flight_case_ids.clear()
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Case destined to raise error",
    )
    db_session.add(case)
    await db_session.commit()
    case_id = case.id

    async def failing_analyze(cid: uuid.UUID, db: AsyncSession) -> Case:
        await asyncio.sleep(0.05)
        raise ValueError("Simulated pipeline crash with sensitive text")

    monkeypatch.setattr(analysis_service, "analyze_case", failing_analyze)

    res = await client.post(
        f"/cases/{case_id}/analyze",
        params={"background": "true"},
        headers=auth_headers,
    )
    assert res.status_code == 202

    for _ in range(30):
        await asyncio.sleep(0.05)
        if not analysis_service.is_case_in_flight(case_id):
            break

    db_session.expire_all()
    updated = (await db_session.execute(select(Case).where(Case.id == case_id))).scalar_one()
    assert updated.status == "submitted"
    err = (updated.pipeline_metadata or {}).get("analysis_error")
    assert err is not None
    assert err["type"] == "ValueError"
    assert "at" in err


@pytest.mark.asyncio
async def test_recovery_and_manual_trigger_never_run_same_case_twice(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """Startup recovery skips cases already registered in _in_flight_case_ids."""
    analysis_service._in_flight_case_ids.clear()
    case = Case(
        id=uuid.uuid4(),
        status="processing",
        complaint_text="In-flight case should not be double-run by recovery",
    )
    db_session.add(case)
    await db_session.commit()
    case_id = case.id

    calls = 0

    async def slow_analyze(cid: uuid.UUID, db: AsyncSession) -> Case:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.2)
        target = (await db.execute(select(Case).where(Case.id == cid))).scalar_one()
        target.risk_score = 70
        target.priority_tier = "MEDIUM"
        target.status = "submitted"
        target.pipeline_metadata = {"completed_stages": ["threat_fusion"]}
        await db.commit()
        await db.refresh(target)
        return target

    monkeypatch.setattr(analysis_service, "analyze_case", slow_analyze)

    task = analysis_service.schedule_background_analysis(
        case_id, session_factory=TestingSessionLocal
    )
    await asyncio.sleep(0.02)
    recovered_count = await analysis_service.recover_incomplete_cases(
        session_factory=TestingSessionLocal
    )
    await task

    assert recovered_count == 0
    assert calls == 1


@pytest.mark.asyncio
async def test_default_analyze_without_background_param_stays_synchronous(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    """POST /cases/{id}/analyze without ?background=true preserves synchronous 200 CaseDetail."""
    analysis_service._in_flight_case_ids.clear()
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="CBI arrest threat immediate transfer to scammer@ybl",
    )
    db_session.add(case)
    await db_session.commit()

    monkeypatch.setattr(cases_api.settings if hasattr(cases_api, "settings") else analysis_service.get_settings(), "llm_enabled", False, raising=False)
    analysis_service.get_settings().llm_enabled = False

    res = await client.post(f"/cases/{case.id}/analyze", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == str(case.id)
    assert body["risk_score"] is not None
    assert "entities" in body
