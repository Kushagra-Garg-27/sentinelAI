"""
Tests for Item 2.1 — LangGraph entity_extraction order, recursive extraction,
exact SQL watchlist lookup, and idempotency on re-analysis.
"""

import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence import extract_entities_from_case, link_case_entities
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry
from sentinel.services.analysis_service import analyze_case


async def _seed_watchlisted_phone(
    db: AsyncSession, phone: str = "9876543210"
) -> tuple[Case, Entity]:
    """Create a prior confirmed case and a watchlisted phone entity."""
    prior_case = Case(
        id=uuid.uuid4(),
        status="confirmed",
        complaint_text=f"Prior verified scam involving {phone}.",
    )
    db.add(prior_case)
    await db.flush()

    entity = Entity(
        id=uuid.uuid4(),
        type="phone",
        value=phone,
        first_seen_case_id=prior_case.id,
        on_watchlist=True,
    )
    db.add(entity)
    await db.flush()

    db.add(CaseEntityLink(case_id=prior_case.id, entity_id=entity.id))
    db.add(WatchlistEntry(entity_id=entity.id, confirmed_by_case_id=prior_case.id))
    await db.commit()
    return prior_case, entity


@pytest.mark.asyncio
async def test_watchlist_match_phone_in_complaint_text(db_session: AsyncSession):
    """(a) Watchlisted phone in complaint_text triggers watchlist_match with entity and prior case ids."""
    prior_case, _ = await _seed_watchlisted_phone(db_session, "9876543210")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Received threat call from +91-9876543210 demanding transfer.",
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    wl_signals = [s for s in (analyzed.signals or []) if s.get("type") == "watchlist_match"]

    assert len(wl_signals) == 1
    meta = wl_signals[0]["metadata"]
    assert meta["entity_type"] == "phone"
    assert meta["entity_value"] == "9876543210"
    assert meta["confirmed_by_case_id"] == str(prior_case.id)
    assert str(prior_case.id) in meta["prior_case_ids"]
    assert analyzed.pipeline_metadata["completed_stages"] == [
        "voice_intelligence",
        "entity_extraction",
        "fraud_intelligence",
        "graph_intelligence",
        "threat_fusion",
    ]


@pytest.mark.asyncio
async def test_watchlist_match_in_transaction_dict(db_session: AsyncSession):
    """(b) Watchlisted phone nested inside transaction_data dict triggers watchlist_match."""
    prior_case, _ = await _seed_watchlisted_phone(db_session, "9876543210")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Victim reported suspicious payment.",
        transaction_data={
            "amount": 15000,
            "counterparty": {"contact_phone": "+91 9876543210"},
        },
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    wl_signals = [s for s in (analyzed.signals or []) if s.get("type") == "watchlist_match"]

    assert len(wl_signals) == 1
    assert wl_signals[0]["metadata"]["entity_value"] == "9876543210"
    assert str(prior_case.id) in wl_signals[0]["metadata"]["prior_case_ids"]


@pytest.mark.asyncio
async def test_watchlist_match_in_transaction_list_payload(db_session: AsyncSession):
    """(c) Watchlisted phone inside a list-shaped transaction_data triggers watchlist_match."""
    prior_case, _ = await _seed_watchlisted_phone(db_session, "9876543210")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Multiple transfers reported.",
        transaction_data=[
            {"step": 1, "amount": 5000},
            {"step": 2, "details": [{"phone": "9876543210", "channel": "IMPS"}]},
        ],
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    wl_signals = [s for s in (analyzed.signals or []) if s.get("type") == "watchlist_match"]

    assert len(wl_signals) == 1
    assert wl_signals[0]["metadata"]["entity_value"] == "9876543210"
    assert str(prior_case.id) in wl_signals[0]["metadata"]["prior_case_ids"]


@pytest.mark.asyncio
async def test_watchlist_negative_no_substring_account_match(db_session: AsyncSession):
    """(d) Watchlisted phone 9876543210 must NOT match a bank account containing those digits."""
    await _seed_watchlisted_phone(db_session, "9876543210")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Sent money to account no 129876543210 at SBI.",
        transaction_data={
            "account_number": "919876543210",
            "beneficiary_account": "9876543210",
        },
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    wl_signals = [s for s in (analyzed.signals or []) if s.get("type") == "watchlist_match"]

    assert wl_signals == []


@pytest.mark.asyncio
async def test_watchlist_negative_non_watchlisted_entity(db_session: AsyncSession):
    """(e) Case with no watchlisted entity emits no watchlist_match signal."""
    await _seed_watchlisted_phone(db_session, "9876543210")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Called by unknown number 9123456789 asking for OTP.",
        transaction_data={"upi_id": "clean.merchant@oksbi"},
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    wl_signals = [s for s in (analyzed.signals or []) if s.get("type") == "watchlist_match"]

    assert wl_signals == []


@pytest.mark.asyncio
async def test_reanalyze_idempotent_links_and_signals(db_session: AsyncSession):
    """(f) Re-running analyze_case creates no duplicate links and no duplicate signals."""
    await _seed_watchlisted_phone(db_session, "9876543210")

    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Called from 9876543210 threatening arrest unless paid via mule@okaxis.",
        transaction_data={"upi_id": "mule@okaxis", "phone": "9876543210"},
    )
    db_session.add(case)
    await db_session.commit()

    first_run = await analyze_case(case.id, db_session)
    first_signals_count = len(first_run.signals or [])
    links_after_first = (
        await db_session.execute(
            select(func.count())
            .select_from(CaseEntityLink)
            .where(CaseEntityLink.case_id == case.id)
        )
    ).scalar_one()

    second_run = await analyze_case(case.id, db_session)
    second_signals_count = len(second_run.signals or [])
    links_after_second = (
        await db_session.execute(
            select(func.count())
            .select_from(CaseEntityLink)
            .where(CaseEntityLink.case_id == case.id)
        )
    ).scalar_one()

    assert links_after_first >= 2
    assert links_after_second == links_after_first
    assert second_signals_count == first_signals_count
    wl_signals = [s for s in (second_run.signals or []) if s.get("type") == "watchlist_match"]
    assert len(wl_signals) == 1


@pytest.mark.asyncio
async def test_ocr_text_and_transcript_entity_extraction(db_session: AsyncSession):
    """Extraction includes transcript, complaint_text, nested transaction_data, and OCR text."""
    extracted = extract_entities_from_case(
        complaint_text="Victim complaint ref 101.",
        transcript="Caller gave phone 9876501234",
        transaction_data=[[{"meta": {"upi_id": "ocr.mule@okaxis"}}]],
        ocr_text="Screenshot shows beneficiary account 112233445566",
    )
    pairs = {(e["type"], e["value"]) for e in extracted}
    assert ("phone", "9876501234") in pairs
    assert ("upi", "ocr.mule@okaxis") in pairs
    assert ("bank_account", "112233445566") in pairs

    case = Case(id=uuid.uuid4(), status="submitted", complaint_text="Screenshot uploaded")
    db_session.add(case)
    await db_session.flush()
    linked = await link_case_entities(case, db_session, ocr_text="Pay to 9811223344")
    assert any(e.type == "phone" and e.value == "9811223344" for e in linked)
