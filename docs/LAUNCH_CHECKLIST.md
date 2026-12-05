# SentinelAI Launch & Demo Readiness Checklist

> **Scope Reminder**: Synthetic data only (`sentinelai_dataset/` + `demo_scenario.json`). Decision-support output requires analyst review before action.

## 1. Environment & Security Configuration
- [x] `ENV` set explicitly (`dev`, `test`, or `prod`).
- [x] `SECRET_KEY` set to a strong non-placeholder secret (`ENV=test|prod` fails startup without it).
- [x] `SEED_ANALYST_EMAIL` and `SEED_ANALYST_PASSWORD` set for initial dev/test login, or analyst account already present in `analysts` table (zero hardcoded passwords).
- [x] `ENABLE_DEMO_ENDPOINTS` set as intended (`true` for interactive demo seeding in `dev`, `false` in `test`/`prod`).

## 2. Database & Schema Integrity
- [x] PostgreSQL 16 reachable and healthy (`SELECT 1` succeeds; `sentinelai_test` verified locally and in `SentinelAI CI #21`).
- [x] `alembic upgrade head` applied cleanly (`001 -> 004_duplicate_detection`).
- [x] `alembic check` exits `0` (`No new upgrade operations detected.`).

## 3. Packaging, Media & Inference Readiness
- [x] Backend image (`backend/Dockerfile`) builds with `pip install -c constraints.txt ".[whisper]"` (`sentinel-verify-backend:step12` `1.77GB`, `pip check` clean); frontend image builds cleanly with `frontend/.dockerignore`.
- [x] Container runtime includes `tesseract-ocr` (`eng`, `hin`) and `ffmpeg` (host Windows lacks `tesseract` on PATH; container includes both).
- [x] Full Docker Compose stack (`postgres`, `backend`, `frontend` built with [frontend/.dockerignore](file:///c:/Projects/Sentinel/frontend/.dockerignore) + host `qwen3:4b` Ollama in isolated verification project `sentinel_step12`) verified end-to-end: `alembic upgrade head && check`, `GET /` `200`, `GET /health/ready` `healthy`, background analysis (`202` → `62.96s`/`44.76s`), confirm (`0.090s`), peer re-score (`100 HIGH`) + async LLM explanation finalization (`grounding=True`), and container restart persistence.
- [x] Host Whisper English TTS verification passed (`pytest tests/test_whisper_transcriber.py -rs -q`: `6 passed, 0 skipped` including PyAV `19.0.2` fallback tests); Docker `/models/hf` pre-warming and real Hindi/Hinglish audio verification remain **DEFERRED**.
- [x] Ollama serving `LLM_MODEL_NAME` (`qwen3:4b` default, `LATENCY_TARGET_SECONDS=120` p95 performance target — not an unconditional runtime guarantee) verified live via `preflight --require-llm --seed-demo` and Compose E2E.

## 4. Automated Preflight & Test Gates
- [x] `python -m sentinel.scripts.preflight --require-llm --seed-demo` exits `0` (`6 PASS, 4 WARN, 0 FAIL`; `5/5` demo cases `degraded=false`).
- [x] Clean-clone Linux container verification (`sentinel-verify-backend:step12`, `0630a66` + `constraints.txt`, `pip check` clean): `172` collected, SQLite `170 passed, 2 skipped` (unset and `LLM_ENABLED=false`), Postgres `alembic upgrade head && check` clean, Postgres `171 passed, 1 skipped`.
- [x] Host Backend `pytest -q` passes under SQLite (`ENV=test`, hermetic Ollama: `171 passed, 1 skipped` in `79.08s` with Whisper `6 passed, 0 skipped`) and PostgreSQL (`TEST_DATABASE_URL`: `170 passed` pre-Task A.5; `171 passed, 1 skipped` in container; `SentinelAI CI #21` passed `3m 21s`).
- [x] Backend `ruff check .` exits `0` (verified on host, clean container, and `SentinelAI CI #21`).
- [x] Frontend `npm run lint` (`0` errors, `24` warnings audited in Step 12 Task C — no infinite-loop/crash defect) and `npm run build` (`vite build`) pass with exit code `0`.
- [x] Playwright UI conformance (`frontend/e2e/verify_modal_conformance.py` → `E2E_UI_CONFORMANCE_PASS`) and live `qwen3:4b` demo walkthrough (`frontend/e2e/demo_walkthrough.py` → `confirm=0.28s`, `0` console/page errors) pass against `vite preview`.

## 5. Pending Product Decisions & Deferred Benchmarks
- [ ] Priority tier calibration (`HIGH >= 75` / `MEDIUM >= 45` / `LOW < 45`) remains held pending completion of the resumed overnight `--stratify label --per-label 150` run (`300` cases = `150` fraud + `150` legitimate; `4/300` checkpointed at `ckpt_llm_qwen3_4b_2310e66224ae.jsonl`; prior [`docs/eval/calibration_n60_comparison.md`](eval/calibration_n60_comparison.md) had `31` fraud / `14` legitimate — not decision-grade).
- [x] Live Ollama `n=30` benchmark completed ([`docs/eval/LATENCY.md`](eval/LATENCY.md)) and model/target decision signed off: `qwen3:4b` (`LATENCY_TARGET_SECONDS=120` p95 target) selected (`p50=57.85s`, `p95=93.75s`, `100.00%` 1st-try valid, `100.00%` grounding pass, `80.00%` typology acc, `0%` truncated, `5/5` demo cases `degraded=false`).
- [ ] Real Hindi/Hinglish audio Whisper ASR verification deferred (`backend/tests/fixtures/user_audio/` absent and `.gitignore`d; host verification covers English Windows TTS WAV only).

## 6. Language & Governance Audit
- [x] User-facing docs, presentation deck, and UI copy standardized on decision-support framing (unsupported statistics and categorical overclaims removed).
- [x] Synthetic scope clearly stated across runbooks, evaluation reports, architecture docs, and UI demo loaders.
