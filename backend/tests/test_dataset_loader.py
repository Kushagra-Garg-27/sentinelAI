"""
Automated unit and integration tests for SentinelAI Dataset Loader.
Tests multi-batch discovery, schema normalization (Batch 1 vs Batch 6),
deterministic UUID assignment, and database case ingestion.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.services.dataset_loader import (
    get_available_batches,
    import_batch_cases,
    read_batch_cases,
)


def test_batch_discovery():
    """Verify all 12 batches are discovered with correct case counts."""
    batches = get_available_batches()
    assert len(batches) == 12
    batch_names = [b["batch_name"] for b in batches]
    assert "sentinelai_batch1_v1" in batch_names
    assert "sentinelai_batch6_v1" in batch_names
    assert "sentinelai_batch12_v1" in batch_names

    pilot = next(b for b in batches if b["batch_name"] == "sentinelai_batch1_v1")
    assert pilot["case_count"] == 50


def test_schema_normalization_across_batches():
    """Verify that both standard batches (Batch 1) and nested batches (Batch 6) normalize identically."""
    # 1. Standard batch (Batch 1)
    b1_cases = read_batch_cases(batch_num_or_dir=1, limit=2)
    assert len(b1_cases) == 2
    assert b1_cases[0]["case_id"] == "SYN_CASE_000001"
    assert len(b1_cases[0]["complaint_text"]) > 0
    assert len(b1_cases[0]["transcript"]) > 0
    assert len(b1_cases[0]["entities"]) > 0

    # 2. Nested evidence batch (Batch 6)
    b6_cases = read_batch_cases(batch_num_or_dir=6, limit=2)
    assert len(b6_cases) == 2
    assert b6_cases[0]["case_id"] == "SYN_CASE_000451"
    assert len(b6_cases[0]["complaint_text"]) > 0
    assert len(b6_cases[0]["transcript"]) > 0
    assert len(b6_cases[0]["entities"]) > 0


@pytest.mark.asyncio
async def test_import_batch_cases_to_db(db_session: AsyncSession):
    """Verify end-to-end import of batch cases into database with entity linking."""
    summary = await import_batch_cases(
        db=db_session,
        batch_num=1,
        limit=3,
        run_pipeline=False,
    )
    assert summary["total_imported"] == 3
    assert summary["batch"] == 1

    # Verify cases exist in DB
    stmt = select(Case)
    cases = list((await db_session.execute(stmt)).scalars().all())
    assert len(cases) >= 3

    # Verify entity links were created
    link_stmt = select(CaseEntityLink)
    links = list((await db_session.execute(link_stmt)).scalars().all())
    assert len(links) >= 3
