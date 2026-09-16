# Product Requirements Document

## 1. Overview
SentinelAI is a decision-support intelligence platform for cybercrime analysts, purpose-built to detect and connect related digital arrest scam cases in India. It ingests evidence submitted after a scam has already been reported — call recordings, complaint text, chat screenshots, transaction and UPI records — and produces an explainable, risk-scored alert that shows an analyst not just that a case looks suspicious, but why, and whether it connects to other known cases.

This PRD reflects the four-agent architecture (Voice Intelligence, Fraud Intelligence, Graph + Geo Intelligence, Threat Fusion) established in the SentinelAI Project Audit & Optimization Report, translated into implementation-ready product requirements.

## 2. Problem Statement
Digital arrest scam complaints in India are filed and investigated largely in isolation. Even when two complaints share the same phone number, UPI ID, or mule bank account — a strong signal of an organized fraud ring rather than an isolated incident — nothing currently connects them automatically. Analysts must notice these connections manually, if at all, which slows investigation and lets active fraud rings keep operating against new victims.

> **Confirmed:** the problem domain, target scam category, and general workflow (evidence in → analysis → fused risk score → analyst alert → human decision) come directly from the SentinelAI brief and audit.

## 3. Product Vision
Give a cybercrime analyst, in the time it takes to read one alert, the picture a human investigator would otherwise only piece together after manually cross-referencing dozens of case files: is this case connected to others, why does the system think it's high-risk, and what should happen next.

## 4. Goals
- G1: Automatically detect when a new case shares a fraud-relevant entity (phone number, UPI ID, bank account) with a prior case.
- G2: Produce a risk score for every case with a plain-language explanation, not a bare number.
- G3: Let an analyst confirm or reject a case in one action, with that decision immediately strengthening the system's fraud watchlist.
- G4: Demonstrate the full pipeline end-to-end against a clearly-labeled synthetic dataset containing at least one planted, multi-case fraud ring.

## 5. Non-Goals
- Live interception or analysis of an in-progress call.
- Autonomous law-enforcement action of any kind (blocking funds, contacting suspects, notifying police without human review).
- Replacing I4C's Suspect Registry, Pratibimb, or Samanvay platforms — SentinelAI is complementary, not a substitute.
- Guaranteeing real-world fraud prevention or a specific real-world accuracy percentage (no real-world dataset exists to validate against).
- Production-scale, multi-tenant infrastructure.

## 6. Target Users
Cybercrime analysts and investigators at state/UT cyber cells and financial-fraud triage units who currently review digital arrest complaints and decide which to escalate.

> **Assumption:** the primary user is a working analyst, not a supervisor, administrator, or citizen. Supervisor/admin views are listed under Future Considerations (Section 28) unless stated otherwise.

## 7. User Personas

**Persona A — Priya, Cyber Cell Sub-Inspector**
Handles roughly 15-20 new digital-arrest complaints a week at a district cyber cell. Currently cross-references phone numbers and account numbers against past cases manually, using spreadsheets and memory. Limited time per case; needs a fast, plain-language reason to prioritize one case over another.

**Persona B — Arjun, State Cybercrime Analyst**
Reviews escalated and high-value cases, coordinates across jurisdictions when a fraud ring spans multiple districts. More comfortable with technical detail; wants to see the underlying entity graph, not just a summary score.

> **Assumption:** both personas are illustrative, built from the target-user description in the audit rather than direct user research. Validate with real analyst input before finalizing.

## 8. User Stories
- As Priya, I want new alerts sorted by risk score, so that I work on the most urgent cases first.
- As Priya, I want a plain-language reason for a case's risk score, so that I can justify prioritizing it without needing technical training.
- As Arjun, I want to see the entity graph connecting a case to others, so that I can assess the size and structure of a fraud ring.
- As Arjun, I want to confirm or reject an alert, so that the watchlist reflects verified outcomes rather than raw model output.
- As Priya, I want to know when a case has already been reviewed, so that I don't duplicate another analyst's work.

## 9. User Journeys

### Journey 1 — New case becomes an alert (system-driven, analyst-observed)

```mermaid
flowchart TD
    A[Evidence submitted: call recording, complaint text, or transaction record] --> B[Ingestion and normalization]
    B --> C{Parallel agent analysis}
    C --> D[Voice Intelligence]
    C --> E[Fraud Intelligence]
    C --> F[Graph plus Geo Intelligence]
    D --> G[Threat Fusion]
    E --> G
    F --> G
    G --> H[Risk-scored, explained alert created]
    H --> I[Alert appears on analyst dashboard]
```

| State | Description |
|---|---|
| Entry point | New evidence is submitted (upload, or a synthetic case injected into the pipeline for demo purposes) |
| User action | None required — this stage is fully automated |
| System response | Evidence is normalized, analyzed by all three agents in parallel, then fused into one risk-scored, explained case |
| Next state | Alert appears in the analyst's queue |
| Success state | A complete alert with risk score, priority tier, and plain-language explanation is visible on the dashboard |
| Empty state | No prior case shares any entity with this case — risk score reflects Voice/Fraud signals only, explanation states "no prior case connections found" |
| Loading state | Dashboard shows a "processing" status on the case row until Fusion completes |
| Error state | If any agent fails (e.g. ASR fails on corrupted audio), the case still reaches Fusion with a "partial analysis" flag noting which signal is missing, rather than the alert being blocked entirely |
| Permission restrictions | Not applicable at this stage — no analyst action yet |
| Edge cases | Duplicate evidence submitted for the same case; evidence with no extractable entities at all |

### Journey 2 — Analyst reviews and closes an alert

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Scored: Threat Fusion completes
    Scored --> UnderReview: Analyst opens the alert
    UnderReview --> Confirmed: Analyst confirms fraud
    UnderReview --> Rejected: Analyst marks false positive
    Confirmed --> Closed: Watchlist updated
    Rejected --> Closed: No watchlist update
    Closed --> [*]
```

| State | Description |
|---|---|
| Entry point | Analyst opens an alert from the dashboard queue |
| User action | Analyst reviews the risk score, explanation, and (if present) the entity graph, then selects Confirm or Reject |
| System response | On Confirm: entities are added to/reinforced on the fraud watchlist, and any other case sharing those entities is immediately re-scored. On Reject: the case closes with no watchlist change |
| Next state | Case moves to Closed |
| Success state | Case is closed with a recorded outcome; if confirmed, at least one entity is now on the watchlist |
| Empty state | If the case has no connected entities, the entity-graph panel shows "no linked cases" instead of an empty chart |
| Loading state | Confirm/Reject action shows a brief saving indicator before the case list updates |
| Error state | If the watchlist update fails to save, the analyst sees an explicit retry prompt — the case must not silently close without the outcome being recorded |
| Permission restrictions | Only an authenticated analyst account may confirm or reject an alert |
| Edge cases | Two analysts opening the same alert at the same time (see Section 18); an analyst attempting to reject a case already confirmed by someone else |

> **Open Question:** should a Closed case be reopenable if new evidence later contradicts the recorded outcome? Not specified in the source material.

## 10. Scope

### In Scope
- Four-agent pipeline: Voice Intelligence, Fraud Intelligence, Graph + Geo Intelligence, Threat Fusion (per the optimized audit).
- Ingestion/normalization for call recordings, text complaints, and transaction/UPI records.
- Entity extraction, cross-case linking, and a fraud watchlist.
- Explainable, risk-scored, prioritized alerts.
- Analyst dashboard: alert queue, alert detail view, entity graph view, confirm/reject action.
- A synthetic dataset with at least one planted multi-case fraud ring for demonstration.

### Out of Scope
- Live call interception or real-time in-call analysis.
- Integration with real I4C/NCRP data or systems.
- Citizen-facing reporting app.
- Multi-analyst collaboration features beyond basic confirm/reject.
- Any language support beyond English and Hindi (including code-switching) for the initial version.

## 11. Functional Requirements

### 11.1 Ingestion & Normalization

#### FR-001 — Accept call recording evidence
**Requirement:** The system MUST accept an uploaded audio file as evidence for a case.
**Reason:** Call recordings are the primary evidence source for digital arrest scams.
**Acceptance Criteria:**
- Given a supported audio file (e.g. WAV, MP3), when it is uploaded, then the system creates a new Case record with the file attached and status `Submitted`.
- Given an unsupported file type, when upload is attempted, then the system rejects it with a clear error message naming the accepted formats.

#### FR-002 — Accept text-based complaint evidence
**Requirement:** The system MUST accept complaint text and transaction/UPI records as structured or semi-structured input.
**Reason:** Not every case includes a call recording; text complaints and transaction data are equally valid evidence.
**Acceptance Criteria:**
- Given complaint text and optional transaction fields, when submitted, then a Case record is created with those fields populated.

#### FR-003 — Normalize evidence into a structured Case object
**Requirement:** The system MUST convert all accepted evidence types into a single, consistent Case data structure before any agent processes it.
**Reason:** Every downstream agent depends on consistently-shaped input (identified as a gap in Step 9 of the audit).
**Acceptance Criteria:**
- Given any accepted evidence type, when normalization completes, then the resulting Case object has a unique case ID, a timestamp, and populated fields for whichever evidence types were provided.

### 11.2 Voice Intelligence Agent

#### FR-004 — Transcribe call audio
**Requirement:** The system MUST transcribe uploaded call audio into text.
**Reason:** Downstream language-pattern analysis operates on text, not audio.
**Acceptance Criteria:**
- Given a Case with an attached audio file, when Voice Intelligence runs, then a transcript is attached to the Case.

#### FR-005 — Detect authority-impersonation language
**Requirement:** The system MUST flag transcript segments matching authority-impersonation patterns (e.g. claims of being police, CBI, ED, RBI, or telecom-regulator officials).
**Reason:** One of the two defining linguistic markers of a digital arrest script.
**Acceptance Criteria:**
- Given a transcript containing an authority-impersonation phrase, when Voice Intelligence runs, then the output includes a `signal: authority_impersonation` flag with a confidence score and the matched excerpt.

#### FR-006 — Detect urgency/fear-pressure language
**Requirement:** The system MUST flag transcript segments matching urgency or fear-based pressure tactics (e.g. threats of arrest, demands for secrecy, time-limited ultimatums).
**Reason:** The second defining linguistic marker of a digital arrest script; together with FR-005 this is the reusable Cialdini-principle feature set from the phishing-detection project.
**Acceptance Criteria:**
- Given a transcript containing urgency/fear language, when Voice Intelligence runs, then the output includes a `signal: urgency_fear` flag with a confidence score and the matched excerpt.

#### FR-007 — Support Hindi-English code-switched audio
**Requirement:** The system SHOULD correctly transcribe and analyze audio that switches between Hindi and English within the same call.
**Reason:** Most real digital-arrest calls in India are not monolingual; a Voice agent that only handles clean English will miss most real cases.
**Acceptance Criteria:**
- Given audio containing Hindi-English code-switching, when Voice Intelligence runs, then transcription accuracy and signal detection remain within an agreed tolerance of the English-only baseline.

> **Open Question:** what accuracy tolerance is acceptable for FR-007? No baseline has been established — recommend validating against a small hand-labeled code-switched sample before finalizing a number.

### 11.3 Fraud Intelligence Agent

#### FR-008 — Classify case into a scam typology
**Requirement:** The system MUST assign each case a typology label from a defined taxonomy (e.g. law-enforcement impersonation, courier/parcel scam, SIM-deactivation threat).
**Reason:** Gives analysts and Fusion a consistent vocabulary, and aligns SentinelAI's output with how NCRP/I4C already categorizes complaints.
**Acceptance Criteria:**
- Given a normalized Case with transcript and/or complaint text, when Fraud Intelligence runs, then exactly one primary typology label is attached, with a confidence score.

> **Open Question:** the exact typology taxonomy has not been defined. **Recommendation:** base it on publicly described NCRP financial-fraud categories rather than inventing a new one.

#### FR-009 — Match case identifiers against the fraud watchlist
**Requirement:** The system MUST check every extracted phone number, UPI ID, and bank account against the current fraud watchlist.
**Reason:** The mechanism that lets a previously-confirmed fraud entity immediately raise the risk of a brand-new case.
**Acceptance Criteria:**
- Given a Case with an identifier that exists on the watchlist, when Fraud Intelligence runs, then the output includes a `watchlist_match: true` flag naming the matched entity and the prior case(s) it came from.

### 11.4 Graph Intelligence Agent (includes geo enrichment)

#### FR-010 — Extract entities from case evidence
**Requirement:** The system MUST extract phone numbers, UPI IDs, and bank account numbers mentioned in a case's transcript, complaint text, or transaction data.
**Reason:** Entities are the unit that cross-case linking operates on.
**Acceptance Criteria:**
- Given a Case containing at least one identifiable entity, when Graph Intelligence runs, then each entity is stored as a distinct, typed record linked to the Case.

#### FR-011 — Link cases sharing one or more entities
**Requirement:** The system MUST create a link between any two cases that share at least one entity.
**Reason:** The core "connect related entities" capability the platform is built around.
**Acceptance Criteria:**
- Given two cases that share an entity, when Graph Intelligence runs on the newer case, then a link is created between the two cases, visible in the entity graph.

#### FR-012 — Detect fraud-ring clusters
**Requirement:** The system MUST identify clusters of two or more linked cases and label them as a potential fraud ring.
**Reason:** A single shared entity is a link; three or more cases converging on the same identifiers is a ring — analysts need this distinction surfaced, not just a raw graph.
**Acceptance Criteria:**
- Given three or more cases connected via shared entities, when Graph Intelligence runs, then those cases are grouped under a single cluster ID visible to the analyst.

#### FR-013 — Geo-tag cases with available location data
**Requirement:** The system SHOULD attach available location data (victim-reported location, bank-branch location of a flagged account) to a case as a graph attribute.
**Reason:** Per the audit's Step 6 simplification, geo data is retained as an enrichment on the graph, not a separate scoring pipeline.
**Acceptance Criteria:**
- Given a case with available location data, when Graph Intelligence runs, then the location is stored as an attribute on the case node and is visible in the entity graph view, without independently affecting the risk score.

#### FR-014 — Maintain and update the fraud watchlist
**Requirement:** The system MUST add an entity to the fraud watchlist when an analyst confirms a case containing that entity, and MUST make that update immediately available to FR-009.
**Reason:** The feedback mechanism that makes the system proactive rather than static.
**Acceptance Criteria:**
- Given an analyst confirms a case, when the confirmation is saved, then every entity in that case is added to (or reinforced on) the watchlist within the same transaction.

### 11.5 Threat Fusion Agent

#### FR-015 — Compute a composite risk score
**Requirement:** The system MUST compute a single risk score (0-100) for each case, combining Voice, Fraud, and Graph+Geo signals.
**Reason:** Analysts need one number to triage by, even though the underlying signals are richer.
**Acceptance Criteria:**
- Given outputs from all three analysis agents, when Threat Fusion runs, then a numeric risk score between 0 and 100 is attached to the case.

> **Recommendation, not yet confirmed:** use priority tiers of High (≥70), Medium (40-69), Low (<40) as a starting point; tune once the synthetic dataset produces a real score distribution.

#### FR-016 — Generate a plain-language explanation
**Requirement:** The system MUST generate a short, plain-language explanation listing the top contributing signals for every risk score.
**Reason:** A score without a reason is not actionable or defensible — the central finding of Step 4 in the audit.
**Acceptance Criteria:**
- Given a computed risk score, when Threat Fusion runs, then the explanation names at least the single highest-contributing signal (e.g. "authority-impersonation language detected" or "linked to 2 prior confirmed cases via shared UPI ID").

#### FR-017 — Assign a priority tier to each case
**Requirement:** The system MUST assign each case a priority tier (High / Medium / Low) derived from its risk score.
**Reason:** Supports FR-018 (sorted alert queue) and gives analysts a fast visual triage cue.
**Acceptance Criteria:**
- Given a risk score, when Threat Fusion runs, then a priority tier is attached using the current threshold configuration.

### 11.6 Analyst Dashboard & Feedback

#### FR-018 — Display alerts sorted by priority and risk score
**Requirement:** The system MUST display the analyst's alert queue sorted by priority tier, then by risk score within tier.
**Acceptance Criteria:**
- Given multiple open alerts, when the analyst opens the dashboard, then High-priority alerts appear above Medium, which appear above Low, with the highest score first within each tier.

#### FR-019 — Display explanation and supporting evidence
**Requirement:** The system MUST show the plain-language explanation, contributing signals, and underlying evidence (transcript excerpt, matched entity, prior linked cases) when an analyst opens an alert.
**Acceptance Criteria:**
- Given an open alert, when the analyst views it, then every signal referenced in the explanation is traceable to the specific evidence that produced it.

#### FR-020 — Confirm or reject an alert
**Requirement:** The system MUST let an authenticated analyst mark an alert as Confirmed (true fraud) or Rejected (false positive).
**Acceptance Criteria:**
- Given an open alert, when the analyst selects Confirm or Reject, then the case status updates to Closed and the outcome is permanently recorded.

#### FR-021 — Update watchlist immediately on confirmation
**Requirement:** The system MUST trigger FR-014 as part of the same action as FR-020's Confirm path.
**Acceptance Criteria:**
- Given an analyst confirms a case, when the action completes, then the watchlist reflects the new entity within the same response — not on a delay or batch job.

#### FR-022 — Display the entity graph for a case
**Requirement:** The system MUST provide a visual entity graph showing a case's connections to other cases via shared entities.
**Acceptance Criteria:**
- Given a case with at least one linked case, when the analyst opens the entity graph view, then all directly linked cases are shown with the specific shared entity labeled on the connecting edge.

## 12. UX Requirements
- The dashboard MUST distinguish priority tiers using both color and a text label, not color alone, so it remains usable for colorblind analysts.
- Every risk score MUST be shown with its explanation on the same screen — never a bare number requiring a second click to justify.
- The Confirm/Reject action MUST require a single click/tap plus one confirmation step, to keep the feedback loop low-friction.
- Loading states MUST appear for any action that is not instantaneous, including case scoring and watchlist updates.
- The entity graph view MUST keep the case's own node visually distinguished from linked cases (see FR-022).

## 13. Business Rules
- A case is added to the fraud watchlist only after explicit analyst confirmation — never automatically from a model output alone. This is a deliberate human-in-the-loop constraint, not a technical limitation.
- Risk score tiers: High ≥70, Medium 40-69, Low <40.

> **Recommendation, not yet confirmed** — see FR-015.
- A case's status, once Closed, is not automatically reopened by new incoming evidence.

> **Open Question:** should new evidence pointing to a previously-closed case trigger a re-review flag? Not specified.

## 14. Permissions & Roles

| Role | Permissions |
|---|---|
| Analyst (Single User) | View alert queue, view case detail and entity graph, confirm/reject alerts, manual watchlist entry/removal |

> **Simplified Access Model:** The system operates with a single unified `Analyst` role with complete operational oversight, triage authority, and manual watchlist registry controls. Multi-role/Administrator overhead has been eliminated for streamlined operational triage efficiency.

## 15. Data Requirements

| Entity | Key fields |
|---|---|
| Case | case_id, status, submitted_at, transcript, complaint_text, transaction_data, risk_score, priority_tier, explanation |
| Entity (phone / UPI / account) | entity_id, type, value, first_seen_case_id, on_watchlist (boolean) |
| CaseEntityLink | case_id, entity_id |
| Cluster (fraud ring) | cluster_id, member_case_ids, created_at |
| WatchlistEntry | entity_id, confirmed_by_case_id, added_at |
| AnalystAction | case_id, analyst_id, action (confirm/reject), timestamp |
| Analyst | analyst_id, name, role (analyst) |

> **Updated:** added the Analyst entity as the FK target for AnalystAction.analyst_id, matching `architecture.md` Section 7 — a gap in the original draft. The rest of this schema remains a first-draft, not a confirmed data model.

## 16. Technical Requirements
- **Architecture (updated):** a single-process modular monolith — one backend process, four internal modules, no network calls between them; LangGraph coordinates sequential and parallel calls. More precise than the original "service-per-agent" phrasing; see `architecture.md` Section 4.
- **Agent orchestration:** LangGraph, consistent with prior LangChain/MCP work.
- **Speech-to-text:** Whisper (multilingual) for FR-004/FR-007.
- **NLP / typology classification (updated):** a prompted Qwen3-8B call, self-hosted (e.g. via Ollama), for FR-005, FR-006, FR-008 — not a trained classifier. No labeled training data exists or is planned; hand-labeling one before building anything would stack a second data problem on top of the synthetic dataset itself.
- **Graph & entity linking:** NetworkX with Louvain community detection for FR-010 through FR-012.
- **Explainability (updated):** SHAP no longer applies — there are no trained/learned classification components left in the resolved design. Explainability instead comes from structured evidence objects plus prompting Qwen3-8B to cite the specific signal it used, feeding FR-016. See `architecture.md` Section 9.
- **Model serving (new):** Qwen3-8B needs a local serving process (PROPOSED: Ollama) with GPU access or a quantized CPU setup — new infrastructure a hosted-API model would not have required.
- **Backend:** FastAPI.
- **Frontend:** React.
- **Storage:** PostgreSQL for the schema in Section 15.

> **Open Question:** what authentication mechanism should gate analyst actions (FR-020)? **Assumption for MVP scope:** a simple single-role login is sufficient for a hackathon demo; production-grade auth (SSO, MFA) is a Future Consideration.

## 17. Non-Functional Requirements
- The system SHOULD produce a risk-scored, explained alert within a demo-reasonable time of evidence submission.

> **Open Question, higher priority than before:** is there a specific latency target (e.g. under 30 seconds per case)? Not specified — recommend setting one once the ASR/NLP pipeline's real runtime is measured. This moved from a low-urgency gap to worth resolving before demo day: every case now triggers three separate Qwen3-8B calls (Voice, Fraud, Fusion) against a self-hosted model, so per-case latency depends on demo hardware in a way it wouldn't have with a hosted API.
- The system MUST remain functional with a synthetic dataset large enough to demonstrate one multi-case fraud ring (minimum 3 linked cases plus surrounding unlinked cases for contrast).
- Production-scale availability, multi-tenancy, and horizontal scaling are explicitly deferred (Non-Goal, Section 5).

## 18. Error Handling & Edge Cases

| Scenario | Expected behavior |
|---|---|
| Corrupted or unsupported audio file | Rejected at upload (FR-001) with a specific error; the case is not silently dropped |
| One agent fails while others succeed | Case still reaches Fusion with a "partial analysis" flag noting which signal is missing, rather than blocking the alert (see Journey 1) |
| Two analysts open the same alert simultaneously | Second analyst sees a "currently being reviewed by [analyst]" notice; the first analyst's confirm/reject action wins |
| Analyst attempts to act on an already-Closed case | Action is blocked with a message showing the existing outcome and who recorded it |
| Case has no extractable entities at all | Graph Intelligence returns an empty link set rather than an error; risk score is computed from Voice/Fraud signals only |
| Duplicate evidence submitted for an existing case | System MUST detect and merge into the existing Case rather than creating a duplicate |
| Watchlist update fails to save after confirmation | Confirm action is not considered complete until the watchlist write succeeds; analyst sees an explicit retry prompt rather than a false success message |
| Adversarial/evasive scam scripts (rephrased to avoid known trigger phrases) | Out of scope for MVP detection guarantees — flagged under Risks (Section 22), not solved by this PRD |

> **Open Question:** what precisely defines "duplicate evidence" — same audio file hash, same phone number within a time window, or analyst-flagged? Not specified.

## 19. Security & Privacy
- Call recordings and transcripts contain voice biometric data and MUST be treated as sensitive personal data.
- Financial identifiers (UPI IDs, bank account numbers) MUST be treated as sensitive and access-limited to authenticated analyst roles.
- All demo/development data MUST be synthetic; no real complainant data should be used without an explicit, separately-governed data-sharing agreement (none exists at time of writing).

> **Open Question:** what data retention period applies to case evidence, and does it need to align with the Digital Personal Data Protection Act, 2023? Flagged as a Future Consideration (Section 28) rather than an MVP blocker, since MVP data is synthetic.

## 20. Analytics & Success Metrics
- % of planted synthetic fraud-ring cases correctly linked by Graph Intelligence (target: 100% on the controlled demo dataset — a QA correctness check against known ground truth, not a real-world accuracy claim).
- % of explanations that name at least one specific, evidence-traceable signal (target: 100%, per FR-016/FR-019).
- Average end-to-end processing time per case (baseline to be established, see Section 17).
- False-positive rate on the synthetic dataset (requires deliberately including non-fraud cases in the synthetic set to measure).

## 21. Dependencies
- Synthetic dataset generation — blocks all agent development and testing (see Roadmap Phase 1 in the audit).
- Whisper, Qwen3-8B, NetworkX, LangGraph, FastAPI, React, PostgreSQL — all open-source/open-weight, no licensing or procurement cost.
- **Updated:** self-hosting Qwen3-8B is a hardware dependency, not just a software one — GPU access or a quantized CPU setup is needed to run it at usable latency (see `architecture.md` Sections 11, 13). This wasn't a factor under the original "no procurement dependency" framing, which assumed a hosted API.
- No external data or API dependency is required for MVP scope, since no real government dataset is used.

## 22. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| No real dataset exists to validate detection accuracy | Use a clearly-labeled synthetic dataset grounded in real reporting patterns; state this openly rather than implying real-world validation |
| Code-switched audio reduces ASR accuracy, or Qwen3-8B misreads code-switched signal language | Use Whisper's multilingual mode for transcription and validate signal-detection prompts against a hand-labeled code-switched sample (FR-007) |
| Overclaiming system capability to evaluators or stakeholders | Standardize on decision-support language throughout all materials (per audit Step 7) |
| Adversarial scam scripts evolve to evade keyword/pattern signals | Acknowledge as an ongoing limitation, not solved by MVP; logged as a Future Consideration |
| Watchlist grows unmanaged with no removal process | Analyst role (Section 14) provides manual correction; automated expiry is a Future Consideration |
| Self-hosted Qwen3-8B doesn't meet latency needs on available demo hardware | Confirm GPU/CPU capacity and run a latency check before committing to a hosting provider (see `architecture.md` Sections 11, 14) |

## 23. Rollout Strategy
For the hackathon context, "rollout" means demo-readiness rather than production deployment.
1. Build against the synthetic dataset only (Section 5, Non-Goals — no real data integration).
2. Internal run-through of the full pipeline before any live demo.
3. Demo script follows the workflow in Journey 1 and Journey 2, using the planted fraud-ring case as the centerpiece.

> Production rollout, phased real-world piloting, and any government-partner integration are explicitly Future Considerations (Section 28), not part of this PRD's scope.

## 24. QA & Acceptance Criteria
Every functional requirement in Section 11 carries its own Given/When/Then acceptance criteria; these are the primary QA contract. In addition:
- The synthetic dataset MUST include at least one multi-case fraud ring (for FR-011/FR-012 validation) and at least one isolated, unconnected case (for the empty-state paths in Journey 1 and FR-013).
- Every alert shown in a demo MUST be produced by the actual pipeline, not hand-authored — acceptance testing runs against live agent output, not mocked scores.

## 25. Launch Checklist
- [ ] Synthetic dataset finalized, including a planted fraud ring, and labeled as synthetic in all materials.
- [ ] All four agents (Voice, Fraud, Graph+Geo, Fusion) run end-to-end without manual intervention.
- [ ] Analyst dashboard displays alerts, explanations, and the entity graph correctly.
- [ ] Confirm/Reject action updates the watchlist and re-scores connected cases live.
- [ ] All demo materials (slides, README, spoken script) use decision-support language, with no live-interception or autonomous-action claims.
- [ ] Demo script rehearsed against Journey 1 and Journey 2 end-to-end.

## 26. Open Questions
1. Should a Closed case be reopenable if new evidence later contradicts the recorded outcome? (Section 9, Journey 2)
2. What accuracy tolerance is acceptable for Hindi-English code-switched audio relative to English-only? (FR-007)
3. What is the confirmed scam typology taxonomy? (FR-008)
4. Are the proposed risk score tiers (High ≥70 / Medium 40-69 / Low <40) acceptable, or should they be tuned against real score distributions first? (FR-015, Section 13)
5. What authentication mechanism gates analyst actions? (Section 16)
6. Is there a specific latency target for end-to-end case processing? (Section 17)
7. What precisely defines "duplicate evidence" for merge purposes? (Section 18)
8. What data retention period applies to case evidence, and is DPDP Act alignment required even for synthetic-data MVP scope? (Section 19)
9. Streamlined single Analyst access model adopted for MVP with full watchlist management authority (Section 14).

## 27. Assumptions
1. The primary user is a working analyst (Section 6).
2. A single-role (analyst) login is used for operational workflows; multi-user RBAC is deferred (Section 16).
3. English and Hindi (including code-switching) are the only languages in scope for the initial version (Section 10).
4. All MVP/demo data is synthetic; no real complainant data is used (Section 19).
5. The data model in Section 15 is a first-draft schema, not a confirmed final structure.
6. The Analyst possesses full operational triage and watchlist management authority (Section 14).

## 28. Future Considerations
- Multi-language support beyond English/Hindi.
- Real integration or data-sharing partnership with I4C/NCRP infrastructure.
- Production-scale, multi-tenant infrastructure and horizontal scaling.
- Supervisor/admin analytics dashboard (aggregate trends, team workload).
- Multi-analyst collaboration features beyond basic confirm/reject.
- Automated watchlist entry expiry or confidence decay over time.
- Formal data-retention and DPDP Act compliance program, once any real data is involved.
- Adversarial-robustness work as scam scripts evolve to evade current signals.
- Citizen-facing reporting or status-check surface (explicitly out of scope for now, Section 5).
