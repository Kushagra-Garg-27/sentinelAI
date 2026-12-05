"""
Fraud Intelligence module automated tests.
"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.fraud_intelligence.typology import classify_typology
from sentinel.agents.fraud_intelligence.watchlist import check_watchlist
from sentinel.models.case import Case
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry


@pytest.mark.asyncio
async def test_classify_digital_arrest_typology():
    """Test classifying evidence into digital arrest typology."""
    text = (
        "Victim was kept under digital arrest on a Skype video call by people in police uniforms. "
        "Threatened with arrest warrant regarding drugs seized in Taiwan parcel."
    )
    result = await classify_typology(text)
    assert result["typology_label"] == "digital_arrest"
    assert result["confidence"] > 0.7


@pytest.mark.asyncio
async def test_classify_customs_courier_typology():
    """Test classifying customs courier parcel fraud."""
    text = (
        "Caller claimed a FedEx courier package with illegal contraband was intercepted at Delhi customs "
        "and demanded payment for customs clearance."
    )
    result = await classify_typology(text)
    assert result["typology_label"] == "customs_courier_scam"


@pytest.mark.asyncio
async def test_classify_investment_sebi_typology():
    """Test classifying investment and SEBI trading fraud."""
    text = (
        "Added to WhatsApp VIP trading group promising guaranteed 500% returns in institutional shares "
        "via fake SEBI-approved institutional trading portal."
    )
    result = await classify_typology(text)
    assert result["typology_label"] == "investment_sebi_fraud"


@pytest.mark.asyncio
async def test_classify_sextortion_typology():
    """Test classifying sextortion fraud."""
    text = "Victim received an unsolicited video call recording followed by intimate screenshot extortion threats."
    result = await classify_typology(text)
    assert result["typology_label"] == "sextortion"


@pytest.mark.asyncio
async def test_classify_legitimate_communication():
    """Test classifying benign/legitimate banking interactions."""
    text = "Customer called customer care to request a routine monthly bank statement and visit the branch."
    result = await classify_typology(text)
    assert result["typology_label"] == "legitimate"


@pytest.mark.asyncio
async def test_watchlist_match_detection(db_session: AsyncSession):
    """Test deterministic SQL query matches known entity on fraud watchlist."""
    # 1. Seed confirmed watchlist entity
    entity = Entity(
        id=uuid.uuid4(),
        type="upi",
        value="mule.scam99@okhdfcbank",
        on_watchlist=True,
    )
    db_session.add(entity)
    await db_session.flush()

    wl = WatchlistEntry(entity_id=entity.id)
    db_session.add(wl)
    await db_session.commit()

    # 2. Case with the same UPI ID in transaction data
    test_case = Case(
        id=uuid.uuid4(),
        status="submitted",
        transaction_data={"upi_id": "mule.scam99@okhdfcbank", "amount": 50000},
        complaint_text="Payment sent to suspect UPI",
    )

    matches = await check_watchlist(test_case, db_session)
    assert len(matches) == 1
    match = matches[0]
    assert match["type"] == "watchlist_match"
    assert match["confidence"] == 1.0
    assert "mule.scam99@okhdfcbank" in match["metadata"]["entity_value"]


@pytest.mark.asyncio
async def test_watchlist_no_match(db_session: AsyncSession):
    """Test case with non-watchlist entities returns empty matches."""
    test_case = Case(
        id=uuid.uuid4(),
        status="submitted",
        transaction_data={"upi_id": "clean.user@okaxis", "amount": 1000},
        complaint_text="Routine payment",
    )
    matches = await check_watchlist(test_case, db_session)
    assert len(matches) == 0
