# SentinelAI — Academic Presentation Script (7–10 Minutes)

**Target Duration**: ~8 minutes live walkthrough (leaving 2 minutes for Q&A)  
**Environment**: Chrome at `1440×900` (`http://localhost:5173`), backend `127.0.0.1:8000`, Ollama `qwen3:4b` pre-warmed.

---

## Minute 0:00 – 1:00 | Sign In & Problem Framing

**Screen**: `/login` -> `/` (`Investigation Overview`)

- **Action**: Sign in with the seeded analyst credentials from `backend/.env`. Pause briefly on `/login` before clicking **Sign In**, then land on `/`.
- **Talking Points**:
  - *"SentinelAI is a post-hoc cybercrime investigation and decision-support workbench built for cyber-cell analysts reviewing high-volume scam complaints—specifically Indian fraud typologies like Digital Arrest impersonation, courier parcel extortion, and investment/SEBI scams."*
  - *"Three core architectural principles guide this system: first, AI modules only extract structured evidence signals—the final 0–100 risk score is computed deterministically by rule code, never hallucinated by an LLM; second, all explanations are grounded by strict quote verification against the case text or Whisper transcript; and third, nothing enters the fraud watchlist or closes a case without explicit human analyst confirmation."*
  - Point to the header status pill (**Backend & LLM Ready**) verifying live PostgreSQL + Ollama `qwen3:4b` health.

---

## Minute 1:00 – 2:30 | Triage Overview & Complaints Queue

**Screen**: `/` (`Investigation Overview`) -> `/queue` (`Complaints`)

- **Action**: Point out the 4 KPI cards (`Total Complaints`, `High-Risk Cases`, `Pending Review`, `Connected Cases`), the horizontal Risk Tier Distribution bar, and `Needs Attention` list. Click **Complaints** in the left sidebar.
- **Talking Points**:
  - *"On the Overview, analysts immediately see active backlog metrics computed live from PostgreSQL: total complaints, high-risk triage items (threshold ≥ 75), cases awaiting human review, and multi-case fraud rings sharing normalized phone or UPI identifiers."*
  - *"In the Complaints table, we can filter by Risk Tier, Analysis Status—including cases where a fallback occurred cleanly instead of failing silently—and Analyst Review state."*
  - Demonstrate typing `"digital"` or filtering `HIGH` briefly, then click **Clear / Reset**.

---

## Minute 2:30 – 4:15 | Live Multimodal Intake & Background Analysis

**Screen**: `/intake` (`New Complaint`) -> `/cases/<new-id>` (`Case Investigation`)

- **Action**: Click **New Complaint**. Enter synthetic Digital Arrest text + identifier (`verify.demo@okaxis` or `+91 9810011223`), attach `synthetic_escrow_notice.png` (note: attaching the exact `synthetic_digital_arrest_call.wav` bytes already owned by `bda0e745...` triggers intentional `HTTP 200` deduplication merge into confirmed case `bda0e745`, so inspect `bda0e745` separately for `.wav` playback & Whisper ASR!), and click **Create Complaint**.
- **Talking Points**:
  - *"Submitting a complaint persists the evidence files and transaction telemetry cleanly and lands in a pre-analysis state so the analyst controls execution."*
  - Click **Start Analysis**. As **Intelligence Processing** stages advance (polling `/cases/:id` every `3s` while `POST /cases/:id/analyze?background=true` executes):
  - *"While Whisper (CPU small int8) transcribes the voice evidence and local `qwen3:4b` executes structured Voice Intelligence and Fraud Typology extraction in LangGraph, let's look closely at how the pipeline avoids silent failures..."*
  - *(Note: On CPU-only laptop, analysis takes ~45–75 seconds. If time is tight after ~15s, narrate the module stages cleanly or switch to pre-analyzed **Case A** `e2981ad2-af6c-4e3e-8035-126657b64888` while the background job finishes cleanly.)*

---

## Minute 4:15 – 5:45 | Inspection: Media, Signals & Deterministic Score Breakdown

**Screen**: `/cases/bda0e745-47e9-4574-8802-15cb102b44e2` (or newly completed case) & Case A `e2981ad2...`

- **Action**: Point to **Evidence** (`<audio controls>` playback + Whisper transcript + uploaded PNG notice preview), **AI Findings** cards, **Risk Assessment** horizontal bar, and click **Score Breakdown** to expand the waterfall.
- **Talking Points**:
  - *"Every finding card is auditable: it displays the signal type, `qwen3:4b` attribution, confidence, and an exact quote from the complaint or Whisper transcript."*
  - *"And notice full honesty in operational telemetry: because this Windows host does not have native Tesseract installed, `Evidence processing` honestly marks OCR unavailable on host while audio transcription and image preview/download work normally."*
  - *"Look at the collapsible Score Breakdown: exact deterministic additive weights—authority impersonation, urgency/coercion, digital arrest typology, normalized entity correlation, and watchlist match—producing `100 / 100 HIGH`."*

---

## Minute 5:45 – 7:00 | Syndicate Network Graph & Human-in-the-Loop Confirmation

**Screen**: `/graph?caseId=...` -> back to `/cases/:id` -> `/watchlist`

- **Action**: Click **View Full Graph** (or **Network / Graph** -> select Case A or `#bda0e745`). Click a connected phone node (`PHONE: 98******223`) or peer case node in the sidebar.
- **Talking Points**:
  - *"Instead of fragile fuzzy matching, SentinelAI normalizes phones (`+91`/leading zeros stripped) and UPI/bank IDs deterministically and runs Louvain community detection across cases."*
  - *"This reveals multi-complaint fraud rings targeting different victims with the same payment mule or phone number."*
- **Action**: Open an unconfirmed `HIGH` case (Case A `e2981ad2...`), click **Confirm Finding**, pause to highlight the explicit confirmation bar, then click **Confirm Decision**. Navigate to **Fraud Watchlist** (`/watchlist`).
- **Talking Points**:
  - *"Two critical safeguards happen here: first, confirmation requires explicit two-step human review; second, once confirmed, extracted entities atomically enroll onto the Fraud Watchlist and immediately trigger deterministic re-scoring on connected peer cases—updating cluster priority in under a second."*

---

## Minute 7:00 – 8:00 | Legitimate Contrast Case & System Architecture Close

**Screen**: `/cases/e9b87cd8-64a6-4140-93ab-c82172bd8e4b` -> `/architecture`

- **Action**: Open Case C (`#e9b87cd8`) directly from Complaints (`LOW 0/100`). Show `Fraud Category: Legitimate` and `0` connected cases. Then open **System Architecture**.
- **Talking Points**:
  - *"Equally important for real decision support is restraint on legitimate inquiries—this routine bank KYC and statement complaint scores `0 / 100 LOW` with `Legitimate` classification."*
  - *"On System Architecture, you can inspect our verified pipeline contract, grounded `qwen3:4b` inference setup, and calibrated evaluation metrics. I'd be glad to take questions on the scoring weights, `n=300` calibration results, or failure-recovery design."*
