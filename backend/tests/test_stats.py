"""
Dashboard statistics endpoint tests.
"""

import uuid
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.models.entity import Entity
from sentinel.models.watchlist_entry import WatchlistEntry


@pytest.mark.asyncio
async def test_get_stats_unauthenticated(client: AsyncClient):
    """Test that GET /stats requires authentication."""
    response = await client.get("/stats")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_stats_authenticated_empty(
    client: AsyncClient, auth_headers: dict[str, str]
):
    """Test GET /stats on empty database."""
    response = await client.get("/stats", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_cases"] == 0
    assert "by_status" in data
    assert "by_priority" in data
    assert "watchlist_count" in data
    assert "risk_score_histogram" in data
    assert "typology_distribution" in data
    assert "recent_cases" in data


@pytest.mark.asyncio
async def test_get_stats_with_data(
    client: AsyncClient, auth_headers: dict[str, str], db_session: AsyncSession
):
    """Test GET /stats reflects inserted cases and watchlist entries."""
    case1 = Case(
        id=uuid.uuid4(),
        status="confirmed",
        complaint_text="CBI officer called demanding Rs 5 lakh digital arrest immediately",
        risk_score=92,
        priority_tier="HIGH",
        signals=[
            {
                "type": "typology",
                "confidence": 0.95,
                "metadata": {"typology": "digital_arrest"},
            }
        ],
    )
    case2 = Case(
        id=uuid.uuid4(),
        status="submitted",
        complaint_text="Legitimate bank alert",
        risk_score=15,
        priority_tier="LOW",
        signals=[],
    )
    ent_id = uuid.uuid4()
    entity = Entity(
        id=ent_id,
        type="phone",
        value="+919999988888",
    )
    wl_entry = WatchlistEntry(
        entity_id=ent_id,
    )
    db_session.add_all([case1, case2, entity, wl_entry])
    await db_session.commit()

    response = await client.get("/stats", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_cases"] == 2
    assert data["by_status"]["confirmed"] == 1
    assert data["by_status"]["submitted"] == 1
    assert data["by_priority"]["HIGH"] == 1
    assert data["by_priority"]["LOW"] == 1
    assert data["watchlist_count"] == 1
    assert len(data["recent_cases"]) == 2
