# SentinelAI — Project Audit Report

**Generated:** 2026-09-11  
**Status:** Pre-implementation audit  
**Repository:** `d:\edi`

---

## A. Current Repository Structure

```
d:\edi\
├── SentinelAI_architecture.md    (23,528 bytes — finalized technical architecture)
├── SentinelAI_rules.md           (26,224 bytes — development rules & constraints)
├── SentinelAI_PRD.md             (34,721 bytes — product requirements document)
└── SentinelAI_implementation_roadmap.md  (6,909 bytes — 6-phase implementation plan)
```

**Total files:** 4 documentation files  
**Total directories:** 0 subdirectories  
**Source code:** None  
**Tests:** None  
**Configuration:** None  
**Dependencies:** None  

The repository is documentation-only. No implementation exists.

---

## B. Existing Implementation

### Backend
- [ ] FastAPI application — **Does not exist**
- [ ] API routes — **Do not exist**
- [ ] Services/business logic — **Does not exist**
- [ ] Database models — **Do not exist**
- [ ] LangGraph orchestration — **Does not exist**
- [ ] Agent/module implementations — **Do not exist**

### Frontend
- [ ] React application — **Does not exist**
- [ ] Analyst dashboard — **Does not exist**
- [ ] Graph visualization — **Does not exist**

### Database
- [ ] PostgreSQL connection — **Not configured**
- [ ] Schema/migrations — **DDL defined in architecture.md Section 7 only (not applied)**
- [ ] Seed data — **Does not exist**

### AI/ML
- [ ] Qwen3-8B integration — **Does not exist**
- [ ] Whisper integration — **Does not exist**
- [ ] Tesseract OCR integration — **Does not exist**
- [ ] Prompt templates — **Do not exist**

### Infrastructure
- [ ] Environment configuration — **Does not exist**
- [ ] Docker/containerization — **Does not exist**
- [ ] Dependency management (requirements.txt / pyproject.toml) — **Does not exist**

### Documentation (existing)
- [x] Architecture document — **Complete**
- [x] Development rules — **Complete**
- [x] PRD — **Complete**
- [x] Implementation roadmap — **Complete**

---

## C. Missing Implementation

Everything required by the architecture is missing. Organized by module:

### C.1 Project Foundation
| Component | Status |
|---|---|
| Python project structure (pyproject.toml / requirements.txt) | Missing |
| FastAPI application entry point | Missing |
| Environment configuration (.env.example, config module) | Missing |
| PostgreSQL connection/session management | Missing |
| Health endpoint | Missing |
| CORS configuration | Missing |
| Logging setup | Missing |
| React project scaffold | Missing |

### C.2 Database Layer
| Component | Status |
|---|---|
| SQLAlchemy models for all 7 tables | Missing |
| Alembic migrations | Missing |
| Database session management | Missing |
| Synthetic seed data | Missing |

### C.3 Authentication & Authorization
| Component | Status |
|---|---|
| `POST /auth/login` endpoint | Missing |
| JWT/session token generation | Missing |
| Authentication & access control (analyst) | Missing |
| Auth middleware/dependencies | Missing |
| Analyst model with password hash | Missing |

### C.4 Ingestion & Normalization
| Component | Status |
|---|---|
| `POST /cases` endpoint | Missing |
| Audio file upload handling | Missing |
| Complaint text intake | Missing |
| Transaction fields intake | Missing |
| Screenshot upload + Tesseract OCR | Missing |
| Input validation | Missing |
| Case creation with `status = submitted` | Missing |

### C.5 Voice Intelligence
| Component | Status |
|---|---|
| Whisper ASR integration | Missing |
| Qwen3-8B voice signal detection prompt | Missing |
| Structured signal output (authority_impersonation, urgency_fear) | Missing |
| Transcript storage | Missing |

### C.6 Fraud Intelligence
| Component | Status |
|---|---|
| Fraud typology taxonomy definition | Missing |
| Qwen3-8B typology classification prompt | Missing |
| Deterministic watchlist lookup | Missing |
| Structured fraud signal output | Missing |

### C.7 Graph Intelligence + Geospatial
| Component | Status |
|---|---|
| Entity extraction (phone, UPI, bank_account) | Missing |
| Entity normalization | Missing |
| Cross-case entity linking | Missing |
| NetworkX graph construction | Missing |
| Louvain community detection | Missing |
| Geospatial enrichment | Missing |
| `GET /cases/:id/graph` endpoint | Missing |

### C.8 Threat Fusion
| Component | Status |
|---|---|
| Structured state aggregation | Missing |
| Deterministic risk score formula | Missing |
| Priority tier assignment | Missing |
| Qwen3-8B explanation prompt | Missing |
| Unified intelligence report generation | Missing |

### C.9 Analyst Dashboard (React)
| Component | Status |
|---|---|
| Case list view | Missing |
| Case detail view | Missing |
| Evidence display | Missing |
| Voice signals display | Missing |
| Fraud indicators display | Missing |
| Graph visualization | Missing |
| Threat score + priority display | Missing |
| Explanation display | Missing |
| Confirm/Reject controls | Missing |
| Login page | Missing |

### C.10 Human-in-the-Loop
| Component | Status |
|---|---|
| `POST /cases/:id/decision` endpoint | Missing |
| Analyst action recording | Missing |
| Atomic watchlist update on confirm | Missing |
| Audit trail | Missing |

### C.11 Watchlist
| Component | Status |
|---|---|
| `GET /watchlist` endpoint | Missing |
| `POST /watchlist/:entity_id` endpoint | Missing |
| Watchlist entry management | Missing |

---

## D. Architecture Compliance

| Requirement | Status | Notes |
|---|---|---|
| FastAPI backend | ❌ Not started | No code exists |
| React frontend | ❌ Not started | No code exists |
| LangGraph orchestration | ❌ Not started | No code exists |
| PostgreSQL (sole datastore) | ❌ Not configured | DDL is defined in architecture docs |
| Qwen3-8B (3 prompt templates) | ❌ Not started | Model not yet served |
| Whisper (ASR) | ❌ Not started | |
| Tesseract OCR | ❌ Not started | |
| NetworkX + Louvain | ❌ Not started | |
| Four analysis/fusion modules | ❌ Not started | Voice, Fraud, Graph, Fusion |
| Ingestion (deterministic pipeline) | ❌ Not started | |
| Human-in-the-loop | ❌ Not started | |
| No Neo4j | ✅ Compliant | Nothing contradicts this |
| No message broker | ✅ Compliant | Nothing contradicts this |
| No microservices | ✅ Compliant | Single-process design |
| No live integrations | ✅ Compliant | Post-hoc only |
| No standalone geospatial agent | ✅ Compliant | Will be part of Graph Intelligence |

**Overall:** The documentation is fully compliant with the architecture. No implementation exists yet, so there are no architectural violations, but also no progress.

---

## E. Dependency Audit

### Existing Dependencies
None. No `requirements.txt`, `pyproject.toml`, `package.json`, or any dependency file exists.

### Required Backend Dependencies

| Dependency | Purpose | Status |
|---|---|---|
| `fastapi` | Web framework | Missing |
| `uvicorn` | ASGI server | Missing |
| `sqlalchemy` | ORM / database access | Missing |
| `alembic` | Database migrations | Missing |
| `psycopg2-binary` or `asyncpg` | PostgreSQL driver | Missing |
| `pydantic` | Data validation / schemas | Missing (bundled with FastAPI) |
| `python-jose` or `PyJWT` | JWT token handling | Missing |
| `passlib[bcrypt]` | Password hashing | Missing |
| `python-multipart` | File upload support | Missing |
| `langgraph` | Workflow orchestration | Missing |
| `langchain-core` | LangGraph dependency | Missing |
| `openai-whisper` or `faster-whisper` | Speech-to-text | Missing |
| `pytesseract` | OCR wrapper | Missing |
| `Pillow` | Image processing for OCR | Missing |
| `networkx` | Graph analysis | Missing |
| `python-louvain` (community) | Community detection | Missing |
| `httpx` | Ollama API client | Missing |
| `python-dotenv` | Environment variable loading | Missing |

### Required Frontend Dependencies

| Dependency | Purpose | Status |
|---|---|---|
| `react` | UI framework | Missing |
| `react-dom` | React DOM rendering | Missing |
| `react-router-dom` | Client-side routing | Missing |
| Graph visualization library (e.g., `react-force-graph`, `d3`) | Entity graph display | Missing |
| `axios` or `fetch` wrapper | API communication | Missing |

### Unnecessary Dependencies
N/A — no dependencies exist to evaluate.

### Conflicting Dependencies
N/A — no dependencies exist to evaluate.

---

## F. Database Audit

### Existing Schema
No database connection, schema, or migrations exist.

### Architecture-Defined Schema (from architecture.md Section 7)

The architecture defines 7 tables with complete DDL:

| Table | Purpose | DDL Defined |
|---|---|---|
| `analysts` | User accounts (analyst) | ✅ |
| `clusters` | Fraud case clusters | ✅ |
| `cases` | Core case records with evidence and analysis results | ✅ |
| `entities` | Extracted entities (phone, UPI, bank_account) | ✅ |
| `case_entity_links` | Many-to-many case↔entity relationship | ✅ |
| `watchlist_entries` | Analyst-confirmed fraud entities | ✅ |
| `analyst_actions` | Audit trail for confirm/reject decisions | ✅ |

### Required Changes for Implementation

| Item | Notes |
|---|---|
| Password hash field for `analysts` | Architecture DDL has `name` and `role` only. Need `password_hash` and optionally `email`/`username` for authentication. This is a minimal schema addition consistent with the auth requirement. |
| Screenshot file reference on `cases` | Architecture has `audio_file_ref` but no `screenshot_file_ref`. Screenshots are a supported evidence type. May store as part of `transaction_data` JSONB or add a dedicated column. |
| Fraud typology fields on `cases` | `typology_label` and `typology_confidence` from Fraud Intelligence output. Could be stored in `signals` JSONB or as dedicated columns. |

> [!IMPORTANT]
> These are minor additions, not schema redesigns. The core 7-table structure from architecture.md Section 7 must be preserved exactly. Any additions should be the smallest possible extension.

### Migrations
No Alembic configuration or migration files exist. Need to set up from scratch.

---

## G. API Audit

### Existing Endpoints
None — no API code exists.

### Required Endpoints (from architecture.md Section 8)

| Method | Path | Purpose | Auth | Status |
|---|---|---|---|---|
| POST | `/auth/login` | Obtain session/token | Public | ❌ Missing |
| POST | `/cases` | Submit evidence | Analyst | ❌ Missing |
| GET | `/cases` | List cases (sorted by priority/score, filterable by status) | Analyst | ❌ Missing |
| GET | `/cases/:id` | Case detail (evidence, signals, score, explanation) | Analyst | ❌ Missing |
| GET | `/cases/:id/graph` | Linked cases and shared entities | Analyst | ❌ Missing |
| POST | `/cases/:id/decision` | Confirm/reject alert | Analyst | ❌ Missing |
| GET | `/watchlist` | List watchlist entries | Analyst | ❌ Missing |
| POST | `/watchlist/:entity_id` | Manually manage watchlist entry | Analyst | ❌ Missing |

### Additional Utility Endpoints to Consider

| Method | Path | Purpose | Notes |
|---|---|---|---|
| GET | `/health` | Health check | Standard practice, not in architecture but non-controversial |
| GET | `/auth/me` | Current user info | Useful for frontend session management |

---

## H. Frontend Audit

### Current Implementation
No React application exists.

### Required Dashboard Features

| Feature | Status |
|---|---|
| Login page | ❌ Missing |
| Case list view (priority-sorted queue) | ❌ Missing |
| Case detail view | ❌ Missing |
| Evidence display (audio, text, transaction, screenshot) | ❌ Missing |
| Transcript display | ❌ Missing |
| Voice signals display | ❌ Missing |
| Fraud typology + confidence | ❌ Missing |
| Evidence references | ❌ Missing |
| Linked entities display | ❌ Missing |
| Cross-case relationship view | ❌ Missing |
| Graph visualization | ❌ Missing |
| Threat score + priority tier | ❌ Missing |
| Threat Fusion explanation | ❌ Missing |
| AI Finding vs Analyst Confirmed distinction | ❌ Missing |
| Confirm/Reject controls | ❌ Missing |
| Watchlist management (analyst) | ❌ Missing |

---

## I. Testing Audit

### Existing Tests
None — no test files exist.

### Required Test Coverage (from rules.md Section 26)

| Test Area | Status |
|---|---|
| Input validation | ❌ Missing |
| Evidence ingestion | ❌ Missing |
| OCR handling | ❌ Missing |
| Whisper integration boundaries | ❌ Missing |
| Qwen3-8B structured outputs | ❌ Missing |
| Entity extraction | ❌ Missing |
| Entity normalization | ❌ Missing |
| Cross-case linking | ❌ Missing |
| Graph construction | ❌ Missing |
| Community detection | ❌ Missing |
| Geospatial enrichment | ❌ Missing |
| Risk formula | ❌ Missing |
| Threat Fusion | ❌ Missing |
| Watchlist behavior | ❌ Missing |
| Analyst confirmation/rejection | ❌ Missing |
| API endpoints | ❌ Missing |
| Error handling | ❌ Missing |
| Edge cases | ❌ Missing |

---

## J. Recommended Implementation Order

Based on the repository being documentation-only with zero existing code, the implementation should follow the architecture's implied dependencies and the existing roadmap's phasing.

### Phase 1 — Project Foundation

**Goal:** Runnable skeleton with database connectivity.

1. Create Python project structure matching rules.md Section 23
2. Set up `pyproject.toml` with core dependencies
3. Create FastAPI application entry point (`main.py`)
4. Set up environment configuration (`.env.example`, config module)
5. Configure PostgreSQL connection with SQLAlchemy (async)
6. Create SQLAlchemy models for all 7 architecture tables
7. Set up Alembic migrations
8. Apply initial migration
9. Add `GET /health` endpoint
10. Create React project scaffold (Vite)
11. Set up CORS between frontend and backend
12. Verify end-to-end connectivity: React → FastAPI → PostgreSQL

**Dependencies:** PostgreSQL must be installed and running.

### Phase 2 — Authentication & Database Seeding

**Goal:** Analyst login, role-based access, synthetic data.

1. Add `password_hash` to analysts table (minimal schema addition)
2. Implement `POST /auth/login` with JWT
3. Create auth dependency for protected routes
4. Implement analyst authentication and security controls
5. Create synthetic seed data script
6. Build login page in React
7. Wire up authenticated API calls

### Phase 3 — Evidence Ingestion & Normalization

**Goal:** Case creation from all evidence types.

1. Implement `POST /cases` — file upload + text fields
2. Audio file upload and storage
3. Complaint text intake
4. Transaction fields intake (JSONB)
5. Screenshot upload + Tesseract OCR text extraction
6. Input validation (file types, sizes, required fields)
7. Case creation with `status = submitted`
8. Implement `GET /cases` (list) and `GET /cases/:id` (detail)
9. Build case list and case detail UI in React

### Phase 4 — Voice Intelligence

**Goal:** Audio → transcript → linguistic fraud signals.

1. Integrate Whisper for speech-to-text
2. Design voice signal detection prompt for Qwen3-8B
3. Implement Ollama client for Qwen3-8B API calls
4. Parse structured signal output
5. Store transcript and signals on Case
6. Handle errors (model timeout, invalid output)
7. Display transcript and voice signals in React

### Phase 5 — Fraud Intelligence

**Goal:** Typology classification + watchlist lookup.

1. Define fraud typology taxonomy
2. Design typology classification prompt for Qwen3-8B
3. Implement deterministic watchlist lookup (SQL)
4. Parse and validate structured output
5. Store typology, confidence, evidence references
6. Display fraud findings in React

### Phase 6 — Graph Intelligence + Geospatial

**Goal:** Cross-case entity linking, clustering, geo enrichment.

1. Implement entity extraction (regex: phone, UPI, bank_account)
2. Entity normalization
3. Store entities and case_entity_links
4. Build NetworkX graph from PostgreSQL data
5. Run Louvain community detection
6. Store cluster assignments
7. Add geospatial enrichment when location data exists
8. Implement `GET /cases/:id/graph`
9. Build graph visualization in React

### Phase 7 — Threat Fusion

**Goal:** Combined risk assessment with explainable output.

1. Aggregate structured signals from Voice, Fraud, Graph
2. Implement deterministic risk score formula (documented weights)
3. Assign priority tier based on score
4. Design explanation prompt for Qwen3-8B
5. Generate evidence-grounded explanation
6. Store risk_score, priority_tier, explanation on Case
7. Display threat assessment in React

### Phase 8 — LangGraph Orchestration

**Goal:** Wire all modules into a unified LangGraph pipeline.

1. Define LangGraph state schema
2. Create graph nodes for each module
3. Wire ingestion → parallel(voice, fraud, graph) → fusion flow
4. Handle partial failures gracefully
5. Update case status through pipeline stages

### Phase 9 — Human-in-the-Loop & Watchlist

**Goal:** Analyst confirm/reject with watchlist updates.

1. Implement `POST /cases/:id/decision`
2. Record analyst_actions atomically
3. On confirm: create/update watchlist_entries in same transaction
4. Implement `GET /watchlist` and `POST /watchlist/:entity_id`
5. Build confirm/reject UI controls in React
6. Show AI Finding vs Analyst Confirmed distinction
7. Display watchlist management for analysts

### Phase 10 — Testing, Polish & Documentation

**Goal:** Comprehensive test coverage, UI polish, final documentation.

1. Unit tests for each module
2. API integration tests
3. Risk formula tests
4. Entity extraction tests
5. Watchlist behavior tests
6. Error handling / edge case tests
7. UI polish and responsive design
8. Documentation update
9. End-to-end demo walkthrough validation

---

## K. Architecture Notes & Clarifications

### Minor Schema Addition Required
The `analysts` table DDL in architecture.md lacks a `password_hash` column needed for authentication. This is the smallest possible addition — one column — and is fully consistent with the auth requirement in Section 8 (`POST /auth/login`).

### IndicBERT Reference in Technology Table
Architecture.md Section 13 lists "IndicBERT-family / HF transformers" for signal & typology classification, but Sections 5.2 and 5.3 explicitly **resolve** this in favor of Qwen3-8B prompted calls (no labeled training data exists). The implementation will follow the resolved decision.

### SHAP Reference
Architecture.md Section 9 mentions SHAP for trained classifiers. Since the resolved architecture uses prompted LLM calls instead of trained classifiers, SHAP is not needed for the MVP. The LLM is prompted to quote the exact excerpt it flagged, which serves the explainability requirement.

### File Storage for Evidence
The architecture specifies `audio_file_ref TEXT` on the cases table. For MVP, uploaded files (audio, screenshots) will be stored on the local filesystem with paths stored in the database. No cloud storage integration.

---

## L. Risk Assessment

| Risk | Impact | Mitigation |
|---|---|---|
| Qwen3-8B CPU inference latency | High — 3 LLM calls per case on CPU may be slow | Use quantized model (Q4_K_M); set reasonable timeouts; show processing status in UI |
| Whisper CPU inference latency | Medium — transcription of long audio on CPU | Use `faster-whisper` with smaller model sizes; limit audio duration for MVP |
| PostgreSQL setup complexity | Low — standard local installation | Provide clear setup instructions |
| React + FastAPI CORS | Low — common setup | Configure properly in Phase 1 |
| LangGraph state management complexity | Medium — first-time integration | Implement modules independently first, wire LangGraph last |

---

> **Next Step:** Begin Phase 1 — Project Foundation. Create the Python project structure, FastAPI skeleton, PostgreSQL connection, and React scaffold.
