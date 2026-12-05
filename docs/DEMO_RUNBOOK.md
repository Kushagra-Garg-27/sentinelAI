# SentinelAI Demo Runbook

> **Scope Notice**: SentinelAI is a **post-hoc decision-support platform** demonstrated exclusively on synthetic cases (`backend/sentinel/data/demo_scenario.json` and `sentinelai_dataset/`). It performs **no live call interception** and executes **no automated enforcement or financial freezes**.

---

## 1. Prerequisites & Environment

1. Copy `backend/.env.example` to `backend/.env` and set required runtime variables:
   - `DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/sentinelai`
   - `DATABASE_URL_SYNC=postgresql+psycopg2://postgres:postgres@localhost:5432/sentinelai`
   - `SECRET_KEY` (required in `ENV=test|prod`; leave blank in `ENV=dev` only if ephemeral restart keys are acceptable)
   - `SEED_ANALYST_EMAIL` and `SEED_ANALYST_PASSWORD` (used in `dev`/`test` startup to seed the single `analyst` user if `analysts` is empty)
   - `LLM_MODEL_NAME=qwen3:4b` (default, with `LATENCY_TARGET_SECONDS=120`)
   - `WHISPER_MODEL_SIZE=small` (`WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`, `WHISPER_LOCAL_FILES_ONLY=false`)
2. Ensure Docker Desktop (or local PostgreSQL 16 + Python 3.12 + Node 20+) is running.

---

## 2. Cold Start (Docker Compose)

1. Start PostgreSQL first, apply schema migrations before starting the API container (so `init_db`'s `create_all` fallback does not pre-create tables without `alembic_version`), then start backend and frontend:
   ```powershell
   docker compose up -d --wait postgres
   docker compose run --rm backend sh -c "alembic upgrade head && alembic check"
   docker compose up -d backend frontend
   ```
   *(For live LLM explanations/classification, also start Ollama and ensure `qwen3:4b` is pulled in `ollama_data`: `docker compose up -d ollama && docker compose exec ollama ollama pull qwen3:4b`.)*
2. Verify readiness and seed the 5-case synthetic fraud-ring scenario (`demo_scenario.json`):
   ```powershell
   docker compose exec backend python -m sentinel.scripts.preflight --seed-demo
   ```
   Add `--require-llm` to enforce live Ollama inference (`5/5` demo cases complete with `degraded=false` and live LLM explanations under `qwen3:4b`).

---

## 3. Local Dev Start (Host Python + Vite)

```powershell
# Terminal 1 — Postgres (containerized) + Migrations + Preflight + Backend
# Note: use .\venv\Scripts\python.exe -m ... to avoid older global `python` and Windows App Control .exe shim blocks
docker compose up -d postgres
cd backend
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m sentinel.scripts.preflight --seed-demo
.\venv\Scripts\python.exe -m uvicorn sentinel.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 4. Walkthrough Script (Journeys 1 & 2)

1. **Authenticate (`LoginPage`)**:
   - Sign in at `http://127.0.0.1:5173` using the analyst account seeded from `SEED_ANALYST_EMAIL` / `SEED_ANALYST_PASSWORD`.
   - Point out header readiness pill (`GET /health/ready`), noting whether Ollama is active or heuristic fallback is running.
2. **Command Center (`/`) & Incident Queue (`/queue`) — Journey 1**:
   - Inspect seeded clusters in Command Center KPIs and open `/queue`.
   - Filter or select a `HIGH`-tier Digital Arrest case seeded from `demo_scenario.json` to open `CaseDetailModal`.
   - Show the **Threat Fusion Scorecard** (`risk_score` `0–100`, `HIGH >= 75 | MEDIUM >= 45 | LOW < 45`, auditable per-signal weights from `scorer.py`, and grounded explanation citing the top contributing signal).
   - Open the **Entity Graph Panel** (`GET /cases/:id/graph`) highlighting linked cases sharing the same suspect phone/UPI/bank account inside the Louvain cluster, plus signal **Provenance** (`GET /cases/:id/provenance`) and investigative **Playbook** (`GET /cases/:id/playbook`).
3. **Analyst Decision & Watchlist Feedback Loop — Journey 2**:
   - Click **Confirm Fraud** -> **Yes, Confirm Fraud** (`POST /cases/:id/decision`) to atomically record `analyst_actions` and enroll extracted suspect entities into `watchlist_entries`. Connected peer cases in the same cluster re-score deterministically from stored signals during confirmation (`< 1s` UI response), while background tasks refresh peer LLM explanations (`explanation_refresh_pending`).
   - Navigate to **Watchlist (`/watchlist`)** to confirm enrollment traceability (`confirmed_by_case_id`).
   - Open **Intake (`/intake`)** and submit a new complaint/evidence payload referencing the same watchlisted entity (`POST /cases`), demonstrating `+40` Watchlist Hit boosting and `409 Conflict` duplicate rejection if the exact same `primary_utr` or audio SHA-256 is re-uploaded.

---

## 5. Offline / Failure Recovery Procedures

- **Ollama Offline / Timed Out**: No manual intervention needed — `GET /health/ready` reports `offline_heuristic_fallback`, and the pipeline automatically runs deterministic regex/heuristic Voice & Fraud extractors plus grounded template Fusion explanations. Re-run individual cases later via **Re-Run Analysis** (`POST /cases/:id/analyze`) once Ollama is restored.
- **Whisper Model Offline Cache Missing**: Set `WHISPER_LOCAL_FILES_ONLY=true` only after warming `/models/hf` (`hf_cache` Docker volume). If an audio file cannot be transcribed, `pipeline_metadata.modules.voice_intelligence` records `asr_unavailable` cleanly while complaint/transaction analysis proceeds.
- **Interrupted Case Recovery**: On FastAPI startup (`lifespan`), `recover_incomplete_cases()` resumes pending `submitted`/`analyzing` cases up to `RECOVERY_BATCH_LIMIT`.
