"""
Tests for Item 2.4 — Entity extraction precision, KEY_ROLE_MAP,
case_entity_links.role propagation + CHECK constraint, victim link filtering,
stoplist filtering, IFSC exclusion from entities, and strict allowed entity types.
"""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence import (
    compute_clusters_and_cross_links,
    extract_entities_from_case,
    extract_ifsc_codes,
    link_case_entities,
)
from sentinel.agents.graph_intelligence.entity_extractor import extract_entities_with_meta
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.services.analysis_service import analyze_case


def test_role_mapping_stoplist_ifsc_and_allowed_types():
    """Verify KEY_ROLE_MAP roles, stoplist exclusion, IFSC exclusion, and strict types."""
    extracted = extract_entities_from_case(
        complaint_text=(
            "Contacted 9999999999 and 9811112222. Support email helpdesk@cybercrime.gov.in, "
            "noreply@sbi.co.in, placeholder user@bank. Transfer via IFSC HDFC0000240."
        ),
        transaction_data={
            "remitter": {"account_number": "111222333444", "upi_id": "victim.payer@okaxis"},
            "beneficiary": {"account_number": "999888777666", "upi_id": "scam.payee@oksbi"},
            "sender_entity": "SYN_PHONE_VICTIM_1",
            "receiver_entity": "SYN_PHONE_SUSPECT_1",
        },
        entities_hint=[
            {"type": "organization", "value": "FAKE_CBI"},
            {"type": "device", "value": "DEV_123"},
            {"type": "phone", "value": "9822223333"},
        ],
    )

    by_val = {(e["type"], e["value"]): e["role"] for e in extracted}
    assert all(t in {"phone", "upi", "bank_account"} for t, _ in by_val)

    # Role assignments
    assert by_val[("bank_account", "111222333444")] == "victim"
    assert by_val[("upi", "victim.payer@okaxis")] == "victim"
    assert by_val[("phone", "SYN_PHONE_VICTIM_1")] == "victim"

    assert by_val[("bank_account", "999888777666")] == "suspect"
    assert by_val[("upi", "scam.payee@oksbi")] == "suspect"
    assert by_val[("phone", "SYN_PHONE_SUSPECT_1")] == "suspect"

    assert by_val[("phone", "9811112222")] == "unknown"
    assert by_val[("phone", "9822223333")] == "unknown"

    # Stoplisted & IFSC values excluded from entities
    all_values = {v for _, v in by_val}
    assert "9999999999" not in all_values
    assert "user@bank" not in all_values
    assert "helpdesk@cybercrime.gov.in" not in all_values
    assert "noreply@sbi.co.in" not in all_values
    assert "FAKE_CBI" not in all_values
    assert not any(v.startswith("IFSC:") for v in all_values)

    assert extract_ifsc_codes(complaint_text="Branch IFSC: HDFC0000240 and SBIN0001234.") == [
        "HDFC0000240",
        "SBIN0001234",
    ]


@pytest.mark.asyncio
async def test_victim_links_do_not_cross_link_or_cluster_while_suspect_links_do(
    db_session: AsyncSession,
):
    """Two cases sharing only a 'victim' identifier must not cross-link or cluster."""
    shared_victim_acc = "123456789012"
    v_case1 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Unauthorized debit from my savings account.",
        transaction_data={"remitter_account": shared_victim_acc},
    )
    v_case2 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Phishing debit from shared family remitter account.",
        transaction_data={"remitter_account": shared_victim_acc},
    )
    db_session.add_all([v_case1, v_case2])
    await db_session.commit()

    await link_case_entities(v_case1, db_session)
    await link_case_entities(v_case2, db_session)

    # Confirm DB persisted role='victim'
    roles = (
        await db_session.execute(
            select(CaseEntityLink.role).where(CaseEntityLink.case_id.in_([v_case1.id, v_case2.id]))
        )
    ).scalars().all()
    assert set(roles) == {"victim"}

    cluster_id, graph_signals, _ = await compute_clusters_and_cross_links(v_case2, db_session)
    assert cluster_id is None
    assert graph_signals == []

    # Meanwhile, sharing a 'suspect' account MUST link and cluster
    shared_suspect_acc = "987654321098"
    s_case1 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Sent money to mule account.",
        transaction_data={"beneficiary_account": shared_suspect_acc},
    )
    s_case2 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Also tricked into paying same mule account.",
        transaction_data={"beneficiary_account": shared_suspect_acc},
    )
    db_session.add_all([s_case1, s_case2])
    await db_session.commit()

    await link_case_entities(s_case1, db_session)
    await link_case_entities(s_case2, db_session)

    s_cluster_id, s_signals, _ = await compute_clusters_and_cross_links(s_case2, db_session)
    assert s_cluster_id is not None
    link_sig = next(s for s in s_signals if s["type"] == "entity_link")
    assert str(s_case1.id) in link_sig["metadata"]["linked_case_ids"]


@pytest.mark.asyncio
async def test_ifsc_stored_in_pipeline_metadata_not_entities_table(db_session: AsyncSession):
    """IFSC codes are stored in pipeline_metadata.ifsc_codes and omitted from entities table."""
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Transfer Rs 50,000 to safe account 987654321012 IFSC: HDFC0000240.",
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    assert analyzed.pipeline_metadata["ifsc_codes"] == ["HDFC0000240"]

    entities = (await db_session.execute(select(Entity))).scalars().all()
    assert not any(e.value.startswith("IFSC:") for e in entities)
    assert any(e.type == "bank_account" and e.value == "987654321012" for e in entities)


@pytest.mark.asyncio
async def test_case_entity_link_role_check_constraint_and_upgrade(db_session: AsyncSession):
    """Invalid role violates CHECK constraint; re-linking upgrades 'unknown' -> 'suspect'."""
    case = Case(id=uuid.uuid4(), status="submitted", complaint_text="Pay 9833334444")
    db_session.add(case)
    await db_session.flush()

    await link_case_entities(case, db_session)
    link = (
        await db_session.execute(
            select(CaseEntityLink).where(CaseEntityLink.case_id == case.id)
        )
    ).scalar_one()
    assert link.role == "unknown"

    # Re-link when transaction_data clarifies the entity is beneficiary/suspect -> upgrades role
    case.transaction_data = {"beneficiary": "9833334444"}
    await link_case_entities(case, db_session)
    await db_session.refresh(link)
    assert link.role == "suspect"

    # CHECK constraint rejects invalid role value
    bad_ent = Entity(id=uuid.uuid4(), type="phone", value="9844445555", on_watchlist=False)
    db_session.add(bad_ent)
    await db_session.commit()

    db_session.add(CaseEntityLink(case_id=case.id, entity_id=bad_ent.id, role="invalid_role"))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


def test_email_like_strings_excluded_and_upi_handles_included():
    """Verify email-like handles with '.' are excluded while UPI handles without '.' are extracted."""
    extracted = extract_entities_from_case(
        complaint_text=(
            "Email name@gmail.com or support@cbi.in or alert@ybl.com for status, "
            "or pay to name@okhdfcbank and rahul.sharma@oksbi."
        ),
        transaction_data={
            "payee_upi": "officer@portal.co.uk",
            "beneficiary_upi": "scam.collector@paytm",
        },
    )
    upis = {e["value"] for e in extracted if e["type"] == "upi"}
    assert "name@gmail.com" not in upis
    assert "support@cbi.in" not in upis
    assert "alert@ybl.com" not in upis
    assert "officer@portal.co.uk" not in upis
    assert "name@okhdfcbank" in upis
    assert "rahul.sharma@oksbi" in upis
    assert "scam.collector@paytm" in upis


def test_unicode_decimal_and_spelled_digit_word_normalization():
    """Verify Devanagari digits and >=9 spelled English digit words normalize for phone and bank_account only."""
    # Devanagari-digit phone + spelled-out 10-digit phone + spelled-out 12-digit account + ordinary dedup
    text = (
        "Call ९८११११२२२२ or nine, eight, one-one-one, one two two two two or 9811112222 immediately. "
        "Also transfer to account no: one one two two three three four four five five six six. "
        "Spelled UPI alice zero zero zero zero zero zero zero zero zero@okaxis must stay excluded."
    )
    entities, stats = extract_entities_with_meta(complaint_text=text)
    phones = [e["value"] for e in entities if e["type"] == "phone"]
    accounts = [e["value"] for e in entities if e["type"] == "bank_account"]
    upis = [e["value"] for e in entities if e["type"] == "upi"]

    assert phones == ["9811112222"]
    assert accounts == ["112233445566"]
    assert "alice000000000@okaxis" not in upis
    # 4 runs: Devanagari phone, phone word run, bank_account word run, plus raw-text word run (not applied to UPI)
    assert stats["normalized_runs"] == 4


def test_digit_word_normalization_negative_cases():
    """Verify <9-token runs, Hindi number words, sentence breaks, and OTP runs produce no false entities."""
    # <9 digit words, Hindi number words, sentence break splitting 5+5 words, and 12-digit OTP run
    text = (
        "OTP is one seven five eight three eight. "
        "Send ek lakh pachas hazaar rupees. "
        "Code five five five five stopped. Then nine eight seven six five. "
        "Repeat OTP six five zero three three zero six five zero three three zero."
    )
    entities, stats = extract_entities_with_meta(complaint_text=text)
    assert entities == []
    # Only the 12-token OTP run crosses >=9 tokens; <9 runs and non-vocab Hindi words do not
    assert stats["normalized_runs"] == 1


@pytest.mark.asyncio
async def test_workflow_records_normalized_runs_in_pipeline_metadata(db_session: AsyncSession):
    """Verify pipeline_metadata.modules.entity_extraction.normalized_runs records normalization count."""
    case = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Scammer called from nine eight two two three three four four five five.",
    )
    db_session.add(case)
    await db_session.commit()

    analyzed = await analyze_case(case.id, db_session)
    mod_meta = analyzed.pipeline_metadata["modules"]["entity_extraction"]
    assert mod_meta["status"] == "ok"
    assert mod_meta["normalized_runs"] >= 1
    entities = (await db_session.execute(select(Entity))).scalars().all()
    assert any(e.type == "phone" and e.value == "9822334455" for e in entities)


