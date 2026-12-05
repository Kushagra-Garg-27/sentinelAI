# SentinelAI Live Demo Walkthrough

> **Model**: `qwen3:4b` (`LLM_DISABLE_THINKING=true`, `LATENCY_TARGET_SECONDS=120`) | **Captured**: `2026-12-05 06:48 UTC` | **Scope**: **synthetic data only** (`backend/sentinel/data/demo_scenario.json`).

Generated automatically by [`frontend/e2e/demo_walkthrough.py`](../../frontend/e2e/demo_walkthrough.py) against a fresh SQLite database seeded via `python -m sentinel.scripts.preflight --require-llm --seed-demo` (`0` console errors, `0` page errors).

## Walkthrough Steps & Measured Elapsed Times

| Step | Elapsed (s) | Screenshot |
|---|---:|---|
| 0. Preflight & Demo Seed (5 synthetic cases) | 242.29 | — |
| 1. Analyst Login Screen (empty form) | 3.13 | [01_login.png](screens/01_login.png) |
| 2. Command Center Dashboard | 1.29 | [02_dashboard.png](screens/02_dashboard.png) |
| 3. Incident Triage Queue | 0.78 | [03_queue.png](screens/03_queue.png) |
| 4. Case Modal & Score Breakdown | 0.89 | [04_modal_briefing.png](screens/04_modal_briefing.png) |
| 5. Syndicate Entity Graph | 0.88 | [05_modal_graph.png](screens/05_modal_graph.png) |
| 6. Fast Analyst Confirmation (0.28s) | 0.28 | [06_confirm_done.png](screens/06_confirm_done.png) |
| 7. Watchlist Auto-Enrollment | 0.94 | [07_watchlist.png](screens/07_watchlist.png) |
| 8. Reopened Peer Ring Case (Watchlist Hit) | 2.53 | [08_peer_reopened.png](screens/08_peer_reopened.png) |

## Screens

### 1. Analyst Login Screen (empty form) (3.13s)
![1. Analyst Login Screen (empty form)](screens/01_login.png)

### 2. Command Center Dashboard (1.29s)
![2. Command Center Dashboard](screens/02_dashboard.png)

### 3. Incident Triage Queue (0.78s)
![3. Incident Triage Queue](screens/03_queue.png)

### 4. Case Modal & Score Breakdown (0.89s)
![4. Case Modal & Score Breakdown](screens/04_modal_briefing.png)

### 5. Syndicate Entity Graph (0.88s)
![5. Syndicate Entity Graph](screens/05_modal_graph.png)

### 6. Fast Analyst Confirmation (0.28s) (0.28s)
![6. Fast Analyst Confirmation (0.28s)](screens/06_confirm_done.png)

### 7. Watchlist Auto-Enrollment (0.94s)
![7. Watchlist Auto-Enrollment](screens/07_watchlist.png)

### 8. Reopened Peer Ring Case (Watchlist Hit) (2.53s)
![8. Reopened Peer Ring Case (Watchlist Hit)](screens/08_peer_reopened.png)
