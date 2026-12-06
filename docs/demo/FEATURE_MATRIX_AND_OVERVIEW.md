# SentinelAI — Feature Verification Matrix, Academic Overview & Fallback Plan

---

## 1. Feature Verification Matrix (Verified Post-Final-Edits)

| Screen / Feature | Route / Endpoint | Status | Screenshot Evidence | Observed Scope & Honest Limitations |
|---|---|---:|---|---|
| **Analyst Authentication** | `/login`, `POST /auth/login` | **PASS** | `01_login.png` | Real JWT sign-in (`localStorage`), unauthenticated route guard redirects to `/login`. Credentials stay strictly in `backend/.env`. |
| **Investigation Overview** | `/`, `GET /stats`, `GET /command-center`, `GET /cases` | **PASS** | `02_overview.png`, `resp2_390_home.png` | Live KPI totals, Risk Tier bar (`HIGH >= 75`, `MEDIUM >= 45`, `LOW < 45`), recent complaints & `Needs Attention` backlog. |
| **Complaints Queue** | `/queue`, `GET /cases` | **PASS** | `03_complaints.png`, `resp2_1024_queue.png` | Real search filter (`q`), Risk / Analysis / Review filters, `Degraded: heuristic fallback` pill, pagination (`15/page`), both `Open` page and `Inspect` modal. |
| **Multimodal Complaint Intake** | `/intake`, `POST /cases` | **PASS** | `04_new_complaint.png` | Structured complaint + telemetry JSON + `.wav`/`.png` upload + client validation + `HTTP 200` duplicate audio/UTR merge guard; navigates cleanly to `/cases/:id`. |
| **Pre- & During-Analysis Case View** | `/cases/:id`, `POST /cases/:id/analyze?background=true` | **PASS** | `05_case_before_analysis.png`, `06_case_during_analysis.png` | Explicit `Start Analysis` trigger, background execution, live `3s` stage polling without freezing UI (`Processing...` timer). |
| **Protected Evidence Media Serving** | `GET /cases/{id}/evidence/{audio\|screenshot}` | **PASS** | `07_case_completed_report.png`, `07b_case_findings.png` | Auth-checked file streaming with strict upload-dir path containment (`400`/`404` checks verified in `test_evidence_download.py`). Native HTML5 `<audio>` playback & PNG preview/download work. |
| **Whisper Audio ASR + `qwen3:4b` Report** | LangGraph (`voice`, `fraud`, `entity`, `graph`, `fusion`) | **PASS** | `07_case_completed_report.png`, `07b_case_findings.png` | Verified `faster-whisper` (`small` CPU `int8`) transcript on synthetic `.wav` + `qwen3:4b` SignalCards + deterministic Score Breakdown + Playbook + Provenance. |
| **Image OCR (Tesseract)** | `backend/sentinel/services/ocr.py` | **PARTIAL** | `07_case_completed_report.png` | **Honest host limitation**: Windows host lacks `tesseract` on PATH, so host image OCR logs `tesseract_not_found` and marks `Evidence processing: Failed` while `eng+hin` OCR is supported in Docker `backend`. |
| **Syndicate Network / Graph** | `/graph`, `GET /cases/{id}/graph`, `/stats` | **PASS** | `08_entity_graph.png` | Clean interactive canvas (`react-force-graph-2d`), normalized exact entity linkage (phone/UPI/bank), auto-focus via `?caseId=...`, Node Details inspector. |
| **Human Analyst Decision & Watchlist** | `POST /cases/{id}/decision`, `/watchlist`, `/cases/{id}/watchlist` | **PASS** | `09_analyst_review.png`, `09b_watchlist_updated.png` | Two-step confirmation (`Confirm Finding` -> `Confirm Decision`), atomic `analyst_actions` audit record, watchlist enrollment, immediate peer re-score, inline removal confirmation. |
| **Legitimate Contrast Behavior** | `/cases/e9b87cd8...` | **PASS** | `10_legitimate_contrast.png` | Routine customer branch inquiry scored `0 / 100 LOW` (`Fraud Typology: Legitimate`), proving false-positive restraint on benign inputs. |
| **Responsive Layout & Error UX** | `1440×900`, `1280×800`, `1024×768`, `390×844` | **PASS** | `scratch/resp2_*.png`, `scratch/err_404_case.png` | Zero horizontal overflow (`scrollWidth === innerWidth`), collapsed icon rail at `1024px`, off-canvas drawer & clean stacking at `390px`, explicit retry/back panel on 404 case. |
| **Updated Playwright E2E Conformance & Live Integration** | `frontend/e2e/verify_modal_conformance.py` | **PASS** | — | Both `E2E_MOCKED_CONFORMANCE_PASS` (Queue, CaseDetailPage, Modal, Graph, Architecture `qwen3:4b`, Sidebar, Intake redirect) and `E2E_LIVE_INTEGRATION_PASS` (isolated SQLite Uvicorn live Login -> Intake -> Start Analysis -> persistence) pass with `0` console/page errors. |

---

## 2. Concise Academic Project Explanation

### System Purpose & Scope
SentinelAI addresses post-hoc cybercrime complaint triage for high-volume financial and coercion scams (such as Digital Arrest, customs parcel extortion, and fraudulent investment schemes). It operates strictly as **analyst decision support** on synthetic scenarios and synthetic media fixtures—never performing live telephony interception or automated financial blocks.

### Hybrid Deterministic + Local LLM Architecture
1. **Multimodal Pre-Processing**: Uploaded call recordings are transcribed offline via local `faster-whisper` (`small`, CPU `int8`), and submitted complaints/telemetry undergo deterministic identifier normalization (phones, UPI IDs, bank account numbers).
2. **LangGraph Investigation Pipeline (`qwen3:4b`)**:
   - **Voice Intelligence** and **Fraud Intelligence** run structured JSON extraction using local Ollama `qwen3:4b` (temperature `0`, thinking disabled) to flag psychological manipulation cues (`authority_impersonation`, `urgency_fear`) and classify fraud typology while preserving exact verbatim quotes.
   - **Entity Extraction & Graph Intelligence** link complaints across shared normalized identifiers via Louvain community detection, without relying on probabilistic string guessing.
   - **Deterministic Threat Fusion (`scorer.py`)**: Combines extracted signals, watchlist hits, and cluster linkage using transparent additive weights into a `0–100` priority score (`HIGH >= 75`, `MEDIUM >= 45`, `LOW < 45`) and verifies that explanations cite the primary contributing signal.
3. **Human-in-the-Loop Governance**: No suspect phone, UPI handle, or account enters `watchlist_entries` without explicit analyst confirmation (`POST /cases/:id/decision`). Confirmed entities automatically boost matching connected cluster peers deterministically in `< 1s`.

### Verified Quantitative Evaluation (`n = 300`, Stratified Labels)
Measured in [`docs/eval/calibration_voice_fraud_stratlabel_n300_20261205.json`](../eval/calibration_voice_fraud_stratlabel_n300_20261205.json) on synthetic dataset (`150` fraudulent / `150` legitimate cases, seed `42`, Ryzen 5 5625U CPU, `qwen3:4b` for `voice,fraud`, `latency_target_seconds=120`):

- **Typology Accuracy**: Heuristic baseline `47.33%` vs. local `qwen3:4b` `59.00%` (`n=300`, raw JSON measurement before downstream evaluation adjustments).
- **Voice Cue Detection (vs. annotator labels)**:
  - `authority_impersonation`: Precision `14.83%`, Recall `97.22%` (`TP=35, FP=201, FN=1, TN=63`) — tuned for high recall at the cost of false positives on benign institutional inquiries.
  - `urgency_fear`: Precision `23.43%`, Recall `80.39%` (`TP=41, FP=134, FN=10, TN=115`).
- **Priority Tier Separation (`HIGH >= 75`, `MEDIUM >= 45`)**:
  - **Fraud (`n=150`)**: `HIGH=40` (`26.67%`), `MEDIUM=74`, `LOW=36` (`24.00%` missed to LOW; median score `57.0`).
  - **Legitimate (`n=150`)**: `LOW=97`, `MEDIUM=43`, `HIGH=10` (`35.33%` Medium+ false-positive rate, `6.67%` High; median score `0.0`).
- **Execution Reliability & Latency**:
  - Active LLM first-try JSON schema validity: `599 / 600` calls (`99.67%` voice, `100.0%` fraud; `0` truncations).
  - Grounding pass rate: `300 / 300` (`100%`; `0` cases omitting top signal).
  - End-to-end latency (`voice,fraud`): `p50 = 38.66s`, `p95 = 62.70s`, `max = 77.17s` (well inside the `120s` per-case CPU budget; Fusion ran deterministically in `<1 ms` p50).

*(Key empirical takeaway for the viva/panel: local `qwen3:4b` exhibits strong structural JSON reliability and grounding plus `+11.67` percentage points typology improvement over regex heuristics, while its primary calibration bottleneck—high `authority_impersonation` / `urgency_fear` false positives raising benign cases to `35.33%` MEDIUM+—motivates the strict requirement for human analyst review rather than automated enforcement.)*

---

## 3. Demonstration Fallback Plan (Live Viva Contingencies)

| Failure Scenario During Live Demo | Immediate Recovery Action (< 10 Seconds) | What Remains Verifiable |
|---|---|---|
| **CPU Ollama analysis runs slowly (`> 60s`)** | Keep the background run active (polling safely continues in UI) and open **previously persisted** genuine `qwen3:4b` cases (**Case A** `e2981ad2...` or **Multimodal Case** `bda0e745...`), explicitly noting they are cached persisted runs, not newly generated output. | Live background execution, signal evidence, score breakdown, graph & analyst confirmation. |
| **Ollama daemon unavailable / crashes** | Continue cleanly—backend automatically falls back to deterministic heuristic extractors & grounded templates (`Degraded: heuristic fallback` pill clearly identifies degraded mode). | Triage queue, deterministic scoring, graph clustering, watchlist review, audio playback. |
| **Duplicate WAV `HTTP 200` merge on `/intake`** | Show the existing merged case `bda0e745...` as intentional SHA-256 evidence deduplication (`ingest_or_merge_case`), or upload PNG + text without the duplicate `.wav` bytes to create a fresh unconfirmed case. | Idempotent media SHA-256 deduplication and full Case `bda0e745` Whisper transcript. |
| **Host OCR shows `Evidence processing: Failed`** | Explain candidly that Windows host lacks `tesseract.exe` on PATH (`eng+hin` OCR is packaged in Docker `backend`), and point directly to the live PNG notice preview, download link, and extracted telemetry below it. | Architectural honesty, fail-closed module diagnostics, media persistence. |
| **Postgres or Vite accidentally stopped** | Run `.\scripts\start_demo.ps1` from repository root to recover Postgres (`sentinelai-postgres`), verify Alembic + preflight, and restart Uvicorn/Vite cleanly without wiping data. | Full stack recovery without data loss (`alembic_version` & demo seed intact). |
