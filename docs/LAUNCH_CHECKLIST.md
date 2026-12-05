# SentinelAI Launch & Demo Readiness Checklist

> **Scope Reminder**: Synthetic data only (`sentinelai_dataset/` + `demo_scenario.json`). Decision-support output requires analyst review before action.

## 1. Environment & Security Configuration
- [ ] `ENV` set explicitly (`dev`, `test`, or `prod`).
- [ ] `SECRET_KEY` set to a strong non-placeholder secret (`ENV=test|prod` fails startup without it).
- [ ] `SEED_ANALYST_EMAIL` and `SEED_ANALYST_PASSWORD` set for initial dev/test login, or analyst account already present in `analysts` table (zero hardcoded passwords).
- [ ] `ENABLE_DEMO_ENDPOINTS` set as intended (`true` for interactive demo seeding in `dev`, `false` in `test`/`prod`).

## 2. Database & Schema Integrity
- [ ] PostgreSQL 16 reachable and healthy (`SELECT 1` succeeds).
- [ ] `alembic upgrade head` applied cleanly (at `004_add_duplicate_detection_columns`).
- [ ] `alembic check` exits `0` (ORM models match migration state).

## 3. Packaging, Media & Inference Readiness
- [ ] Backend image builds with `pip install ".[whisper]"` (`faster-whisper` installed).
- [ ] Container runtime includes `tesseract-ocr` (`eng`, `hin`) and `ffmpeg`.
- [ ] `HF_HOME=/models/hf` (`hf_cache` volume) writable for Whisper weights; `WHISPER_LOCAL_FILES_ONLY` matches network policy.
- [x] Ollama serving `LLM_MODEL_NAME` (`qwen3:4b` default, `LATENCY_TARGET_SECONDS=120`) if running live LLM mode; otherwise confirm heuristic fallback expectations with `python -m sentinel.scripts.preflight`.

## 4. Automated Preflight & Test Gates
- [ ] `python -m sentinel.scripts.preflight --seed-demo` exits `0` (add `--require-llm` for live LLM gate).
- [ ] Backend `pytest -q` passes under SQLite (`ENV=test`, `OLLAMA_BASE_URL` forced hermetic) and PostgreSQL (`TEST_DATABASE_URL`).
- [ ] Backend `ruff check .` exits `0` (enforced in `.github/workflows/ci.yml`).
- [ ] Frontend `npm run lint` and `npm run build` pass with exit code `0`.
- [ ] Playwright modal/UI conformance test (`frontend/e2e/verify_modal_conformance.py`) passes against live backend + built/served frontend.

## 5. Pending Product Decisions & Deferred Benchmarks
- [ ] Priority tier calibration (`HIGH >= 75` / `MEDIUM >= 45` / `LOW < 45`) remains held pending >=150 cases per label group ([`docs/eval/calibration_voice_fraud_n60_20261205.json`](eval/calibration_voice_fraud_n60_20261205.json) reached `n=31` fraud / `n=14` legitimate — not decision-grade).
- [x] Live Ollama `n=30` benchmark completed ([`docs/eval/LATENCY.md`](eval/LATENCY.md)) and model/SLA decision signed off: `qwen3:4b` (`LATENCY_TARGET_SECONDS=120`) selected (`p50=57.85s`, `p95=93.75s`, `100.00%` 1st-try valid, `100.00%` grounding pass, `80.00%` typology acc, `0%` truncated, `5/5` demo cases `degraded=false`); [`docs/eval/calibration_n60_comparison.md`](eval/calibration_n60_comparison.md) and [`docs/eval/fp_audit.md`](eval/fp_audit.md) document `n=60` calibration and FP audit.
- [ ] Live Whisper Hinglish/Hindi ASR check deferred (`Systran/faster-whisper-small` HF cache lacks `model.bin` locally; `backend/tests/fixtures/user_audio/` absent).

## 6. Language & Governance Audit
- [ ] All user-facing docs and UI copy use decision-support framing (no live-interception, no autonomous-enforcement, no unverified accuracy guarantees).
- [ ] Synthetic scope clearly stated across runbooks, evaluation reports, and UI demo loaders.
