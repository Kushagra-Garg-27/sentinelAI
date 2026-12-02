# SentinelAI Pipeline Evaluation Report

> **Scope & Disclaimer**: Evaluated exclusively on **synthetic** dataset batches (`sentinelai_dataset/`). In **heuristic mode** (`llm_enabled=False`), this report measures deterministic rule/regex fallbacks, NOT the LLM. No claim of real-world operational accuracy is made.

Generated: `2026-12-02 08:59:04Z` | Mode: `heuristic` | Total Cases: `1150`

## 1. Dataset Ground-Truth Field Coverage

| Field | Cases Present |
|---|---:|
| `ground_truth.signals` | 1050 |
| `ground_truth.classification_status` | 900 |
| `ground_truth.is_fraud` | 873 |
| `ground_truth.annotator_rationale` | 800 |
| `ground_truth.typology` | 582 |
| `ground_truth.epistemic_state` | 500 |
| `ground_truth.primary_typology` | 400 |
| `ground_truth.counter_evidence` | 286 |
| `ground_truth.surface_features` | 268 |
| `ground_truth.typology_confidence` | 170 |
| `ground_truth.qualitative_severity` | 165 |
| `ground_truth.typology_uncertain` | 150 |
| `ground_truth.canonical_values` | 100 |
| `ground_truth.case_category` | 100 |
| `ground_truth.epistemic_status` | 100 |
| `ground_truth.evidence_sufficiency` | 100 |
| `ground_truth.label` | 100 |
| `ground_truth.label_confidence` | 100 |
| `ground_truth.rationale` | 100 |
| `ground_truth.speaker_attribution` | 100 |
| `ground_truth.transaction_outcome` | 100 |
| `ground_truth.typology_applicable` | 100 |
| `ground_truth.behavioral_signals` | 86 |
| `ground_truth.claimed_typology` | 86 |
| `ground_truth.evidence_conflicts` | 82 |
| `ground_truth.entity_resolution` | 62 |
| `ground_truth.transaction_status` | 58 |
| `ground_truth.secondary_mechanism` | 35 |
| `ground_truth.known_limitations` | 34 |
| `ground_truth.legitimate_counter_evidence` | 14 |
| `ground_truth.suspected_typologies` | 14 |
| `ground_truth.transition` | 10 |

## 2. Typology Classification (`n=1126`)

- **Overall Accuracy**: **60.12%**

| Fixed Typology Class | Support | Precision | Recall |
|---|---:|---:|---:|
| `customs_courier_scam` | 53 | 73.08% | 71.70% |
| `digital_arrest` | 246 | 67.84% | 54.88% |
| `investment_sebi_fraud` | 38 | 100.00% | 15.79% |
| `job_fraud` | 43 | 0.00% | 0.00% |
| `legitimate` | 172 | 18.64% | 6.40% |
| `other_fraud` | 574 | 60.27% | 84.84% |

### Typology Confusion Matrix (rows = ground truth, cols = predicted)

| GT \ Pred | `customs_courier_scam` | `digital_arrest` | `investment_sebi_fraud` | `job_fraud` | `legitimate` | `other_fraud` |
|---|---:|---:|---:|---:|---:|---:|
| `customs_courier_scam` | 38 | 1 | 0 | 0 | 0 | 14 |
| `digital_arrest` | 2 | 135 | 0 | 0 | 3 | 106 |
| `investment_sebi_fraud` | 0 | 2 | 6 | 0 | 2 | 28 |
| `job_fraud` | 0 | 1 | 0 | 0 | 4 | 38 |
| `legitimate` | 6 | 20 | 0 | 0 | 11 | 135 |
| `other_fraud` | 6 | 40 | 0 | 2 | 39 | 487 |

## 3. Linguistic Voice Signals

| Signal Type | n | TP | FP | FN | TN | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| `authority_impersonation` | 1050 | 124 | 206 | 29 | 691 | 37.58% | 81.05% |
| `urgency_fear` | 1050 | 87 | 183 | 153 | 627 | 32.22% | 36.25% |

## 4. Fraud vs. Legitimate Risk Scoring (`n=873`: fraud=601, legitimate=272)

| Label | n | Min | P25 | Median | P75 | Max | HIGH | MEDIUM | LOW |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `fraud` | 601 | 0 | 0.0 | 0.0 | 44.0 | 94 | 10 | 135 | 456 |
| `legitimate` | 272 | 0 | 0.0 | 22.0 | 27.0 | 72 | 0 | 54 | 218 |

- Current thresholds (HIGH≥75, MEDIUM≥45): `legit→≥MEDIUM` = **19.85%**, `legit→HIGH` = **0.00%**, `fraud→LOW` = **75.87%**, `fraud→HIGH` = **1.66%**.

### Threshold Sweep (`HIGH ∈ {70, 75, 80} × MEDIUM ∈ {40, 45, 50}`)

| HIGH | MEDIUM | legit → ≥MEDIUM | legit → HIGH | fraud → LOW | fraud → HIGH |
|---:|---:|---:|---:|---:|---:|
| 70 | 40 | 22.79% | 0.74% | 70.05% | 2.66% |
| 70 | 45 | 19.85% | 0.74% | 75.87% | 2.66% |
| 70 | 50 | 6.25% | 0.74% | 85.36% | 2.66% |
| 75 | 40 | 22.79% | 0.00% | 70.05% | 1.66% |
| 75 | 45 | 19.85% | 0.00% | 75.87% | 1.66% |
| 75 | 50 | 6.25% | 0.00% | 85.36% | 1.66% |
| 80 | 40 | 22.79% | 0.00% | 70.05% | 1.66% |
| 80 | 45 | 19.85% | 0.00% | 75.87% | 1.66% |
| 80 | 50 | 6.25% | 0.00% | 85.36% | 1.66% |

## 5. Reliability, Grounding & Latency

| Metric | Value |
|---|---|
| `degraded` rate | 1150 / 1150 (100.00%) |
| `partial_analysis` rate | 0 / 1150 (0.00%) |
| `explanation_grounding` pass rate | 1150 / 1150 (100.00%) |
| `names-a-signal` rate (`signals >= 1`) | 869 / 1150 (75.57%) |
| Seconds / case (`p50` / `p95`) | 0.0211s / 0.0461s (total 28.38s) |
