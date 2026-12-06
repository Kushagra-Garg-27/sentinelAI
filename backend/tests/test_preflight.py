"""Tests for Item 6.3 — Demo preflight script checks, flags, exit codes, and secret hygiene."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from sentinel.config import Settings, get_settings
from sentinel.database import Base
from sentinel.models import Analyst, Entity, WatchlistEntry
from sentinel.scripts.preflight import format_preflight_report, run_preflight
from sentinel.services.auth import hash_password


async def _make_isolated_engine_and_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        await conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('rev_head')"))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, factory


@pytest.mark.asyncio
async def test_preflight_default_vs_require_llm_and_seed_demo(tmp_path: Path, monkeypatch):
    """Verify PASS/WARN/FAIL semantics, --require-llm exit code, --seed-demo, and secret masking."""
    engine, factory = await _make_isolated_engine_and_factory()
    secret_sentinel = "super-secret-jwt-value-do-not-print"
    analyst_secret = "super-secret-analyst-password"
    monkeypatch.setenv("SECRET_KEY", secret_sentinel)
    monkeypatch.setattr(get_settings(), "llm_enabled", False)

    async with factory() as session:
        analyst = Analyst(
            id=uuid.uuid4(),
            name="Demo Analyst",
            email="demo@sentinel.local",
            password_hash=hash_password(analyst_secret),
            role="analyst",
        )
        ent = Entity(id=uuid.uuid4(), type="phone", value="9876500001")
        session.add_all([analyst, ent])
        await session.flush()
        session.add(WatchlistEntry(entity_id=ent.id))
        await session.commit()

    settings = Settings(
        _env_file=None,
        environment="dev",
        database_url="sqlite+aiosqlite:///:memory:",
        secret_key=secret_sentinel,
        seed_analyst_email="demo@sentinel.local",
        seed_analyst_password=analyst_secret,
        upload_dir=str(tmp_path / "uploads"),
        llm_enabled=True,
        llm_model_name="qwen2.5:3b",
    )

    async def offline_ollama() -> tuple[bool, bool]:
        return False, False

    # 1. Default mode with Ollama offline -> WARN on LLM, exit code 0; --seed-demo seeds cases -> PASS
    checks_default = await run_preflight(
        require_llm=False,
        seed_demo=True,
        settings=settings,
        engine=engine,
        session_factory=factory,
        ollama_probe=offline_ollama,
        whisper_cache_probe=lambda _: (True, True, None),
        ffmpeg_probe=lambda: "/usr/bin/ffmpeg",
        ocr_probe=lambda: (True, True, ["eng", "hin"]),
        alembic_heads_fn=lambda: ("rev_head",),
    )
    by_key = {c.key: c for c in checks_default}
    assert by_key["database"].status == "PASS"
    assert by_key["alembic"].status == "PASS"
    assert by_key["analysts"].status == "PASS"
    assert by_key["auth_env"].status == "PASS"
    assert by_key["llm"].status == "WARN"
    assert by_key["whisper_asr"].status == "PASS"
    assert by_key["ocr"].status == "PASS"
    assert by_key["storage"].status == "PASS"
    assert by_key["watchlist"].status == "PASS"
    assert by_key["demo_scenario"].status == "PASS"
    assert "seeded 5 demo cases (high_risk=3, clustered=3)" in by_key["demo_scenario"].detail

    report_default, exit_default = format_preflight_report(checks_default)
    assert exit_default == 0
    assert secret_sentinel not in report_default
    assert analyst_secret not in report_default

    # 2. With --require-llm and Ollama offline -> FAIL on LLM, exit code 1
    checks_strict = await run_preflight(
        require_llm=True,
        seed_demo=False,
        settings=settings,
        engine=engine,
        session_factory=factory,
        ollama_probe=offline_ollama,
        whisper_cache_probe=lambda _: (True, True, None),
        ffmpeg_probe=lambda: "/usr/bin/ffmpeg",
        ocr_probe=lambda: (True, True, ["eng", "hin"]),
        alembic_heads_fn=lambda: ("rev_head",),
    )
    by_key_strict = {c.key: c for c in checks_strict}
    assert by_key_strict["llm"].status == "FAIL"
    _, exit_strict = format_preflight_report(checks_strict)
    assert exit_strict == 1

    await engine.dispose()


@pytest.mark.asyncio
async def test_preflight_failures_for_stale_alembic_and_missing_analyst(tmp_path: Path, monkeypatch):
    """Verify FAIL states when Alembic is behind head, analysts table is empty, and secrets stay redacted."""
    engine, factory = await _make_isolated_engine_and_factory()
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("SEED_ANALYST_EMAIL", raising=False)
    monkeypatch.delenv("SEED_ANALYST_PASSWORD", raising=False)
    settings = Settings(
        _env_file=None,
        environment="dev",
        database_url="postgresql+asyncpg://user:my_db_pw@127.0.0.1:59999/sentinelai",
        secret_key=None,
        seed_analyst_email=None,
        seed_analyst_password=None,
        upload_dir=str(tmp_path / "uploads"),
        llm_enabled=True,
    )

    # DB passes on sqlite engine, but alembic_heads mismatch + 0 analysts + offline local_files_only=True
    settings.whisper_local_files_only = True
    checks = await run_preflight(
        require_llm=False,
        seed_demo=False,
        settings=settings,
        engine=engine,
        session_factory=factory,
        ollama_probe=lambda: _async_pair(True, True),
        whisper_cache_probe=lambda _: (True, False, "LocalEntryNotFoundError"),
        ffmpeg_probe=lambda: None,
        ocr_probe=lambda: (True, False, []),
        alembic_heads_fn=lambda: ("different_head",),
    )
    by_key = {c.key: c for c in checks}
    assert by_key["alembic"].status == "FAIL"
    assert by_key["analysts"].status == "FAIL"
    assert by_key["auth_env"].status == "WARN"
    assert by_key["llm"].status == "PASS"
    assert by_key["whisper_asr"].status == "FAIL"
    assert by_key["ocr"].status == "WARN"
    assert by_key["watchlist"].status == "WARN"
    assert by_key["demo_scenario"].status == "WARN"

    report, exit_code = format_preflight_report(checks)
    assert exit_code == 1
    assert "my_db_pw" not in report

    await engine.dispose()


async def _async_pair(a: bool, b: bool) -> tuple[bool, bool]:
    return a, b
