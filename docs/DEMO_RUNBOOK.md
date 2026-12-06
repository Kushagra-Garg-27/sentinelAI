# SentinelAI Demo Runbook

> **Scope Notice**: SentinelAI is a **post-hoc cybercrime investigation and decision-support workbench** demonstrated exclusively on **synthetic complaints and synthetic media fixtures** (`backend/sentinel/data/demo_scenario.json`, `backend/sentinel/data/demo_evidence/`, and `sentinelai_dataset/`). It performs **no live call interception** and executes **no automated enforcement or financial freezes**.

---

## 1. Prerequisites & Environment

1. **Services required on the demo machine**:
   - **Docker Desktop** running PostgreSQL container `sentinelai-postgres` (`localhost:5432`, DB `sentinelai`)
   - **Ollama** running locally on `http://127.0.0.1:11434` with `qwen3:4b` pulled (`ollama list`)
   - **Backend Python venv**: `backend/venv/Scripts/python.exe` (Python 3.12, `faster-whisper` `small` cached in `%USERPROFILE%\.cache\huggingface\hub`, FFmpeg on PATH)
   - **Frontend Node 20+**: `frontend/node_modules` installed (`npm ci`)
2. **Configuration (`backend/.env`)**:
   - `DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/sentinelai`
   - `SECRET_KEY` set to a persistent local secret
   - `SEED_ANALYST_EMAIL` and `SEED_ANALYST_PASSWORD` configured for the demo analyst account (never commit or hardcode credentials in client source or docs)
   - `LLM_MODEL_NAME=qwen3:4b` (`LATENCY_TARGET_SECONDS=120`)
   - `WHISPER_MODEL_SIZE=small` (`WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`)
3. **Host OCR limitation & Windows Tesseract setup**:
   - Currently, `tesseract.exe` is **not installed** on the Windows host (`ocr: tesseract_not_found`, `Evidence processing: Failed` in UI). Audio playback, Whisper ASR (`small` INT8), PNG preview/download, and `qwen3:4b` reasoning all execute live. Full `eng+hin` Tesseract OCR runs natively inside the Docker `backend` image.
   - **To enable native Windows host OCR (requires Administrator approval)**:
     1. Install the official UB Mannheim 64-bit Windows build **v5.4.0.20240606** (`UB-Mannheim.TesseractOCR`):
        ```powershell
        winget install --id UB-Mannheim.TesseractOCR
        ```
        *(Or run `tesseract-ocr-w64-setup-5.4.0.20240606.exe` from GitHub `UB-Mannheim/tesseract/releases`.)*
     2. During installation, check **Additional script data -> Hindi** (or place `hin.traineddata` beside `eng.traineddata` in `C:\Program Files\Tesseract-OCR\tessdata\`) and add `C:\Program Files\Tesseract-OCR` to System `PATH`.
     3. Restart terminals and verify with:
        ```powershell
        tesseract --list-langs   # must include eng and hin
        cd backend ; .\venv\Scripts\python.exe -m sentinel.scripts.preflight
        ```

---

## 2. Pre-Presentation Checklist

Run through this 10-point check before opening the room / sharing screen:

- [ ] **Power connection**: Laptop plugged into AC power (prevents CPU thermal/power throttling on `qwen3:4b`).
- [ ] **Windows sleep settings**: Prevent mid-demo sleep/hibernation while plugged in:
  ```powershell
  powercfg /change standby-timeout-ac 0 ; powercfg /change hibernate-timeout-ac 0
  ```
- [ ] **PostgreSQL**: Container `sentinelai-postgres` healthy (`docker compose up -d --wait postgres`), schema at `004_duplicate_detection`.
- [ ] **Ollama model availability**: Ollama running on `127.0.0.1:11434` with `qwen3:4b` prewarmed (`.\scripts\start_demo.ps1 -Warm -SkipSeed`).
- [ ] **Backend & frontend readiness**: `http://127.0.0.1:8000/health/ready` returns `"status": "healthy"` (`qwen3:4b`) and `http://localhost:5173` loads cleanly.
- [ ] **Whisper model availability**: `faster-whisper` (`small`, INT8) cached locally and `ffmpeg` available on `PATH`.
- [ ] **OCR executable status**: Either `[PASS] Tesseract OCR` (`eng, hin` installed via UB-Mannheim) **or** confirm `[WARN] tesseract binary not on PATH` is understood and narrated honestly if running on unprivileged Windows host.
- [ ] **Demo analyst account**: `SEED_ANALYST_EMAIL` and `SEED_ANALYST_PASSWORD` verified in `backend/.env` (at least `1` analyst row present in `analysts`).
- [ ] **Synthetic cases present**: Stable seeded cases (`e2981ad2...`, `9e1f9fed...`, `e9b87cd8...`, `7dec928c...`, `bda0e745...`) confirmed in `Complaints` queue.
- [ ] **Browser & presentation resolution**: Chrome open at `1440×900` (`100%` zoom), signed in before screen-share, no dev-console overlay blocking panels.

---

## 3. One-Command Verification & Startup

Run from the repository root (`c:\Projects\Sentinel`):

```powershell
# Quick verification only (Postgres, Alembic, Ollama qwen3:4b, Whisper, Seeded DB):
.\scripts\start_demo.ps1 -CheckOnly -SkipSeed

# Prewarm Ollama + verify + start backend (127.0.0.1:8000) and frontend (localhost:5173):
.\scripts\start_demo.ps1 -Warm -SkipSeed
```

Canonical backend test & lint command (hermetic; safe to run while `backend/.env` is configured):

```powershell
cd backend ; .\venv\Scripts\ruff.exe check . ; .\venv\Scripts\python.exe -m pytest tests -rs -q
```

Manual two-terminal startup (if starting services directly):

```powershell
# Terminal 1 — Postgres check, Alembic, Preflight, Backend API (127.0.0.1:8000)
docker compose up -d postgres
cd backend
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m sentinel.scripts.preflight --require-llm --seed-demo
.\venv\Scripts\python.exe -m uvicorn sentinel.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend UI (localhost:5173)
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

### Pre-warm Ollama Before Walking Into the Room

On CPU-only laptops (Ryzen 5 5625U / 16 GB RAM), warming `qwen3:4b` into RAM takes ~5–10 s once so your first live complaint does not pay cold model-load latency:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:11434/api/generate" -ContentType "application/json" -Body '{"model":"qwen3:4b","prompt":"OK","stream":false}'
```

---

## 4. Verified Seeded Demo Cases (Live PostgreSQL)

| Role in Demo | Case UUID | Summary / Purpose | Tier / Score |
|---|---|---|---|
| **Case A — Digital Arrest Ring Lead** | `e2981ad2-af6c-4e3e-8035-126657b64888` | Impersonated CBI coercion + shared ring phone `9810011223` & UPI `syndicate.mule99@okhdfcbank` | `HIGH` (`100/100`), non-degraded |
| **Case B — Connected Cluster Peer** | `9e1f9fed-1222-468b-8270-5f15f816d03a` | Shares `9810011223` in cluster `c33106db` for graph linkage & watchlist boost | `HIGH` (`100/100`), non-degraded |
| **Case C — Legitimate Contrast** | `e9b87cd8-64a6-4140-93ab-c82172bd8e4b` | Routine HDFC bank branch KYC / monthly statement inquiry (`legitimate` typology) | `LOW` (`0/100`), non-degraded |
| **Case D — Financial / SEBI Fraud** | `7dec928c-445e-4987-b764-661c8cb0038c` | Pre-IPO institutional block allocation scam referencing `wealth.desk04@okicici` | `MEDIUM` (`74/100`), non-degraded |
| **Multimodal Fixture Reference** | `bda0e745-47e9-4574-8802-15cb102b44e2` | Verified upload of `synthetic_digital_arrest_call.wav` + `synthetic_escrow_notice.png` (confirmed; watchlist active) | `HIGH` (`100/100`), Whisper ASR + `qwen3:4b` |
| **Verified QA Intake Case** | `924a6b63-1226-4d3e-a5d4-8cb7f33a5ea7` | Live browser walkthrough case with `synthetic_escrow_notice.png`, `qwen3:4b` analysis, graph link (`9810011223`) & confirmation | `HIGH` (`100/100`), confirmed |

### Synthetic Evidence Fixtures for Live Upload (`/intake`)

Located in `backend/sentinel/data/demo_evidence/`:
- Audio (`21s` synthesized call): `synthetic_digital_arrest_call.wav`
- Document (`960x480` notice PNG): `synthetic_escrow_notice.png`

> **Duplicate Audio / UTR Deduplication (`HTTP 200` Merge)**: Uploading `synthetic_digital_arrest_call.wav` a second time intentionally triggers backend SHA-256 deduplication (`ingest_or_merge_case`), merging into the existing case (`bda0e745...`, already confirmed) with `HTTP 200` (`duplicate=true`). To demonstrate creating a brand-new unconfirmed complaint whose **Start Analysis** button is enabled, attach only `synthetic_escrow_notice.png` + fresh identifiers/text (or use a distinct `.wav` file).

---

## 5. Recommended Presentation Route Order

1. **`/login`**: Sign in using `SEED_ANALYST_EMAIL` / `SEED_ANALYST_PASSWORD` from `backend/.env`. Highlight the architectural overview without exposing sensitive fields.
2. **`/` (Investigation Overview)**: Point out header live readiness indicator (`Backend & LLM Ready`), 4 KPIs (`Total Complaints`, `High-Risk Cases`, `Pending Review`, `Connected Cases`), Tier Distribution bar, and `Needs Attention` queue.
3. **`/queue` (Complaints)**: Demonstrate search (`q`), Risk Tier filter, Analysis Status filter (`Completed` vs `Degraded`), and Review filter.
4. **`/intake` (New Complaint)**: Fill structured incident metadata, attach `synthetic_digital_arrest_call.wav` + `synthetic_escrow_notice.png`, click **Create Complaint** -> navigates to `/cases/:id` in pre-analysis state.
5. **`/cases/:id` (Case Investigation — Analysis)**: Click **Start Analysis** (runs `POST /cases/:id/analyze?background=true`, polls every `3s`). On CPU `qwen3:4b` + Whisper `small`, allow **~45–75 seconds** while explaining the deterministic vs LLM module architecture.
6. **Inspect Completed Report**: Show embedded `<audio>` playback + Whisper transcript, image notice preview/download, SignalCards with quoted evidence & `engine: qwen3:4b`, `Why this case was prioritised`, collapsible `Score Breakdown`, and `Playbook` / `Provenance`.
7. **`/graph?caseId=<uuid>` (Network / Graph)**: Show the focused complaint node, linked synthetic phone (`98******223`) & UPI handle, shared peer cluster, and right-hand Node Details inspector.
8. **Analyst Review & Watchlist Feedback**: On an unconfirmed `HIGH` case (e.g. Case A `e2981ad2...`), click **Confirm Finding** -> **Confirm Decision** (`POST /cases/:id/decision`). Navigate to **`/watchlist`** (`Fraud Watchlist`) to confirm human-approved watchlist enrollment and deterministic peer re-scoring.
9. **Legitimate Contrast (`/cases/e9b87cd8-64a6-4140-93ab-c82172bd8e4b`)**: Open Case C to prove false-positive restraint (`LOW 0/100`, `Fraud Typology: Legitimate`).
10. **`/architecture` (System Architecture)**: Close by showing live Ollama runtime model (`qwen3:4b`), LangGraph node pipeline, and normalized exact entity matching rules.

---

## 6. Offline / Failure Recovery & Shutdown

- **Ollama Unreachable or Too Slow**: The backend automatically degrades gracefully to deterministic heuristic regex Voice/Fraud extraction + template Threat Fusion (`Degraded: heuristic fallback` pill clearly visible in UI). Re-run anytime with **Retry Analysis**.
- **Duplicate Audio / UTR Merge**: If submitting `synthetic_digital_arrest_call.wav` merges (`HTTP 200`, `duplicate=true`) into confirmed Case `bda0e745...`, switch cleanly to unconfirmed **Case A** (`e2981ad2...`) or create a text+PNG intake without duplicate `.wav` bytes rather than deleting DB records mid-demo.
- **Previously Persisted Genuine Analysis Fallback (Contingency)**: If live CPU inference is too slow or Ollama stops during the session, inspect previously persisted genuine `qwen3:4b` outputs on `e2981ad2...`, `9e1f9fed...`, `7dec928c...`, `e9b87cd8...`, and `bda0e745...`, **stating clearly** that those cases hold previously run persisted results rather than newly generated real-time output.
- **Clean Shutdown After Demo**:
  - Stop frontend (`Ctrl+C` in Vite terminal) and backend (`Ctrl+C` in Uvicorn terminal).
  - Keep `sentinelai-postgres` container running or stop safely with `docker compose stop postgres` (do NOT run `docker compose down -v`, which destroys demo data).
