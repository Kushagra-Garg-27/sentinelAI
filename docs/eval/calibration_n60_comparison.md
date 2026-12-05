# Calibration Same-Sample Comparison (`n=60`, Synthetic Data)

> **Scope & Provenance**: All rows below are computed from the identical stratified `n=60` sample (`seed=42`, batches `1..12`, `--llm-modules voice,fraud`, Threat Fusion deterministic template fallback) recorded in [`calibration_voice_fraud_n60_20261205.json`](calibration_voice_fraud_n60_20261205.json). Labelled subset: `31` fraud, `14` legitimate (`15` unlabelled excluded from fraud/legitimate rates); typology `n=58`.

## Summary Comparison Table

| Metric | `heuristic (matched sample)` | `qwen2.5:3b (voice,fraud)` | `qwen3:4b (voice,fraud)` |
|---|---:|---:|---:|
| Typology accuracy (`n=58`) | 65.52% | 36.21% | 62.07% |
| `authority_impersonation` TP / FP / FN / TN | 11 / 13 / 1 / 35 | 11 / 13 / 1 / 35 | 12 / 40 / 0 / 8 |
| `authority_impersonation` Precision / Recall | 45.83% / 91.67% | 45.83% / 91.67% | 23.08% / 100.00% |
| `urgency_fear` TP / FP / FN / TN | 4 / 12 / 11 / 33 | 13 / 37 / 2 / 8 | 13 / 29 / 2 / 16 |
| `urgency_fear` Precision / Recall | 25.00% / 26.67% | 26.00% / 86.67% | 30.95% / 86.67% |
| Fraud tier distribution (HIGH / MEDIUM / LOW) | 2 / 9 / 20 | 7 / 11 / 13 | 11 / 14 / 6 |
| Legitimate tier distribution (HIGH / MEDIUM / LOW) | 0 / 4 / 10 | 0 / 5 / 9 | 2 / 3 / 9 |
| Fraud median / p25–p75 score (`n=31`) | 0.0 (0.0–48.0) | 53.0 (44.0–72.0) | 68.0 (55.0–78.0) |
| Legitimate median / p25–p75 score (`n=14`) | 22.0 (0.0–42.75) | 37.0 (0.0–61.0) | 6.5 (0.0–53.25) |
| `fraud -> LOW` rate (`75/45` thresholds) | 64.52% | 41.94% | 19.35% |
| `legit -> MEDIUM+` rate (`75/45` thresholds) | 28.57% | 35.71% | 35.71% |
| `legit -> HIGH` rate (`75/45` thresholds) | 0.00% | 0.00% | 14.29% |
| Clean latency `p50` / `p95` / `max` (s) | 0.06 / 0.12 / 0.27 | 24.83 / 40.30 / 59.52 | 49.40 / 86.93 / 132.10 |
| Timing anomalies flagged (`> 5x` median) | 0 | 0 | 2 (`SYN_CASE_000069`, `SYN_CASE_000222`) |

> **Latency Note**: Under `qwen3:4b (voice,fraud)`, two cases recorded host sleep-gap wall-clock durations (`SYN_CASE_000069`: 14,274.00 s; `SYN_CASE_000222`: 22,580.33 s), exceeding the `5x` median threshold (`248.91 s`). Both are flagged as `timing_anomaly` and excluded from latency percentiles while remaining in accuracy, signal, and tier metrics (`n=60` / `n=58`).
