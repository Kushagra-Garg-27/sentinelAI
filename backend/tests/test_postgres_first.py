"""
Tests for Postgres-first configuration and environment-gated SQLite fallback.
"""

import logging
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from sentinel import database
from sentinel.config import Settings


def test_settings_environment_from_env_var(monkeypatch):
    """ENV environment variable configures Settings.environment."""
    monkeypatch.setenv("ENV", "prod")
    s = Settings(_env_file=None)
    assert s.environment == "prod"

    monkeypatch.setenv("ENV", "test")
    s_test = Settings(_env_file=None)
    assert s_test.environment == "test"

    monkeypatch.setenv("ENV", "invalid")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_derives_sync_url_from_database_url(monkeypatch):
    """DATABASE_URL automatically derives database_url_sync when not explicitly set."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@dbhost:5432/mydb")
    monkeypatch.delenv("DATABASE_URL_SYNC", raising=False)
    s = Settings(_env_file=None)
    assert s.database_url_sync == "postgresql+psycopg2://u:p@dbhost:5432/mydb"


@pytest.mark.asyncio
async def test_init_db_fails_in_prod_when_postgres_unreachable(monkeypatch):
    """In prod, init_db must fail startup if PostgreSQL cannot be reached."""
    prod_settings = Settings(_env_file=None, environment="prod")

    failing_engine = MagicMock()
    failing_engine.url = database._create_engine_for_url(prod_settings.database_url).url
    failing_engine.connect.side_effect = ConnectionRefusedError("postgres unreachable")

    monkeypatch.setattr(database, "get_settings", lambda: prod_settings)
    monkeypatch.setattr(database, "engine", failing_engine)

    with pytest.raises(ConnectionRefusedError):
        await database.init_db()


@pytest.mark.asyncio
async def test_init_db_rejects_sqlite_url_in_prod(monkeypatch):
    """In prod, an explicit SQLite DATABASE_URL must fail startup."""
    prod_settings = Settings(
        _env_file=None,
        environment="prod",
        database_url="sqlite+aiosqlite:///:memory:",
    )
    sqlite_engine = database._create_engine_for_url("sqlite+aiosqlite:///:memory:")

    monkeypatch.setattr(database, "get_settings", lambda: prod_settings)
    monkeypatch.setattr(database, "engine", sqlite_engine)

    try:
        with pytest.raises(RuntimeError, match="ENV=prod"):
            await database.init_db()
    finally:
        await sqlite_engine.dispose()


@pytest.mark.asyncio
async def test_init_db_warns_and_falls_back_in_dev(monkeypatch, caplog):
    """In dev/test, init_db logs a WARNING naming the SQLite fallback when Postgres is down."""
    dev_settings = Settings(_env_file=None, environment="dev")

    failing_engine = MagicMock()
    failing_engine.url = database._create_engine_for_url(dev_settings.database_url).url
    failing_engine.connect.side_effect = ConnectionRefusedError("postgres unreachable")

    fallback_mem_engine = database._create_engine_for_url("sqlite+aiosqlite:///:memory:")
    real_create = database._create_engine_for_url

    def fake_create(url: str):
        if "sentinelai.db" in url:
            return fallback_mem_engine
        return real_create(url)

    monkeypatch.setattr(database, "get_settings", lambda: dev_settings)
    monkeypatch.setattr(database, "engine", failing_engine)
    monkeypatch.setattr(database, "async_session_factory", database.async_session_factory)
    monkeypatch.setattr(database, "_create_engine_for_url", fake_create)
    monkeypatch.setattr(database, "_seed_default_analysts", AsyncMock())

    orig_engine = database.engine
    orig_factory = database.async_session_factory
    try:
        with caplog.at_level(logging.WARNING, logger="sentinel.database"):
            await database.init_db()
        assert any("Falling back to SQLite" in rec.message for rec in caplog.records)
    finally:
        database.engine = orig_engine
        database.async_session_factory = orig_factory
        await fallback_mem_engine.dispose()
