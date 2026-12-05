"""
Pipeline Evaluation Harness (Item 4.5).

Runs synthetic dataset batches through the production LangGraph analyze_case pipeline
(never forwarding ground-truth labels or entity hints) and outputs structured JSON and
regenerated docs/eval/EVALUATION.md tables.

Usage:
    python -m sentinel.scripts.eval_pipeline --mode heuristic --batches all --out docs/eval/
    python -m sentinel.scripts.eval_pipeline --mode llm --sample 5 --seed 42 --out docs/eval/
"""

import argparse
import asyncio
import hashlib
import json
import math
import os
import platform
import random
import subprocess
import tempfile
import time
import uuid
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload
from sqlalchemy.pool import StaticPool

from sentinel.agents.fraud_intelligence import typology as fraud_typology_mod
from sentinel.agents.threat_fusion import explainer as fusion_explainer_mod
from sentinel.agents.threat_fusion.scorer import (
    explanation_names_top_signal,
    get_signal_contributions,
)
from sentinel.agents.voice_intelligence import signal_detector as voice_detector_mod
from sentinel.config import get_settings
from sentinel.database import Base
from sentinel.models.case import Case
from sentinel.models.case_entity_link import CaseEntityLink
from sentinel.services.analysis_service import analyze_case
from sentinel.services.dataset_loader import read_batch_cases
from sentinel.services.llm import (
    _last_llm_failure_reason,
    generate_completion,
    reset_ollama_status_cache,
)

ALL_LLM_MODULES = ("voice", "fraud", "fusion")

ALL_BATCHES = list(range(1, 13))

TYPOLOGY_MAPPING: dict[str, str] = {
    "digital_arrest": "digital_arrest",
    "police_impersonation": "digital_arrest",
    "cbi_or_government_impersonation": "digital_arrest",
    "government_impersonation": "digital_arrest",
    "courier_customs_scam": "customs_courier_scam",
    "courier_customs": "customs_courier_scam",
    "investment_or_trading_scam": "investment_sebi_fraud",
    "investment_trading": "investment_sebi_fraud",
    "job_scam": "job_fraud",
    "job": "job_fraud",
    "sextortion": "sextortion",
    "lottery_scam": "lottery_scam",
    "legitimate": "legitimate",
    "kyc_verification": "other_fraud",
    "bank_account_verification": "other_fraud",
    "bank_verification": "other_fraud",
    "otp_or_payment_scam": "other_fraud",
    "otp_payment": "other_fraud",
    "upi_payment_scam": "other_fraud",
    "upi_payment": "other_fraud",
    "loan_scam": "other_fraud",
    "loan": "other_fraud",
    "utility_bill_or_service_scam": "other_fraud",
    "utility_service": "other_fraud",
    "account_compromise": "other_fraud",
    "identity_document_scam": "other_fraud",
    "identity_document": "other_fraud",
    "other_or_unknown": "other_fraud",
    "other_unknown": "other_fraud",
}

SIGNAL_EXPLAINER_LABELS: dict[str, tuple[str, ...]] = {
    "authority_impersonation": ("authority impersonation",),
    "urgency_fear": ("coercive urgency & isolation", "urgency & isolation", "urgency"),
    "watchlist_match": ("watchlist hit",),
    "entity_link": ("cross-case entity linkage",),
}


def _parse_batches(raw_batches: str) -> list[int]:
    if raw_batches.strip().lower() == "all":
        return list(ALL_BATCHES)
    parsed = sorted({int(p.strip()) for p in raw_batches.split(",") if p.strip()})
    for b in parsed:
        if b not in ALL_BATCHES:
            raise ValueError(f"Unsupported batch number: {b}")
    return parsed


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    idx = (len(sorted_vals) - 1) * pct
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return float(sorted_vals[lo])
    frac = idx - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def _score_summary(scores: list[int]) -> dict[str, float | int]:
    if not scores:
        return {"n": 0, "min": 0, "p25": 0.0, "median": 0.0, "p75": 0.0, "max": 0}
    s = sorted(float(x) for x in scores)
    return {
        "n": len(scores),
        "min": int(s[0]),
        "p25": round(_percentile(s, 0.25), 2),
        "median": round(_percentile(s, 0.50), 2),
        "p75": round(_percentile(s, 0.75), 2),
        "max": int(s[-1]),
    }


def _map_gt_typology(raw_gt: dict[str, Any]) -> str | None:
    raw_val = raw_gt.get("typology") or raw_gt.get("primary_typology")
    if not raw_val:
        if raw_gt.get("classification_status") == "legitimate" or raw_gt.get("is_fraud") is False:
            return "legitimate"
        return None
    norm = str(raw_val).strip().lower()
    if norm.startswith("legit_"):
        return "legitimate"
    return TYPOLOGY_MAPPING.get(norm)


def _explanation_names_signal(
    explanation: str,
    signals: list[dict[str, Any]],
    entity_values: list[str],
) -> bool:
    if not explanation:
        return False
    low = explanation.lower()
    for val in entity_values:
        if val and str(val).lower() in low:
            return True
    for sig in signals:
        if not isinstance(sig, dict):
            continue
        stype = str(sig.get("type") or "")
        for lbl in SIGNAL_EXPLAINER_LABELS.get(stype, ()):
            if lbl in low:
                return True
        if stype == "typology":
            tlabel = str((sig.get("metadata") or {}).get("typology_label") or "").strip().lower()
            if tlabel and (tlabel.replace("_", " ") in low or tlabel in low):
                return True
        meta = sig.get("metadata") or {}
        for k in ("entity", "entity_value"):
            ev = meta.get(k)
            if ev and str(ev).lower() in low:
                return True
    return False


def _inspect_gt_coverage(items_by_batch: dict[int, list[dict[str, Any]]]) -> tuple[int, dict[str, int]]:
    total = 0
    coverage: Counter[str] = Counter()
    for items in items_by_batch.values():
        for item in items:
            total += 1
            gt = item.get("ground_truth") or {}
            for k, v in gt.items():
                if v is not None and v != {} and not (isinstance(v, str) and not v.strip()):
                    if isinstance(v, list) and k != "signals" and not v:
                        continue
                    coverage[f"ground_truth.{k}"] += 1
    return total, dict(sorted(coverage.items(), key=lambda kv: (-kv[1], kv[0])))


def _has_both_transcripts(raw: dict[str, Any]) -> bool:
    """Return True if a raw record contains both clean and noisy transcript variants."""
    has_clean_top = isinstance(raw.get("clean_transcript"), str) and bool(raw["clean_transcript"].strip())
    has_noisy_top = isinstance(raw.get("noisy_transcript"), str) and bool(raw["noisy_transcript"].strip())
    if has_clean_top and has_noisy_top:
        return True
    ev = raw.get("evidence")
    tr = ev.get("transcripts") if isinstance(ev, dict) else None
    if isinstance(tr, dict):
        has_clean_ev = (
            (isinstance(tr.get("reference_transcript_text"), str) and bool(tr["reference_transcript_text"].strip()))
            or (isinstance(tr.get("reference_transcript"), list) and bool(tr["reference_transcript"]))
        )
        has_noisy_ev = (
            (isinstance(tr.get("asr_noisy_transcript_text"), str) and bool(tr["asr_noisy_transcript_text"].strip()))
            or (isinstance(tr.get("asr_noisy_transcript"), list) and bool(tr["asr_noisy_transcript"]))
        )
        return has_clean_ev and has_noisy_ev
    return False


def _parse_llm_modules(raw_modules: str | None) -> tuple[str, ...]:
    if not raw_modules or not raw_modules.strip():
        return ALL_LLM_MODULES
    parts = [p.strip().lower() for p in raw_modules.split(",") if p.strip()]
    ordered = [m for m in ALL_LLM_MODULES if m in set(parts)]
    invalid = [p for p in parts if p not in ALL_LLM_MODULES]
    if invalid:
        raise ValueError(f"Unsupported --llm-modules value(s): {invalid}; choose from {ALL_LLM_MODULES}")
    if not ordered:
        raise ValueError("At least one module must be specified in --llm-modules")
    return tuple(ordered)


@contextmanager
def _scoped_llm_modules(enabled_modules: tuple[str, ...]):
    """Temporarily stub generate_completion to None for disabled LLM modules."""
    async def _disabled_generate(*_args: Any, **_kwargs: Any) -> None:
        _last_llm_failure_reason.set("llm_offline")

    saved: list[tuple[Any, Any]] = []
    module_targets = {
        "voice": voice_detector_mod,
        "fraud": fraud_typology_mod,
        "fusion": fusion_explainer_mod,
    }
    try:
        for short_name, mod_obj in module_targets.items():
            if short_name not in enabled_modules:
                saved.append((mod_obj, mod_obj.generate_completion))
                mod_obj.generate_completion = _disabled_generate  # type: ignore[assignment]
        yield
    finally:
        for mod_obj, orig_fn in saved:
            mod_obj.generate_completion = orig_fn  # type: ignore[assignment]


def _checkpoint_file_path(
    *,
    mode: str,
    model_tag: str,
    llm_modules: tuple[str, ...],
    batches: list[int],
    sample: int | None,
    seed: int,
    transcript_field: str,
    stratify: str = "none",
    per_label: int | None = None,
) -> Path:
    ckpt_dir = Path(tempfile.gettempdir()) / "sentinel_eval_checkpoints"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    key_obj: dict[str, Any] = {
        "mode": mode,
        "model": model_tag,
        "llm_modules": list(llm_modules),
        "batches": batches,
        "sample": sample,
        "seed": seed,
        "transcript_field": transcript_field,
    }
    if stratify != "none":
        key_obj["stratify"] = stratify
        key_obj["per_label"] = per_label
    digest = hashlib.sha256(json.dumps(key_obj, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    safe_model = model_tag.replace(":", "_").replace("/", "_")
    return ckpt_dir / f"ckpt_{mode}_{safe_model}_{digest}.jsonl"


def _load_checkpoint_records(ckpt_path: Path) -> dict[tuple[int, str], dict[str, Any]]:
    loaded: dict[tuple[int, str], dict[str, Any]] = {}
    if not ckpt_path.exists():
        return loaded
    for line in ckpt_path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict) and "batch" in rec and "case_id" in rec:
            loaded[(int(rec["batch"]), str(rec["case_id"]))] = rec
    return loaded


async def _run_batch(
    batch_num: int,
    items: list[dict[str, Any]],
    *,
    checkpoint_path: Path | None = None,
    cached_records: dict[tuple[int, str], dict[str, Any]] | None = None,
    progress_prefix: str = "",
) -> list[dict[str, Any]]:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    records: list[dict[str, Any]] = []

    async with session_maker() as db:
        id_map: list[tuple[uuid.UUID, dict[str, Any]]] = []
        for item in items:
            key = (batch_num, str(item["case_id"]))
            if cached_records and key in cached_records:
                id_map.append((uuid.uuid5(uuid.NAMESPACE_DNS, item["case_id"]), item))
                continue
            cid = uuid.uuid5(uuid.NAMESPACE_DNS, item["case_id"])
            db.add(
                Case(
                    id=cid,
                    status="submitted",
                    complaint_text=item["complaint_text"],
                    transcript=item["transcript"],
                    transaction_data=item["transaction_data"],
                    pipeline_metadata={"transcript_source": item.get("transcript_source", "none")},
                )
            )
            id_map.append((cid, item))
        await db.commit()

        for cid, item in id_map:
            key = (batch_num, str(item["case_id"]))
            if cached_records and key in cached_records:
                records.append(cached_records[key])
                continue
            t0 = time.perf_counter()
            case_obj = await analyze_case(cid, db)
            elapsed_s = time.perf_counter() - t0

            loaded = (
                await db.execute(
                    select(Case)
                    .where(Case.id == cid)
                    .options(selectinload(Case.entity_links).selectinload(CaseEntityLink.entity))
                )
            ).scalar_one()
            entity_vals = [
                lk.entity.value
                for lk in (loaded.entity_links or [])
                if lk.entity is not None
            ]

            sigs = case_obj.signals or []
            pred_typ = next(
                (
                    str((s.get("metadata") or {}).get("typology_label") or "")
                    for s in sigs
                    if isinstance(s, dict) and s.get("type") == "typology"
                ),
                "other_fraud",
            )
            pred_sigs = {
                str(s.get("type"))
                for s in sigs
                if isinstance(s, dict) and s.get("type")
            }
            meta = case_obj.pipeline_metadata or {}
            grounding = meta.get("explanation_grounding") or {}
            contribs = get_signal_contributions(sigs)
            top_contrib = contribs[0] if contribs else None
            modules_meta = meta.get("modules") or {}
            stage_timings = meta.get("stage_timings_ms") or {}
            llm_calls: list[dict[str, Any]] = []
            for mod_name in ("voice_intelligence", "fraud_intelligence", "threat_fusion"):
                m_info = modules_meta.get(mod_name)
                if not isinstance(m_info, dict):
                    continue
                llm_info = m_info.get("llm")
                trace_info = m_info.get("llm_trace")
                mod_status = m_info.get("status")
                mod_reason = m_info.get("reason")
                if llm_info is not None or trace_info is not None or mod_status == "degraded":
                    llm_dict = llm_info if isinstance(llm_info, dict) else {}
                    trace_dict = trace_info if isinstance(trace_info, dict) else {}
                    llm_calls.append({
                        "module": mod_name,
                        "status": mod_status,
                        "reason": mod_reason,
                        "fallback_used": mod_status != "ok",
                        "attempts": int(trace_dict.get("attempts", 0)),
                        "first_try_valid": bool(trace_dict.get("first_try_valid", False)) and mod_status == "ok",
                        "retried": bool(trace_dict.get("retried", False)),
                        "truncated": bool(
                            m_info.get("input_truncated")
                            or trace_dict.get("output_truncated")
                            or trace_dict.get("prompt_truncated")
                            or mod_reason == "llm_output_truncated"
                        ),
                        "tokens_per_second": llm_dict.get("tokens_per_second"),
                        "eval_count": llm_dict.get("eval_count"),
                        "eval_duration_ms": llm_dict.get("eval_duration_ms"),
                    })

            rec = {
                "batch": batch_num,
                "case_id": item["case_id"],
                "transcript_source": item.get("transcript_source", "none"),
                "has_both_transcripts": _has_both_transcripts(item.get("raw") or {}),
                "ground_truth": item.get("ground_truth") or {},
                "pred_typology": pred_typ,
                "pred_signal_types": sorted(pred_sigs),
                "risk_score": int(case_obj.risk_score or 0),
                "priority_tier": str(case_obj.priority_tier or "LOW"),
                "degraded": bool(meta.get("degraded")),
                "partial_analysis": bool(meta.get("partial_analysis")),
                "grounding_passed": bool(grounding.get("passed", False)),
                "signal_count": len(sigs),
                "names_a_signal": _explanation_names_signal(
                    case_obj.explanation or "", sigs, entity_vals
                ),
                "has_contributing_signal": top_contrib is not None,
                "names_top_signal": (
                    explanation_names_top_signal(case_obj.explanation or "", top_contrib)
                    if top_contrib is not None
                    else None
                ),
                "top_signal_not_named": bool(grounding.get("top_signal_not_named", False)),
                "elapsed_seconds": round(elapsed_s, 6),
                "module_timings_ms": {
                    k: float(stage_timings.get(k, 0.0))
                    for k in (
                        "voice_intelligence",
                        "entity_extraction",
                        "fraud_intelligence",
                        "graph_intelligence",
                        "threat_fusion",
                    )
                },
                "signals": [
                    {
                        "type": s.get("type"),
                        "confidence": s.get("confidence"),
                        "excerpt": str(s.get("excerpt") or "")[:200],
                        "metadata": s.get("metadata") or {},
                    }
                    for s in sigs
                    if isinstance(s, dict)
                ],
                "llm_calls": llm_calls,
            }
            records.append(rec)
            if checkpoint_path is not None:
                with checkpoint_path.open("a", encoding="utf-8") as ckpt_f:
                    ckpt_f.write(json.dumps(rec) + "\n")
                    ckpt_f.flush()
            if progress_prefix:
                print(
                    f"{progress_prefix} b{batch_num}:{item['case_id']} {elapsed_s:.2f}s deg={rec['degraded']}",
                    flush=True,
                )

    await engine.dispose()
    return records


def _compute_metrics(records: list[dict[str, Any]], gt_coverage: dict[str, int], mode: str) -> dict[str, Any]:
    total = len(records)

    # 1. Typology evaluation (only where mapped GT typology exists)
    typ_pairs: list[tuple[str, str]] = []
    for r in records:
        gt_typ = _map_gt_typology(r["ground_truth"])
        if gt_typ is not None:
            typ_pairs.append((gt_typ, r["pred_typology"]))

    typ_classes = sorted({y for y, _ in typ_pairs} | {p for _, p in typ_pairs})
    confusion: dict[str, dict[str, int]] = {
        gt_c: {pr_c: 0 for pr_c in typ_classes} for gt_c in typ_classes
    }
    typ_correct = 0
    for gt_c, pr_c in typ_pairs:
        confusion[gt_c][pr_c] += 1
        if gt_c == pr_c:
            typ_correct += 1

    per_class_typ: dict[str, dict[str, Any]] = {}
    for cls in typ_classes:
        tp = confusion[cls][cls]
        fp = sum(confusion[other][cls] for other in typ_classes if other != cls)
        fn = sum(confusion[cls][other] for other in typ_classes if other != cls)
        support = tp + fn
        per_class_typ[cls] = {
            "support": support,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(tp / (tp + fp), 4) if (tp + fp) > 0 else None,
            "recall": round(tp / (tp + fn), 4) if (tp + fn) > 0 else None,
        }

    # 2. Voice signals (authority_impersonation, urgency_fear) where ground_truth.signals or behavioral_signals exists
    def _extract_gt_signal_set(gt: dict[str, Any]) -> set[str] | None:
        raw_sigs = gt.get("signals")
        if isinstance(raw_sigs, list):
            return {
                str(s.get("type")).strip().lower()
                for s in raw_sigs
                if isinstance(s, dict) and s.get("type")
            }
        beh_sigs = gt.get("behavioral_signals")
        if isinstance(beh_sigs, list):
            out_set: set[str] = set()
            for s in beh_sigs:
                if isinstance(s, str) and s.strip():
                    out_set.add(s.strip().lower())
                elif isinstance(s, dict):
                    lbl = s.get("signal") or s.get("type")
                    if lbl:
                        out_set.add(str(lbl).strip().lower())
            return out_set
        return None

    def _compute_sig_metrics(subset: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        sub_sig_recs = [
            (r, gt_set)
            for r in subset
            if (gt_set := _extract_gt_signal_set(r["ground_truth"])) is not None
        ]
        out: dict[str, dict[str, Any]] = {}
        for sig_name in ("authority_impersonation", "urgency_fear"):
            tp = fp = fn = tn = 0
            for r, gt_set in sub_sig_recs:
                gt_pos = sig_name in gt_set
                pred_pos = sig_name in r["pred_signal_types"]
                if gt_pos and pred_pos:
                    tp += 1
                elif not gt_pos and pred_pos:
                    fp += 1
                elif gt_pos and not pred_pos:
                    fn += 1
                else:
                    tn += 1
            out[sig_name] = {
                "n": len(sub_sig_recs),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": round(tp / (tp + fp), 4) if (tp + fp) > 0 else None,
                "recall": round(tp / (tp + fn), 4) if (tp + fn) > 0 else None,
            }
        return out

    sig_metrics = _compute_sig_metrics(records)
    sig_metrics_by_batch: dict[str, dict[str, Any]] = {}
    for b in sorted({r["batch"] for r in records}):
        b_recs = [r for r in records if r["batch"] == b]
        b_paired = [r for r in b_recs if r.get("has_both_transcripts")]
        sig_metrics_by_batch[str(b)] = {
            "all": _compute_sig_metrics(b_recs),
            "paired": _compute_sig_metrics(b_paired),
            "paired_n": len(b_paired),
        }

    # 3. Fraud vs Legitimate (only where ground_truth.is_fraud is bool)
    binary_records = [
        r for r in records if isinstance(r["ground_truth"].get("is_fraud"), bool)
    ]
    fraud_recs = [r for r in binary_records if r["ground_truth"]["is_fraud"] is True]
    legit_recs = [r for r in binary_records if r["ground_truth"]["is_fraud"] is False]

    def _rates_for_thresholds(h_th: int, m_th: int) -> dict[str, float | int]:
        def _tier(sc: int) -> str:
            return "HIGH" if sc >= h_th else ("MEDIUM" if sc >= m_th else "LOW")

        n_legit = len(legit_recs)
        n_fraud = len(fraud_recs)
        legit_med_plus = sum(1 for r in legit_recs if _tier(r["risk_score"]) in ("MEDIUM", "HIGH"))
        legit_high = sum(1 for r in legit_recs if _tier(r["risk_score"]) == "HIGH")
        fraud_low = sum(1 for r in fraud_recs if _tier(r["risk_score"]) == "LOW")
        fraud_high = sum(1 for r in fraud_recs if _tier(r["risk_score"]) == "HIGH")
        return {
            "high_threshold": h_th,
            "medium_threshold": m_th,
            "legit_to_medium_plus_rate": round(legit_med_plus / n_legit, 4) if n_legit else 0.0,
            "legit_to_high_rate": round(legit_high / n_legit, 4) if n_legit else 0.0,
            "fraud_to_low_rate": round(fraud_low / n_fraud, 4) if n_fraud else 0.0,
            "fraud_to_high_rate": round(fraud_high / n_fraud, 4) if n_fraud else 0.0,
        }

    tier_by_label = {
        "fraud": dict(Counter(r["priority_tier"] for r in fraud_recs)),
        "legitimate": dict(Counter(r["priority_tier"] for r in legit_recs)),
    }
    threshold_table = [
        _rates_for_thresholds(h, m)
        for h in (70, 75, 80)
        for m in (40, 45, 50)
    ]
    current_rates = _rates_for_thresholds(75, 45)

    # 4. Reliability, grounding, explanation citation, timing
    degraded_count = sum(1 for r in records if r["degraded"])
    partial_count = sum(1 for r in records if r["partial_analysis"])
    grounding_pass_count = sum(1 for r in records if r["grounding_passed"])
    with_signals = [r for r in records if r["signal_count"] >= 1]
    names_signal_count = sum(1 for r in with_signals if r["names_a_signal"])
    with_contribs = [r for r in records if r.get("has_contributing_signal")]
    names_top_count = sum(1 for r in with_contribs if r.get("names_top_signal"))
    top_not_named_count = sum(1 for r in records if r.get("top_signal_not_named"))
    raw_latencies = sorted(r["elapsed_seconds"] for r in records)
    med_all = _percentile(raw_latencies, 0.50)
    anomaly_threshold = round(5.0 * med_all, 6) if med_all > 0 else 0.0
    timing_anomaly_ids: list[str] = []
    clean_latencies: list[float] = []
    for r in records:
        is_anom = bool(anomaly_threshold > 0 and r["elapsed_seconds"] > anomaly_threshold)
        r["timing_anomaly"] = is_anom
        if is_anom:
            timing_anomaly_ids.append(str(r["case_id"]))
        else:
            clean_latencies.append(float(r["elapsed_seconds"]))
    latencies = sorted(clean_latencies) if clean_latencies else raw_latencies
    module_names = (
        "voice_intelligence",
        "entity_extraction",
        "fraud_intelligence",
        "graph_intelligence",
        "threat_fusion",
    )
    module_p50_ms: dict[str, float] = {}
    for m_name in module_names:
        vals = sorted(
            float((r.get("module_timings_ms") or {}).get(m_name, 0.0))
            for r in records
        )
        module_p50_ms[m_name] = round(_percentile(vals, 0.50), 2) if vals else 0.0

    all_llm_calls = [c for r in records for c in (r.get("llm_calls") or [])]
    llm_call_n = len(all_llm_calls)
    first_try_n = sum(1 for c in all_llm_calls if c.get("first_try_valid"))
    retry_n = sum(1 for c in all_llm_calls if c.get("retried"))
    fallback_n = sum(1 for c in all_llm_calls if c.get("fallback_used"))
    truncated_n = sum(1 for c in all_llm_calls if c.get("truncated"))
    tps_vals = sorted(
        float(c["tokens_per_second"])
        for c in all_llm_calls
        if c.get("tokens_per_second") is not None
    )

    per_module_llm: dict[str, dict[str, Any]] = {}
    for mod_name in ("voice_intelligence", "fraud_intelligence", "threat_fusion"):
        m_calls = [c for c in all_llm_calls if c.get("module") == mod_name]
        m_n = len(m_calls)
        m_ftv = sum(1 for c in m_calls if c.get("first_try_valid"))
        m_ret = sum(1 for c in m_calls if c.get("retried"))
        m_fb = sum(1 for c in m_calls if c.get("fallback_used"))
        m_tr = sum(1 for c in m_calls if c.get("truncated"))
        per_module_llm[mod_name] = {
            "calls_total": m_n,
            "first_try_valid_count": m_ftv,
            "first_try_valid_rate": round(m_ftv / m_n, 4) if m_n else 0.0,
            "retry_count": m_ret,
            "retry_rate": round(m_ret / m_n, 4) if m_n else 0.0,
            "fallback_count": m_fb,
            "fallback_rate": round(m_fb / m_n, 4) if m_n else 0.0,
            "truncated_count": m_tr,
            "truncated_rate": round(m_tr / m_n, 4) if m_n else 0.0,
        }

    return {
        "mode": mode,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "total_cases": total,
        "ground_truth_coverage": gt_coverage,
        "typology": {
            "n": len(typ_pairs),
            "accuracy": round(typ_correct / len(typ_pairs), 4) if typ_pairs else None,
            "classes": typ_classes,
            "per_class": per_class_typ,
            "confusion_matrix": confusion,
        },
        "voice_signals": sig_metrics,
        "voice_signals_by_batch": sig_metrics_by_batch,
        "fraud_vs_legit": {
            "n": len(binary_records),
            "fraud_n": len(fraud_recs),
            "legit_n": len(legit_recs),
            "score_summary_by_label": {
                "fraud": _score_summary([r["risk_score"] for r in fraud_recs]),
                "legitimate": _score_summary([r["risk_score"] for r in legit_recs]),
            },
            "tier_distribution_by_label": tier_by_label,
            "current_rates_75_45": current_rates,
        },
        "threshold_sweep": threshold_table,
        "reliability": {
            "degraded_count": degraded_count,
            "degraded_rate": round(degraded_count / total, 4) if total else 0.0,
            "partial_analysis_count": partial_count,
            "partial_analysis_rate": round(partial_count / total, 4) if total else 0.0,
            "explanation_grounding_pass_count": grounding_pass_count,
            "explanation_grounding_pass_rate": round(grounding_pass_count / total, 4) if total else 0.0,
            "names_a_signal_n": len(with_signals),
            "names_a_signal_count": names_signal_count,
            "names_a_signal_rate": round(names_signal_count / len(with_signals), 4) if with_signals else 0.0,
            "contributing_signals_n": len(with_contribs),
            "names_top_signal_count": names_top_count,
            "names_top_signal_rate": round(names_top_count / len(with_contribs), 4) if with_contribs else 0.0,
            "top_signal_not_named_count": top_not_named_count,
        },
        "llm_telemetry": {
            "calls_total": llm_call_n,
            "first_try_valid_count": first_try_n,
            "first_try_valid_rate": round(first_try_n / llm_call_n, 4) if llm_call_n else 0.0,
            "retry_count": retry_n,
            "retry_rate": round(retry_n / llm_call_n, 4) if llm_call_n else 0.0,
            "fallback_count": fallback_n,
            "fallback_rate": round(fallback_n / llm_call_n, 4) if llm_call_n else 0.0,
            "truncated_count": truncated_n,
            "truncated_rate": round(truncated_n / llm_call_n, 4) if llm_call_n else 0.0,
            "tokens_per_second_median": round(_percentile(tps_vals, 0.50), 2) if tps_vals else 0.0,
            "tokens_per_second_mean": round(sum(tps_vals) / len(tps_vals), 2) if tps_vals else 0.0,
            "per_module": per_module_llm,
        },
        "latency_seconds": {
            "p50": round(_percentile(latencies, 0.50), 4),
            "p95": round(_percentile(latencies, 0.95), 4),
            "max": round(max(latencies), 4) if latencies else 0.0,
            "total": round(sum(latencies), 2),
            "timing_anomaly_threshold_seconds": anomaly_threshold,
            "timing_anomaly_count": len(timing_anomaly_ids),
            "timing_anomaly_case_ids": timing_anomaly_ids,
        },
        "module_p50_ms": module_p50_ms,
    }


def _render_markdown(metrics: dict[str, Any]) -> str:
    typ = metrics["typology"]
    fvl = metrics["fraud_vs_legit"]
    rel = metrics["reliability"]
    lat = metrics["latency_seconds"]

    lines: list[str] = [
        "# SentinelAI Pipeline Evaluation Report",
        "",
        (
            "> **Scope & Disclaimer**: Evaluated exclusively on **synthetic** dataset batches (`sentinelai_dataset/`). "
            "In **heuristic mode** (`llm_enabled=False`), this report measures deterministic rule/regex fallbacks, NOT the LLM. "
            "No claim of real-world operational accuracy is made."
        ),
        "",
        f"Generated: `{metrics['generated_at']}` | Mode: `{metrics['mode']}` | Total Cases: `{metrics['total_cases']}`",
        "",
        "## 1. Dataset Ground-Truth Field Coverage",
        "",
        "| Field | Cases Present |",
        "|---|---:|",
    ]
    for field, cnt in metrics["ground_truth_coverage"].items():
        lines.append(f"| `{field}` | {cnt} |")

    lines.extend([
        "",
        f"## 2. Typology Classification (`n={typ['n']}`)",
        "",
        f"- **Overall Accuracy**: **{typ['accuracy']:.2%}**" if typ["accuracy"] is not None else "- **Overall Accuracy**: n/a",
        "",
        "| Fixed Typology Class | Support | Precision | Recall |",
        "|---|---:|---:|---:|",
    ])
    for cls in typ["classes"]:
        pc = typ["per_class"][cls]
        pr = f"{pc['precision']:.2%}" if pc["precision"] is not None else "n/a"
        rc = f"{pc['recall']:.2%}" if pc["recall"] is not None else "n/a"
        lines.append(f"| `{cls}` | {pc['support']} | {pr} | {rc} |")

    lines.extend(["", "### Typology Confusion Matrix (rows = ground truth, cols = predicted)", ""])
    header = "| GT \\ Pred | " + " | ".join(f"`{c}`" for c in typ["classes"]) + " |"
    sep = "|---|" + "|".join("---:" for _ in typ["classes"]) + "|"
    lines.extend([header, sep])
    for gt_c in typ["classes"]:
        row = " | ".join(str(typ["confusion_matrix"][gt_c][pr_c]) for pr_c in typ["classes"])
        lines.append(f"| `{gt_c}` | {row} |")

    lines.extend([
        "",
        "## 3. Linguistic Voice Signals",
        "",
        "| Signal Type | n | TP | FP | FN | TN | Precision | Recall |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for sig_name, sm in metrics["voice_signals"].items():
        pr = f"{sm['precision']:.2%}" if sm["precision"] is not None else "n/a"
        rc = f"{sm['recall']:.2%}" if sm["recall"] is not None else "n/a"
        lines.append(
            f"| `{sig_name}` | {sm['n']} | {sm['tp']} | {sm['fp']} | {sm['fn']} | {sm['tn']} | {pr} | {rc} |"
        )

    lines.extend([
        "",
        f"## 4. Fraud vs. Legitimate Risk Scoring (`n={fvl['n']}`: fraud={fvl['fraud_n']}, legitimate={fvl['legit_n']})",
        "",
        "| Label | n | Min | P25 | Median | P75 | Max | HIGH | MEDIUM | LOW |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for lbl in ("fraud", "legitimate"):
        ss = fvl["score_summary_by_label"][lbl]
        td = fvl["tier_distribution_by_label"][lbl]
        lines.append(
            f"| `{lbl}` | {ss['n']} | {ss['min']} | {ss['p25']} | {ss['median']} | {ss['p75']} | {ss['max']} | "
            f"{td.get('HIGH', 0)} | {td.get('MEDIUM', 0)} | {td.get('LOW', 0)} |"
        )

    cr = fvl["current_rates_75_45"]
    lines.extend([
        "",
        (
            f"- Current thresholds (HIGH≥75, MEDIUM≥45): `legit→≥MEDIUM` = **{cr['legit_to_medium_plus_rate']:.2%}**, "
            f"`legit→HIGH` = **{cr['legit_to_high_rate']:.2%}**, `fraud→LOW` = **{cr['fraud_to_low_rate']:.2%}**, "
            f"`fraud→HIGH` = **{cr['fraud_to_high_rate']:.2%}**."
        ),
        "",
        "### Threshold Sweep (`HIGH ∈ {70, 75, 80} × MEDIUM ∈ {40, 45, 50}`)",
        "",
        "| HIGH | MEDIUM | legit → ≥MEDIUM | legit → HIGH | fraud → LOW | fraud → HIGH |",
        "|---:|---:|---:|---:|---:|---:|",
    ])
    for row in metrics["threshold_sweep"]:
        lines.append(
            f"| {row['high_threshold']} | {row['medium_threshold']} | "
            f"{row['legit_to_medium_plus_rate']:.2%} | {row['legit_to_high_rate']:.2%} | "
            f"{row['fraud_to_low_rate']:.2%} | {row['fraud_to_high_rate']:.2%} |"
        )

    lines.extend([
        "",
        "## 5. Reliability, Grounding & Latency",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| `degraded` rate | {rel['degraded_count']} / {metrics['total_cases']} ({rel['degraded_rate']:.2%}) |",
        f"| `partial_analysis` rate | {rel['partial_analysis_count']} / {metrics['total_cases']} ({rel['partial_analysis_rate']:.2%}) |",
        f"| `explanation_grounding` pass rate | {rel['explanation_grounding_pass_count']} / {metrics['total_cases']} ({rel['explanation_grounding_pass_rate']:.2%}) |",
        f"| `names-a-signal` rate (`signals >= 1`) | {rel['names_a_signal_count']} / {rel['names_a_signal_n']} ({rel['names_a_signal_rate']:.2%}) |",
        f"| `names_top_signal_rate` (`contributing >= 1`) | {rel['names_top_signal_count']} / {rel['contributing_signals_n']} ({rel['names_top_signal_rate']:.2%}) |",
        f"| `top_signal_not_named` soft warning count | {rel['top_signal_not_named_count']} |",
        f"| Seconds / case (`p50` / `p95`) | {lat['p50']}s / {lat['p95']}s (total {lat['total']}s) |",
    ])
    return "\n".join(lines) + "\n"


def _run_cmd_text(cmd: list[str], timeout_s: int = 10, default: str = "unavailable") -> str:
    try:
        return subprocess.check_output(cmd, text=True, timeout=timeout_s).strip()
    except (subprocess.SubprocessError, OSError):
        return default


def _capture_hardware_info() -> dict[str, Any]:
    """Inspect local CPU, logical threads, OS, and Ollama version/ps status."""
    ollama_ver = _run_cmd_text(["ollama", "--version"], timeout_s=5, default="unknown")
    ollama_ps = _run_cmd_text(["ollama", "ps"], timeout_s=5, default="unavailable")
    cpu_name = platform.processor() or "unknown"
    ram_gb = "unknown"
    gpu_name = "unknown"
    if platform.system() == "Windows":
        ps_cmd = (
            "$c=(Get-CimInstance Win32_Processor | Select-Object -First 1); "
            "$m=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory; "
            "$g=(Get-CimInstance Win32_VideoController | Select-Object -First 1).Name; "
            "Write-Output \"$($c.Name)|$($c.NumberOfCores)|$($c.NumberOfLogicalProcessors)|$([math]::Round($m/1GB,2))GB|$g\""
        )
        out = _run_cmd_text(["powershell", "-NoProfile", "-Command", ps_cmd], timeout_s=10, default="")
        parts = out.split("|")
        if len(parts) == 5:
            cpu_name = f"{parts[0].strip()} ({parts[1]} cores / {parts[2]} threads)"
            ram_gb = parts[3].strip()
            gpu_name = parts[4].strip()
    return {
        "cpu": cpu_name,
        "logical_cpus": os.cpu_count(),
        "ram": ram_gb,
        "gpu": gpu_name,
        "os": f"{platform.system()} {platform.release()}",
        "ollama_version": ollama_ver,
        "ollama_ps": ollama_ps,
    }


def _select_stratified_sample(
    all_by_batch: dict[int, list[dict[str, Any]]],
    batches: list[int],
    sample_n: int,
    seed: int,
) -> dict[int, list[dict[str, Any]]]:
    """Select deterministic stratified sample evenly distributed across batches."""
    rng = random.Random(seed)
    selected_by_batch: dict[int, list[dict[str, Any]]] = defaultdict(list)
    if not batches:
        return selected_by_batch
    per_batch, rem = divmod(sample_n, len(batches))
    leftovers: list[tuple[int, dict[str, Any]]] = []
    for b in sorted(batches):
        pool = list(all_by_batch[b])
        rng.shuffle(pool)
        take = min(per_batch, len(pool))
        selected_by_batch[b].extend(pool[:take])
        for it in pool[take:]:
            leftovers.append((b, it))
    if rem > 0 and leftovers:
        # Round-robin remainders across batches with remaining capacity
        chosen_rem = rng.sample(leftovers, min(rem, len(leftovers)))
        for b, it in chosen_rem:
            selected_by_batch[b].append(it)
    return selected_by_batch


def _select_label_stratified_sample(
    all_by_batch: dict[int, list[dict[str, Any]]],
    batches: list[int],
    per_label: int,
    seed: int,
) -> tuple[dict[int, list[dict[str, Any]]], dict[str, int]]:
    """Deterministically sample up to per_label fraud and legitimate cases; exclude unlabelled."""
    fraud_pool: list[tuple[int, dict[str, Any]]] = []
    legit_pool: list[tuple[int, dict[str, Any]]] = []
    unlabelled_cnt = 0
    for b in sorted(batches):
        for item in all_by_batch[b]:
            is_fraud = (item.get("ground_truth") or {}).get("is_fraud")
            if is_fraud is True:
                fraud_pool.append((b, item))
            elif is_fraud is False:
                legit_pool.append((b, item))
            else:
                unlabelled_cnt += 1

    rng = random.Random(seed)
    rng.shuffle(fraud_pool)
    rng.shuffle(legit_pool)
    chosen_fraud = fraud_pool[: min(per_label, len(fraud_pool))]
    chosen_legit = legit_pool[: min(per_label, len(legit_pool))]

    selected_by_batch: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for b, item in chosen_fraud + chosen_legit:
        selected_by_batch[b].append(item)

    counts = {
        "available_fraud": len(fraud_pool),
        "available_legitimate": len(legit_pool),
        "excluded_unlabelled": unlabelled_cnt,
        "sampled_fraud": len(chosen_fraud),
        "sampled_legitimate": len(chosen_legit),
    }
    return selected_by_batch, counts


def _render_latency_markdown(report: dict[str, Any]) -> str:
    """Render docs/eval/LATENCY.md strictly from measured run JSON (tables + hardware header)."""
    hw = report["hardware"]
    target_s = report["latency_target_seconds"]
    lines = [
        "# SentinelAI Live LLM Latency & Quality Benchmark",
        "",
        f"Generated: `{report['generated_at']}` | Sample Size: `{report['sample_size']}` (`seed={report['seed']}`, batches `{','.join(str(b) for b in report['batches'])}`)",
        "",
        "> **Scope Note**: Results apply to this machine only (`sentinelai_dataset/` synthetic cases).",
        "",
        "## Hardware & Runtime Environment",
        "",
        "| Property | Value |",
        "|---|---|",
        f"| CPU | {hw['cpu']} |",
        f"| RAM | {hw['ram']} |",
        f"| GPU / Display | {hw['gpu']} |",
        f"| OS | {hw['os']} |",
        f"| Ollama Version | `{hw['ollama_version']}` |",
        f"| Target Pass Rule | `p95 <= {target_s}s` AND `first_try_valid >= 95.00%` |",
        "",
        "## Model Latency, Reliability & Quality Comparison",
        "",
        "| Config / Model | p50 (s) | p95 (s) | Max (s) | Voice p50 (ms) | Fraud p50 (ms) | Fusion p50 (ms) | Tok/s (med) | 1st-Try Valid | Retry | Fallback | Truncated | Grounding | Top Not Named | Typology Acc | Auth P / R | Urg P / R | Result |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for row in report["rows"]:
        lt = row.get("llm_telemetry") or {}
        lat = row["latency_seconds"]
        mp = row.get("module_p50_ms") or {}
        rel = row["reliability"]
        typ = row["typology"]
        vs = row["voice_signals"]
        au = vs["authority_impersonation"]
        ur = vs["urgency_fear"]
        au_pr = f"{au['precision']:.1%} / {au['recall']:.1%} (TP={au['tp']},FP={au['fp']},FN={au['fn']})" if au["precision"] is not None and au["recall"] is not None else "n/a"
        ur_pr = f"{ur['precision']:.1%} / {ur['recall']:.1%} (TP={ur['tp']},FP={ur['fp']},FN={ur['fn']})" if ur["precision"] is not None and ur["recall"] is not None else "n/a"
        typ_s = f"{typ['accuracy']:.2%} (n={typ['n']})" if typ["accuracy"] is not None else "n/a"
        if row["mode"] == "heuristic":
            tok_s = ftv_s = ret_s = fb_s = tr_s = res_s = "—"
        else:
            tok_s = str(lt.get("tokens_per_second_median", 0.0))
            ftv_s = f"{lt.get('first_try_valid_rate', 0.0):.2%}"
            ret_s = f"{lt.get('retry_rate', 0.0):.2%}"
            fb_s = f"{lt.get('fallback_rate', 0.0):.2%}"
            tr_s = f"{lt.get('truncated_rate', 0.0):.2%}"
            res_s = "**PASS**" if row.get("pass_latency_target") else "**FAIL**"
        lines.append(
            f"| `{row['label']}` | {lat['p50']} | {lat['p95']} | {lat['max']} | "
            f"{mp.get('voice_intelligence', 0.0)} | {mp.get('fraud_intelligence', 0.0)} | {mp.get('threat_fusion', 0.0)} | "
            f"{tok_s} | {ftv_s} | {ret_s} | {fb_s} | {tr_s} | "
            f"{rel['explanation_grounding_pass_rate']:.2%} | {rel['top_signal_not_named_count']} | "
            f"{typ_s} | {au_pr} | {ur_pr} | {res_s} |"
        )
    lines.append("")
    lines.extend(["## `ollama ps` Snapshot", "", "```text", *(row.get("ollama_ps_after", hw["ollama_ps"]) for row in report["rows"] if row["mode"] != "heuristic"), "```"])
    return "\n".join(lines) + "\n"


async def run_evaluation(args: argparse.Namespace) -> None:
    settings = get_settings()
    batches = _parse_batches(args.batches)
    all_by_batch: dict[int, list[dict[str, Any]]] = {
        b: read_batch_cases(b, transcript_preference=args.transcript_field)
        for b in batches
    }

    stratify_counts: dict[str, int] | None = None
    if args.stratify == "label":
        target_per_label = args.per_label if args.per_label is not None else 150
        selected_by_batch, stratify_counts = _select_label_stratified_sample(
            all_by_batch, batches, target_per_label, args.seed
        )
        print(
            "Label-stratified sampling: "
            f"available_fraud={stratify_counts['available_fraud']}, "
            f"available_legitimate={stratify_counts['available_legitimate']}, "
            f"excluded_unlabelled={stratify_counts['excluded_unlabelled']} -> "
            f"sampled fraud={stratify_counts['sampled_fraud']}, "
            f"legitimate={stratify_counts['sampled_legitimate']}",
            flush=True,
        )
    elif args.sample is not None:
        selected_by_batch = _select_stratified_sample(all_by_batch, batches, args.sample, args.seed)
    else:
        selected_by_batch = all_by_batch

    total_selected, gt_coverage = _inspect_gt_coverage(selected_by_batch)
    print(f"Dataset ground-truth fields across {total_selected} cases:")
    for k, cnt in gt_coverage.items():
        print(f"  {k}: {cnt}/{total_selected}")

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        out_dir = repo_root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")

    if args.mode == "heuristic":
        settings.llm_enabled = False
        all_records: list[dict[str, Any]] = []
        for b in sorted(selected_by_batch.keys()):
            recs = await _run_batch(b, selected_by_batch[b])
            all_records.extend(recs)
            print(f"Evaluated batch {b}: {len(recs)} cases")
        metrics = _compute_metrics(all_records, gt_coverage, "heuristic")
        json_path = out_dir / f"pipeline_heuristic_{date_tag}.json"
        json_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        md_path = out_dir / "EVALUATION.md"
        md_path.write_text(_render_markdown(metrics), encoding="utf-8")
        print(f"Saved JSON metrics: {json_path}")
        print(f"Saved markdown report: {md_path}")
        return

    # Live LLM mode benchmark (with matched heuristic baseline on identical sample)
    models = [m.strip() for m in (args.models or settings.llm_model_name).split(",") if m.strip()]
    enabled_llm_modules = _parse_llm_modules(args.llm_modules)
    prev_model = settings.llm_model_name
    prev_disable_thinking = settings.llm_disable_thinking
    prev_enabled = settings.llm_enabled
    rows: list[dict[str, Any]] = []

    try:
        # Heuristic baseline on exact same sample
        settings.llm_enabled = False
        h_records: list[dict[str, Any]] = []
        for b in sorted(selected_by_batch.keys()):
            h_records.extend(await _run_batch(b, selected_by_batch[b]))
        h_metrics = _compute_metrics(h_records, gt_coverage, "heuristic")
        h_metrics["label"] = "heuristic (matched sample)"
        rows.append(h_metrics)

        for model_tag in models:
            settings.llm_enabled = True
            settings.llm_model_name = model_tag
            settings.llm_disable_thinking = model_tag.strip().lower().startswith("qwen3")
            reset_ollama_status_cache()

            ckpt_path = _checkpoint_file_path(
                mode="llm",
                model_tag=model_tag,
                llm_modules=enabled_llm_modules,
                batches=batches,
                sample=args.sample,
                seed=args.seed,
                transcript_field=args.transcript_field,
                stratify=args.stratify,
                per_label=args.per_label,
            )
            if args.resume:
                cached = _load_checkpoint_records(ckpt_path)
                print(
                    f"[{model_tag}] Checkpoint ({ckpt_path}): resuming with {len(cached)} cached case(s)",
                    flush=True,
                )
            else:
                if ckpt_path.exists():
                    ckpt_path.unlink()
                cached = {}
                print(f"[{model_tag}] Checkpoint ({ckpt_path}): fresh run", flush=True)

            total_needed = sum(len(v) for v in selected_by_batch.values())
            if len(cached) < total_needed:
                # 1 discarded warm-up call per model
                await generate_completion(
                    prompt='Respond with valid JSON: {"ok": true}',
                    require_json=True,
                    num_predict=16,
                )

            m_records: list[dict[str, Any]] = []
            with _scoped_llm_modules(enabled_llm_modules):
                for b in sorted(selected_by_batch.keys()):
                    recs = await _run_batch(
                        b,
                        selected_by_batch[b],
                        checkpoint_path=ckpt_path,
                        cached_records=cached,
                        progress_prefix=f"[{model_tag}]",
                    )
                    m_records.extend(recs)
                    print(f"[{model_tag}] Evaluated batch {b}: {len(recs)} cases", flush=True)

            m_metrics = _compute_metrics(m_records, gt_coverage, "llm")
            m_metrics["label"] = (
                model_tag
                if enabled_llm_modules == ALL_LLM_MODULES
                else f"{model_tag} ({','.join(enabled_llm_modules)})"
            )
            m_metrics["model"] = model_tag
            m_metrics["llm_modules"] = list(enabled_llm_modules)
            lt = m_metrics["llm_telemetry"]
            lat = m_metrics["latency_seconds"]
            target_s = getattr(settings, "latency_target_seconds", 90)
            m_metrics["pass_latency_target"] = (
                lat["p95"] <= target_s and lt["first_try_valid_rate"] >= 0.95
            )
            m_metrics["pass_latency_targets"] = {
                str(t): (lat["p95"] <= t and lt["first_try_valid_rate"] >= 0.95)
                for t in (90, 120, 150)
            }
            m_metrics["ollama_ps_after"] = await asyncio.to_thread(
                _run_cmd_text, ["ollama", "ps"], 5, "unavailable"
            )
            rows.append(m_metrics)
    finally:
        settings.llm_enabled = prev_enabled
        settings.llm_model_name = prev_model
        settings.llm_disable_thinking = prev_disable_thinking
        reset_ollama_status_cache()

    hw = await asyncio.to_thread(_capture_hardware_info)
    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "sample_size": total_selected,
        "seed": args.seed,
        "batches": batches,
        "stratify": args.stratify,
        "stratify_counts": stratify_counts,
        "llm_modules": list(enabled_llm_modules),
        "latency_target_seconds": getattr(settings, "latency_target_seconds", 90),
        "hardware": hw,
        "rows": rows,
    }
    mod_prefix = (
        "pipeline_llm"
        if enabled_llm_modules == ALL_LLM_MODULES
        else f"calibration_{'_'.join(enabled_llm_modules)}"
    )
    strat_suffix = f"_strat{args.stratify}" if args.stratify != "none" else ""
    json_path = out_dir / f"{mod_prefix}{strat_suffix}_n{total_selected}_{date_tag}.json"
    if json_path.exists():
        hms_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        json_path = out_dir / f"{mod_prefix}{strat_suffix}_n{total_selected}_{hms_tag}.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not args.skip_latency_md:
        lat_md = out_dir / "LATENCY.md"
        lat_md.write_text(_render_latency_markdown(report), encoding="utf-8")
        print(f"Saved latency markdown: {lat_md}")
    print(f"Saved LLM JSON metrics: {json_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate SentinelAI pipeline against synthetic dataset.")
    parser.add_argument("--mode", choices=["heuristic", "llm"], default="heuristic")
    parser.add_argument("--models", default=None, help="Comma-separated Ollama model tags for --mode llm")
    parser.add_argument(
        "--llm-modules",
        default=None,
        help="Comma-separated subset of voice,fraud,fusion to run via LLM in --mode llm",
    )
    parser.add_argument("--batches", default="all", help="'all' or comma-separated batch numbers")
    parser.add_argument("--sample", type=int, default=None, help="Optional sample size N")
    parser.add_argument(
        "--stratify",
        choices=["none", "label"],
        default="none",
        help="Sampling stratification mode ('label' samples equally from fraud/legitimate)",
    )
    parser.add_argument(
        "--per-label",
        type=int,
        default=None,
        help="Target sample count per label when --stratify label is used",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--transcript-field",
        choices=["auto", "clean", "noisy"],
        default="auto",
        help="Eval-only transcript candidate preference",
    )
    parser.add_argument("--out", default="docs/eval/")
    parser.add_argument("--skip-latency-md", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Resume from per-case JSONL checkpoint")
    args = parser.parse_args()
    asyncio.run(run_evaluation(args))


if __name__ == "__main__":
    main()
