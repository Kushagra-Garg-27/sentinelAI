"""
Automated tests for Fraud Watchlist API.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_watchlist_crud_analyst(
    client: AsyncClient,
    auth_headers: dict[str, str],
):
    """Test analyst watchlist CRUD operations."""
    # 1. Analyst adds UPI to watchlist (201 Created)
    res_add = await client.post(
        "/watchlist",
        headers=auth_headers,
        json={"type": "upi", "value": "SCAM.mule@OkHDFCbank"},
    )
    assert res_add.status_code == 201
    entry_data = res_add.json()
    assert entry_data["type"] == "upi"
    assert entry_data["value"] == "scam.mule@okhdfcbank"
    entity_id = entry_data["entity_id"]

    # 2. Analyst lists watchlist entries (200 OK)
    res_list = await client.get("/watchlist", headers=auth_headers)
    assert res_list.status_code == 200
    list_data = res_list.json()
    assert list_data["total"] >= 1
    values = [e["value"] for e in list_data["entries"]]
    assert "scam.mule@okhdfcbank" in values

    # 3. Analyst deletes from watchlist (200 OK)
    res_del_ok = await client.delete(
        f"/watchlist/{entity_id}",
        headers=auth_headers,
    )
    assert res_del_ok.status_code == 200

    # 4. Verify entry no longer in list
    res_list_after = await client.get("/watchlist", headers=auth_headers)
    assert res_list_after.status_code == 200
    values_after = [e["value"] for e in res_list_after.json()["entries"]]
    assert "scam.mule@okhdfcbank" not in values_after

    # 5. Unauthenticated requests are rejected (401 Unauthorized)
    res_unauth = await client.get("/watchlist")
    assert res_unauth.status_code == 401
