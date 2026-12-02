"""
SentinelAI — Synthetic Dataset Loader and Evaluation Service (PRD Section 24, Launch Checklist Item 1).

Provides utilities to:
1. Scan and inspect all 12 batches in `sentinelai_dataset/` (~1,150 cases).
2. Normalize schema discrepancies across batch variations (e.g. Batch 6 nested evidence vs Batch 1-5 top-level fields).
3. Ingest cases into the database with deterministic UUIDs.
4. Extract and link both real-world and synthetic financial identifiers (phone, UPI, bank accounts).
5. Optionally execute the 4-module intelligence pipeline (Voice, Fraud, Graph+Geo, Fusion).
6. Benchmark SentinelAI's detection accuracy against ground truth annotations.
"""

import json
import logging
import os
from pathlib import Path
import time
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.agents.graph_intelligence.entity_extractor import extract_entities_from_case
from sentinel.agents.graph_intelligence.graph_builder import link_case_entities
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.models.entity import Entity
from sentinel.services.analysis_service import analyze_case
from sentinel.services.case_service import get_case_by_id

logger = logging.getLogger("sentinel.dataset_loader")

# Default dataset root directory (resolves relative to project root or workspace)
DEFAULT_DATASET_DIR = Path(__file__).resolve().parent.parent.parent.parent / "sentinelai_dataset"


def _format_transcript_turns(turns: Any) -> str:
    """Format structured speaker turns into newline-delimited transcript text."""
    if not isinstance(turns, list):
        return ""
    formatted = "\n".join(
        f"{t.get('speaker', 'SPEAKER')}: {t.get('text', '')}"
        for t in turns
        if isinstance(t, dict) and str(t.get("text", "")).strip()
    )
    return formatted.strip()


def extract_transcript_from_raw(
    raw: dict[str, Any],
    preference: str = "auto",
) -> tuple[str, str]:
    """Resolve transcript text and origin key across all 12 batch schemas.

    When preference == "auto" (production loader default), top-level resolution checks
    transcript -> noisy_transcript -> clean_transcript, and nested evidence.transcripts
    prioritizes noisy ASR fields before clean reference transcripts so ASR noise models
    real audio ingestion. Eval-only preferences ("clean", "noisy") reorder candidates
    without modifying the record schema.
    """
    if preference not in {"auto", "clean", "noisy"}:
        raise ValueError(f"Unsupported transcript preference: {preference!r}")

    def _top(key: str) -> str:
        val = raw.get(key)
        return val.strip() if isinstance(val, str) and val.strip() else ""

    transcripts_dict = (
        raw["evidence"].get("transcripts")
        if isinstance(raw.get("evidence"), dict)
        and isinstance(raw["evidence"].get("transcripts"), dict)
        else {}
    )

    def _nested_str(key: str) -> str:
        val = transcripts_dict.get(key)
        return val.strip() if isinstance(val, str) and val.strip() else ""

    if preference == "clean":
        candidates: list[tuple[str, str]] = [
            ("clean_transcript", _top("clean_transcript")),
            ("evidence.transcripts.reference_transcript_text", _nested_str("reference_transcript_text")),
            ("evidence.transcripts.reference_transcript", _format_transcript_turns(transcripts_dict.get("reference_transcript"))),
            ("transcript", _top("transcript")),
            ("noisy_transcript", _top("noisy_transcript")),
            ("evidence.transcripts.asr_noisy_transcript_text", _nested_str("asr_noisy_transcript_text")),
            ("evidence.transcripts.single_asr_transcript_text", _nested_str("single_asr_transcript_text")),
            ("evidence.transcripts.asr_noisy_transcript", _format_transcript_turns(transcripts_dict.get("asr_noisy_transcript"))),
            ("evidence.transcripts.single_asr_transcript", _format_transcript_turns(transcripts_dict.get("single_asr_transcript"))),
        ]
    elif preference == "noisy":
        candidates = [
            ("noisy_transcript", _top("noisy_transcript")),
            ("evidence.transcripts.asr_noisy_transcript_text", _nested_str("asr_noisy_transcript_text")),
            ("evidence.transcripts.single_asr_transcript_text", _nested_str("single_asr_transcript_text")),
            ("evidence.transcripts.asr_noisy_transcript", _format_transcript_turns(transcripts_dict.get("asr_noisy_transcript"))),
            ("evidence.transcripts.single_asr_transcript", _format_transcript_turns(transcripts_dict.get("single_asr_transcript"))),
            ("transcript", _top("transcript")),
            ("clean_transcript", _top("clean_transcript")),
            ("evidence.transcripts.reference_transcript_text", _nested_str("reference_transcript_text")),
            ("evidence.transcripts.reference_transcript", _format_transcript_turns(transcripts_dict.get("reference_transcript"))),
        ]
    else:
        candidates = [
            ("transcript", _top("transcript")),
            ("noisy_transcript", _top("noisy_transcript")),
            ("clean_transcript", _top("clean_transcript")),
            ("evidence.transcripts.asr_noisy_transcript_text", _nested_str("asr_noisy_transcript_text")),
            ("evidence.transcripts.single_asr_transcript_text", _nested_str("single_asr_transcript_text")),
            ("evidence.transcripts.asr_noisy_transcript", _format_transcript_turns(transcripts_dict.get("asr_noisy_transcript"))),
            ("evidence.transcripts.single_asr_transcript", _format_transcript_turns(transcripts_dict.get("single_asr_transcript"))),
            ("evidence.transcripts.reference_transcript_text", _nested_str("reference_transcript_text")),
            ("evidence.transcripts.reference_transcript", _format_transcript_turns(transcripts_dict.get("reference_transcript"))),
        ]

    for source_name, text in candidates:
        if text:
            return text, source_name
    return "", "none"


def normalize_case_record(
    raw: dict[str, Any],
    transcript_preference: str = "auto",
) -> dict[str, Any]:
    """
    Normalize case record schema variations across all 12 batches into a canonical structure.
    Handles:
    - Standard batches (1-5, 7-12): top-level complaint_text, transcript/noisy_transcript/clean_transcript, transaction_data
    - Robustness batch (Batch 6): nested inside raw['evidence']
    - Adversarial batch (Batch 12): noisy transcripts, conflict metadata
    """
    case_id = raw.get("case_id", f"SYN_CASE_{uuid.uuid4().hex[:8]}")

    # 1. Extract Complaint Text
    complaint_text = raw.get("complaint_text")
    if not complaint_text and "evidence" in raw and isinstance(raw["evidence"], dict):
        comp = raw["evidence"].get("complaint")
        if isinstance(comp, dict):
            complaint_text = comp.get("complaint_text")
        elif isinstance(comp, str):
            complaint_text = comp

    # 2. Extract Transcript via unified mapping function
    transcript, transcript_source = extract_transcript_from_raw(
        raw, preference=transcript_preference
    )

    # 3. Extract Transaction Data
    tx_data = raw.get("transaction_data")
    if not tx_data and "evidence" in raw and isinstance(raw["evidence"], dict):
        tx_data = raw["evidence"].get("transaction_evidence") or raw["evidence"].get("transaction_data")

    # 4. Extract Entities
    entities = raw.get("entities", [])
    if not entities and "evidence" in raw and isinstance(raw["evidence"], dict):
        graph_ctx = raw["evidence"].get("graph_context")
        if isinstance(graph_ctx, dict) and "entity_ids" in graph_ctx:
            entities = []
            for eid in graph_ctx.get("entity_ids", []):
                etype = "phone" if "PHONE" in eid else ("upi" if "UPI" in eid else "bank_account")
                entities.append({"type": etype, "value": eid})

    # 5. Extract Ground Truth
    ground_truth = raw.get("ground_truth", {})
    if not isinstance(ground_truth, dict):
        ground_truth = {}

    expected_cluster = (
        raw.get("graph_expectations", {}).get("expected_cluster")
        if isinstance(raw.get("graph_expectations"), dict)
        else None
    )

    return {
        "case_id": case_id,
        "complaint_text": complaint_text or "",
        "transcript": transcript,
        "transcript_source": transcript_source,
        "transaction_data": tx_data,
        "entities": entities,
        "ground_truth": ground_truth,
        "case_type": raw.get("case_type") or ground_truth.get("typology") or "other_or_unknown",
        "expected_cluster": expected_cluster,
        "raw": raw,
    }


def get_available_batches(dataset_dir: Path | str | None = None) -> list[dict[str, Any]]:
    """Scan and return metadata for all batches found in dataset_dir."""
    root = Path(dataset_dir) if dataset_dir else DEFAULT_DATASET_DIR
    if not root.exists():
        return []

    batches = []
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and entry.name.startswith("sentinelai_batch"):
            meta_file = entry / "dataset_metadata.json"
            cases_file = entry / "cases.jsonl"
            case_count = 0
            if cases_file.exists():
                with open(cases_file, "r", encoding="utf-8") as f:
                    case_count = sum(1 for line in f if line.strip())

            meta_data = {}
            if meta_file.exists():
                try:
                    with open(meta_file, "r", encoding="utf-8") as f:
                        meta_data = json.load(f)
                except Exception:
                    pass

            batches.append({
                "batch_name": entry.name,
                "batch_path": str(entry),
                "case_count": case_count,
                "metadata": meta_data,
            })
    return batches


def read_batch_cases(
    batch_num_or_dir: int | str,
    dataset_dir: Path | str | None = None,
    limit: int | None = None,
    offset: int = 0,
    transcript_preference: str = "auto",
) -> list[dict[str, Any]]:
    """
    Read and normalize cases from a specific batch directory or batch number (1-12).
    """
    root = Path(dataset_dir) if dataset_dir else DEFAULT_DATASET_DIR
    if isinstance(batch_num_or_dir, int):
        batch_folder_name = f"sentinelai_batch{batch_num_or_dir}_v1"
        batch_path = root / batch_folder_name
    else:
        batch_path = Path(batch_num_or_dir)
        if not batch_path.is_absolute():
            batch_path = root / batch_num_or_dir

    cases_file = batch_path / "cases.jsonl"
    if not cases_file.exists():
        raise FileNotFoundError(f"cases.jsonl not found at {cases_file}")

    normalized_cases: list[dict[str, Any]] = []
    with open(cases_file, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            if idx < offset:
                continue
            if limit is not None and len(normalized_cases) >= limit:
                break
            raw_data = json.loads(line)
            normalized_cases.append(
                normalize_case_record(
                    raw_data, transcript_preference=transcript_preference
                )
            )

    return normalized_cases


async def import_batch_cases(
    db: AsyncSession,
    batch_num: int = 1,
    limit: int | None = None,
    offset: int = 0,
    run_pipeline: bool = True,
    dataset_dir: Path | str | None = None,
) -> dict[str, Any]:
    """
    Import synthetic cases from a dataset batch into the database and run the pipeline.
    Uses deterministic UUIDs derived from `case_id` so repeat imports are idempotent.
    """
    cases_data = read_batch_cases(
        batch_num_or_dir=batch_num,
        dataset_dir=dataset_dir,
        limit=limit,
        offset=offset,
    )

    t0 = time.time()
    imported_cases = []
    typologies_tally: dict[str, int] = {}
    clusters_tally: set[str] = set()

    for item in cases_data:
        raw_case_id = item["case_id"]
        # Generate stable, deterministic UUID for each synthetic case
        case_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, raw_case_id)

        # Check if case exists in database
        stmt = select(Case).where(Case.id == case_uuid)
        existing_case = (await db.execute(stmt)).scalar_one_or_none()

        if not existing_case:
            case = Case(
                id=case_uuid,
                status="submitted",
                complaint_text=item["complaint_text"],
                transcript=item["transcript"],
                transaction_data=item["transaction_data"],
                pipeline_metadata={"transcript_source": item["transcript_source"]},
            )
            db.add(case)
            await db.flush()
        else:
            case = existing_case
            case.complaint_text = item["complaint_text"]
            case.transcript = item["transcript"]
            case.transaction_data = item["transaction_data"]
            case.pipeline_metadata = {
                **(case.pipeline_metadata or {}),
                "transcript_source": item["transcript_source"],
            }
            await db.flush()

        # Link entities (incorporating both regex extraction and dataset hints)
        await link_case_entities(case, db)

        # Run intelligence analysis pipeline if requested
        if run_pipeline:
            analyzed_case = await analyze_case(case.id, db)
            if analyzed_case.cluster_id:
                clusters_tally.add(str(analyzed_case.cluster_id))

            # Tally detected typology
            typology = "unclassified"
            for sig in (analyzed_case.signals or []):
                if sig.get("type") == "typology":
                    meta = sig.get("metadata", {})
                    typology = meta.get("typology_label") or sig.get("label") or "unclassified"
                    break
            typologies_tally[typology] = typologies_tally.get(typology, 0) + 1

            imported_cases.append({
                "case_id": raw_case_id,
                "db_uuid": str(case.id),
                "risk_score": analyzed_case.risk_score,
                "priority_tier": analyzed_case.priority_tier,
                "detected_typology": typology,
                "cluster_id": str(analyzed_case.cluster_id) if analyzed_case.cluster_id else None,
                "signals_count": len(analyzed_case.signals or []),
            })
        else:
            imported_cases.append({
                "case_id": raw_case_id,
                "db_uuid": str(case.id),
                "status": case.status,
            })

    await db.commit()
    elapsed = round(time.time() - t0, 2)

    return {
        "batch": batch_num,
        "total_imported": len(imported_cases),
        "pipeline_executed": run_pipeline,
        "elapsed_seconds": elapsed,
        "unique_clusters_identified": len(clusters_tally),
        "detected_typologies": typologies_tally,
        "cases": imported_cases,
    }


async def evaluate_dataset_batch(
    db: AsyncSession,
    batch_num: int = 1,
    limit: int = 20,
    dataset_dir: Path | str | None = None,
) -> dict[str, Any]:
    """
    Benchmark SentinelAI's detection against dataset ground-truth annotations.
    Computes:
    - Typology classification match rate
    - High risk detection rate on fraudulent cases
    - Signal detection coverage (authority impersonation, urgency/fear)
    """
    cases_data = read_batch_cases(
        batch_num_or_dir=batch_num,
        dataset_dir=dataset_dir,
        limit=limit,
    )

    eval_results = []
    typology_matches = 0
    signal_recall_hits = 0
    total_ground_truth_signals = 0

    for item in cases_data:
        raw_case_id = item["case_id"]
        case_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, raw_case_id)

        # Ensure case exists and is linked
        stmt = select(Case).where(Case.id == case_uuid)
        case = (await db.execute(stmt)).scalar_one_or_none()
        if not case:
            case = Case(
                id=case_uuid,
                status="submitted",
                complaint_text=item["complaint_text"],
                transcript=item["transcript"],
                transaction_data=item["transaction_data"],
                pipeline_metadata={"transcript_source": item["transcript_source"]},
            )
            db.add(case)
            await db.flush()

        await link_case_entities(case, db)
        analyzed_case = await analyze_case(case.id, db)

        # Compare Typology
        gt = item["ground_truth"]
        gt_typology = str(gt.get("typology") or item.get("case_type") or "").lower()

        detected_typology = "none"
        detected_signal_types = set()
        for sig in (analyzed_case.signals or []):
            stype = sig.get("type")
            if stype == "typology":
                detected_typology = str(
                    sig.get("metadata", {}).get("typology_label") or sig.get("label") or "none"
                ).lower()
            elif stype:
                detected_signal_types.add(stype)

        is_gov_impersonation = (
            gt_typology in [
                "digital_arrest",
                "police_impersonation",
                "cbi_or_government_impersonation",
                "law_enforcement",
            ]
            and detected_typology == "digital_arrest"
        )
        typology_match = (
            gt_typology in detected_typology
            or detected_typology in gt_typology
            or is_gov_impersonation
        )
        if typology_match:
            typology_matches += 1

        # Compare signals
        gt_signals = gt.get("signals", [])
        matched_signals = 0
        for s in gt_signals:
            stype = s.get("type")
            if stype in ["authority_impersonation", "urgency_fear"]:
                total_ground_truth_signals += 1
                if stype in detected_signal_types:
                    matched_signals += 1
                    signal_recall_hits += 1

        eval_results.append({
            "case_id": raw_case_id,
            "db_uuid": str(case.id),
            "ground_truth_typology": gt_typology,
            "detected_typology": detected_typology,
            "typology_match": typology_match,
            "risk_score": analyzed_case.risk_score,
            "priority_tier": analyzed_case.priority_tier,
            "detected_signals": list(detected_signal_types),
            "cluster_id": str(analyzed_case.cluster_id) if analyzed_case.cluster_id else None,
        })

    accuracy = round(typology_matches / max(len(cases_data), 1), 3)
    signal_recall = round(signal_recall_hits / max(total_ground_truth_signals, 1), 3)

    return {
        "batch": batch_num,
        "sample_size": len(cases_data),
        "typology_accuracy": accuracy,
        "core_signal_recall": signal_recall,
        "detailed_results": eval_results,
    }
