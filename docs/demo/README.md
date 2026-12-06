# SentinelAI Final Academic MVP — Presentation & QA Package

> **Model**: `qwen3:4b` (`LATENCY_TARGET_SECONDS=120`) + `faster-whisper` (`small`, CPU `int8`)  
> **Scope**: **Synthetic demonstration data only** (`backend/sentinel/data/demo_scenario.json`, `backend/sentinel/data/demo_evidence/`)

## Documentation Index

- **[Demo Runbook](../DEMO_RUNBOOK.md)** — Prerequisites, `scripts/start_demo.ps1`, seeded demo case UUIDs, presentation route order, and recovery procedures.
- **[Presenter Script (7–10 Min)](PRESENTER_SCRIPT.md)** — Timestamped live walkthrough actions and evaluator talking points.
- **[Feature Matrix, Academic Explanation & Fallback Plan](FEATURE_MATRIX_AND_OVERVIEW.md)** — Per-feature verification table, verified `n=300` calibration metrics, and live contingency playbook.

## Captured QA Walkthrough Screens (`1440×900`, Zero Console/Page Errors)

| Step | Screen | Screenshot |
|---|---|---|
| 1 | Analyst Sign-In (`/login`) | [01_login.png](screens/01_login.png) |
| 2 | Investigation Overview (`/`) | [02_overview.png](screens/02_overview.png) |
| 3 | Complaints Queue (`/queue`) | [03_complaints.png](screens/03_complaints.png) |
| 4 | New Complaint Intake with `.wav` + `.png` (`/intake`) | [04_new_complaint.png](screens/04_new_complaint.png) |
| 5 | Pre-Analysis Case View with `<audio>` Player (`/cases/:id`) | [05_case_before_analysis.png](screens/05_case_before_analysis.png) |
| 6 | Live Background Processing Poll (`3s`) | [06_case_during_analysis.png](screens/06_case_during_analysis.png) |
| 7a | Completed Report (`100/100 HIGH`, Whisper Transcript, Honest Host OCR Status) | [07_case_completed_report.png](screens/07_case_completed_report.png) |
| 7b | Uploaded Notice Preview & Quoted `qwen3:4b` Signal Cards | [07b_case_findings.png](screens/07b_case_findings.png) |
| 8 | Syndicate Entity & Network Graph (`/graph?caseId=...`) | [08_entity_graph.png](screens/08_entity_graph.png) |
| 9a | Analyst Two-Step Confirmation & Peer Re-Score | [09_analyst_review.png](screens/09_analyst_review.png) |
| 9b | Auto-Enrolled Fraud Watchlist (`/watchlist`) | [09b_watchlist_updated.png](screens/09b_watchlist_updated.png) |
| 10 | Legitimate Contrast Case (`0/100 LOW`, `Legitimate`) | [10_legitimate_contrast.png](screens/10_legitimate_contrast.png) |
