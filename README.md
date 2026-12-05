# 🛡️ SentinelAI — Cybercrime Intelligence & Decision-Support System

> **Decision-Support Platform for Indian Cybercrime Triage & Syndicate Disruption**  
> Multimodal Ingestion • LangGraph Orchestration • Offline/Local Ollama Inference (`qwen3:4b`) • Louvain Community Syndicate Graphing

---

## 📌 Executive Overview

**SentinelAI** is an advanced operational decision-support system engineered for law enforcement agencies, cyber cells, and financial fraud response units tackling high-velocity digital fraud in India (Digital Arrest operations, Customs Courier parcels, SEBI stock trading fraud, Sextortion syndicates, and Mule UPI rings).

Rather than claiming brittle "autonomous AI decision-making", SentinelAI implements a **Human-in-the-Loop Intelligence Pipeline**:
1. **Multi-Modal Evidence Intake**: Ingests victim narratives, audio recordings (Whisper ASR), transaction data (UPI, Bank, IFSC, UTR), and screenshot evidence.
2. **LangGraph StateGraph Multi-Agent Engine**: Executes sequential pipeline nodes for Voice Intelligence, Fraud Typology Classification, Graph + Geospatial Correlation, and Threat Fusion.
3. **Local/Offline Inference**: Powered by local **Ollama** (`qwen3:4b` default with a `120s` p95 performance target — not an unconditional runtime guarantee — optimized for local CPU/16GB RAM) with transparent deterministic heuristic fallback when offline, plus `faster-whisper` (`small`, `cpu`, `int8`) for speech-to-text transcription.
4. **Interactive Analyst Dashboard**: Built in React with real-time risk gauges, interactive syndicate graph visualizations (vis-network), and a dynamic Fraud Watchlist registry.

---

## 🏛️ System Architecture

```
                                 [ Evidence Input ]
                  (Audio Call, Complaint Text, UPI/Bank Tx, Screenshots)
                                         │
                                         ▼
                            ┌────────────────────────┐
                            │   Evidence Ingestion   │
                            │   & Normalization      │
                            └───────────┬────────────┘
                                        │
             ┌──────────────────────────┼──────────────────────────┐
             ▼                          ▼                          ▼
   ┌───────────────────┐      ┌───────────────────┐      ┌───────────────────┐
   │ Voice Intelligence│      │Fraud Intelligence │      │Graph Intelligence │
   │   (Whisper ASR    │      │ (Fixed Typologies │      │  (Entity Linking, │
   │ & Linguistic LLM) │      │& Watchlist Match) │      │ Louvain Clusters) │
   └─────────┬─────────┘      └─────────┬─────────┘      └─────────┬─────────┘
             │                          │                          │
             └──────────────────────────┼──────────────────────────┘
                                        │
                                        ▼
                            ┌────────────────────────┐
                            │     Threat Fusion      │
                            │   Math Scoring Engine  │
                            │ & Grounded Explanation │
                            └───────────┬────────────┘
                                        │
                                        ▼
                            ┌────────────────────────┐
                            │  Analyst Triage Queue  │
                            │  (Human-in-the-Loop)   │
                            └───────────┬────────────┘
                                        │
                   ┌────────────────────┴────────────────────┐
                   ▼                                         ▼
         [ Confirm Fraud Target ]                 [ Reject / Dismiss ]
                   │
                   ▼
         [ Watchlist Registry & ]
         [ Re-score Graph Ring  ]
```

### Core Agents

1. **Voice Intelligence (`sentinel.agents.voice_intelligence`)**:
   - Transcribes audio evidence via Whisper (supports Indian English, Hindi, and Hinglish code-switching).
   - Extracts forensic linguistic coercion cues: `authority_impersonation` and `urgency_fear` with verbatim source quotes.
2. **Fraud Intelligence (`sentinel.agents.fraud_intelligence`)**:
   - Classifies scam typologies into a fixed taxonomy: `digital_arrest`, `customs_courier_scam`, `investment_sebi_fraud`, `sextortion`, `lottery_scam`, `job_fraud`, `legitimate`, or `other_fraud`.
   - Performs automated O(1) correlation against the active Fraud Watchlist.
3. **Graph & Geospatial Intelligence (`sentinel.agents.graph_intelligence`)**:
   - Normalizes identifiers (`phone`, `upi`, `bank_account`).
   - Discovers shared cross-case entities and builds syndicate clusters via NetworkX Louvain community detection.
   - Computes geospatial threat vectors across Indian states.
4. **Threat Fusion Engine (`sentinel.agents.threat_fusion`)**:
   - Transparent, auditable mathematical risk scoring formula (0–100 scale, HIGH/MEDIUM/LOW priority tiers).
   - Generates evidence-grounded plain-language intelligence briefings citing exact signals, quotes, and recommended containment steps.

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11–3.12 (`3.12` recommended; `requires-python = ">=3.11,<3.13"`)
- Node.js 20+ & npm (or Docker Compose for containerized PostgreSQL/backend/frontend)
- [Ollama](https://ollama.com) (for local LLM inference; optional during offline/heuristic runs)

### 1. Local LLM Setup (Ollama)
```bash
# Pull the default model for local CPU / 16GB RAM inference:
ollama pull qwen3:4b

# Start the Ollama server (default: http://localhost:11434):
ollama serve
```

### 2. Backend Setup
```bash
cd backend

# Create & activate virtual environment (requires Python 3.11 or 3.12)
# On Windows:
py -3.12 -m venv venv
.\venv\Scripts\activate
# On Linux/macOS:
# python3.12 -m venv venv
# source venv/bin/activate

# Install tested dependency constraints (include [whisper] for audio ASR, [dev] for test/lint tools)
python -m pip install -c constraints.txt -e ".[dev,whisper]"

# Copy environment template and configure required variables:
# - ENV=dev (or test | prod)
# - SECRET_KEY (required when ENV != dev; ephemeral random key generated in dev if blank)
# - SEED_ANALYST_EMAIL & SEED_ANALYST_PASSWORD (optional in dev/test to create an initial analyst)
# - ENABLE_DEMO_ENDPOINTS (defaults to true in dev, false in test/prod)
cp .env.example .env

# Apply database migrations and verify readiness (on Windows PowerShell, you can also invoke .\venv\Scripts\python.exe -m ...)
python -m alembic upgrade head
python -m sentinel.scripts.preflight --seed-demo

# Run FastAPI server
python -m uvicorn sentinel.main:app --host 127.0.0.1 --port 8000 --reload
```
API Documentation: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup
```bash
cd frontend

# Install exact locked dependencies
npm ci

# Start Vite dev server
npm run dev -- --host 127.0.0.1 --port 5173
```
Analyst Portal: `http://127.0.0.1:5173`

---

## 🔑 Analyst Account Setup

No default analyst credentials are hardcoded. To seed an initial local `analyst` user when `ENV=dev` (or `ENV=test`), set both `SEED_ANALYST_EMAIL` and `SEED_ANALYST_PASSWORD` in `backend/.env` before starting the backend (seeding is always disabled when `ENV=prod`).

---

## 🧪 Test Suite & Evaluation

Run automated unit and integration tests (supports both in-memory SQLite under `ENV=test` and PostgreSQL via `TEST_DATABASE_URL`; see [PROJECT_STATUS.md](PROJECT_STATUS.md) for current verification counts):
```bash
cd backend
ENV=test python -m pytest -q
```

Evaluation and demo artifacts (synthetic dataset `sentinelai_dataset/` and `demo_scenario.json`):
- [docs/eval/LATENCY.md](docs/eval/LATENCY.md) — Live Ollama latency & quality benchmark (`qwen2.5:3b` vs `qwen3:4b`, `n=30`)
- [docs/eval/calibration_n60_comparison.md](docs/eval/calibration_n60_comparison.md) — Same-sample `n=60` Voice+Fraud calibration comparison
- [docs/eval/fp_audit.md](docs/eval/fp_audit.md) — False-positive audit (`qwen3:4b`) & overnight stratified calibration ETA
- [docs/eval/EVALUATION.md](docs/eval/EVALUATION.md) — Heuristic-mode pipeline baseline & scope disclaimers
- [docs/eval/graph_diagnosis.md](docs/eval/graph_diagnosis.md) — Per-batch entity recall/precision & miss buckets
- [docs/eval/ring_linkability.md](docs/eval/ring_linkability.md) — Ring-linkability decomposition & control analysis
- [docs/demo/README.md](docs/demo/README.md) — Automated live `qwen3:4b` Playwright walkthrough report & screens
- [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md), [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md), & [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md)

---

## 📜 Key Project Documents

- [SentinelAI_architecture.md](SentinelAI_architecture.md) — Technical specifications, state schema, and mathematical scoring.
- [SentinelAI_PRD.md](SentinelAI_PRD.md) — Product requirements, functional scope, and threat models.
- [SentinelAI_rules.md](SentinelAI_rules.md) — Architectural governance, security constraints, and coding rules.
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — Live test, route, migration, and readiness summary.

---

## ⚖️ Ethical & Compliance Notice

SentinelAI is strictly a **decision-support platform** designed for law enforcement oversight. All AI classifications, risk scores, and entity linkages are presented as investigative intelligence and require human analyst review before legal action, bank freezing, or watchlist enrollment.
