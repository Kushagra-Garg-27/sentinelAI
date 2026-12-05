# SentinelAI — Architecture

Source of truth: *SentinelAI Project Audit & Optimization Report*. This document translates that audit's optimized plan into an implementation-ready technical architecture.


## 1. Purpose & Scope

This architecture covers: evidence ingestion, the four analysis/fusion modules, the fraud watchlist, the analyst dashboard and feedback loop, and the data store behind all of it.

It explicitly does not cover: live-call interception, any integration with government or telecom systems, or production-scale infrastructure. These are out of scope by design (Section 12), not by omission.

## 2. Guiding Principles

1. **Post-hoc, not live.** The system analyzes submitted evidence. It does not intercept, monitor, or gain access to an in-progress call. No telecom-level integration exists or is proposed anywhere in this architecture.
2. **Simplest sufficient design.** Every component must answer "why does this need to exist?" No component is included because it's common in similar systems.
3. **Explainability by construction.** Every analytical output carries the evidence that produced it. Nothing returns a bare score.
4. **Human-in-the-loop.** The system produces alerts and recommendations. It never takes autonomous action; every change to the fraud watchlist requires explicit analyst confirmation.
5. **Honesty about "agent."** A component is described as agentic only where it exercises genuine judgment under ambiguity. Where a component is really a deterministic pipeline, this document says so plainly, even though it keeps the established name for pitch consistency.

## 3. System Context

```mermaid
flowchart LR
    subgraph NotConnected["Exist in the real world — NOT connected to this system"]
        I4C[I4C / NCRP systems]
        Telecom[Telecom providers]
        Banks[Banks / RBI]
    end
    Analyst((Analyst)) -->|reviews, confirms, rejects| System[SentinelAI]
    Evidence[Submitted evidence: recordings, complaint text,\ntransactions, screenshots] -->|upload, not a live feed| System
    System -.->|no integration exists or is proposed| NotConnected
```

I4C's Suspect Registry, Pratibimb, and Samanvay platforms are real (EXISTING), and SentinelAI is conceptually complementary to them per the audit — but no API access, data-sharing agreement, or technical connection to them exists or is proposed here.

## 4. High-Level Architecture

A single-process modular monolith: one backend process containing four internal modules, one database, no message broker, no separate graph store.

```mermaid
flowchart TB
    subgraph Client["Frontend — React"]
        Dashboard[Analyst Dashboard]
    end
    subgraph Backend["Single backend process — FastAPI"]
        API[API layer]
        subgraph Orch["LangGraph orchestration"]
            Ingest[Ingestion and normalization]
            Voice[Voice Intelligence]
            Fraud[Fraud Intelligence]
            Graph[Graph and Geo Intelligence]
            Fusion[Threat Fusion]
        end
    end
    DB[(PostgreSQL)]

    Dashboard <--> API
    API --> Ingest
    Ingest --> Voice
    Ingest --> Fraud
    Ingest --> Graph
    Voice --> Fusion
    Fraud --> Fusion
    Graph --> Fusion
    Fusion --> DB
    API <--> DB
```

**Why not separate microservices per agent?** For a single-team build, in-process module boundaries (plain Python classes/functions, orchestrated by LangGraph) give the same separation of concerns as network-separated services, without deployment or network complexity. The module boundaries are drawn so that any module could be extracted into its own service later without a redesign — but doing that now would be complexity with no current benefit.

**Why not a message queue?** At demo scale (a handful of cases processed at a time), a simple async background task within the same FastAPI process is enough to keep the UI responsive while ASR/LLM calls run. A broker (Kafka, RabbitMQ, Celery) would add operational surface — deployment, retry/dead-letter handling — with no corresponding benefit yet.

## 5. Component Breakdown

### 5.1 Ingestion & Normalization
- **Why does this exist?** Every downstream module needs consistently-shaped input; without this stage, each module would duplicate validation and format-handling logic.
- **Why AI?** Mostly not AI — this is validation and storage code. The one AI-adjacent step is OCR on screenshot evidence, used narrowly to extract text (e.g. a UPI ID visible in a payment screenshot).
- **Why an agent?** It isn't one. Deterministic pipeline: validate → store → normalize into a `Case` row.
- **Inputs:** uploaded audio file, complaint text, transaction fields, or a screenshot image.
- **Outputs:** a `Case` row, `status = submitted`.
- **Technology:** Tesseract OCR (EXISTING open-source tool, PROPOSED for use here) — chosen to avoid a paid API dependency for a narrow extraction task.

> OCR here extracts *text*, for entity extraction. It does not attempt to verify whether a document — a fake police ID, a fake arrest warrant — is authentic or forged. That is a distinct capability, discussed but not decided (see Section 14), and is not part of this architecture.

### 5.2 Voice Intelligence
- **Why does this exist?** Call/video-call audio is the primary evidence format for digital arrest scams.
- **Why AI?** Transcribing natural, code-switched speech and detecting linguistic patterns (authority-impersonation, urgency/fear framing) isn't reliably achievable with hand-written rules alone.
- **Why an agent?** Largely isn't one, in the autonomous-reasoning sense — a deterministic two-stage pipeline (ASR → LLM/heuristic signal extractor), grouped with the other modules as "agents" for architectural consistency rather than independent decision-making.
- **Inputs:** `Case.audio_file_ref`.
- **Outputs:** `transcript`; `signals: [{type: authority_impersonation | urgency_fear, confidence, excerpt}]`.
- **Technology:** `faster-whisper` (`small`, `cpu`, `int8`, multilingual Hindi-English mode) for transcription; a prompted Ollama call (configurable via `LLM_MODEL_NAME`, default `qwen3:4b`) for signal detection, with deterministic regex heuristic fallback when Ollama is offline.

> **RESOLVED:** ships as a prompted local LLM call (default `qwen3:4b` via Ollama, originally proposed as `Qwen3-8B`) with deterministic heuristic fallback, not a trained classifier — no labeled training data exists or is planned. The model is prompted to quote the exact excerpt it flagged, feeding structured signals downstream. See Section 13 for the shared model choice.

### 5.3 Fraud Intelligence
- **Why does this exist?** Connects a case's audio/text signals to the platform's broader knowledge: known typologies and previously-confirmed fraud identifiers.
- **Why AI?** Typology classification handles cases that don't match keywords cleanly. The watchlist match itself is a plain database lookup — not AI.
- **Why an agent?** Partially. Watchlist matching is deterministic. Typology classification handles ambiguous narratives via prompted classification with deterministic heuristic fallback.
- **Inputs:** normalized `Case` + entities extracted from evidence.
- **Outputs:** `typology` signal (`typology_label`, confidence) constrained to the fixed taxonomy, plus `watchlist_match` signals if matched.
- **Technology:** a prompted Ollama call (`LLM_MODEL_NAME`, default `qwen3:4b`) constrained to a fixed taxonomy (with heuristic fallback); SQL lookup against `watchlist_entries` for exact normalized matches.

### 5.4 Graph Intelligence (includes geo enrichment)
- **Why does this exist?** Cross-case entity linking is the platform's core differentiator.
- **Why AI?** Entity extraction pulls phones, UPI handles, and bank accounts from complaint text, transcripts, OCR text, and nested `transaction_data`, normalizing Unicode decimal digits (e.g., Devanagari) and `>=9`-token spelled English digit runs into `phone` and `bank_account` candidates while recording `pipeline_metadata.modules.entity_extraction.normalized_runs`. Linking and clustering are classical graph algorithms — not model inference.
- **Inputs:** evidence text (`complaint_text`, `transcript`, `ocr_text`), `transaction_data`, and existing database entities/links.
- **Outputs:** normalized `entities` (`phone | upi | bank_account`); `case_entity_links` with role (`suspect | victim | unknown`); `ifsc_codes` stored in `pipeline_metadata` (excluded from `entities`); a `cluster_id` if the case links into a multi-case ring (`>= 2` cases); deterministic IFSC-prefix geo enrichment.
- **Technology:** regex + Unicode/word-run normalizers for extraction; NetworkX + Louvain community detection (`GRAPH_LOUVAIN_SEED`), run in-memory over SQLAlchemy rows fetched from PostgreSQL.

> **Why not a graph database?** At demo scale (dozens to low hundreds of cases), reconstructing the graph in memory from Postgres rows is fast enough and avoids a second, separately-synced datastore. Revisit only if case volume grows into the tens of thousands.

### 5.5 Threat Fusion
- **Why does this exist?** Combines Voice, Fraud, and Graph signals into one prioritized, explainable assessment.
- **Why AI?** Threat score calculation itself is 100% deterministic (`scorer.py`); the LLM synthesizes structured signals into an officer-facing narrative explanation.
- **Inputs:** structured evidence objects from Voice, Fraud, and Graph plus `transaction_data`.
- **Outputs:** `risk_score (0–100)`, `priority_tier` (`HIGH >= 75 | MEDIUM >= 45 | LOW < 45`), `explanation` (citing specific input signals, protected by a grounding guard against `get_signal_contributions()`).
- **Technology:** deterministic weighted scoring (`calculate_risk_score`) feeding a prompted Ollama call (`LLM_MODEL_NAME`, default `qwen3:4b`, `LLM_NUM_PREDICT_FUSION=400`) constrained to the top 5 structured signals with template fallback when offline.

> **Why a formula instead of a trained model for the score itself?** An auditable deterministic formula is directly verifiable from extracted signal records. The LLM only drafts explanation prose around already-computed inputs and never alters the score.

### 5.6 Fraud Watchlist (cross-cutting, not a separate module)
- **Why does this exist?** The actual proactive mechanism — a confirmed-fraud entity immediately raises the risk of any future case that touches it.
- **Why AI?** No. It's a table and a lookup query. Framing it as an AI feature would be exactly the AI-branding the audit warned against.
- **Technology:** a PostgreSQL table (`watchlist_entries`), written by the feedback loop, read by Fraud Intelligence.

### 5.7 Analyst Dashboard / API layer
- **Why does this exist?** The human-in-the-loop decision point — without it, Fusion's output never becomes an action.
- **Why AI?** None. Standard REST API and React frontend.
- **Technology:** FastAPI, React.

### 5.8 Feedback Loop
- **Why does this exist?** Closes the loop the audit identified as missing — without it, the watchlist never grows and there's no real accuracy signal.
- **Why AI?** No.
- **Mechanism:** `POST /cases/:id/decision` writes an `analyst_actions` row and, on confirm, writes/updates `watchlist_entries` in the same transaction — this atomicity is a hard requirement, not a nice-to-have.

## 6. Data Flow

```mermaid
sequenceDiagram
    participant A as Analyst
    participant UI as Dashboard
    participant API as API layer
    participant M as Voice / Fraud / Graph modules
    participant FU as Threat Fusion
    participant DB as PostgreSQL

    Note over M,DB: Evidence submitted — fully automated, no analyst yet
    M->>DB: Create Case, status = submitted
    M->>M: Extract signals, entities, links
    M->>FU: Structured evidence objects
    FU->>DB: Write risk_score, priority_tier, explanation

    Note over A,DB: Analyst review
    A->>UI: Open dashboard
    UI->>API: GET /cases
    API->>DB: Query cases
    DB-->>API: Case list
    API-->>UI: Render queue
    A->>UI: Open an alert
    UI->>API: GET /cases/:id
    API-->>UI: Explanation, evidence, linked cases
    A->>UI: Confirm or Reject
    UI->>API: POST /cases/:id/decision
    API->>DB: Write AnalystAction, and WatchlistEntry if confirmed
    DB-->>API: OK
    API-->>UI: Updated status
```

## 7. Data Model

```mermaid
erDiagram
    CASE ||--o{ CASE_ENTITY_LINK : has
    ENTITY ||--o{ CASE_ENTITY_LINK : referenced_by
    CLUSTER ||--o{ CASE : contains
    ENTITY ||--o| WATCHLIST_ENTRY : may_have
    CASE ||--o{ ANALYST_ACTION : has
    ANALYST ||--o{ ANALYST_ACTION : performs

    CASE {
        uuid id PK
        string status
        timestamp submitted_at
        text audio_file_ref
        string audio_sha256
        text screenshot_file_ref
        text transcript
        text complaint_text
        string primary_utr
        jsonb transaction_data
        jsonb signals
        int risk_score
        string priority_tier
        text explanation
        jsonb pipeline_metadata
        uuid cluster_id FK
    }
    ENTITY {
        uuid id PK
        string type
        string value
        uuid first_seen_case_id FK
        boolean on_watchlist
    }
    CASE_ENTITY_LINK {
        uuid case_id FK
        uuid entity_id FK
        string role
    }
    CLUSTER {
        uuid id PK
        timestamp created_at
    }
    WATCHLIST_ENTRY {
        uuid entity_id FK
        uuid confirmed_by_case_id FK
        timestamp added_at
    }
    ANALYST_ACTION {
        uuid id PK
        uuid case_id FK
        uuid analyst_id FK
        string action
        timestamp created_at
    }
    ANALYST {
        uuid id PK
        string name
        string email
        string role
    }
```

> Schema managed via Alembic migrations `001_initial_schema` through `004_add_duplicate_detection_columns`. Representative DDL:

```sql
CREATE TABLE analysts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'analyst'
);

CREATE TABLE clusters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    status TEXT NOT NULL DEFAULT 'submitted',       -- submitted | analyzing | ready | failed
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    audio_file_ref TEXT,
    audio_sha256 VARCHAR(64),
    screenshot_file_ref TEXT,
    transcript TEXT,
    complaint_text TEXT,
    primary_utr VARCHAR(128),
    transaction_data JSONB,
    signals JSONB NOT NULL DEFAULT '[]',
    risk_score INT,
    priority_tier TEXT,                            -- HIGH | MEDIUM | LOW
    explanation TEXT,
    pipeline_metadata JSONB,
    cluster_id UUID REFERENCES clusters(id)
);

CREATE TABLE entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    type TEXT NOT NULL,                            -- phone | upi | bank_account
    value TEXT NOT NULL,
    first_seen_case_id UUID REFERENCES cases(id),
    on_watchlist BOOLEAN NOT NULL DEFAULT false,
    UNIQUE (type, value)
);

CREATE TABLE case_entity_links (
    case_id UUID REFERENCES cases(id),
    entity_id UUID REFERENCES entities(id),
    role TEXT NOT NULL DEFAULT 'unknown',          -- suspect | victim | unknown (CHECK constrained)
    PRIMARY KEY (case_id, entity_id)
);

CREATE TABLE watchlist_entries (
    entity_id UUID PRIMARY KEY REFERENCES entities(id),
    confirmed_by_case_id UUID REFERENCES cases(id),
    added_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE analyst_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    case_id UUID REFERENCES cases(id),
    analyst_id UUID REFERENCES analysts(id),
    action TEXT NOT NULL,                          -- confirm | reject
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

> **ASSUMED:** entity `value` fields (phone/UPI/account) are stored in plaintext. This is acceptable only while all data is synthetic (current phase) — see Section 10.

## 8. API Surface

| Method | Path | Purpose | Auth |
|---|---|---|---|
| GET | `/health`, `/health/ready` | Liveness and deep DB/LLM/storage readiness checks | Public |
| POST | `/auth/login` | Obtain a JWT session token | Public |
| GET | `/auth/me` | Return authenticated analyst profile | Analyst |
| POST | `/cases` | Submit evidence (audio, text, transaction fields, screenshot); returns `409` on duplicate UTR or audio SHA-256 | Analyst |
| GET | `/cases` | List cases, sorted by priority then score, filterable by status | Analyst |
| GET | `/cases/:id` | Case detail — evidence, signals, score, explanation, `pipeline_metadata` | Analyst |
| POST | `/cases/:id/analyze` | Trigger asynchronous/re-run pipeline analysis | Analyst |
| GET | `/cases/:id/graph` | Linked cases and shared entities (`entities` / `case_entity_links`) | Analyst |
| GET | `/cases/:id/fingerprint` | Behavioral risk fingerprint across evidence dimensions | Analyst |
| GET | `/cases/:id/provenance` | Per-signal and module provenance inspection | Analyst |
| GET/POST | `/cases/:id/playbook`, `/cases/:id/playbook/toggle-step`, `/playbooks` | Guided investigator playbooks & checklist state | Analyst |
| POST | `/cases/:id/decision` | Confirm or reject an alert (`analyst_actions` + watchlist commit; deterministic peer re-score + async LLM explanation refresh) | Analyst |
| GET | `/watchlist` | List current watchlist entries | Analyst |
| POST | `/watchlist` | Manually add a watchlist entry | Analyst |
| DELETE | `/watchlist/:entity_id` | Remove a watchlist entry | Analyst |
| GET | `/stats`, `/command-center` | Aggregated KPI distributions and Command Center feed | Analyst |
| GET/POST | `/demo/batches`, `/demo/seed`, `/demo/seed-batch` | Synthetic dataset browsing & seeding (`ENABLE_DEMO_ENDPOINTS`, default `false` in `test`/`prod`) | Analyst |

## 9. Explainability & Provenance

Every module emits structured signal objects appended to `Case.signals`. Nothing produces a bare ungrounded score.

- **Voice & Fraud Signals**: Emit typed signal objects (`authority_impersonation`, `urgency_fear`, `typology`, `watchlist_match`) with source excerpts or matched entity references.
- **Deterministic Risk Score**: `scorer.py` (`calculate_risk_score`) computes a reproducible `0–100` score and tier (`HIGH >= 75`, `MEDIUM >= 45`, `LOW < 45`) directly from structured signals and transaction amount (`get_signal_contributions`).
- **Grounded Narrative & Guard**: Fusion's LLM call receives structured evidence summaries and `top_signal` context; a grounding guard (`finalize_threat_explanation` / `explanation_names_top_signal`) checks that the highest-contributing signal or entity appears in the explanation and deterministically appends a factual summary sentence (`llm+top_signal_appended`) if omitted, guaranteeing FR-016 compliance by construction.

## 10. Security & Privacy

- Transcripts and entity values (phone/UPI/account) are sensitive and are stored in plaintext in PostgreSQL during the current synthetic-data phase.

> **ASSUMED acceptable only because current-phase data is entirely synthetic.** Before any real complainant data is used, field-level encryption or tokenization for `entities.value` and `cases.transcript` is required — flagged as a Future Consideration in the PRD, not solved here.
- Access control uses single-role JWT authentication (`analyst`, bearer token) enforced across protected endpoints. Ephemeral dev `SECRET_KEY` generation is permitted only when `ENV=dev`; `ENV=test|prod` requires explicit `SECRET_KEY`.
- Raw audio, transcripts, and entity values are never exposed outside authenticated API endpoints.
- No integration with any external system creates a new data-sharing surface (Section 3, Section 12).

## 11. Deployment Architecture

Docker Compose (`docker-compose.yml`) defines four services:
- `postgres`: PostgreSQL 16 container (`postgres_data` persistent volume).
- `ollama`: Local Ollama serving container (`ollama_data` persistent volume) for `LLM_MODEL_NAME` (default `qwen3:4b`).
- `backend`: FastAPI container (`python:3.12-slim` with `.[whisper]`, `tesseract-ocr`, `tesseract-ocr-hin`, `ffmpeg`), mounting `uploads_data:/app/uploads` and `hf_cache:/models/hf`.
- `frontend`: React SPA served statically by Nginx (`./frontend/Dockerfile`).

> **ASSUMED:** a single VM or local host is sufficient for demo scale; when Ollama or Whisper weights are unavailable, deterministic fallback paths preserve core API availability without requiring external APIs.

## 12. Explicitly Not Part of This Architecture

- Live-call interception or any telecom-level integration. (Telecom-level call access EXISTS as a capability at the telecom/law-enforcement level; it is not accessed by or connected to this system.)
- Integration with I4C, NCRP, RBI, or bank systems. (These EXIST as real government/financial systems; no API access or data-sharing agreement with them exists or is proposed.)
- Production identity provider / SSO.
- Message queue or event broker.
- A dedicated graph database.
- Microservice decomposition of the four modules.
- Document/ID authenticity forensics (OCR extracts text only — Section 5.1).
- Counterfeit-currency-note detection — discussed separately in the project's development, not part of this architecture.

## 13. Technology Justification

| Technology | Used for | Why necessary | Status |
|---|---|---|---|
| `faster-whisper` (CTranslate2) | Multilingual ASR | Open-source, Hindi-English code-switch support, `int8` CPU efficiency; no paid API dependency | Implemented (`small`, `cpu`, `int8`) |
| Tesseract OCR (`eng` + `hin`) | Screenshot text extraction | Open-source, avoids a paid API for a narrow extraction task | Implemented |
| NetworkX + Louvain | Entity linking & cluster detection | Sufficient at demo scale; avoids a second, separately-synced datastore | Implemented |
| Ollama local LLM (`qwen3:4b` default) | Voice signal detection, Fraud typology, Fusion explanation | Open-weight, offline-capable, runs on consumer CPU/RAM (`LLM_MODEL_NAME`, originally scoped as `Qwen3-8B`) with deterministic heuristic fallback | Implemented |
| LangGraph | Orchestrates module execution order and state | Fits a multi-step pipeline mixing deterministic and LLM-based nodes | Implemented |
| FastAPI | Backend framework | Async support for I/O-bound ASR/LLM calls and PostgreSQL persistence | Implemented |
| React + Vite | Frontend SPA | Interactive triage workspace, entity graph, and provenance views | Implemented |
| PostgreSQL 16 (SQLite in `ENV=dev/test`) | Sole persistent datastore | One relational database for structured evidence, entity links, and audit trails | Implemented |

> **Note on evaluation artifacts:** Quantitative heuristic-mode evaluation baselines, graph recall/precision breakdowns, and ring-linkability findings live in [`docs/eval/EVALUATION.md`](docs/eval/EVALUATION.md), [`docs/eval/graph_diagnosis.md`](docs/eval/graph_diagnosis.md), and [`docs/eval/ring_linkability.md`](docs/eval/ring_linkability.md).

## 14. Assumptions, Resolved Decisions & Deferred Items

**ASSUMED**
- Demo-scale data volumes (dozens to low hundreds of cases) — this architecture needs revisiting before any production scale.
- A single unified `analyst` role covers triage, explanation review, and manual watchlist registry controls (Section 8).
- Plaintext entity storage is acceptable only because current data is synthetic (Section 10).

**RESOLVED**
- Default local LLM configured via `LLM_MODEL_NAME=qwen3:4b` via Ollama with `LATENCY_TARGET_SECONDS=120` (benchmark decision over `qwen2.5:3b` in [`docs/eval/LATENCY.md`](docs/eval/LATENCY.md); historical early specs referenced `Qwen3-8B`), paired with deterministic heuristic fallback when offline (Sections 5.2, 5.3, 5.5, 13).
- Risk scoring uses deterministic weighted contributions (`HIGH >= 75`, `MEDIUM >= 45`, `LOW < 45`) in `scorer.py`.
- Cross-case graph linking extracts entities exclusively from case evidence (`complaint_text`, `transcript`, `ocr_text`, `transaction_data`), never synthetic ground-truth metadata.

**PENDING PRODUCT DECISIONS & DEFERRED ITEMS**
- **Tier threshold review (`75` / `45`) and legitimate-case cluster suppression**: Held at `75 / 45` pending a `>=150` per-label stratified calibration run (`--stratify label --per-label 150`; see [`docs/eval/calibration_n60_comparison.md`](docs/eval/calibration_n60_comparison.md) and [`docs/eval/fp_audit.md`](docs/eval/fp_audit.md)).
- **Live Whisper real-audio benchmark**: Deferred until HF `Systran/faster-whisper-small` `model.bin` cache and `backend/tests/fixtures/user_audio/` fixtures are available locally.

## 15. Release Architecture Decisions & Known Limitations

### 15.1 Finalized Release Decisions
- **Selected Model & p95 Target (`qwen3:4b`, `120 s` target)**: Selected `qwen3:4b` (`LATENCY_TARGET_SECONDS=120` performance target — not an unconditional runtime guarantee — with `LLM_DISABLE_THINKING=true`, `LLM_NUM_PREDICT_FUSION=400`) over `qwen2.5:3b` based on same-sample `n=30` evidence ([`docs/eval/LATENCY.md`](docs/eval/LATENCY.md)): `80.00%` vs `60.00%` typology accuracy, `100.00%` vs `96.67%` grounding pass rate, `0` vs `4` top-signal omissions, `0%` output truncation, and `100.00%` (`90/90`) first-try JSON validity on CPU (`p50=57.85 s`, `p95=93.75 s`).
- **Non-Blocking Analyst Confirm Path**: `POST /cases/:id/decision` commits `analyst_actions` and `watchlist_entries` in a single transaction, immediately releases the row lock, deterministically re-scores connected ring peers from stored signals (`0.28 s` UI confirm measured in [`docs/demo/README.md`](docs/demo/README.md)), and schedules asynchronous background LLM explanation refresh (`explanation_refresh_pending`).
- **FR-016 Top-Signal Guarantee by Construction**: `finalize_threat_explanation` (`backend/sentinel/agents/threat_fusion/__init__.py`) verifies that grounded LLM explanations cite the highest-contributing signal (or entity for `entity_link`/`watchlist_match`), deterministically appending a factual sentence (`explanation_source="llm+top_signal_appended"`) when omitted.
- **Tested Dependency Reproducibility**: `backend/constraints.txt` pins the verified 95-package stack (`fastapi==0.165.0`, `sqlalchemy==2.1.9`, `alembic==1.20.1`, `faster-whisper==1.2.1`, `langgraph==1.2.25`) while keeping flexible bounds in `backend/pyproject.toml`.

### 15.2 Known System & Validation Limitations
- **Heuristic Fallback Floor vs. Live LLM Mode**: Deterministic heuristics yield a `0` median fraud score (`76%` fraud -> `LOW`) and treat LLM outages gracefully as degraded fallbacks ([`docs/eval/EVALUATION.md`](docs/eval/EVALUATION.md)); interactive demos require live Ollama inference (`preflight --require-llm --seed-demo`).
- **Synthetic Dataset Ring Labels vs. Evidence Linkability**: `67` dataset ring groups include out-of-evidence hint IDs, capping dataset-wide exact match at `34%` while Graph Intelligence matches `23/23` (`100%`) of evidence-recoverable components plus the planted `demo_scenario.json` ring ([`docs/eval/ring_linkability.md`](docs/eval/ring_linkability.md)).
- **Pending Tier Calibration (`75 / 45`)**: Stratified `n=60` calibration (`fraud_n=31`, `legit_n=14`; [`docs/eval/calibration_n60_comparison.md`](docs/eval/calibration_n60_comparison.md), [`docs/eval/fp_audit.md`](docs/eval/fp_audit.md)) surfaced `5` legitimate cases `>= MEDIUM` (`5` genuine over-flags, mostly customer-support dialogues mentioning scam ticket names) and `3` GT label-definition mismatches among `15` sampled `authority_impersonation` FPs; threshold changes remain held until `>=150` per-label runs finish.
- **Live Whisper Audio Path (`Systran/faster-whisper-small`)**: Host English TTS WAV end-to-end test (`test_cached_whisper_tts_audio_upload_end_to_end`, aided by `_decode_audio_pyav_compat` for PyAV `19.0.2` compatibility, plus 2 PyAV fallback unit tests) passed (`6 passed, 0 skipped` on host; `2` skipped in container without HF cache), while Hindi/Hinglish real-audio benchmarking (`backend/tests/fixtures/user_audio/`) and containerized `/models/hf` pre-warming remain deferred.
- **Single-Host CPU Latency Proximity**: `qwen3:4b` `max = 117.93 s` (`n=30`) approaches the `120 s` p95 performance target under host CPU contention (`n=60` encountered `2` host sleep-gap outliers `SYN_CASE_000069` & `SYN_CASE_000222` > `5x` median excluded via `timing_anomaly`); `120 s` is treated as a benchmarked target rather than an unconditional guarantee.
- **Host Windows Application Control**: Fresh virtual environments on locked-down Windows hosts may have newly downloaded `.exe` shims or unsigned `.pyd` extensions (`_collections_cy.cp312-win_amd64.pyd`) blocked by Windows Application Control policy; Docker (`python:3.12-slim`) and Ubuntu CI provide clean Linux execution.
- Whether document/ID authenticity forensics or counterfeit-currency detection become separate future modules (Section 12) — out of scope for this architecture.
