"""
Pytest configuration and fixtures.

Sets up an isolated in-memory SQLite database and authenticated test clients.
"""

import os
import uuid
from collections.abc import AsyncGenerator

os.environ.setdefault("ENV", "test")
os.environ.setdefault("SECRET_KEY", "pytest-test-secret-key-not-for-prod")
os.environ["OLLAMA_BASE_URL"] = "http://127.0.0.1:9"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool, StaticPool

from sentinel.config import get_settings
from sentinel.database import Base, get_db
from sentinel.main import app
from sentinel.models.analyst import Analyst
from sentinel.services.auth import create_access_token, hash_password
from sentinel.services.llm import reset_ollama_status_cache

HERMETIC_OLLAMA_URL = "http://127.0.0.1:9"


@pytest.fixture(scope="session", autouse=True)
def _hermetic_ollama_session():
    """Force tests to probe a closed local port rather than any live host Ollama."""
    prev_env = os.environ.get("OLLAMA_BASE_URL")
    os.environ["OLLAMA_BASE_URL"] = HERMETIC_OLLAMA_URL
    get_settings.cache_clear()
    settings = get_settings()
    settings.ollama_base_url = HERMETIC_OLLAMA_URL
    reset_ollama_status_cache()
    try:
        yield HERMETIC_OLLAMA_URL
    finally:
        reset_ollama_status_cache()
        get_settings.cache_clear()
        if prev_env is None:
            os.environ.pop("OLLAMA_BASE_URL", None)
        else:
            os.environ["OLLAMA_BASE_URL"] = prev_env

TEST_DATABASE_URL = (
    os.environ.get("TEST_DATABASE_URL", "").strip()
    or "sqlite+aiosqlite:///:memory:"
)


def _create_test_engine(url: str):
    if url.startswith("sqlite"):
        return create_async_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    return create_async_engine(url, poolclass=NullPool)


# Active test engine (defaults to in-memory SQLite unless TEST_DATABASE_URL is set)
test_engine = _create_test_engine(TEST_DATABASE_URL)
TestingSessionLocal = async_sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)


def pytest_report_header(config):
    """Print active database dialect in pytest header."""
    return f"sentinelai-test-db: dialect={test_engine.dialect.name}"


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean database session for each test function."""
    import sentinel.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    try:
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
    finally:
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

