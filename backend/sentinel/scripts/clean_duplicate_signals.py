"""
SentinelAI Database Migration / Sanitization Script.

Deduplicates accumulated Specialist Agent Signals across all cases in the database.
Supports both SQLAlchemy async session and direct SQLite database sanitization.
"""

import asyncio
import json
import logging
import sqlite3
from pathlib import Path

from sentinel import database
from sentinel.models.case import Case
from sentinel.utils.signals import deduplicate_signals

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("sentinel.clean_signals")


async def clean_via_sqlalchemy() -> bool:
    """Attempt cleanup via Sentinel database session."""
    try:
        await database.init_db()
        from sqlalchemy import select
        async with database.async_session_factory() as session:
            stmt = select(Case)
            result = await session.execute(stmt)
            cases = list(result.scalars().all())
            logger.info(f"Loaded {len(cases)} cases via SQLAlchemy session.")

            updated_cases = 0
            total_duplicates_removed = 0

            for case in cases:
                raw_signals = list(case.signals or [])
                if not raw_signals:
                    continue

                cleaned_signals = deduplicate_signals(raw_signals)
                diff = len(raw_signals) - len(cleaned_signals)

                if diff > 0:
                    logger.info(
                        f"Case #{str(case.id)[:8]}: pruned {diff} duplicate signals "
                        f"({len(raw_signals)} -> {len(cleaned_signals)})"
                    )
                    case.signals = cleaned_signals
                    updated_cases += 1
                    total_duplicates_removed += diff

            if updated_cases > 0:
                await session.commit()
                logger.info(
                    f"SQLAlchemy: Successfully sanitized {updated_cases} cases. "
                    f"Removed a total of {total_duplicates_removed} duplicate signals."
                )
            else:
                logger.info("SQLAlchemy: All cases already have clean signals.")
        return True
    except Exception as exc:  # noqa: BLE001 - fallback to direct SQLite cleanup if async DB fails
        logger.warning(f"SQLAlchemy cleanup encountered error: {exc}. Will attempt SQLite direct file.")
        return False


def clean_via_sqlite_direct() -> None:
    """Direct SQLite database sanitization for local development database files."""
    db_paths = [
        Path("backend/sentinelai.db"),
        Path("sentinelai.db"),
        Path("./sentinelai.db"),
    ]
    target_db = next((p for p in db_paths if p.exists()), None)
    if not target_db:
        logger.info("No local SQLite database file found to sanitize directly.")
        return

    logger.info(f"Opening SQLite database directly at {target_db}...")
    conn = sqlite3.connect(str(target_db))
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, signals FROM cases WHERE signals IS NOT NULL")
        rows = cursor.fetchall()
        logger.info(f"Found {len(rows)} cases with signals in {target_db}.")

        updated = 0
        total_pruned = 0
        for case_id, sigs_json in rows:
            if not sigs_json:
                continue
            try:
                raw_sigs = json.loads(sigs_json) if isinstance(sigs_json, str) else sigs_json
            except Exception:  # noqa: BLE001, S112 - skip malformed stored signal JSON during cleanup
                continue

            if not isinstance(raw_sigs, list) or not raw_sigs:
                continue

            cleaned = deduplicate_signals(raw_sigs)
            diff = len(raw_sigs) - len(cleaned)
            if diff > 0:
                cursor.execute(
                    "UPDATE cases SET signals = ? WHERE id = ?",
                    (json.dumps(cleaned), case_id),
                )
                updated += 1
                total_pruned += diff
                logger.info(
                    f"Case #{str(case_id)[:8]}: pruned {diff} duplicate signals "
                    f"({len(raw_sigs)} -> {len(cleaned)})"
                )

        conn.commit()
        logger.info(
            f"SQLite direct: Successfully sanitized {updated} cases. "
            f"Removed {total_pruned} duplicate signals from {target_db}."
        )
    finally:
        conn.close()


async def main() -> None:
    # Run SQLAlchemy session clean
    await clean_via_sqlalchemy()
    # Always ensure direct SQLite file is also checked/sanitized
    clean_via_sqlite_direct()


if __name__ == "__main__":
    asyncio.run(main())
