"""
Authentication and Authorization tests.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    """Test successful login with valid credentials."""
    response = await client.post(
        "/auth/login",
        json={"email": "analyst@sentinel.ai", "password": "testpass123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["analyst"]["email"] == "analyst@sentinel.ai"
    assert data["analyst"]["role"] == "analyst"


@pytest.mark.asyncio
async def test_login_invalid_password(client: AsyncClient):
    """Test login failure with wrong password."""
    response = await client.post(
        "/auth/login",
        json={"email": "analyst@sentinel.ai", "password": "wrongpassword"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    """Test login failure with unknown email."""
    response = await client.post(
        "/auth/login",
        json={"email": "unknown@sentinel.ai", "password": "testpass123"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me_authenticated(client: AsyncClient, auth_headers: dict[str, str]):
    """Test accessing current user profile with valid JWT."""
    response = await client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "analyst@sentinel.ai"


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client: AsyncClient):
    """Test accessing current user profile without token fails with 401."""
    response = await client.get("/auth/me")
    assert response.status_code == 401
