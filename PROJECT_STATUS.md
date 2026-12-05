# SentinelAI — Project Status & Technical Profile

> **Snapshot Date:** 2026-12-05  
> **Workspace:** `c:\Projects\Sentinel`  
> **Branch:** `phase5/release-prep` (parent tag `phase5-step8-done` at `897433d`)  
> **Previous Snapshot:** Saved at `PROJECT_STATUS.prev.md` (untracked local backup)  
> **Historical Pre-Implementation Baseline:** [PROJECT_AUDIT.md](PROJECT_AUDIT.md)

---

## 1. Executive Summary

**SentinelAI** (`sentinel-ai` v`0.1.0`) is a single-process, on-premise **Cybercrime Intelligence & Decision-Support Platform** built with FastAPI (`backend/`), React + Vite (`frontend/`), PostgreSQL 16 (with SQLite fallback in `ENV=dev/test`), `faster-whisper`, Tesseract OCR, NetworkX/Louvain, and local Ollama LLM inference paired with deterministic heuristic fallbacks:

1. **Multimodal Evidence Ingestion & Duplicate Guard**: Accepts complaints, audio recordings (`faster-whisper` ASR), screenshots (`pytesseract` / `tesseract-ocr` `eng+hin`), and financial payloads (`transaction_data`, `primary_utr`), enforcing `409 Conflict` duplicate detection on `primary_utr` and `audio_sha256`.
2. **LangGraph Sequential Pipeline** (`backend/sentinel/orchestration/workflow.py`):  
   `START -> voice_intelligence -> fraud_intelligence -> graph_intelligence -> threat_fusion -> END`.
3. **Hermetic Structured Extraction, Grounding & FR-016 by Construction**:
   - Voice Intelligence (`signal_detector.py`) preserves schema-valid empty `[]` Ollama outputs as `([], "llm")` (`status="ok"`) without overriding with keyword fallback.
   - Threat Fusion (`explainer.py` + `finalize_threat_explanation` in `threat_fusion/__init__.py`) uses structured schema `FusionExplanationLLMResponse` (`require_json=True`, `llm_num_predict_fusion=400`) restricted to the top 5 contributing signals and allowed entities list. If a grounded LLM explanation omits the top signal label (or entity value), `finalize_threat_explanation` deterministically appends a factual summary sentence and marks `explanation_source="llm+top_signal_appended"`, guaranteeing FR-016 compliance by construction.
   - Grounding Guard (`grounding.py`) shares `UPI_REGEX` with `entity_extractor.py` and treats case/whitespace-normalized prefix/suffix substrings of known entity values as grounded.
4. **Fast Analyst Confirm Path (`9.2`)**: `POST /cases/:id/decision` commits the analyst decision and `watchlist_entries` in a single transaction, deterministically re-scores connected peer cases from stored signals in sub-second time (`0.28 s` measured in Playwright demo walkthrough), and schedules asynchronous background LLM explanation refresh (`explanation_refresh_pending` / `pollPeerRefreshes`).
5. **Auditable Scoring & Graph Rings**: Deterministic weights (`scorer.py`, `HIGH >= 75 | MEDIUM >= 45 | LOW < 45`) + Louvain community clustering (`GRAPH_LOUVAIN_SEED=42`).

---

## 2. Live Codebase & Runtime Defaults

- **Authorized Model & SLA Defaults (`backend/sentinel/config.py`)**:
  - `llm_model_name`: `qwen3:4b` (`latency_target_seconds`: `120`, `ollama_base_url`: `http://localhost:11434`, `llm_timeout_seconds`: `180`, `llm_max_concurrency`: `1`, `llm_num_ctx`: `4096`, `llm_num_predict_voice`: `400`, `llm_num_predict_typology`: `200`, `llm_num_predict_fusion`: `400`)
  - `whisper_model_size`: `small` (`whisper_device`: `cpu`, `whisper_compute_type`: `int8`, `whisper_local_files_only`: `False`)
  - `graph_louvain_seed`: `42`
  - `enable_demo_endpoints`: `True` in `ENV=dev`, `False` in `ENV=test|prod`
- **Test Hermeticity (`backend/tests/conftest.py`)**: Test session forces `OLLAMA_BASE_URL=http://127.0.0.1:9` (`autouse` session fixture) so live host Ollama never affects unit/integration test timing or results.
- **Alembic Migrations (`backend/alembic/versions/`)**: `001_initial_schema.py`, `002_add_pipeline_metadata.py`, `003_add_case_entity_link_role.py`, `004_duplicate_detection_columns.py`.

---

## 3. Latest Verification Results (`2026-12-05`)

| Check | Result |
|---|---|
| Backend `pytest --collect-only -q` | `170 tests collected` |
| Backend `pytest -q` (SQLite, `ENV=test`, hermetic Ollama) | `168 passed, 2 skipped` (`71.90s`, `LLM_ENABLED` unset; `53.06s`, `LLM_ENABLED=false`) |
| Backend `pytest -q` (PostgreSQL `sentinelai_test`, hermetic Ollama) | `169 passed, 1 skipped` (`114.01s`, `LLM_ENABLED` unset) |
| `alembic stamp base && alembic upgrade head && alembic check` (PostgreSQL 16 `sentinelai_test`) | Passed (`No new upgrade operations detected.`) |
| Backend `ruff check .` (from `backend/`, matching CI) | `All checks passed!` (`0` errors) |
| Frontend `npm run lint` (`oxlint`) | Passed (`0` errors, `24` warnings in `58ms` across `34` files) |
| Frontend `npm run build` (`vite build`) | Passed (`761ms`) |
| Playwright `frontend/e2e/verify_modal_conformance.py` | Passed (`E2E_UI_CONFORMANCE_PASS`) |
| Live LLM Demo Walkthrough (`frontend/e2e/demo_walkthrough.py`, `qwen3:4b`) | Passed (`confirm=0.28s`, `0` console errors, `0` page errors; `8` screenshots + `docs/demo/README.md`) |

---

## 4. Live LLM & Calibration Benchmarks

Evaluated exclusively on **synthetic** cases (`sentinelai_dataset/` + `demo_scenario.json`):

- **Full Pipeline Benchmark (`n=30`, `seed=42`, batches `3,5,6,9,11`)** ([`docs/eval/LATENCY.md`](docs/eval/LATENCY.md), [`docs/eval/pipeline_llm_n30_20261204_1721.json`](docs/eval/pipeline_llm_n30_20261204_1721.json)):
  - **`qwen3:4b` (Selected Default)**: `p50=57.85s`, `p95=93.75s`, `max=117.93s` (**PASS** at `120s`/`150s`), `100.00%` (`90/90`) 1st-try valid, `0.00%` truncated, `100.00%` (`30/30`) grounding pass, `0.00%` (`0/30`) degraded, `top_signal_not_named=0`, typology `80.00%` (`n=30`).
  - **`qwen2.5:3b` (Baseline Alternative)**: `p50=34.68s`, `p95=46.75s`, `max=56.87s`, `98.89%` (`89/90`) 1st-try valid, `0.00%` truncated, `96.67%` (`29/30`) grounding pass, `3.33%` (`1/30`) degraded, `top_signal_not_named=4`, typology `60.00%` (`n=30`).
- **Voice + Fraud Calibration Sweep (`--llm-modules voice,fraud`, `n=60`, `seed=42`, batches `all`)** ([`docs/eval/calibration_voice_fraud_n60_20261205.json`](docs/eval/calibration_voice_fraud_n60_20261205.json), [`docs/eval/calibration_n60_comparison.md`](docs/eval/calibration_n60_comparison.md)):
  - **NOT decision-grade** (`fraud_n=31`, `legit_n=14`; minimum required `>=150` per label group). Two sleep-gap timing anomalies in `qwen3:4b` (`SYN_CASE_000069`: 14,274 s; `SYN_CASE_000222`: 22,580 s) are flagged and excluded from clean latency (`p50=49.40s`, `p95=86.93s`, `max=132.10s`).
  - `fp_audit.md` ([`docs/eval/fp_audit.md`](docs/eval/fp_audit.md)) documents all `5` `legitimate >= MEDIUM` cases (`5 genuine over-flag`) and `15` `authority_impersonation` FPs (`3 label-definition mismatch`, `11 genuine over-flag`, `1 other`).
- **Heuristic Floor & Graph Baselines**: [`docs/eval/EVALUATION.md`](docs/eval/EVALUATION.md), [`docs/eval/graph_diagnosis.md`](docs/eval/graph_diagnosis.md), [`docs/eval/ring_linkability.md`](docs/eval/ring_linkability.md).

---

## 5. Pending Calibration & Deferred Items

- **Pending Tier Threshold Calibration**: Run overnight `--stratify label --per-label 150` (`300` cases = `150` fraud + `150` legitimate; estimated `~4h 38m` at clean mean `55.64 s/case` on `qwen3:4b`) before any change to `75 / 45` thresholds.
- **Deferred Live Whisper (`small`) Check**: HuggingFace cache (`Systran/faster-whisper-small`) contains metadata only (`2,665,470` bytes, no `model.bin`).
- **Operational & Release Docs**: [`docs/RELEASE_NOTES.md`](docs/RELEASE_NOTES.md), [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md), [`docs/LAUNCH_CHECKLIST.md`](docs/LAUNCH_CHECKLIST.md), [`docs/demo/README.md`](docs/demo/README.md).
