"""
Pytest configuration and fixtures.

Sets up an isolated in-memory SQLite database and authenticated test clients.
"""

import asyncio
import os
import uuid
from typing import AsyncGenerator

os.environ.setdefault("ENV", "test")
os.environ.setdefault("SECRET_KEY", "pytest-test-secret-key-not-for-prod")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from sentinel.database import Base, get_db
from sentinel.main import app
from sentinel.models.analyst import Analyst
from sentinel.services.auth import create_access_token, hash_password

# Test SQLite in-memory engine
test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean database session for each test function."""
    import sentinel.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestingSessionLocal() as session:
        # Seed test analyst (single user)
        analyst = Analyst(
            id=uuid.uuid4(),
            name="Test Analyst",
            email="analyst@sentinel.ai",
            password_hash=hash_password("testpass123"),
            role="analyst",
        )
        session.add(analyst)
        await session.commit()
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTP client with database dependency override."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def analyst_token(db_session: AsyncSession) -> str:
    """Generate a valid JWT token for the seeded analyst."""
    from sqlalchemy import select
    result = await db_session.execute(select(Analyst).where(Analyst.email == "analyst@sentinel.ai"))
    analyst = result.scalar_one()
    return create_access_token(
        data={"sub": str(analyst.id), "email": analyst.email, "role": analyst.role}
    )


@pytest_asyncio.fixture(scope="function")
async def auth_headers(analyst_token: str) -> dict[str, str]:
    """Return authorization headers with Bearer token."""
    return {"Authorization": f"Bearer {analyst_token}"}

