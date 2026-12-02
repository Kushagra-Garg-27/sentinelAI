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
- [ ] Ollama serving `LLM_MODEL_NAME` (`qwen2.5:3b` default) if running live LLM mode; otherwise confirm heuristic fallback expectations with `python -m sentinel.scripts.preflight`.

## 4. Automated Preflight & Test Gates
- [ ] `python -m sentinel.scripts.preflight --seed-demo` exits `0` (add `--require-llm` for live LLM gate).
- [ ] Backend `pytest -q` passes under SQLite (`ENV=test`) and PostgreSQL (`TEST_DATABASE_URL`).
- [ ] Frontend `npm run lint` and `npm run build` pass with exit code `0`.
- [ ] Playwright modal/UI conformance test (`frontend/e2e/verify_modal_conformance.py`) passes against live backend + built/served frontend.

## 5. Pending Product Decisions & Deferred Benchmarks
- [ ] Priority tier calibration (`HIGH >= 75` / `MEDIUM >= 45` / `LOW < 45`) and legitimate-cluster suppression remain **pending live LLM-mode evaluation** — do not tune against heuristic floor results ([`docs/eval/EVALUATION.md`](eval/EVALUATION.md), [`docs/eval/ring_linkability.md`](eval/ring_linkability.md)).
- [ ] Live Ollama latency benchmark (`qwen2.5:3b`) deferred until local Ollama weights are pulled on target demo hardware.
- [ ] Real user-recorded Hinglish/Hindi Whisper check deferred until non-synthetic audio fixtures are supplied (`backend/tests/fixtures/user_audio/`).

## 6. Language & Governance Audit
- [ ] All user-facing docs and UI copy use decision-support framing (no live-interception, no autonomous-enforcement, no unverified accuracy guarantees).
- [ ] Synthetic scope clearly stated across runbooks, evaluation reports, and UI demo loaders.
