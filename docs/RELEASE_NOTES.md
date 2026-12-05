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

- **Live Whisper Audio Scope**: Fixed PyAV `19.0.2` (`metadata_errors` kwarg removal) compatibility in [`transcriber.py`](../backend/sentinel/agents/voice_intelligence/transcriber.py) and [`test_whisper_transcriber.py`](../backend/tests/test_whisper_transcriber.py). With `Systran/faster-whisper-small` `model.bin` cached on host, `test_whisper_transcriber.py` passed (`4 passed, 0 skipped` in `9.12s`, English Windows TTS WAV end-to-end); Hindi/Hinglish real-audio benchmarking remains deferred (`backend/tests/fixtures/user_audio/` is `.gitignore`d with `0` tracked files).
- **Tier Thresholds (`75 / 45`)**: Calibration sweep `n=60` ([`docs/eval/calibration_n60_comparison.md`](eval/calibration_n60_comparison.md)) reached `fraud=31`, `legitimate=14`, below the `>=150` per-label requirement. `HIGH >= 75` / `MEDIUM >= 45` remains unchanged until the overnight `--stratify label --per-label 150` run completes (~4.6 h on CPU laptop).
- **Dependency Reproducibility & Windows App Control**: Fresh Windows venv installs resolve unpinned dependencies (`SQLAlchemy 2.1.10` vs original `2.1.9`) whose freshly downloaded unsigned `.pyd`/`.exe` binaries can trigger Windows Application Control blocks; [`backend/constraints.txt`](../backend/constraints.txt) pins the verified 95-package stack (`-c constraints.txt`) for reproducible Docker/CI Linux builds.
- **Docker Runtime Stack (`docker compose up`)**: `docker compose config --quiet` (0 warnings) and `docker compose build backend` (`sentinel-backend:latest`, `1.77GB`) passed, and ephemeral container tests ran cleanly; full multi-service `docker compose up` deployment was not exercised to avoid colliding with host services.
- **Frontend Lint Warnings (`oxlint`)**: `npm run lint` passes with `0` errors and `24` non-blocking warnings across `34` files.
- **CPU-Only Laptop Timing Variance**: On host CPU (`AMD Ryzen 5 5625U`), two `qwen3:4b` `n=60` cases (`SYN_CASE_000069`, `SYN_CASE_000222`) hit host sleep-gap wall-clock stalls (`14,274 s` and `22,580 s`) and are filtered as `timing_anomaly`. On `n=30`, `qwen3:4b` `max = 117.93 s` sits near the `120 s` SLA (`p95 = 93.75 s`).
- **Synthetic Data Scope**: All evaluation and demo runs use synthetic fixtures only (`sentinelai_dataset/` and `demo_scenario.json`); no real PII or live law-enforcement streams are integrated.

---

## 5. Verification Summary & Commands

- **GitHub Actions (`SentinelAI CI #21`, commit `6788096`)**: **Success** (`3m 24s` total) — `Backend Migrations & Tests`: Passed (`3m 21s`); `Frontend Lint & Build`: Passed (`21s`). *(Individual job logs inaccessible from unauthenticated host CLI.)*
- **Clean-Clone Linux Container Verification (`sentinel-backend:latest`, `git archive HEAD` + `-c constraints.txt`, pre-Whisper fix)**: `ruff check .` passed (`0` errors); `pytest --collect-only -q` (`170` tests); SQLite `168 passed, 2 skipped` (`50.43s` unset, `46.74s` `LLM_ENABLED=false`); Postgres `alembic upgrade head && alembic check` clean; Postgres `169 passed, 1 skipped` (`79.09s` on `sentinelai_test`).
- **Final Host Verification (`c:\Projects\Sentinel`, post-Whisper fix)**: SQLite `169 passed, 1 skipped` (`77.88s`), PostgreSQL `170 passed` (`117.59s`), `test_whisper_transcriber.py` `4 passed, 0 skipped` (`9.12s`), `ruff check .` (`0` errors), `npm run lint` (`0` errors, `24` warnings), `npm run build` (`861ms`), `verify_modal_conformance.py` (`E2E_UI_CONFORMANCE_PASS`), `docker compose config --quiet` (`0` warnings).

```powershell
# Backend test suite (SQLite hermetic Ollama, ENV=test) -> 169 passed, 1 skipped (77.88s, 170 collected)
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
