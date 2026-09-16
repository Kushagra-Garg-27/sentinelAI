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
- **Why AI?** Transcribing natural, code-switched speech and detecting linguistic patterns (authority-impersonation, urgency/fear framing) isn't reliably achievable with hand-written rules.
- **Why an agent?** Largely isn't one, in the autonomous-reasoning sense — a deterministic two-stage pipeline (ASR → classifier), grouped with the other modules as "agents" for architectural/pitch consistency, not because it makes independent decisions.
- **Inputs:** `Case.audio_file_ref`.
- **Outputs:** `transcript`; `signals: [{type: authority_impersonation | urgency_fear, confidence, excerpt}]`.
- **Technology:** Whisper, multilingual mode (EXISTING, PROPOSED for use here) for transcription; a prompted Qwen3-8B call for signal detection.

> **RESOLVED:** ships as a prompted LLM call (Qwen3-8B), not a trained classifier — no labeled training data exists or is planned, and hand-labeling a synthetic set before building anything would stack a second data problem on top of generating the synthetic dataset itself. Trade-off: no SHAP-style attribution, but the model is prompted to quote the exact excerpt it flagged, which is arguably just as explainable to a non-technical evaluator. See Section 13 for the shared model choice.

### 5.3 Fraud Intelligence
- **Why does this exist?** Connects a case's audio-derived signals to the platform's broader knowledge: known typologies and previously-confirmed fraud identifiers.
- **Why AI?** Typology classification benefits from a trained classifier when a case doesn't match keywords exactly. The watchlist match itself is a plain database lookup — not AI.
- **Why an agent?** Partially. Watchlist matching is deterministic. Typology classification has a real judgment component for ambiguous or novel cases; that's the part worth calling agentic.
- **Inputs:** normalized `Case` + entities from Graph Intelligence.
- **Outputs:** `typology_label`, `typology_confidence`, `watchlist_match: {entity, prior_case_ids}` if any.
- **Technology:** a prompted Qwen3-8B call, constrained to a fixed taxonomy, for typology classification (resolved — see Section 13); a SQL lookup against `watchlist_entries` for matching, which remains plain code, not AI.

### 5.4 Graph Intelligence (includes geo enrichment)
- **Why does this exist?** Cross-case entity linking is the platform's stated differentiator — no other component does this.
- **Why AI?** Entity extraction (pulling a phone number or UPI ID out of free text) benefits from NLP. Linking and clustering, once entities are extracted, are classical graph algorithms — not model inference.
- **Why an agent?** The genuinely judgment-heavy part is entity resolution: deciding whether two near-identical strings (a UPI ID with a typo, a phone number with/without a country code) refer to the same real entity. Exact-match linking is deterministic; fuzzy resolution needs real judgment.
- **Inputs:** case text/transcript, the existing entity graph.
- **Outputs:** extracted entities; new/updated `case_entity_links`; a `cluster_id` if the case joins a ring of 2+ linked cases; a geo attribute if location data is present.
- **Technology:** regex-assisted extraction for structured formats (UPI IDs, phone numbers have predictable shapes — AI isn't required for this half); NetworkX + Louvain community detection, run in-memory over data pulled from PostgreSQL.

> **Why not a graph database?** At demo scale (dozens to low hundreds of cases), reconstructing the graph in memory from Postgres rows on each request is fast enough, and avoids a second, separately-synced datastore. Revisit only if case volume grows into the tens of thousands.

### 5.5 Threat Fusion
- **Why does this exist?** Something has to combine three independent, sometimes-partial signal streams into one prioritized, explainable decision — the one place correlation actually happens.
- **Why AI?** This is the component that most genuinely benefits from an LLM: turning heterogeneous structured evidence into a coherent plain-language explanation is a synthesis task language models suit well — better than a hand-written template needing a rule for every signal combination.
- **Why an agent?** The clearest case in the system. It operates under genuine uncertainty (signals can be partial or conflicting) and produces a judgment call — the priority tier — not a lookup.
- **Inputs:** structured evidence objects from Voice, Fraud, and Graph.
- **Outputs:** `risk_score (0–100)`, `priority_tier`, `explanation` (citing specific input signals).
- **Technology:** a transparent, inspectable weighted-combination formula (PROPOSED) for the score itself, feeding a prompted Qwen3-8B call, constrained to cite only the structured signals it was given, for the explanation text (resolved — see Section 13).

> **Why a formula instead of a trained model for the score itself?** An auditable formula is easier to defend to a cybersecurity or government evaluator than a black-box model producing the headline number — explainability was a P0 finding in the audit. The LLM's role is deliberately narrowed to explanation-writing from already-computed, already-traceable inputs, not to inventing the score.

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
        text transcript
        text complaint_text
        jsonb transaction_data
        jsonb signals
        int risk_score
        string priority_tier
        text explanation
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
        string role
    }
```

```sql
CREATE TABLE analysts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'analyst'          -- analyst
);

CREATE TABLE clusters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE cases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    status TEXT NOT NULL DEFAULT 'submitted',
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    audio_file_ref TEXT,
    transcript TEXT,
    complaint_text TEXT,
    transaction_data JSONB,
    signals JSONB NOT NULL DEFAULT '[]',
    risk_score INT,
    priority_tier TEXT,
    explanation TEXT,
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
| POST | `/auth/login` | Obtain a session/token | Public |
| POST | `/cases` | Submit evidence (audio, text, transaction fields, or screenshot) | Analyst |
| GET | `/cases` | List cases, sorted by priority then score, filterable by status | Analyst |
| GET | `/cases/:id` | Case detail — evidence, signals, score, explanation | Analyst |
| GET | `/cases/:id/graph` | Linked cases and the shared entity for each link | Analyst |
| POST | `/cases/:id/decision` | Confirm or reject an alert | Analyst |
| GET | `/watchlist` | List current watchlist entries | Analyst |
| POST | `/watchlist` | Manually add a watchlist entry | Analyst |
| DELETE | `/watchlist/:entity_id` | Remove a watchlist entry | Analyst |

## 9. Explainability & Provenance

Every module emits a structured signal object — `{signal_type, confidence, source_excerpt_or_reference}` — appended to `Case.signals`. Nothing produces a bare number.

- For trained classifiers (typology, and Voice signal detection if implemented as a classifier rather than a prompted LLM), SHAP feature-attribution computes the `confidence`/contribution values that populate the structured signal.
- Fusion's LLM call receives *only* the accumulated structured signals as context and is constrained to cite specific entries when writing `explanation` — it does not freely reason from raw transcripts, which keeps the explanation traceable back to a specific piece of evidence rather than an LLM-invented narrative.
- Every score is therefore traceable: risk score → contributing signals → source excerpt or matched entity → originating case. This is what FR-019's traceability requirement resolves to at the implementation level.

## 10. Security & Privacy

- Transcripts and entity values (phone/UPI/account) are sensitive and are currently stored in plaintext in PostgreSQL.

> **ASSUMED acceptable only because current-phase data is entirely synthetic.** Before any real complainant data is used, field-level encryption or tokenization for `entities.value` and `cases.transcript` is required — flagged as a Future Consideration in the PRD, not solved here.
- Access control is streamlined for the `analyst` role, enforced at the API layer — every protected endpoint checks analyst authentication before executing.
- Raw audio, transcripts, and entity values are never exposed outside the authenticated API.
- No integration with any external system creates a new data-sharing surface (Section 3, Section 12).

## 11. Deployment Architecture

- Single container running the FastAPI backend, serving the API and the built React static assets.
- PostgreSQL as a single managed or containerized instance.
- A local model-serving process for Qwen3-8B (PROPOSED: Ollama — simplest to stand up for a demo; a quantized GGUF build keeps it runnable on a single consumer GPU, or CPU with higher latency). This is new infrastructure the earlier draft didn't need — a hosted-API model would have required none of this.

> **ASSUMED:** a single VM or PaaS instance (or a local machine for the demo itself) is sufficient hosting, provided it has GPU access or enough CPU/RAM headroom to run a quantized 8B model at usable latency. No Kubernetes, no auto-scaling, no multi-region — none of these are justified at demo scale.
> **DEFERRED, discuss at hosting time:** final hosting provider (Section 14) — the one open item this doesn't resolve is whether the chosen host can actually serve Qwen3-8B fast enough; worth a quick latency check before committing to a provider.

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
| Whisper | Multilingual ASR | Open-source, strong Hindi-English code-switch support; no paid API dependency | EXISTING, PROPOSED for use here |
| IndicBERT-family / HF transformers | Signal & typology classification | Indian-language-aware; a plain English-only model would misread code-switched text | EXISTING, PROPOSED for use here |
| Tesseract OCR | Screenshot text extraction | Open-source, avoids a paid API for a narrow extraction task | EXISTING, PROPOSED for use here |
| NetworkX + Louvain | Entity linking & cluster detection | Sufficient at demo scale; avoids a second, separately-synced datastore | EXISTING, PROPOSED for use here |
| SHAP | Feature attribution for trained classifiers | Makes classifier confidence values genuinely explainable, not just labeled | EXISTING, PROPOSED for use here |
| Qwen3-8B (self-hosted, e.g. via Ollama) | Voice signal detection, Fraud typology, Fusion's explanation text — one shared model, three prompt templates | Open-weight, no per-call API cost, runs locally; resolved in place of a trained classifier because no labeled training data exists (Section 5.2) | EXISTING open-weight model, PROPOSED for use here |
| LangGraph | Orchestrates module execution order and state | Fits a multi-step pipeline mixing deterministic and LLM-based nodes | EXISTING, PROPOSED for use here |
| FastAPI | Backend framework | Async support for I/O-bound ASR/LLM calls | EXISTING, PROPOSED for use here |
| React | Frontend | — | EXISTING, PROPOSED for use here |
| PostgreSQL | Sole persistent datastore | One database for all structured data avoids a sync problem between two stores | EXISTING, PROPOSED for use here |

> **Note on this choice:** self-hosting an LLM is *more* infrastructure than the hosted-API alternative considered earlier — it needs a model-serving process and either GPU access or a quantized CPU setup (Section 11). This is a deliberate trade accepted for control and zero per-call cost, not a simplification — it's the one piece of new infrastructure this update adds to an otherwise queue-free, single-database design.

## 14. Assumptions, Resolved Decisions & Deferred Items

**ASSUMED**
- Demo-scale data volumes (dozens to low hundreds of cases) — this architecture needs revisiting before any production scale.
- A single team builds and hosts this — no staging/production environment split is needed yet.
- A single unified analyst role covers triage, explanation review, and manual watchlist registry controls (Section 8).
- Plaintext entity storage is acceptable only because current data is synthetic (Section 10).
- The hosting environment has GPU access or sufficient CPU/RAM headroom to serve a quantized Qwen3-8B at usable latency (Section 11) — to be confirmed at hosting time.

**RESOLVED**
- LLM for Voice signal detection, Fraud typology, and Fusion's explanation: Qwen3-8B, self-hosted (Sections 5.2, 5.3, 5.5, 13).
- Voice/Fraud signal detection ships as a prompted LLM call, not a trained classifier — no labeled training data exists (Section 5.2).

**DEFERRED — to be decided later, not blocking implementation**
- Final hosting provider (Section 11) — to be settled at hosting time.
- Whether document/ID authenticity forensics or counterfeit-currency detection become separate future modules (Section 12) — actively under discussion, out of scope for this architecture.
