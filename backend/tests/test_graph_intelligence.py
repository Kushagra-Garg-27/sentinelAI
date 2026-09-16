"""
Graph Intelligence Module automated tests.

Tests regex entity extraction, normalization, geospatial enrichment,
cross-case entity linking, and Louvain community detection.
"""

import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from sentinel.agents.graph_intelligence.entity_extractor import (
    extract_entities_from_case,
    normalize_phone,
    normalize_upi,
    normalize_account,
)
from sentinel.agents.graph_intelligence.geo_enricher import enrich_entity_geography
from sentinel.agents.graph_intelligence.graph_builder import (
    link_case_entities,
    compute_clusters_and_cross_links,
)
from sentinel.models.case import Case
from sentinel.models.entity import Entity
from sentinel.models.case_entity_link import CaseEntityLink


def test_entity_normalization():
    """Verify phone and UPI normalization rules."""
    assert normalize_phone("+91 98101-23456") == "9810123456"
    assert normalize_phone("09810123456") == "9810123456"
    assert normalize_phone("9810123456") == "9810123456"

    assert normalize_upi(" Mule.SCAM@OkHDFCbank ") == "mule.scam@okhdfcbank"
    assert normalize_account(" 9182 7364 5019 ") == "918273645019"


def test_extract_entities_from_text_and_tx():
    """Verify extraction of identifiers from free text and transaction metadata."""
    complaint = (
        "Victim was told to transfer ₹1,50,000 to safe account 987654321012 IFSC: HDFC0000240. "
        "The imposter called from +91-9820123456 stating they were Mumbai Police."
    )
    tx = {
        "amount": 150000,
        "upi_id": "cyber.police.verify@okhdfcbank",
    }
    extracted = extract_entities_from_case(
        complaint_text=complaint,
        transaction_data=tx,
    )

    types = {e["type"]: e["value"] for e in extracted}
    assert "phone" in types
    assert types["phone"] == "9820123456"
    assert "upi" in types
    assert types["upi"] == "cyber.police.verify@okhdfcbank"
    assert "bank_account" in types


def test_geospatial_enrichment():
    """Verify telecom circle and bank network enrichment."""
    delhi_geo = enrich_entity_geography("phone", "9810123456")
    assert delhi_geo["telecom_circle"] == "Delhi NCR"

    mumbai_geo = enrich_entity_geography("phone", "9820998877")
    assert "Mumbai" in mumbai_geo["telecom_circle"]

    upi_geo = enrich_entity_geography("upi", "fraud@okhdfcbank")
    assert upi_geo["bank_network"] == "HDFC Bank"


@pytest.mark.asyncio
async def test_cross_case_linking_and_clustering(db_session: AsyncSession):
    """
    Test end-to-end multi-case linking:
    - Case 1 submits phone A and UPI B.
    - Case 2 submits phone A (shares identifier with Case 1).
    - Case 3 submits UPI B (shares identifier with Case 1).
    Both Case 2 and Case 3 link back to Case 1.
    Louvain algorithm clusters them into a single fraud ring.
    """
    # 1. Create Case 1
    case1 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Scammer called from 9810999888 and told me to send money to mule99@okaxis",
        transaction_data={"upi_id": "mule99@okaxis", "amount": 50000},
    )
    db_session.add(case1)
    await db_session.commit()
    await link_case_entities(case1, db_session)

    # Verify Case 1 entity links
    links_stmt = select(CaseEntityLink).where(CaseEntityLink.case_id == case1.id)
    links_res = (await db_session.execute(links_stmt)).scalars().all()
    assert len(links_res) >= 2

    # 2. Create Case 2 (shares the same phone number 9810999888)
    case2 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Received threat call from 9810999888 claiming to be Delhi Police.",
    )
    db_session.add(case2)
    await db_session.commit()
    await link_case_entities(case2, db_session)

    # Run clustering on Case 2
    cluster_id2, signals2, topology2 = await compute_clusters_and_cross_links(case2, db_session)
    assert cluster_id2 is not None
    assert len(signals2) > 0
    link_signal2 = next(s for s in signals2 if s["type"] == "entity_link")
    assert link_signal2["confidence"] == 1.0
    assert str(case1.id) in link_signal2["metadata"]["linked_case_ids"]

    # 3. Create Case 3 (shares the same UPI mule99@okaxis)
    case3 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Victim sent ₹75,000 to mule99@okaxis after video call threats.",
        transaction_data={"upi_id": "mule99@okaxis", "amount": 75000},
    )
    db_session.add(case3)
    await db_session.commit()
    await link_case_entities(case3, db_session)

    # Run clustering on Case 3
    cluster_id3, signals3, topology3 = await compute_clusters_and_cross_links(case3, db_session)
    assert cluster_id3 is not None
    # All 3 cases belong to the same community cluster
    assert cluster_id3 == cluster_id2
    assert topology3["cluster_size"] >= 3
    assert len(topology3["nodes"]) >= 3


def test_synthetic_entity_extraction():
    """Verify extraction of synthetic dataset entity formats (SYN_PHONE, SYN_UPI, SYN_BANK)."""
    complaint = "Scammer called from SYN_PHONE_7001 instructing transfer to SYN_UPI_7101."
    transcript = "SCAMMER: Send verification deposit to SYN_BANK_7201 immediately."
    tx_list = [
        {
            "transaction_id": "SYN_TXN_00001_01",
            "amount": 1250,
            "currency": "INR",
            "destination_entity": "SYN_UPI_7101",
        }
    ]
    extracted = extract_entities_from_case(
        complaint_text=complaint,
        transcript=transcript,
        transaction_data=tx_list,
    )

    types = {e["type"]: e["value"] for e in extracted}
    assert types.get("phone") == "SYN_PHONE_7001"
    assert types.get("upi") == "syn_upi_7101"
    assert types.get("bank_account") == "SYN_BANK_7201"

