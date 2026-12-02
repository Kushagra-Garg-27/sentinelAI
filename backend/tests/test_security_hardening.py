"""
Security hardening tests:
- Dev analyst seeding skipped without SEED_ANALYST_EMAIL / SEED_ANALYST_PASSWORD
- Seeding creates hashed analyst account when both env vars are set
- Seeding never runs in prod
- SECRET_KEY required when ENV != dev; ephemeral random key generated in dev
- /demo/* endpoints enforce authentication (401) and enable_demo_endpoints flag (404)
"""

import logging

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from sentinel import database
from sentinel.api import demo as demo_api
from sentinel.config import Settings
from sentinel.models.analyst import Analyst
from sentinel.services.auth import verify_password


def test_secret_key_required_in_prod_and_test(monkeypatch):
    """Settings must fail when SECRET_KEY is absent in prod or test."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    for env_name in ("prod", "test"):
        with pytest.raises(ValidationError, match="SECRET_KEY"):
            Settings(_env_file=None, environment=env_name)


def test_secret_key_ephemeral_in_dev_and_logged(monkeypatch, caplog):
    """In dev without SECRET_KEY, a random key is generated and session reset is logged."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with caplog.at_level(logging.WARNING, logger="sentinel.config"):
        s1 = Settings(_env_file=None, environment="dev")
        s2 = Settings(_env_file=None, environment="dev")

    assert s1.secret_key and len(s1.secret_key) >= 32
    assert s1.secret_key != s2.secret_key
    assert any("reset on server restart" in rec.message for rec in caplog.records)
    assert s1.enable_demo_endpoints is True


def test_enable_demo_endpoints_default_false_outside_dev():
    """Demo endpoints default to False in test and prod environments."""
    s_test = Settings(_env_file=None, environment="test", secret_key="k")
    s_prod = Settings(_env_file=None, environment="prod", secret_key="k")
    assert s_test.enable_demo_endpoints is False
    assert s_prod.enable_demo_endpoints is False


@pytest.mark.asyncio
async def test_seed_skipped_without_env_vars_in_dev(monkeypatch, db_session: AsyncSession, caplog):
    """In dev without SEED_ANALYST_EMAIL / SEED_ANALYST_PASSWORD, seeding is skipped and INFO logged."""
    from tests.conftest import TestingSessionLocal

    dev_settings = Settings(_env_file=None, environment="dev")
    monkeypatch.setattr(database, "get_settings", lambda: dev_settings)
    monkeypatch.setattr(database, "async_session_factory", TestingSessionLocal)

    before = list((await db_session.execute(select(Analyst))).scalars().all())
    with caplog.at_level(logging.INFO, logger="sentinel.database"):
        await database._seed_default_analysts()
    after = list((await db_session.execute(select(Analyst))).scalars().all())

    assert len(after) == len(before)
    assert any(
        "SEED_ANALYST_EMAIL" in rec.message and "SEED_ANALYST_PASSWORD" in rec.message
        for rec in caplog.records
    )


@pytest.mark.asyncio
async def test_seed_creates_analyst_when_env_vars_set(monkeypatch, db_session: AsyncSession):
    """When both SEED_ANALYST_EMAIL and SEED_ANALYST_PASSWORD are set in dev, analyst is seeded with hashed password."""
    from tests.conftest import TestingSessionLocal

    dev_settings = Settings(
        _env_file=None,
        environment="dev",
        seed_analyst_email="seeded@sentinel.ai",
        seed_analyst_password="ephemeral-ci-seed-value",
    )
    monkeypatch.setattr(database, "get_settings", lambda: dev_settings)
    monkeypatch.setattr(database, "async_session_factory", TestingSessionLocal)

    await database._seed_default_analysts()

    seeded = (
        await db_session.execute(select(Analyst).where(Analyst.email == "seeded@sentinel.ai"))
    ).scalar_one_or_none()
    assert seeded is not None
    assert seeded.role == "analyst"
    assert seeded.password_hash != "ephemeral-ci-seed-value"
    assert verify_password("ephemeral-ci-seed-value", seeded.password_hash)


@pytest.mark.asyncio
async def test_seed_never_runs_in_prod(monkeypatch, db_session: AsyncSession):
    """In prod, seeding must never create an analyst even if SEED_ANALYST_* env vars are set."""
    from tests.conftest import TestingSessionLocal

    prod_settings = Settings(
        _env_file=None,
        environment="prod",
        secret_key="prod-secret-key",
        seed_analyst_email="prodseed@sentinel.ai",
        seed_analyst_password="ephemeral-ci-seed-value",
    )
    monkeypatch.setattr(database, "get_settings", lambda: prod_settings)
    monkeypatch.setattr(database, "async_session_factory", TestingSessionLocal)

    await database._seed_default_analysts()

    seeded = (
        await db_session.execute(select(Analyst).where(Analyst.email == "prodseed@sentinel.ai"))
    ).scalar_one_or_none()
    assert seeded is None


@pytest.mark.asyncio
async def test_demo_endpoints_unauthenticated_return_401(client: AsyncClient, monkeypatch):
    """All /demo/* endpoints must return 401 when unauthenticated (both enabled and disabled)."""
    for enabled in (False, True):
        cfg = Settings(
            _env_file=None,
            environment="test",
            secret_key="test-key",
            enable_demo_endpoints=enabled,
        )
        monkeypatch.setattr(demo_api, "get_settings", lambda cfg=cfg: cfg)

        assert (await client.post("/demo/seed")).status_code == 401
        assert (await client.get("/demo/batches")).status_code == 401
        assert (await client.post("/demo/seed-batch")).status_code == 401


@pytest.mark.asyncio
async def test_demo_endpoints_disabled_return_404_when_authenticated(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch,
):
    """All /demo/* endpoints must return 404 when enable_demo_endpoints is False."""
    cfg = Settings(
        _env_file=None,
        environment="test",
        secret_key="test-key",
        enable_demo_endpoints=False,
    )
    monkeypatch.setattr(demo_api, "get_settings", lambda: cfg)

    assert (await client.post("/demo/seed", headers=auth_headers)).status_code == 404
    assert (await client.get("/demo/batches", headers=auth_headers)).status_code == 404
    assert (await client.post("/demo/seed-batch", headers=auth_headers)).status_code == 404


@pytest.mark.asyncio
async def test_demo_batches_enabled_returns_200(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch,
):
    """Authenticated GET /demo/batches succeeds when enable_demo_endpoints is True."""
    cfg = Settings(
        _env_file=None,
        environment="dev",
        secret_key="dev-key",
        enable_demo_endpoints=True,
    )
    monkeypatch.setattr(demo_api, "get_settings", lambda: cfg)

    res = await client.get("/demo/batches", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["total_batches"] == 12
