"""
Demo Readiness Preflight Verification Script (Item 6.3).

Verifies database connectivity, Alembic schema revision, seeded analyst account,
auth/env hygiene, Ollama/LLM readiness, Whisper/FFmpeg cache readiness,
Tesseract OCR languages, writable storage, watchlist state, and demo scenario readiness.

Usage:
    python -m sentinel.scripts.preflight
    python -m sentinel.scripts.preflight --require-llm
    python -m sentinel.scripts.preflight --seed-demo
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import os
import shutil
import sys
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import pytesseract
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from sentinel.api.health import _check_storage_writable
from sentinel.config import Settings, get_settings
from sentinel.database import async_session_factory as default_session_factory
from sentinel.database import engine as default_engine
from sentinel.models import Analyst, Case, WatchlistEntry
from sentinel.scripts.seed_demo_scenario import SCENARIO_FILE, load_and_run_demo_scenario
from sentinel.services.llm import check_ollama_health

CheckStatus = Literal["PASS", "WARN", "FAIL"]


@dataclass(frozen=True)
class PreflightCheck:
    """Single preflight check outcome."""

    key: str
    name: str
    status: CheckStatus
    detail: str

    def to_dict(self) -> dict[str, str]:
        """Serialize check outcome for programmatic inspection."""
        return asdict(self)


def _get_alembic_heads() -> tuple[str, ...]:
    """Return expected Alembic head revision(s) from backend/alembic.ini."""
    backend_root = Path(__file__).resolve().parent.parent.parent
    alembic_ini = backend_root / "alembic.ini"
    cfg = AlembicConfig(str(alembic_ini))
    cfg.set_main_option("script_location", str(backend_root / "alembic"))
    script_dir = ScriptDirectory.from_config(cfg)
    return tuple(sorted(script_dir.get_heads()))


def _default_whisper_cache_probe(model_size: str) -> tuple[bool, bool, str | None]:
    """
    Inspect Whisper package and local hub cache without downloading weights.

    Returns (pkg_installed, is_cached_locally, error_detail).
    """
    if importlib.util.find_spec("faster_whisper") is None:
        return False, False, "faster_whisper_not_installed"
    try:
        from faster_whisper.utils import download_model

        download_model(model_size, local_files_only=True)
        return True, True, None
    except Exception as exc:  # noqa: BLE001 - HF cache lookup errors vary by hub version
        return True, False, type(exc).__name__


def _default_ocr_probe() -> tuple[bool, bool, list[str]]:
    """
    Inspect Tesseract binary availability and installed traineddata languages.

    Returns (pkg_installed, binary_found, languages).
    """
    pkg_ok = importlib.util.find_spec("pytesseract") is not None
    binary_ok = shutil.which("tesseract") is not None
    if not (pkg_ok and binary_ok):
        return pkg_ok, binary_ok, []
    try:
        langs = pytesseract.get_languages(config="")
        return pkg_ok, binary_ok, sorted(str(lang) for lang in langs)
    except Exception:  # noqa: BLE001 - tolerate malformed local tesseract config
        return pkg_ok, binary_ok, []


def _check_auth_config(settings: Settings) -> PreflightCheck:
    """Validate runtime auth and environment flags without exposing secret values."""
    env = settings.environment
    raw_secret = (os.environ.get("SECRET_KEY") or "").strip()
    if env == "prod":
        if not raw_secret or raw_secret == "CHANGE_ME_BEFORE_DEPLOYMENT":
            return PreflightCheck(
                "auth_env",
                "Auth & Env Config",
                "FAIL",
                "ENV=prod requires an explicit non-placeholder SECRET_KEY",
            )
        return PreflightCheck(
            "auth_env",
            "Auth & Env Config",
            "PASS",
            f"ENV=prod, SECRET_KEY configured, demo_endpoints={settings.enable_demo_endpoints}",
        )

    if not raw_secret:
        return PreflightCheck(
            "auth_env",
            "Auth & Env Config",
            "WARN",
            f"ENV={env} using ephemeral SECRET_KEY (set SECRET_KEY in .env for persistent sessions)",
        )
    return PreflightCheck(
        "auth_env",
        "Auth & Env Config",
        "PASS",
        f"ENV={env}, SECRET_KEY configured, demo_endpoints={settings.enable_demo_endpoints}",
    )


async def run_preflight(
    *,
    require_llm: bool = False,
    seed_demo: bool = False,
    settings: Settings | None = None,
    engine: AsyncEngine | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    ollama_probe: Callable[[], Awaitable[tuple[bool, bool]]] | None = None,
    whisper_cache_probe: Callable[[str], tuple[bool, bool, str | None]] | None = None,
    ffmpeg_probe: Callable[[], str | None] | None = None,
    ocr_probe: Callable[[], tuple[bool, bool, list[str]]] | None = None,
    alembic_heads_fn: Callable[[], tuple[str, ...]] | None = None,
) -> list[PreflightCheck]:
    """Run all demo readiness checks (a-j) and return structured PreflightCheck results."""
    active_settings = settings or get_settings()
    active_engine = engine or default_engine
    active_factory = session_factory or default_session_factory
    active_ollama_probe = ollama_probe or check_ollama_health
    active_whisper_probe = whisper_cache_probe or _default_whisper_cache_probe
    active_ffmpeg_probe = ffmpeg_probe or (lambda: shutil.which("ffmpeg"))
    active_ocr_probe = ocr_probe or _default_ocr_probe
    active_heads_fn = alembic_heads_fn or _get_alembic_heads

    results: list[PreflightCheck] = []
    masked_db_url = active_engine.url.render_as_string(hide_password=True)
    db_reachable = False

    # (a) Database connectivity
    try:
        async with active_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_reachable = True
        results.append(
            PreflightCheck(
                "database",
                "Database",
                "PASS",
                f"connected ({active_engine.dialect.name}: {masked_db_url})",
            )
        )
    except (SQLAlchemyError, OSError) as exc:
        results.append(
            PreflightCheck(
                "database",
                "Database",
                "FAIL",
                f"connection failed ({type(exc).__name__}) for {masked_db_url}",
            )
        )

    # (b) Alembic schema revision
    if not db_reachable:
        results.append(
            PreflightCheck(
                "alembic",
                "Alembic Revision",
                "FAIL",
                "skipped because database is unreachable",
            )
        )
    else:
        try:
            expected_heads = active_heads_fn()
            async with active_engine.connect() as conn:
                rows = (await conn.execute(text("SELECT version_num FROM alembic_version"))).all()
            current_revs = tuple(sorted(str(row[0]) for row in rows if row and row[0]))
            if current_revs and current_revs == expected_heads:
                results.append(
                    PreflightCheck(
                        "alembic",
                        "Alembic Revision",
                        "PASS",
                        f"at head ({', '.join(current_revs)})",
                    )
                )
            else:
                results.append(
                    PreflightCheck(
                        "alembic",
                        "Alembic Revision",
                        "FAIL",
                        f"current={current_revs or 'none'} != head={expected_heads} (run alembic upgrade head)",
                    )
                )
        except (SQLAlchemyError, OSError, KeyError, ValueError) as exc:
            results.append(
                PreflightCheck(
                    "alembic",
                    "Alembic Revision",
                    "FAIL",
                    f"alembic_version check failed ({type(exc).__name__}); run alembic upgrade head",
                )
            )

    # (c) Seeded / active analyst account
    if not db_reachable:
        results.append(
            PreflightCheck(
                "analysts",
                "Analyst Accounts",
                "FAIL",
                "skipped because database is unreachable",
            )
        )
    else:
        try:
            async with active_factory() as session:
                analyst_count = int(
                    (await session.execute(select(func.count()).select_from(Analyst))).scalar_one()
                )
            seed_email = (active_settings.seed_analyst_email or "").strip()
            seed_pwd_set = bool((active_settings.seed_analyst_password or "").strip())
            if analyst_count >= 1:
                results.append(
                    PreflightCheck(
                        "analysts",
                        "Analyst Accounts",
                        "PASS",
                        f"{analyst_count} analyst account(s) present",
                    )
                )
            elif seed_email and seed_pwd_set and active_settings.environment != "prod":
                results.append(
                    PreflightCheck(
                        "analysts",
                        "Analyst Accounts",
                        "WARN",
                        f"0 rows in analysts table; SEED_ANALYST_EMAIL ({seed_email}) configured for startup seed",
                    )
                )
            else:
                results.append(
                    PreflightCheck(
                        "analysts",
                        "Analyst Accounts",
                        "FAIL",
                        "no analysts in DB and SEED_ANALYST_EMAIL / SEED_ANALYST_PASSWORD not configured",
                    )
                )
        except SQLAlchemyError as exc:
            results.append(
                PreflightCheck(
                    "analysts",
                    "Analyst Accounts",
                    "FAIL",
                    f"analysts table query failed ({type(exc).__name__})",
                )
            )

    # (d) Auth & Environment Config
    results.append(_check_auth_config(active_settings))

    # (e) Ollama & LLM readiness
    ollama_up, model_available = await active_ollama_probe()
    if not active_settings.llm_enabled:
        llm_status: CheckStatus = "FAIL" if require_llm else "WARN"
        llm_detail = "LLM_ENABLED=false (heuristic mode configured)"
    elif ollama_up and model_available:
        llm_status = "PASS"
        llm_detail = f"reachable ({active_settings.ollama_base_url}), model '{active_settings.llm_model_name}' available"
    else:
        llm_status = "FAIL" if require_llm else "WARN"
        reason = "model_not_pulled" if ollama_up else "ollama_offline"
        llm_detail = f"{reason} (model='{active_settings.llm_model_name}'; heuristic fallback active)"
    results.append(PreflightCheck("llm", "Ollama & LLM", llm_status, llm_detail))

    # (f) Whisper ASR & FFmpeg
    fw_installed, model_cached, fw_err = active_whisper_probe(active_settings.whisper_model_size)
    ffmpeg_path = active_ffmpeg_probe()
    if not fw_installed:
        results.append(
            PreflightCheck(
                "whisper_asr",
                "Whisper ASR & FFmpeg",
                "FAIL",
                "faster-whisper package is not installed",
            )
        )
    elif model_cached and ffmpeg_path:
        results.append(
            PreflightCheck(
                "whisper_asr",
                "Whisper ASR & FFmpeg",
                "PASS",
                f"model '{active_settings.whisper_model_size}' cached locally and ffmpeg available",
            )
        )
    elif active_settings.whisper_local_files_only and not model_cached:
        results.append(
            PreflightCheck(
                "whisper_asr",
                "Whisper ASR & FFmpeg",
                "FAIL",
                f"WHISPER_LOCAL_FILES_ONLY=true but '{active_settings.whisper_model_size}' not in local HF cache ({fw_err})",
            )
        )
    else:
        missing_parts: list[str] = []
        if not model_cached:
            missing_parts.append(f"model '{active_settings.whisper_model_size}' not yet cached")
        if not ffmpeg_path:
            missing_parts.append("ffmpeg binary not on PATH")
        results.append(
            PreflightCheck(
                "whisper_asr",
                "Whisper ASR & FFmpeg",
                "WARN",
                "; ".join(missing_parts),
            )
        )

    # (g) Tesseract OCR
    pt_installed, tess_bin, tess_langs = active_ocr_probe()
    if not pt_installed:
        results.append(
            PreflightCheck("ocr", "Tesseract OCR", "FAIL", "pytesseract package is not installed")
        )
    elif not tess_bin:
        results.append(
            PreflightCheck(
                "ocr",
                "Tesseract OCR",
                "WARN",
                "tesseract binary not on PATH (host OCR degraded; Docker image includes eng+hin)",
            )
        )
    elif "eng" in tess_langs and "hin" in tess_langs:
        results.append(
            PreflightCheck(
                "ocr",
                "Tesseract OCR",
                "PASS",
                f"tesseract ready ({', '.join(tess_langs)})",
            )
        )
    else:
        results.append(
            PreflightCheck(
                "ocr",
                "Tesseract OCR",
                "WARN",
                f"missing required language eng/hin (installed: {', '.join(tess_langs) or 'none'})",
            )
        )

    # (h) Storage Writable
    try:
        _check_storage_writable(active_settings.upload_dir)
        results.append(
            PreflightCheck(
                "storage",
                "Upload Storage",
                "PASS",
                f"writable ({active_settings.upload_dir})",
            )
        )
    except OSError as exc:
        results.append(
            PreflightCheck(
                "storage",
                "Upload Storage",
                "FAIL",
                f"not writable ({active_settings.upload_dir}: {type(exc).__name__})",
            )
        )

    # (i) Watchlist
    if not db_reachable:
        results.append(
            PreflightCheck(
                "watchlist",
                "Watchlist",
                "FAIL",
                "skipped because database is unreachable",
            )
        )
    else:
        try:
            async with active_factory() as session:
                wl_count = int(
                    (await session.execute(select(func.count()).select_from(WatchlistEntry))).scalar_one()
                )
            if wl_count > 0:
                results.append(
                    PreflightCheck("watchlist", "Watchlist", "PASS", f"{wl_count} entry/entries loaded")
                )
            else:
                results.append(
                    PreflightCheck(
                        "watchlist",
                        "Watchlist",
                        "WARN",
                        "watchlist_entries is empty (seeded via analyst confirmation decisions)",
                    )
                )
        except SQLAlchemyError as exc:
            results.append(
                PreflightCheck(
                    "watchlist",
                    "Watchlist",
                    "FAIL",
                    f"watchlist query failed ({type(exc).__name__})",
                )
            )

    # (j) Demo scenario check & optional seeding
    if not SCENARIO_FILE.exists():
        results.append(
            PreflightCheck(
                "demo_scenario",
                "Demo Scenario",
                "FAIL",
                f"missing fixture file: {SCENARIO_FILE.name}",
            )
        )
    elif not db_reachable:
        results.append(
            PreflightCheck(
                "demo_scenario",
                "Demo Scenario",
                "FAIL",
                "skipped because database is unreachable",
            )
        )
    else:
        try:
            if seed_demo:
                async with active_factory() as session:
                    seeded = await load_and_run_demo_scenario(session)
                    await session.commit()
                    seeded_ids = [uuid.UUID(item["id"]) for item in seeded]
                    db_cases = (
                        await session.execute(select(Case).where(Case.id.in_(seeded_ids)))
                    ).scalars().all()
                high_count = sum(1 for c in db_cases if c.priority_tier == "HIGH")
                clustered = sum(1 for c in db_cases if c.cluster_id is not None)
                results.append(
                    PreflightCheck(
                        "demo_scenario",
                        "Demo Scenario",
                        "PASS",
                        f"seeded {len(seeded)} demo cases (high_risk={high_count}, clustered={clustered})",
                    )
                )
            else:
                async with active_factory() as session:
                    case_count = int(
                        (await session.execute(select(func.count()).select_from(Case))).scalar_one()
                    )
                if case_count > 0:
                    results.append(
                        PreflightCheck(
                            "demo_scenario",
                            "Demo Scenario",
                            "PASS",
                            f"{case_count} case(s) in DB; {SCENARIO_FILE.name} present",
                        )
                    )
                else:
                    results.append(
                        PreflightCheck(
                            "demo_scenario",
                            "Demo Scenario",
                            "WARN",
                            f"cases table empty; run with --seed-demo to ingest {SCENARIO_FILE.name}",
                        )
                    )
        except (SQLAlchemyError, OSError, ValueError) as exc:
            results.append(
                PreflightCheck(
                    "demo_scenario",
                    "Demo Scenario",
                    "FAIL",
                    f"demo scenario check/seed failed ({type(exc).__name__})",
                )
            )

    return results


def format_preflight_report(checks: list[PreflightCheck]) -> tuple[str, int]:
    """Format human-readable preflight table and return (report_text, exit_code)."""
    lines = [
        "SentinelAI Demo Preflight Report",
        "-" * 78,
    ]
    counts: dict[str, int] = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for chk in checks:
        counts[chk.status] = counts.get(chk.status, 0) + 1
        lines.append(f"[{chk.status:<4}] {chk.name:<22} | {chk.detail}")
    lines.append("-" * 78)
    lines.append(
        f"Summary: {counts['PASS']} PASS, {counts['WARN']} WARN, {counts['FAIL']} FAIL"
    )
    exit_code = 1 if counts["FAIL"] > 0 else 0
    return "\n".join(lines), exit_code


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for SentinelAI demo preflight verification."""
    parser = argparse.ArgumentParser(description="SentinelAI demo readiness preflight check.")
    parser.add_argument(
        "--require-llm",
        action="store_true",
        help="Fail preflight if Ollama is offline or LLM_MODEL_NAME is not pulled.",
    )
    parser.add_argument(
        "--seed-demo",
        action="store_true",
        help="Ingest and analyze demo_scenario.json during preflight.",
    )
    args = parser.parse_args(argv)
    checks = asyncio.run(
        run_preflight(require_llm=args.require_llm, seed_demo=args.seed_demo)
    )
    report, exit_code = format_preflight_report(checks)
    print(report)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
