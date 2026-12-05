"""Tests for eval_pipeline calibration helpers: label stratification and timing anomalies."""

from sentinel.scripts.eval_pipeline import (
    _checkpoint_file_path,
    _compute_metrics,
    _select_label_stratified_sample,
)


def _fake_case(cid: str, is_fraud: bool | None) -> dict:
    return {
        "case_id": cid,
        "ground_truth": {"is_fraud": is_fraud},
    }


def _fake_eval_record(
    cid: str,
    elapsed_seconds: float,
    *,
    is_fraud: bool = True,
    gt_typology: str = "digital_arrest",
    pred_typology: str = "digital_arrest",
) -> dict:
    return {
        "batch": 1,
        "case_id": cid,
        "ground_truth": {
            "is_fraud": is_fraud,
            "typology": gt_typology,
            "signals": [],
        },
        "pred_typology": pred_typology,
        "risk_score": 80 if is_fraud else 10,
        "priority_tier": "HIGH" if is_fraud else "LOW",
        "pred_signal_types": [],
        "signals": [],
        "degraded": False,
        "partial_analysis": False,
        "grounding_passed": True,
        "signal_count": 1,
        "names_a_signal": True,
        "has_contributing_signal": True,
        "names_top_signal": True,
        "top_signal_not_named": False,
        "elapsed_seconds": elapsed_seconds,
        "module_timings_ms": {},
        "llm_calls": [],
    }


def test_select_label_stratified_sample_balances_and_excludes_unlabelled():
    all_by_batch = {
        1: [_fake_case(f"F{i}", True) for i in range(6)]
        + [_fake_case(f"U{i}", None) for i in range(4)],
        2: [_fake_case(f"L{i}", False) for i in range(5)]
        + [_fake_case("U4", None)],
    }

    sel_a, counts_a = _select_label_stratified_sample(all_by_batch, [1, 2], per_label=3, seed=42)
    sel_b, counts_b = _select_label_stratified_sample(all_by_batch, [1, 2], per_label=3, seed=42)

    assert counts_a == counts_b
    assert counts_a == {
        "available_fraud": 6,
        "available_legitimate": 5,
        "excluded_unlabelled": 5,
        "sampled_fraud": 3,
        "sampled_legitimate": 3,
    }
    picked_a = [item["case_id"] for b in sorted(sel_a) for item in sel_a[b]]
    picked_b = [item["case_id"] for b in sorted(sel_b) for item in sel_b[b]]
    assert picked_a == picked_b
    assert len(picked_a) == 6
    assert all(not cid.startswith("U") for cid in picked_a)
    assert sum(1 for cid in picked_a if cid.startswith("F")) == 3
    assert sum(1 for cid in picked_a if cid.startswith("L")) == 3


def test_compute_metrics_flags_and_excludes_timing_anomalies_from_latency():
    records = [
        _fake_eval_record("C1", 10.0),
        _fake_eval_record("C2", 12.0),
        _fake_eval_record("C3", 11.0),
        _fake_eval_record("C4", 13.0),
        _fake_eval_record("C5", 10.5),
        _fake_eval_record("ANOM", 500.0, pred_typology="digital_arrest"),
    ]
    metrics = _compute_metrics(records, {"is_fraud": 6}, mode="llm")

    lat = metrics["latency_seconds"]
    assert lat["timing_anomaly_count"] == 1
    assert lat["timing_anomaly_case_ids"] == ["ANOM"]
    # Clean max should exclude the 500s outlier
    assert lat["max"] == 13.0
    assert lat["p95"] <= 13.0
    # Accuracy and total cases still include all 6 records
    assert metrics["total_cases"] == 6
    assert metrics["typology"]["n"] == 6
    assert metrics["typology"]["accuracy"] == 1.0


def test_checkpoint_path_varies_by_stratify():
    p_none = _checkpoint_file_path(
        mode="llm",
        model_tag="qwen3:4b",
        llm_modules=("voice", "fraud"),
        batches=[1, 2],
        sample=60,
        seed=42,
        transcript_field="auto",
        stratify="none",
        per_label=None,
    )
    p_label = _checkpoint_file_path(
        mode="llm",
        model_tag="qwen3:4b",
        llm_modules=("voice", "fraud"),
        batches=[1, 2],
        sample=None,
        seed=42,
        transcript_field="auto",
        stratify="label",
        per_label=150,
    )
    assert p_none != p_label
