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
- [x] Backend image (`backend/Dockerfile`) builds with `pip install -c constraints.txt ".[whisper]"` (`faster-whisper` pinned cleanly via `backend/constraints.txt`).
- [x] Container runtime includes `tesseract-ocr` (`eng`, `hin`) and `ffmpeg` (host Windows lacks `tesseract` on PATH; container includes both).
- [x] Host Whisper cache (`Systran/faster-whisper-small`, `model.bin` present) verified on English TTS WAV upload (`pytest tests/test_whisper_transcriber.py -rs -q`: `4 passed, 0 skipped`); Docker `/models/hf` volume pre-warming & Hindi/Hinglish real-audio benchmark remain **DEFERRED**.
- [x] Ollama serving `LLM_MODEL_NAME` (`qwen3:4b` default, `LATENCY_TARGET_SECONDS=120`) verified live via `preflight --require-llm --seed-demo`.

## 4. Automated Preflight & Test Gates
- [x] `python -m sentinel.scripts.preflight --require-llm --seed-demo` exits `0` (`6 PASS, 4 WARN, 0 FAIL`; `5/5` demo cases `degraded=false`).
- [x] Backend `pytest -q` passes under SQLite (`ENV=test`, hermetic Ollama: `169 passed, 1 skipped` on host with Whisper cache) and PostgreSQL (`TEST_DATABASE_URL`: `170 passed` on host; `169 passed, 1 skipped` in container without Whisper weights; `SentinelAI CI #21` passed `3m 21s`).
- [x] Backend `ruff check .` exits `0` (verified locally and in `.github/workflows/ci.yml` / `SentinelAI CI #21`).
- [x] Frontend `npm run lint` (`0` errors, `24` warnings) and `npm run build` (`vite build`) pass with exit code `0` (verified locally and in `SentinelAI CI #21`: `21s`).
- [x] Playwright UI conformance (`frontend/e2e/verify_modal_conformance.py` → `E2E_UI_CONFORMANCE_PASS`) and live `qwen3:4b` demo walkthrough (`frontend/e2e/demo_walkthrough.py` → `confirm=0.28s`, `0` console/page errors) pass against `vite preview`.

## 5. Pending Product Decisions & Deferred Benchmarks
- [ ] Priority tier calibration (`HIGH >= 75` / `MEDIUM >= 45` / `LOW < 45`) remains held pending an overnight `>=150` per-label stratified calibration run (`--stratify label --per-label 150`; [`docs/eval/calibration_n60_comparison.md`](eval/calibration_n60_comparison.md) reached `n=31` fraud / `n=14` legitimate — not decision-grade).
- [x] Live Ollama `n=30` benchmark completed ([`docs/eval/LATENCY.md`](eval/LATENCY.md)) and model/SLA decision signed off: `qwen3:4b` (`LATENCY_TARGET_SECONDS=120`) selected (`p50=57.85s`, `p95=93.75s`, `100.00%` 1st-try valid, `100.00%` grounding pass, `80.00%` typology acc, `0%` truncated, `5/5` demo cases `degraded=false`).
- [ ] Live Hindi/Hinglish real-audio Whisper check deferred (`backend/tests/fixtures/user_audio/` absent and `.gitignore`d; English TTS WAV end-to-end passed on host `faster-whisper-small`).

## 6. Language & Governance Audit
- [x] User-facing docs, presentation deck, and UI copy standardized on decision-support framing (unsupported statistics and categorical overclaims removed).
- [x] Synthetic scope clearly stated across runbooks, evaluation reports, architecture docs, and UI demo loaders.
