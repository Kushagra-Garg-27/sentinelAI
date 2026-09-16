# SentinelAI — Implementation Roadmap

Expands the high-level roadmap in the audit (Step 14-J) and the PRD's Rollout Strategy (Section 23) into six actionable phases, each with objectives, exit criteria, and an FR/architecture.md cross-reference.

## How to read the timeline

Week numbers are relative, not calendar dates — I don't know your actual Review 1 / Review 2 dates from the FF No 180 template, so I've anchored phases to *those checkpoints* rather than invented dates. Assumes roughly a full-semester timeline (~16 weeks) for a 4-person team working part-time alongside other coursework. Adjust the week numbers once you know the real review dates; the phase order and exit criteria don't change even if the calendar does.

With four people, phases don't have to be strictly sequential — e.g. one person can start Phase 2's Voice module against stubbed ingestion output while Phase 1 is still being finished by someone else. The dependency that *does* matter: Phase 3 (Fusion) needs real outputs from Phase 2, and Phase 4 (Dashboard) needs something real to display, so those two are harder to parallelize away.

## Summary

| Phase | Focus | Est. weeks | Checkpoint |
|---|---|---|---|
| 0 | Foundations | 1–2 | — |
| 1 | Synthetic data + ingestion | 2–4 | — |
| 2 | Voice + Fraud Intelligence | 4–7 | **Review 1 target** |
| 3 | Graph Intelligence + Threat Fusion | 7–10 | — |
| 4 | Analyst dashboard + feedback loop | 10–13 | **Review 2 target** |
| 5 | Integration, testing & demo prep | 13–16 | Final submission/demo |

---

## Phase 0 — Foundations (Weeks 1–2)

**Objectives**
- [ ] Scaffold the repo to match the module structure in `rules.md` Section 23.
- [ ] Get Ollama serving a quantized Qwen3-8B running on real hardware — this resolves the deferred hardware question from `architecture.md` Section 14 in practice, not just on paper.
- [ ] Stand up PostgreSQL from the Section 7 DDL as a migration, not a hand-run script.
- [ ] Get a skeleton FastAPI backend and React frontend talking to each other and to Postgres — no real logic yet, just the wiring.
- [ ] Divide the four modules, the dashboard, and synthetic-data generation across the team.

**Exit criteria**
- [ ] Empty-but-running FastAPI app backed by the real schema.
- [ ] Qwen3-8B answers a test prompt via Ollama on whatever machine you'll actually develop and demo on.

## Phase 1 — Synthetic Data + Ingestion (Weeks 2–4)

**Objectives**
- [ ] Build the synthetic dataset: a planted fraud ring (3+ cases sharing a phone/UPI/bank identifier), isolated unconnected cases, and at least one deliberate non-fraud case for false-positive testing (PRD Section 24).
- [ ] Implement Ingestion & Normalization — audio, text, transaction, and screenshot intake, all converging on one `Case` record (FR-001, FR-002, FR-003).
- [ ] Wire up Tesseract OCR for screenshot text extraction only — not document authenticity (`architecture.md` Section 5.1).

**Exit criteria**
- [ ] Every evidence type can be POSTed to `/cases` and comes back as a correctly normalized, stored row.
- [ ] The synthetic dataset exists as a seed script and is labeled synthetic everywhere it appears.

## Phase 2 — Voice + Fraud Intelligence (Weeks 4–7)

**Objectives**
- [ ] Whisper transcription (FR-004).
- [ ] Prompted Qwen3-8B signal detection: authority-impersonation and urgency/fear language (FR-005, FR-006).
- [ ] Validate Hindi-English code-switched audio against a small hand-labeled sample — this is PRD open question #2, worth resolving here rather than discovering it late.
- [ ] Prompted Qwen3-8B typology classification (FR-008).
- [ ] Watchlist lookup query, even though the table will still be empty at this point (FR-009).

**Exit criteria**
- [ ] Given a synthetic case, Voice and Fraud Intelligence independently produce structured signal objects — type, confidence, excerpt — without Graph or Fusion existing yet.

> **Review 1 fits naturally here.** The two AI-heaviest modules are demonstrably working against real (synthetic) evidence, which turns the literature review's claims about Whisper and prompted-LLM signal detection into something you can actually show, not just cite.

## Phase 3 — Graph Intelligence + Threat Fusion (Weeks 7–10)

**Objectives**
- [ ] Regex-based entity extraction — phone, UPI, bank account (FR-010).
- [ ] Cross-case linking and Louvain clustering (FR-011, FR-012).
- [ ] Geo-tagging as a graph attribute only — it must not influence the risk score (FR-013, `architecture.md` Section 5.4).
- [ ] Watchlist write path (FR-014) — test with manually-seeded confirmed entities until Phase 4's feedback loop exists to populate it for real.
- [ ] The weighted risk-score formula, then a prompted Qwen3-8B call constrained to cite only the structured signals it's given (FR-015, FR-016, FR-017).

**Exit criteria**
- [ ] The planted fraud ring is detected end-to-end — three synthetic cases sharing an entity form a cluster.
- [ ] Fusion's output cites the actual shared entity in its explanation, not a generic justification.

## Phase 4 — Analyst Dashboard + Feedback Loop (Weeks 10–13)

**Objectives**
- [ ] Alert queue sorted by priority tier then score (FR-018).
- [ ] Case detail view: explanation, supporting evidence, entity graph (FR-019, FR-022).
- [ ] Confirm/Reject action, wired atomically to a watchlist update on confirm (FR-020, FR-021).
- [ ] Analyst authentication and security controls (`rules.md` Section 12).

**Exit criteria**
- [ ] An analyst opens the dashboard, reviews an alert's full evidence trail, confirms it, and watches the watchlist update immediately — demonstrated live end-to-end, not simulated with fixtures.

> **Review 2 fits naturally here.** The full pipeline is now integrated with a human in the loop, which lines up closely with the PRD's Launch Checklist (Section 25).

## Phase 5 — Integration, Testing & Demo Prep (Weeks 13–16)

**Objectives**
- [ ] Full run against the complete synthetic dataset per the PRD's QA & Acceptance Criteria (Section 24).
- [ ] Latency check on the real three-Qwen3-8B-calls-per-case pipeline, on the actual hosting hardware — this was flagged as a higher-priority open question after the self-hosting decision.
- [ ] Work through the Launch Checklist (PRD Section 25) line by line.
- [ ] Rehearse the demo script (audit Step 14-K) start to finish, more than once.
- [ ] A documentation pass: confirm `architecture.md`, `PRD.md`, and `rules.md` still describe the system as it was actually built, not as it was originally planned — the same accuracy check this conversation has been running on the documents, now run against the finished code.

**Exit criteria**
- [ ] Every Launch Checklist item is checked.
- [ ] The demo has been rehearsed end-to-end at least once.
- [ ] Nothing in the documentation contradicts what the running system actually does.
