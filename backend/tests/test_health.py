"""
Health endpoint tests.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Test that GET /health returns status ok."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "app" in data
    assert "version" in data
    assert "X-Request-ID" in response.headers


@pytest.mark.asyncio
async def test_readiness_check(client: AsyncClient):
    """Test that GET /health/ready returns component statuses."""
    response = await client.get("/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("healthy", "degraded")
    assert "components" in data
    assert "database" in data["components"]
    assert data["components"]["database"]["status"] == "up"
    assert data["components"]["database"]["dialect"] in ("sqlite", "postgresql")
    assert "llm" in data["components"]
    assert "model" in data["components"]["llm"]
    assert isinstance(data["components"]["llm"]["reachable"], bool)
    assert "storage" in data["components"]
    assert "X-Request-ID" in response.headers
