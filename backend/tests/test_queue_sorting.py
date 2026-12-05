"""
Automated tests for FR-018: Alert queue priority tier and risk score sorting.
"""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case


@pytest.mark.asyncio
async def test_case_queue_priority_and_score_sorting(
    client: AsyncClient,
    auth_headers: dict[str, str],
    db_session: AsyncSession,
):
    """
    Verify FR-018 queue ordering:
    HIGH (desc score) -> MEDIUM (desc score) -> LOW (desc score) -> unanalyzed.
    """
    # Create test cases with distinct priority tiers and scores
    c_low = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Low priority test case",
        priority_tier="LOW",
        risk_score=25,
    )
    c_high_80 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="High priority 80 test case",
        priority_tier="HIGH",
        risk_score=80,
    )
    c_medium = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Medium priority test case",
        priority_tier="MEDIUM",
        risk_score=60,
    )
    c_high_95 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="High priority 95 test case",
        priority_tier="HIGH",
        risk_score=95,
    )
    c_unanalyzed = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Unanalyzed case",
        priority_tier=None,
        risk_score=None,
    )

    db_session.add_all([c_low, c_high_80, c_medium, c_high_95, c_unanalyzed])
    await db_session.commit()

    # Query GET /cases
    res = await client.get("/cases?limit=100", headers=auth_headers)
    assert res.status_code == 200
    returned_cases = res.json()["cases"]

    returned_ids = [c["id"] for c in returned_cases]

    # Find the positions of our test cases
    pos_high_95 = returned_ids.index(str(c_high_95.id))
    pos_high_80 = returned_ids.index(str(c_high_80.id))
    pos_medium = returned_ids.index(str(c_medium.id))
    pos_low = returned_ids.index(str(c_low.id))
    pos_unanalyzed = returned_ids.index(str(c_unanalyzed.id))

    # Assert strict FR-018 priority ordering
    assert pos_high_95 < pos_high_80, "Score 95 must appear before Score 80 in HIGH tier"
    assert pos_high_80 < pos_medium, "HIGH tier must appear before MEDIUM tier"
    assert pos_medium < pos_low, "MEDIUM tier must appear before LOW tier"
    assert pos_low < pos_unanalyzed, "LOW tier must appear before unanalyzed cases"
