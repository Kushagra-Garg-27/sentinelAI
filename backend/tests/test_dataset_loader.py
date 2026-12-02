"""
Automated unit and integration tests for SentinelAI Dataset Loader.
Tests multi-batch discovery, schema normalization (Batch 1 vs Batch 6),
deterministic UUID assignment, and database case ingestion.
"""

import json
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.scripts import eval_graph, eval_pipeline
from sentinel.services.dataset_loader import (
    DEFAULT_DATASET_DIR,
    extract_transcript_from_raw,
    get_available_batches,
    import_batch_cases,
    normalize_case_record,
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


def test_extract_transcript_from_raw_sources_with_dataset_literals():
    """Verify literal dataset priority order and pipeline_metadata.transcript_source labels."""
    # Literal Batch 2 style (transcript / noisy_transcript / clean_transcript)
    b2_row = {
        "case_id": "SYN_CASE_000051",
        "transcript": "AGENT: consent-based video identity check ref rents SYN-REF-B2-0051.",
        "noisy_transcript": "AGENT: consent-based video identity check ref rents SYN-REF-B2-0051.",
        "clean_transcript": "AGENT: consent-based video identity check reference SYN-REF-B2-0051.",
    }
    text, src = extract_transcript_from_raw(b2_row)
    assert src == "transcript"
    assert "ref rents" in text

    # Noisy preferred over clean when top-level 'transcript' is absent
    noisy_only = {k: v for k, v in b2_row.items() if k != "transcript"}
    text_n, src_n = extract_transcript_from_raw(noisy_only)
    assert src_n == "noisy_transcript"
    assert "ref rents" in text_n

    # Clean fallback when both 'transcript' and 'noisy_transcript' are absent
    clean_only = {"case_id": "SYN_CASE_000051", "clean_transcript": b2_row["clean_transcript"]}
    text_c, src_c = extract_transcript_from_raw(clean_only)
    assert src_c == "clean_transcript"
    assert "reference SYN-REF-B2-0051" in text_c

    # Literal Batch 6 cases loaded directly from dataset JSONL
    b6_lines = [
        json.loads(line)
        for line in (DEFAULT_DATASET_DIR / "sentinelai_batch6_v1" / "cases.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    by_id = {c["case_id"]: c for c in b6_lines}

    # Case with both asr_noisy_transcript_text and reference_transcript_text -> noisy wins
    norm_451 = normalize_case_record(by_id["SYN_CASE_000451"])
    assert norm_451["transcript_source"] == "evidence.transcripts.asr_noisy_transcript_text"
    assert norm_451["transcript"]

    # Case with only single_asr_transcript_text (previously loaded empty) -> now extracted
    norm_459 = normalize_case_record(by_id["SYN_CASE_000459"])
    assert norm_459["transcript_source"] == "evidence.transcripts.single_asr_transcript_text"
    assert "Payments Support Desk" in norm_459["transcript"]

    # Case with no usable transcript -> explicit 'none'
    norm_463 = normalize_case_record(by_id["SYN_CASE_000463"])
    assert norm_463["transcript_source"] == "none"
    assert norm_463["transcript"] == ""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "entry_point",
    [
        "normalize_case_record",
        "read_batch_cases",
        "import_batch_cases",
        "demo_seed_batch",
        "eval_graph",
        "eval_pipeline",
    ],
)
async def test_all_loader_paths_use_shared_transcript_mapping(
    entry_point: str,
    db_session: AsyncSession,
    client,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    """Prove every dataset ingestion/evaluation path routes through extract_transcript_from_raw."""
    monkeypatch.setattr(
        "sentinel.api.demo.get_settings",
        lambda: type("S", (), {"enable_demo_endpoints": True})(),
    )

    with patch(
        "sentinel.services.dataset_loader.extract_transcript_from_raw",
        wraps=extract_transcript_from_raw,
    ) as spy:
        if entry_point == "normalize_case_record":
            raw = {"case_id": "SYN_UNIT_1", "noisy_transcript": "Caller asks for SYN_UPI_TEST1"}
            out = normalize_case_record(raw)
            assert out["transcript_source"] == "noisy_transcript"
        elif entry_point == "read_batch_cases":
            items = read_batch_cases(6, limit=1, offset=8)
            assert items[0]["transcript_source"] == "evidence.transcripts.single_asr_transcript_text"
        elif entry_point == "import_batch_cases":
            res = await import_batch_cases(db_session, batch_num=6, limit=1, offset=8, run_pipeline=False)
            assert res["total_imported"] == 1
            case_obj = (await db_session.execute(select(Case).limit(1))).scalar_one()
            assert (case_obj.pipeline_metadata or {}).get("transcript_source") is not None
        elif entry_point == "demo_seed_batch":
            resp = await client.post(
                "/demo/seed-batch?batch=6&limit=1&run_pipeline=false",
                headers=auth_headers,
            )
            assert resp.status_code == 201
            case_obj = (await db_session.execute(select(Case).limit(1))).scalar_one()
            assert (case_obj.pipeline_metadata or {}).get("transcript_source") is not None
        elif entry_point == "eval_graph":
            out = await eval_graph.evaluate_batch(1)
            assert out["cases_total"] == 50
        elif entry_point == "eval_pipeline":
            sample = read_batch_cases(6, limit=1, offset=8)
            recs = await eval_pipeline._run_batch(6, sample)
            assert recs[0]["transcript_source"] == "evidence.transcripts.single_asr_transcript_text"

        assert spy.call_count >= 1

