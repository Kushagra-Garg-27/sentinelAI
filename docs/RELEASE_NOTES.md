# SentinelAI v0.1.0 (`v0.1.0-demo`) — Release Notes

> **Release Candidate Branch**: `phase5/release-prep` | **Date**: `2026-12-05` | **Scope**: Synthetic-data MVP (`sentinelai_dataset/` + `backend/sentinel/data/demo_scenario.json`); decision-support only (no live call interception, no autonomous enforcement).

---

## 1. Release Highlights

- **Decision Defaults (`qwen3:4b`, `120 s` SLA)**: Switched default `LLM_MODEL_NAME` from `qwen2.5:3b` to `qwen3:4b` and `LATENCY_TARGET_SECONDS` from `90` to `120` in [`backend/sentinel/config.py`](../backend/sentinel/config.py), `.env.example`, `.env.production.example`, and [`docker-compose.yml`](../docker-compose.yml).
- **Non-Blocking Fast Analyst Confirm Path**: `POST /cases/{case_id}/decision` commits `analyst_actions`, `watchlist_entries`, `entity.on_watchlist`, and `case.status` in Transaction 1, deterministically re-scores connected ring peers from stored signals (`0.28 s` UI confirm in Playwright walkthrough), and refreshes peer LLM explanations in background tasks (`explanation_refresh_pending` + frontend polling).
- **FR-016 Top-Signal Guarantee by Construction**: [`finalize_threat_explanation()`](../backend/sentinel/agents/threat_fusion/__init__.py) verifies that grounded Threat Fusion explanations name the top contributing signal (or entity for `entity_link`/`watchlist_match`), deterministically appending a factual sentence (`explanation_source="llm+top_signal_appended"`) when omitted.
- **Label-Stratified Calibration & Anomaly Audit**: [`eval_pipeline.py`](../backend/sentinel/scripts/eval_pipeline.py) now supports `--stratify label --per-label N`, flags `timing_anomaly` outliers (`> 5x` median duration), and backs [`docs/eval/calibration_n60_comparison.md`](eval/calibration_n60_comparison.md) and [`docs/eval/fp_audit.md`](eval/fp_audit.md).
- **Automated Live Demo Artifacts**: [`frontend/e2e/demo_walkthrough.py`](../frontend/e2e/demo_walkthrough.py) captures end-to-end `qwen3:4b` screenshots and timing reports into [`docs/demo/README.md`](demo/README.md).

---

## 2. Configuration Defaults (`sentinel.config.Settings`)

Introspected directly from `Settings.model_fields` (`backend/sentinel/config.py`):

| Setting | Default |
|---|---|
| `environment` (`ENV`) | `'dev'` |
| `database_url` | `'postgresql+asyncpg://postgres:postgres@localhost:5432/sentinelai'` |
| `database_url_sync` | `'postgresql+psycopg2://postgres:postgres@localhost:5432/sentinelai'` |
| `secret_key` | `None` (ephemeral in `dev`; required in `test`/`prod`) |
| `access_token_expire_minutes` | `480` |
| `algorithm` | `'HS256'` |
| `enable_demo_endpoints` | `None` (`True` when `dev`, `False` when `test`/`prod`) |
| `llm_enabled` | `True` |
| `ollama_base_url` | `'http://localhost:11434'` |
| `llm_model_name` | `'qwen3:4b'` |
| `llm_seed` | `42` |
| `llm_disable_thinking` | `None` (auto-enabled for `qwen3*` models) |
| `llm_timeout_seconds` | `180` |
| `llm_keep_alive` | `'30m'` |
| `llm_num_ctx` | `4096` |
| `llm_max_input_chars` | `6000` |
| `llm_num_predict_voice` | `400` |
| `llm_num_predict_typology` | `200` |
| `llm_num_predict_fusion` | `400` |
| `llm_max_concurrency` | `1` |
| `latency_target_seconds` | `120` |
| `recovery_batch_limit` | `50` |
| `whisper_model_size` | `'small'` |
| `whisper_device` | `'cpu'` |
| `whisper_compute_type` | `'int8'` |
| `whisper_local_files_only` | `False` |
| `whisper_language` | `None` |
| `graph_louvain_seed` | `42` |
| `upload_dir` | `'./uploads'` |
| `app_name` / `app_version` | `'SentinelAI'` / `'0.1.0'` |

---

## 3. Registered API Endpoints (`sentinel.main.app.openapi()['paths']`)

- **Health**: `GET /health`, `GET /health/ready`
- **Auth**: `POST /auth/login`, `GET /auth/me`
- **Cases & Analysis**: `GET /cases`, `POST /cases`, `GET /cases/{case_id}`, `POST /cases/{case_id}/analyze`, `POST /cases/{case_id}/decision`
- **Investigation Views**: `GET /cases/{case_id}/graph`, `GET /cases/{case_id}/fingerprint`, `GET /cases/{case_id}/provenance`, `GET /cases/{case_id}/playbook`, `POST /cases/{case_id}/playbook/toggle-step`, `GET /playbooks`
- **Watchlist**: `GET /watchlist`, `POST /watchlist`, `DELETE /watchlist/{entity_id}`
- **Command Center & Stats**: `GET /stats`, `GET /command-center`
- **Synthetic Demo (`ENABLE_DEMO_ENDPOINTS`)**: `GET /demo/batches`, `POST /demo/seed`, `POST /demo/seed-batch`

---

## 4. Known Limitations, Deferred & Unverified Items

- **Live Whisper Audio Scope (English TTS vs. Real Hindi/Hinglish Audio)**: Fixed PyAV `19.0.2` (`metadata_errors` kwarg removal) compatibility in [`transcriber.py`](../backend/sentinel/agents/voice_intelligence/transcriber.py) and added fallback regression coverage in [`test_whisper_transcriber.py`](../backend/tests/test_whisper_transcriber.py) (`6 passed, 0 skipped` in `11.40s` on host `Systran/faster-whisper-small`, using synthesized English Windows TTS WAV end-to-end). Real Hindi/Hinglish audio verification (`backend/tests/fixtures/user_audio/` `.gitignore`d with `0` tracked files) and containerized `/models/hf` volume pre-warming remain **DEFERRED**.
- **Tier Thresholds (`75 / 45`)**: Stratified `n=300` (`--stratify label --per-label 150 --seed 42 --resume`) calibration initialized (`4/300` checkpointed at `ckpt_llm_qwen3_4b_2310e66224ae.jsonl`); prior `n=60` sweep ([`docs/eval/calibration_n60_comparison.md`](eval/calibration_n60_comparison.md)) reached `fraud=31`, `legitimate=14`, below the `>=150` per-label requirement. `HIGH >= 75` / `MEDIUM >= 45` remains unchanged until full `300`-case completion (~3.4–4.5 h on CPU).
- **Dependency Reproducibility & Windows App Control**: Fresh Windows venv installs resolve unpinned dependencies (`SQLAlchemy 2.1.10` vs original `2.1.9`) whose freshly downloaded unsigned `.pyd`/`.exe` binaries can trigger Windows Application Control blocks; [`backend/constraints.txt`](../backend/constraints.txt) pins the verified 95-package stack (`-c constraints.txt`, `pip check` clean) for reproducible Docker/CI Linux builds.
- **Docker Compose Deployment Verification**: Added [frontend/.dockerignore](../frontend/.dockerignore) so Docker `vite build` does not copy Windows `node_modules`. Verified full Compose deployment (`postgres`, `backend`, `frontend` + host `qwen3:4b` Ollama in isolated `sentinel_step12`): migrations (`alembic upgrade head && check`), health/readiness, frontend `200`, background `analyze` (`202`), confirm (`0.090s`), peer re-score (`100 HIGH`) + async explanation finalization (`grounding=True`), and restart persistence all passed. *(Compose `ollama` container image was not pulled separately; host `qwen3:4b` Ollama was used via `host.docker.internal:11434`.)*
- **Frontend Lint Warnings (`oxlint`)**: `npm run lint` passes with `0` errors and `24` warnings across `34` files (`16` unused imports/vars/params, `1` Fast Refresh export warning, `4` async `useEffect` loader `set-state-in-effect`, `2` `preserve-manual-memoization`, `1` `Date.now()` render `purity`).
- **`120 s` Latency Performance Target**: `LATENCY_TARGET_SECONDS=120` is a benchmarked `p95` performance target on `qwen3:4b` rather than an unconditional runtime guarantee (`n=30` `p95=93.75 s`, `max=117.93 s`; two `n=60` host sleep-gap stalls `14,274 s` and `22,580 s` filtered as `timing_anomaly`).
- **Synthetic Data Scope**: All evaluation and demo runs use synthetic fixtures only (`sentinelai_dataset/` and `demo_scenario.json`); no real PII or live law-enforcement streams are integrated.

---

## 5. Verification Summary & Commands

- **GitHub Actions (`SentinelAI CI #21`, commit `6788096`)**: **Success** (`3m 24s` total) — `Backend Migrations & Tests`: Passed (`3m 21s`); `Frontend Lint & Build`: Passed (`21s`). *(Individual job logs inaccessible from unauthenticated host CLI.)*
- **Clean-Clone Linux Container Verification (`sentinel-verify-backend:step12`, `0630a66` + `constraints.txt`, `pip check` clean)**: `pip check`: `No broken requirements found.`; `ruff check .` (`0` errors); `pytest --collect-only -q` (`172` tests); SQLite `170 passed, 2 skipped` (`50.01s` unset, `48.48s` `LLM_ENABLED=false`); Postgres `alembic upgrade head && alembic check` clean; Postgres `171 passed, 1 skipped` (`83.88s` on `sentinelai_test`).
- **Host Verification (`c:\Projects\Sentinel`, post-Task A.5 Whisper fix)**: SQLite `171 passed, 1 skipped` (`79.08s`, `172` collected); `test_whisper_transcriber.py` `6 passed, 0 skipped` (`11.40s`); PostgreSQL `170 passed` (`117.59s`, pre-Task A.5 unit tests; container `171 passed, 1 skipped`); `ruff check .` (`0` errors); `npm run lint` (`0` errors, `24` warnings); `npm run build` (`861ms`); `verify_modal_conformance.py` (`E2E_UI_CONFORMANCE_PASS`); `docker compose config --quiet` (`0` warnings); Compose E2E (`TASK_B_COMPOSE_E2E_PASS`).

```powershell
# Backend test suite (SQLite hermetic Ollama, ENV=test) -> 171 passed, 1 skipped (79.08s, 172 collected)
cd backend
$env:ENV='test'
.\venv\Scripts\python.exe -m pytest -q

# Backend test suite + Alembic clean migration check (PostgreSQL 16) -> 170 passed (117.59s); alembic check clean
$env:TEST_DATABASE_URL='postgresql+asyncpg://postgres:postgres@localhost:5432/sentinelai_test'
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m alembic check

# Backend lint & Docker Compose validation -> All checks passed! (0 errors)
.\venv\Scripts\python.exe -m ruff check .
cd ..
docker compose config --quiet

# Frontend lint, build & Playwright conformance / live demo walkthrough
cd frontend
npm run lint
npm run build
cd ..
py -3.12 frontend/e2e/verify_modal_conformance.py
py -3.12 frontend/e2e/demo_walkthrough.py
```
