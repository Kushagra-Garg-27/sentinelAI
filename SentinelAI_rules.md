# SentinelAI — Development Rules

*Rules and architecture reference for SentinelAI development.*

---

## 1. Project Identity

SentinelAI is an Agentic AI-powered Digital Public Safety Intelligence Platform for analyzing submitted evidence related to cybercrime and fraud, especially Digital Arrest scams.

The system is an **intelligence-support system**, not an autonomous law-enforcement decision-maker.

**Core capabilities:**
- Analyze submitted audio, complaint text, transaction data, and screenshots.
- Extract and normalize evidence.
- Detect fraud/scam indicators.
- Link entities across multiple cases.
- Identify potentially connected fraud networks.
- Enrich graph intelligence with geospatial information.
- Generate explainable intelligence reports.
- Maintain a fraud watchlist through analyst-confirmed feedback.
- Keep a human analyst in the decision loop.

**Current architecture boundary**

SentinelAI is post-hoc. It analyzes submitted evidence and does not intercept, monitor, or access an in-progress call.

The current MVP does not integrate with:
- Telecom providers.
- I4C / NCRP systems.
- RBI / banks.
- Other external government or law-enforcement systems.

Do not imply that these integrations exist.

---

## 2. Source of Truth

The final SentinelAI Architecture is the technical source of truth for implementation.

Development rules must remain consistent with it.

The current architecture is:
- A single-process modular monolith.
- FastAPI backend.
- React frontend.
- LangGraph orchestration.
- PostgreSQL as the sole persistent datastore.
- Four internal analysis/fusion modules:
  - Voice Intelligence
  - Fraud Intelligence
  - Graph Intelligence, including geospatial enrichment
  - Threat Fusion
- Ollama local LLM (`LLM_MODEL_NAME`, default `qwen3:4b`; historically scoped as `Qwen3-8B`), self-hosted, shared by three prompt templates with deterministic heuristic fallback:
  - Voice signal detection
  - Fraud typology classification
  - Threat Fusion explanation
- `faster-whisper` (`small`, `cpu`, `int8`) for multilingual speech-to-text.
- Tesseract OCR for narrow screenshot text extraction.
- NetworkX + Louvain for graph analysis and community detection.

Do not introduce a different architecture without an explicit project decision.

---

## 3. Architecture Principles

### 3.1 Post-hoc, not live

Only analyze submitted evidence.

Do not implement:
- Live call interception.
- Telecom-level monitoring.
- Live surveillance.
- Real-time access to external law-enforcement or banking systems.

### 3.2 Simplest sufficient design

Every component must have a clear purpose.

Do not add:
- Microservices without a justified need.
- Message brokers without a justified need.
- Dedicated graph databases without a justified need.
- Extra agents without a clearly defined responsibility.
- Dependencies merely because they are popular.

The MVP should remain a single-process modular monolith.

### 3.3 Explainability by construction

Every important analytical output must be traceable to evidence.

Nothing should return a bare unexplained score.

### 3.4 Human-in-the-loop

AI produces intelligence, alerts, assessments, and recommendations.

AI must not:
- Arrest suspects.
- Declare someone guilty.
- Make final law-enforcement decisions.
- Take autonomous enforcement action.

Every change to the fraud watchlist requires explicit analyst confirmation.

### 3.5 Honest use of the term "agent"

Not every module is genuinely autonomous.

Use "agent" for architectural/presentation consistency, but do not implement artificial autonomy merely to make the system appear more agentic.

---

## 4. Module Responsibilities

### 4.1 Ingestion & Normalization

This is a **deterministic pipeline, not an agent**.

**Responsibilities:**
- Validate uploaded evidence.
- Accept audio, complaint text, transaction fields, and screenshots.
- Run Tesseract OCR on screenshots when text extraction is required.
- Normalize inputs into a consistent case structure.
- Create/store the Case record.
- Set initial case status to `submitted`.

**OCR:**
- Extracts text only.
- May extract identifiers such as a UPI ID visible in a screenshot.
- Must not claim that a document, police ID, arrest warrant, or other document is authentic or forged.
- Document authenticity forensics are outside the current architecture.

### 4.2 Voice Intelligence

Primary purpose: analyze submitted call/audio evidence for Digital Arrest scam signals.

**Responsibilities:**
- Convert speech to text using Whisper.
- Handle multilingual/code-switched speech where supported.
- Detect linguistic fraud indicators.
- Detect signals such as:
  - `authority_impersonation`
  - `urgency_fear`
- Return exact supporting excerpts where possible.
- Produce structured signals rather than unsupported conclusions.

**Technology:**
- `faster-whisper` for ASR.
- Prompted local Ollama call (`LLM_MODEL_NAME`, default `qwen3:4b`) with deterministic heuristic fallback for signal detection.

**Important boundary:**

Voice Intelligence must not claim that a speaker is fraudulent solely from voice characteristics. Speaker identification/biometric verification is not part of the current architecture unless explicitly added through a future architecture decision.

### 4.3 Fraud Intelligence

Primary purpose: classify fraud typology and connect current evidence with known confirmed fraud intelligence.

**Responsibilities:**
- Analyze normalized case information and relevant transcript/text.
- Classify fraud typology using a fixed taxonomy.
- Extract or consume relevant entities.
- Identify fraud indicators.
- Check the fraud watchlist using deterministic database lookup.
- Return:
  - `typology_label`
  - `typology_confidence`
  - `watchlist_match`
  - supporting evidence references

**Technology:**
- Prompted local Ollama call (`LLM_MODEL_NAME`, default `qwen3:4b`) constrained to the approved typology taxonomy, with deterministic heuristic fallback.
- PostgreSQL lookup for watchlist matching.

**Important boundary:**

Watchlist matching is not AI. The LLM must not invent a watchlist match.

### 4.4 Graph Intelligence

Primary purpose: discover relationships across cases and identify potentially connected fraud networks. This module also contains geospatial enrichment.

**Responsibilities:**
- Extract structured entities from case text/transcripts where required.
- Normalize entity representations.
- Link entities to cases.
- Perform cross-case entity linking.
- Resolve near-identical entities where appropriate.
- Construct an in-memory graph from PostgreSQL data.
- Identify communities/clusters.
- Identify potentially connected fraud cases.
- Add relevant geospatial attributes.
- Perform geospatial enrichment and spatial analysis when location data exists.

**Entities currently in scope:**
- Phone numbers.
- UPI IDs.
- Bank/account identifiers.

These three match the `entities.type` field in the current schema (architecture.md Section 7). Do not extract or store email addresses, URLs, devices, organizations, or other identifier types without a schema and architecture update first.

**Technology:**
- Regex-assisted extraction for predictable structured formats.
- NetworkX.
- Louvain community detection.
- Appropriate geospatial libraries when required.

**Graph database rule:**

A dedicated graph database is not part of the current MVP. Do not introduce Neo4j or another graph database unless a future architecture decision explicitly justifies it.

**Core differentiator:**

Cross-case entity linking is a core SentinelAI differentiator. Do not treat every case as an isolated investigation. Relationships must be based on available evidence. Never create relationships merely because they appear plausible.

### 4.5 Threat Fusion

Primary purpose: combine structured outputs from Voice, Fraud, and Graph Intelligence into one prioritized, explainable intelligence assessment.

**Responsibilities:**
- Combine heterogeneous structured evidence.
- Handle partial or conflicting signals.
- Produce a unified threat assessment.
- Generate a priority tier.
- Generate an evidence-grounded explanation.
- Reference the specific structured signals used.
- Produce the final intelligence report.

**Technology:**
- Transparent, inspectable weighted-combination formula (`scorer.py`, tiers `HIGH >= 75`, `MEDIUM 45–74`, `LOW < 45`) for the risk score.
- Prompted local Ollama call (`LLM_MODEL_NAME`, default `qwen3:4b`) with deterministic template fallback and grounding guard (`finalize_threat_explanation` / `explanation_names_top_signal`, guaranteeing FR-016 compliance by construction via `llm+top_signal_appended`) for explanation generation.

**Critical rule:**

The LLM does not independently invent the final risk score. The flow is:

```
Structured signals
      ↓
Auditable risk formula
      ↓
Risk score (0–100)
      ↓
Ollama LLM (qwen3:4b default)
      ↓
Evidence-grounded explanation
```

The LLM receives the structured evidence/signals required for explanation and must not invent facts, evidence, entities, scores, or relationships.

---

## 5. Local LLM Rules (`LLM_MODEL_NAME`, default `qwen3:4b`)

The configured local Ollama model (default `qwen3:4b`, `LATENCY_TARGET_SECONDS=120`, configurable via `LLM_MODEL_NAME`; early drafts proposed 8B sizing and Step 8 evaluated `qwen2.5:3b`) is the shared local model for the current architecture.

It is used through three controlled prompt templates:
1. Voice signal detection.
2. Fraud typology classification.
3. Threat Fusion explanation generation.

**Model rules:**
- Use the configured local Ollama model via `LLM_MODEL_NAME`.
- Keep the model replaceable through configuration.
- Do not hardcode provider-specific assumptions throughout the codebase.
- Constrain outputs with structured schemas where practical.
- Do not claim model accuracy without measured evaluation.
- Do not fabricate confidence values.
- Do not fabricate evidence.
- Do not allow the model to create unsupported relationships.
- Do not allow the model to independently create watchlist entries.
- Do not allow the model to make legal or enforcement decisions.

**Hardware/deployment rule:**

Hardware and hosting remain configurable — do not hardcode assumptions about a specific machine.
- Use a quantized local deployment suitable for consumer CPU/GPU inference (`qwen3:4b` default, `LLM_MAX_CONCURRENCY=1`, `LATENCY_TARGET_SECONDS=120`).
- Ollama is the configured model-serving layer for local inference, with automatic deterministic heuristic fallback when offline.
- Do not assume GPU availability.
- Account for CPU inference latency when benchmarking live LLM mode.

---

## 6. Agent Communication

Agent/module outputs must preferably be structured.

Example:

```json
{
  "agent": "fraud_intelligence",
  "case_id": "CASE-001",
  "entities": [],
  "indicators": [],
  "relationships": [],
  "confidence": 0.0,
  "evidence_refs": [],
  "reasoning": "",
  "status": "pending_review"
}
```

Use schemas for important inter-module contracts.

Do not rely on free-form natural language when downstream code requires structured data.

Every important signal should carry, where applicable:
- Signal type.
- Confidence.
- Supporting excerpt/reference.
- Case ID.
- Producing module.
- Relevant entity/relationship.
- Timestamp or provenance information.

---

## 7. Explainability & Provenance

Every important finding must be traceable.

The system should answer:
- What was detected?
- Where was it detected?
- Which evidence supports it?
- Which entity is involved?
- Which relationship is involved?
- Which module produced the finding?
- What confidence was assigned?
- Has an analyst confirmed the finding?

For the LLM-generated Fusion explanation:
- Provide only relevant structured evidence/signals as context.
- Require references to those signals.
- Do not allow the LLM to freely invent a narrative from unsupported information.

Traceability should follow:

```
Risk score
    ↓
Contributing signals
    ↓
Evidence excerpt / matched entity
    ↓
Originating case
```

---

## 8. Fraud Watchlist

The fraud watchlist is a cross-cutting PostgreSQL capability, not an AI agent.

**Entities currently in scope:**
- Phone numbers.
- UPI IDs.
- Bank/account identifiers.

Same three types as Section 4.4 — the watchlist tracks confirmed-fraud instances of these specifically. Do not extend to other entity types without a schema update.

**Rules:**
- Watchlist entries must be traceable to evidence/cases.
- AI prediction alone must not create a confirmed fraud watchlist entry.
- Analyst confirmation is required before a case-confirmed entity is added through the feedback loop.
- Watchlist lookup remains deterministic SQL/database logic.
- Watchlist state must be auditable.

---

## 9. Human Feedback Loop

Human review is mandatory.

The analyst must be able to:
- Review the case.
- Review evidence.
- Review AI findings.
- Review linked cases/entities.
- Confirm an alert.
- Reject an alert.

The decision endpoint:

```
POST /cases/:id/decision
```

must:
- Record the analyst action.
- Preserve audit information.
- If confirmed, write/update the relevant watchlist entry.
- Perform the related database changes atomically.

Analyst confirmation and rejection are valuable feedback/audit information.

---

## 10. Evidence Rules

Never fabricate investigation data and present it as real.

Synthetic data may be used for:
- Development.
- Demonstrations.
- Testing.
- UI previews.
- Reproducible examples.

Synthetic data must be clearly identifiable as synthetic.

Never hardcode real investigation data into source code.

Sensitive evidence must not be unnecessarily logged.

Supported current evidence includes:
- Audio recordings.
- Complaint text.
- Transaction fields.
- Screenshots.

Do not silently add unsupported evidence sources or integrations.

---

## 11. Data Rules

Current MVP/demo data is synthetic.

During the synthetic-data phase, PostgreSQL may store transcript and entity values in plaintext as specified by the architecture.

Before any real complainant/investigation data is introduced:
- Encrypt or tokenize sensitive entity values.
- Protect transcripts.
- Protect audio references/storage.
- Review access controls.
- Review retention requirements.
- Review audit requirements.

Never expose raw evidence outside the authenticated API.

---

## 12. Security Rules

Never hardcode:
- API keys.
- Passwords.
- Tokens.
- Secrets.
- Database credentials.
- Private keys.

Use environment variables or secure secret management.

Never commit `.env` files containing real credentials.

Validate uploaded files.

Do not execute arbitrary user-provided code.

Sanitize external input.

Apply role-based access control:
- `analyst` (single unified operational role with full triage and watchlist capabilities)

Every protected endpoint must enforce authentication for the analyst.

---

## 13. Backend Rules

**Backend technology:**
- FastAPI.
- Python.
- PostgreSQL.

**API rules:**
- Validate all input.
- Use typed request/response structures where practical.
- Return meaningful HTTP errors.
- Avoid exposing internal stack traces.
- Keep API routes separate from business logic.
- Keep agent/module logic separate from API logic.
- Avoid duplicated logic.
- Log important operations safely.
- Never place large amounts of AI/module logic directly inside API route handlers.

---

## 14. Orchestration Rules

Use LangGraph for workflow orchestration and state management.

The intended conceptual flow is:

```
START
  ↓
Ingestion & Normalization
  ↓
Voice / Fraud / Graph Analysis
  ↓
Structured Evidence
  ↓
Threat Fusion
  ↓
Report Generation
  ↓
Human Analyst Review
  ↓
Confirm / Reject
  ↓
Watchlist Update when confirmed
  ↓
END
```

Agents/modules must have clearly defined inputs and outputs.

Do not create additional agents unless there is a responsibility that cannot reasonably belong to an existing module.

---

## 15. Technology Rules

**Core stack:**
- Python.
- FastAPI.
- React.
- PostgreSQL.
- LangGraph.

**AI/ML:**
- `faster-whisper` (`small`, `cpu`, `int8`, CTranslate2) for ASR.
- Local Ollama model (`LLM_MODEL_NAME`, default `qwen3:4b`) — prompted, not fine-tuned, for Voice signal detection, Fraud typology, and Fusion explanation, with deterministic heuristic fallback when offline.
- No trained/fine-tuned classifier is part of the current architecture; this was explicitly resolved in favor of prompted LLM calls with heuristic fallback (`SentinelAI_architecture.md` Section 5.2).
- scikit-learn only where justified, and never for a fraud/typology classifier — that role belongs to the prompted local LLM / heuristic module.

**Graph:**
- NetworkX.
- Louvain community detection.

**OCR:**
- Tesseract.

**Geospatial:**
- Appropriate geospatial libraries when required.

**Important:**

Do not add libraries merely because they are popular. Every new dependency must have a clear purpose.

Do not introduce, for the MVP, unless the architecture is explicitly revised to justify them:
- Neo4j.
- Kafka.
- RabbitMQ.
- Celery.
- Microservices.

---

## 16. Backend API Surface

The current architecture defines these primary endpoints:

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/auth/login` | Obtain a session/token | Public |
| POST | `/cases` | Submit evidence | Analyst |
| GET | `/cases` | List cases | Analyst |
| GET | `/cases/:id` | Case detail | Analyst |
| GET | `/cases/:id/graph` | Linked cases and shared entities | Analyst |
| POST | `/cases/:id/decision` | Confirm/reject alert | Analyst |
| GET | `/watchlist` | List watchlist entries | Analyst |
| POST | `/watchlist` | Manually manage/enroll watchlist entry | Analyst |
| DELETE | `/watchlist/:entity_id` | Remove watchlist entry | Analyst |

Do not change API contracts unnecessarily.

---

## 17. Database Rules

PostgreSQL is the sole persistent datastore for the current MVP.

Core entities include:
- `analysts`
- `clusters`
- `cases`
- `entities`
- `case_entity_links`
- `watchlist_entries`
- `analyst_actions`

Do not create a second persistent datastore unless the architecture is explicitly revised.

Graph structures should be reconstructed in memory from PostgreSQL at current demo scale.

---

## 18. UI Rules

The React analyst dashboard should clearly communicate:
- Case information.
- Evidence.
- Agent/module findings.
- Threat indicators.
- Confidence.
- Evidence references.
- Entity relationships.
- Graph connections.
- Threat score.
- Priority tier.
- Explanation.
- Analyst review status.

Clearly distinguish **AI Finding** from **Analyst Confirmed Finding**.

Never present an AI prediction as an established fact.

---

## 19. Graph Visualization Rules

Graph visualizations should prioritize meaningful relationships.

Show where applicable:
- Entity type.
- Appropriately masked identifier.
- Relationship type.
- Case associations.
- Intelligence indicators.
- Relevant metadata.

Avoid irrelevant graph clutter.

Cross-case relationships must be visually and logically discoverable.

Never create a graph relationship without evidence or a clearly documented resolution rule.

---

## 20. Geospatial Rules

Geospatial intelligence is implemented as enrichment inside Graph Intelligence, not as a separate standalone agent in the current implementation.

**Potential functionality:**
- Location extraction.
- Coordinate normalization.
- Geographic proximity analysis.
- Location-based relationship enrichment.
- Spatial clustering.
- Relevant map visualization.

Do not fabricate:
- Coordinates.
- Locations.
- Crime hotspots.
- District risk values.

Only derive geospatial intelligence from available evidence/data.

---

## 21. No Fake Capabilities

Never implement UI elements that imply functionality that does not exist.

Do not display claims such as:
- `LIVE POLICE DATABASE`
- `REAL-TIME CALL INTERCEPTION`
- `100% FRAUD DETECTION`
- `AUTOMATIC ARREST RECOMMENDATION`
- `LIVE TELECOM MONITORING`

unless the underlying capability genuinely exists and the architecture has explicitly been changed to support it.

Demo functionality must be clearly represented as demo functionality.

---

## 22. AI Safety Rules

AI outputs are intelligence suggestions unless directly supported by evidence.

Always distinguish **Observed Evidence** from **AI Inference**.

Never:
- Fabricate evidence.
- Fabricate sources.
- Fabricate model results.
- Fabricate integrations.
- Fabricate accuracy metrics.
- Fabricate relationships.
- Claim real-time access when none exists.
- Claim live surveillance capabilities.
- Claim law-enforcement authority.
- Declare legal guilt.

If information is unavailable, explicitly state that it is unavailable.

---

## 23. Code Organization

Prefer a modular structure such as:

```
sentinel/
│
├── agents/
│   ├── voice_intelligence/
│   ├── fraud_intelligence/
│   ├── graph_intelligence/
│   └── threat_fusion/
│
├── orchestration/
├── graph/
├── geospatial/
├── models/
├── services/
├── api/
├── schemas/
├── data/
├── utils/
├── tests/
├── config/
└── main.py
```

Adapt the structure to the existing repository.

Do not blindly recreate directories if equivalent components already exist.

---

## 24. Coding Style

Write readable, maintainable Python.

**Prefer:**
- Clear function names.
- Small focused functions.
- Type hints.
- Pydantic models where appropriate.
- Constants instead of magic numbers.
- Centralized configuration.
- Meaningful errors.
- Documentation for non-obvious logic.

**Avoid:**
- Giant functions.
- Duplicate implementations.
- Hardcoded configuration.
- Unused imports.
- Dead code.
- Unnecessary abstractions.

---

## 25. Logging

Logs should help developers understand system behavior.

Useful events include:
- Case created.
- Evidence uploaded.
- Module started.
- Module completed.
- Signal extracted.
- Entity extracted.
- Graph relationship created.
- Threat fusion completed.
- Report generated.
- Analyst confirmed/rejected finding.
- Watchlist updated.

Never log sensitive information unnecessarily.

---

## 26. Testing

Every important component must be independently testable.

**Test:**
- Input validation.
- Evidence ingestion.
- OCR handling.
- Whisper integration boundaries (`faster-whisper`).
- Local Ollama LLM structured outputs and fallback boundaries.
- Entity extraction.
- Entity normalization.
- Cross-case linking.
- Graph construction.
- Community detection.
- Geospatial enrichment.
- Risk formula.
- Threat Fusion.
- Watchlist behavior.
- Analyst confirmation/rejection.
- API endpoints.
- Error handling.
- Edge cases.

Use deterministic test data wherever possible.

Tests must not depend on live external services unless explicitly designed as integration tests.

---

## 27. Error Handling

Errors must fail safely.

If a module fails:

```
Module Failure
     ↓
Record Failure
     ↓
Preserve Existing Evidence
     ↓
Continue Where Possible
     ↓
Inform Analyst
```

Never silently replace missing intelligence with fabricated results.

A failed LLM call must not be treated as a successful analysis.

---

## 28. Development Workflow

Before implementing a feature:

1. Read the relevant architecture section.
2. Understand the existing repository.
3. Identify the correct module.
4. Check whether the functionality already exists.
5. Reuse existing utilities/components.
6. Implement the smallest correct change.
7. Validate inputs and outputs.
8. Test the change.
9. Check for regressions.
10. Update documentation when architecture changes.

Do not rewrite working components unnecessarily.

---

## 29. Change Rules

When modifying existing code:
- Preserve existing functionality unless explicitly instructed otherwise.
- Do not change APIs unnecessarily.
- Do not rename important modules without reason.
- Do not remove features without confirmation.
- Do not introduce breaking changes silently.
- Keep changes scoped to the requested feature.
- Do not replace the configured local LLM (`LLM_MODEL_NAME`), PostgreSQL, NetworkX, LangGraph, or core architectural boundaries without an explicit project decision.

---

## 30. Documentation Rules

Important architectural decisions must be documented.

Documentation should explain:
- What the component does.
- Why it exists.
- Inputs.
- Outputs.
- Dependencies.
- Limitations.
- Integration points.
- Whether the behavior is deterministic or model-based.

Do not document capabilities that the implementation does not actually provide.

When implementation changes the architecture, update the architecture documentation.

---

## 31. Dependency Rules

Before adding a dependency:

1. Check whether the functionality already exists in the project.
2. Check whether an existing dependency can solve the problem.
3. Add a new dependency only when justified.
4. Keep versions compatible.
5. Update dependency configuration/documentation.
6. Explain why the dependency is necessary.
7. Avoid dependency bloat.

---

## 32. AI Coding Assistant Rules

When an AI coding assistant modifies SentinelAI:

**MUST:**
- Inspect existing code before modifying it.
- Follow the final SentinelAI architecture.
- Reuse existing components.
- Preserve working functionality.
- Keep changes modular.
- Follow the defined module boundaries.
- Use the configured local Ollama LLM (`LLM_MODEL_NAME`, default `qwen3:4b`) according to its assigned roles.
- Preserve human-in-the-loop behavior.
- Keep outputs evidence-grounded.
- Test modified functionality.
- Clearly identify assumptions.
- Update documentation when architectural behavior changes.

**MUST NOT:**
- Invent files unnecessarily.
- Invent APIs.
- Invent datasets.
- Invent integrations.
- Invent model performance.
- Invent credentials.
- Claim an implementation exists when it does not.
- Replace the architecture without justification.
- Introduce unnecessary microservices.
- Introduce a message broker.
- Introduce a dedicated graph database.
- Create a standalone fifth geospatial agent.
- Turn SentinelAI into an autonomous law-enforcement system.
- Allow the LLM to invent risk scores, evidence, relationships, or watchlist matches.
- Treat synthetic data as real investigation data.

---

## 33. Feature Acceptance Criteria

A feature is complete only when:

- [ ] The implementation exists.
- [ ] It integrates with the existing architecture.
- [ ] Inputs are validated.
- [ ] Outputs follow the expected schema.
- [ ] Errors are handled.
- [ ] Relevant tests exist.
- [ ] The feature does not fabricate information.
- [ ] Existing functionality still works.
- [ ] Security boundaries are preserved.
- [ ] Documentation is updated when necessary.

---

## 34. Final Engineering Principle

> Evidence first, intelligence second, human decision always.

Every component should improve the analyst's ability to understand evidence, relationships, suspicious patterns, and connected cases without pretending that AI-generated conclusions are unquestionable facts.

The system should remain:

**Evidence-grounded → Explainable → Auditable → Human-reviewed.**
