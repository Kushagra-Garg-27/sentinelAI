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
- **Dependency Reproducibility (`backend/constraints.txt`)**: Open lower bounds in `backend/pyproject.toml` allowed clean installs on `2026-12-05` to pull `SQLAlchemy 2.1.10` (plus 14 minor/patch drifts vs the original `2.1.9` host venv), whose newly downloaded unsigned `_collections_cy.cp312-win_amd64.pyd` triggered Windows Application Control DLL blocking on the clean Windows clone. `backend/constraints.txt` pins the verified 95-package stack (`SQLAlchemy==2.1.9`, `fastapi==0.165.0`, etc.) across CI and `backend/Dockerfile`.
- **Test Hermeticity (`backend/tests/conftest.py`)**: Test session forces `OLLAMA_BASE_URL=http://127.0.0.1:9` (`autouse` session fixture) so live host Ollama never affects unit/integration test timing or results.
- **Alembic Migrations (`backend/alembic/versions/`)**: `001_initial_schema.py`, `002_add_pipeline_metadata.py`, `003_add_case_entity_link_role.py`, `004_duplicate_detection_columns.py`.

---

## 3. Latest Verification Results (`2026-12-05`)

| Check | Result |
|---|---|
| **GitHub Actions (`SentinelAI CI #21`, commit `6788096`)** | **Success** (`3m 24s` total): `Backend Migrations & Tests` **Passed** (`3m 21s`), `Frontend Lint & Build` **Passed** (`21s`). *(Individual raw job logs inaccessible from host without GitHub auth.)* |
| Clean-clone Linux Docker verification (`sentinel-verify-backend:step12`, `0630a66` + `constraints.txt`, `pip check` clean) | `pip check`: `No broken requirements found.`; `ruff check .`: `All checks passed!`; `pytest --collect-only -q`: `172 tests collected`; SQLite (`LLM_ENABLED` unset / `false`): `170 passed, 2 skipped` (`50.01s` / `48.48s`); Postgres `alembic upgrade head && check`: `No new upgrade operations detected.`; Postgres (`sentinelai_test`): `171 passed, 1 skipped` (`83.88s`). |
| Full Compose deployment verification (`sentinel_step12`: `postgres` + `backend` + `frontend` + host `qwen3:4b`) | **PASS (`TASK_B_COMPOSE_E2E_PASS`)**: `alembic upgrade head && check` clean; `Frontend HTTP 200`; `Health/Ready` `healthy` (`qwen3:4b`); background `analyze` (`202` → `62.96s`/`44.76s`); graph cluster size `2`; `confirm` (`0.090s`); peer `100 HIGH` re-scored & async LLM explanation finalized (`grounding=True`); persisted across container restarts (`c1=confirmed`, `watchlist=['step12.mule@okaxis']`). |
| Host Backend `pytest -q` (SQLite, `ENV=test`, hermetic Ollama) | `171 passed, 1 skipped` (`79.08s`, `LLM_ENABLED` unset; `172` collected; includes live `faster-whisper-small` TTS + PyAV fallback tests) |
| Host Backend `pytest -q` (PostgreSQL `sentinelai_test`, hermetic Ollama) | `170 passed` (`117.59s`, `0` skipped, pre-Task A.5 PyAV unit tests) |
| Docker Compose validation & backend build (`docker compose config --quiet` / `build`) | Config valid (`0` warnings, obsolete `version:` removed); `sentinel-verify-backend:step12` built (`1.77GB`); [frontend/.dockerignore](frontend/.dockerignore) added so Docker `vite build` succeeds cleanly. |
| Backend `ruff check .` (from `backend/`, matching CI) | `All checks passed!` (`0` errors) |
| Frontend `npm run lint` (`oxlint`) & `npm run build` | `lint`: `0` errors, `24` warnings (`58ms` orig / `0.62s` clone); `build`: `761ms` orig / `1.75s` clone |
| Playwright `frontend/e2e/verify_modal_conformance.py` | Passed (`E2E_UI_CONFORMANCE_PASS`) |
| Live LLM Demo Walkthrough (`frontend/e2e/demo_walkthrough.py`, `qwen3:4b`) | Passed (`confirm=0.28s`, `0` console errors, `0` page errors; `8` screenshots + `docs/demo/README.md`) |

---

## 4. Live LLM & Calibration Benchmarks

Evaluated exclusively on **synthetic** cases (`sentinelai_dataset/` + `demo_scenario.json`):

- **Full Pipeline Benchmark (`n=30`, `seed=42`, batches `3,5,6,9,11`)** ([`docs/eval/LATENCY.md`](docs/eval/LATENCY.md), [`docs/eval/pipeline_llm_n30_20261204_1721.json`](docs/eval/pipeline_llm_n30_20261204_1721.json)):
  - **Historical Step 8 `90s` rule vs. Step 9+ `120s` SLA**: `LATENCY.md` preserves the historical Step 8 `90s` table verbatim; Step 9.1 set `qwen3:4b` with `LATENCY_TARGET_SECONDS=120`, under which `qwen3:4b` (`p95=93.75s`, `100.00%` 1st-try valid, `100.00%` grounding pass, `80.00%` typology accuracy) passes.
  - **`qwen2.5:3b` (Baseline Alternative)**: `p50=34.68s`, `p95=46.75s`, `max=56.87s`, `98.89%` (`89/90`) 1st-try valid, `0.00%` truncated, `96.67%` (`29/30`) grounding pass, `3.33%` (`1/30`) degraded, `top_signal_not_named=4`, typology `60.00%` (`n=30`).
- **Voice + Fraud Calibration Sweep (`--llm-modules voice,fraud`, `n=60`, `seed=42`, batches `all`)** ([`docs/eval/calibration_voice_fraud_n60_20261205.json`](docs/eval/calibration_voice_fraud_n60_20261205.json), [`docs/eval/calibration_n60_comparison.md`](docs/eval/calibration_n60_comparison.md)):
  - **NOT decision-grade** (`fraud_n=31`, `legit_n=14`; minimum required `>=150` per label group). Two sleep-gap timing anomalies in `qwen3:4b` (`SYN_CASE_000069`: 14,274 s; `SYN_CASE_000222`: 22,580 s) are flagged and excluded from clean latency (`p50=49.40s`, `p95=86.93s`, `max=132.10s`).
  - `fp_audit.md` ([`docs/eval/fp_audit.md`](docs/eval/fp_audit.md)) documents all `5` `legitimate >= MEDIUM` cases (`5 genuine over-flag`) and `15` `authority_impersonation` FPs (`3 label-definition mismatch`, `11 genuine over-flag`, `1 other`).
- **Heuristic Floor & Graph Baselines**: [`docs/eval/EVALUATION.md`](docs/eval/EVALUATION.md), [`docs/eval/graph_diagnosis.md`](docs/eval/graph_diagnosis.md), [`docs/eval/ring_linkability.md`](docs/eval/ring_linkability.md).

---

## 5. Pending Calibration & Deferred Items

- **Pending Tier Threshold Calibration**: Initialized `--stratify label --per-label 150 --seed 42 --resume` (`300` cases = `150` fraud + `150` legitimate; `4/300` completed & checkpointed at `ckpt_llm_qwen3_4b_2310e66224ae.jsonl`); resume overnight (`~3.4–4.5 h`) before revisiting `75 / 45` thresholds.
- **Whisper ASR Compatibility & Scope**: Fixed PyAV `19.0.2` (`metadata_errors` kwarg removed) compatibility in `transcriber.py` (`_decode_audio_pyav_compat`) and `test_whisper_transcriber.py` (`6 passed, 0 skipped` including English Windows TTS WAV end-to-end on host `Systran/faster-whisper-small`). Real Hindi/Hinglish audio verification (`backend/tests/fixtures/user_audio/`, `.gitignore`d with `0` tracked files) and containerized `/models/hf` pre-warming remain **DEFERRED**.
- **`120 s` Latency Target Framing**: `LATENCY_TARGET_SECONDS=120` is a benchmarked `p95` performance target on `qwen3:4b` rather than an unconditional runtime guarantee (`n=30` `max=117.93s`).
- **Operational & Release Docs**: [`docs/RELEASE_NOTES.md`](docs/RELEASE_NOTES.md), [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md), [`docs/LAUNCH_CHECKLIST.md`](docs/LAUNCH_CHECKLIST.md), [`docs/demo/README.md`](docs/demo/README.md).
