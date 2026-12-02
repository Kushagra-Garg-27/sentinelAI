# SentinelAI Frontend — Design System & Architecture Specification (`design.md`)

## 1. Executive Summary & Design Philosophy

**SentinelAI** is an AI-powered cybercrime decision-support intelligence platform built for financial fraud analysts, law enforcement investigators, and bank compliance teams.

### Core Design Principles
1. **Intelligence Operations Command Aesthetic**:
   - Sleek, deep-space dark palette (`#070a13` base) inspired by modern cybersecurity incident response and SOC (Security Operations Center) platforms.
   - High-contrast visual hierarchy enabling instantaneous assessment of threat level, fraud typology, and operational priority.
2. **"Don't Make the Analyst Think" (Triage-First Hierarchy)**:
   - Primary visual weight is anchored on **Auditable Risk Score (0–100)** and **Priority Tier (`HIGH` / `MEDIUM` / `LOW`)**.
   - Evidence excerpts and linguistic coercion signals are highlighted with verbatim quotes so analysts can make instant, defensible decisions.
3. **Human-in-the-Loop Transparency**:
   - AI never acts autonomously on punitive or financial decisions. The UI prominently houses dual primary actions: `[Confirm Alert]` and `[Reject Alert]`.
   - Explanations are directly linked to underlying data sources (Voice transcript, OCR extracted text, Transaction metadata, Louvain graph rings).
4. **Tactical Micro-Interactions**:
   - Smooth glassmorphic surfaces (`backdrop-filter: blur(12px)`), radiant accent glows, crisp border lines, and reactive feedback states during multi-stage AI analysis execution.
5. **Dedicated Single-Analyst Role Architecture**:
   - Simplified role and access model focused squarely on the `analyst` persona via `POST /auth/login` (credentials configured via `SEED_ANALYST_EMAIL` / `SEED_ANALYST_PASSWORD` in non-production environments; no hardcoded credentials), keeping auditable session tracking via JWT tokens.

---

## 2. Design Tokens & Visual Style Guide

All styles are centralized in `frontend/src/App.css` utilizing native CSS Custom Properties (`:root`).

### 2.1 Color Palette & Variables
```css
:root {
  /* Canvas & Panel Surfaces */
  --bg-primary: #070a13;          /* Deepest canvas background */
  --bg-secondary: #0d1322;        /* Header, secondary panels, inputs */
  --bg-sidebar: #090d18;          /* Dedicated left navigation rail */
  --bg-card: #121a2d;             /* Container cards, modals, drawers */
  --bg-card-hover: #18223c;       /* Card hover elevation */
  --bg-card-subtle: #0f1728;      /* Recessed content sections */
  --bg-glass: rgba(18, 26, 45, 0.75); /* Glassmorphic backdrops */

  /* Text Hierarchy */
  --text-primary: #f1f5f9;        /* High-emphasis body and headings */
  --text-secondary: #94a3b8;      /* Secondary metadata and field labels */
  --text-muted: #64748b;          /* Captions, timestamps, disabled items */
  --text-accent: #5da8f2;         /* Interactive links and primary highlights */

  /* Semantic Intelligence Accents (Bespoke Forensic Ops Palette) */
  --accent-primary: #2b8aed;      /* Radar/SIGINT blue — primary brand, info, network nodes */
  --accent-primary-hover: #1a6fd4;
  --accent-primary-glow: rgba(43, 138, 237, 0.25);
  --accent-indigo: #5a6acf;       /* Slate-indigo / routing tabs */
  --accent-emerald: #0fa878;      /* Teal-shifted emerald — low risk, cleared, confirmed action */
  --accent-emerald-glow: rgba(15, 168, 120, 0.2);
  --accent-amber: #d4910a;        /* Intelligence advisory gold — medium risk, review pending */
  --accent-amber-glow: rgba(212, 145, 10, 0.2);
  --accent-red: #d93636;          /* Forensic red — critical risk, digital arrest alert */
  --accent-red-glow: rgba(217, 54, 54, 0.25);
  --accent-purple: #7c6bbf;       /* Desaturated slate-violet — Louvain graph clusters, syndicate rings */
  --accent-purple-glow: rgba(124, 107, 191, 0.2);

  /* Borders & Focus States */
  --border-subtle: rgba(255, 255, 255, 0.08);
  --border-hover: rgba(255, 255, 255, 0.16);
  --border-focus: rgba(93, 168, 242, 0.4);

  /* Border Radii */
  --radius-xs: 4px;               /* Classification stamps, severity badges, alert cards */
  --radius-sm: 8px;               /* Base stat cards, Threat Fusion card, small buttons */
  --radius-md: 12px;              /* Standard containers, modals, inputs, buttons */
  --radius-lg: 18px;              /* Major structural outer containers */
  --radius-full: 9999px;          /* Status pills only */

  /* Shadows & Elevation */
  --shadow-card: 0 4px 20px -2px rgba(0, 0, 0, 0.45);
  --shadow-hover: 0 10px 25px -5px rgba(0, 0, 0, 0.6);
  --shadow-glow: 0 0 20px var(--accent-primary-glow);

  /* Typography */
  --font-sans: 'DM Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  --font-mono: 'IBM Plex Mono', monospace;

  /* Layout Constants */
  --header-height: 64px;
  --sidebar-width: 250px;
  --sidebar-collapsed-width: 72px;
}
```

### 2.2 Priority Tier Visual Specifications
| Tier | Score Range | Background | Text Color | Glow / Border Effect |
| :--- | :---: | :---: | :---: | :--- |
| **HIGH** | 75–100 | `rgba(217, 54, 54, 0.2)` | `#f0a0a0` | `0 0 10px rgba(217, 54, 54, 0.3)` |
| **MEDIUM** | 45–74 | `rgba(212, 145, 10, 0.2)` | `#f5d87a` | `0 0 8px rgba(212, 145, 10, 0.25)` |
| **LOW** | 0–44 | `rgba(15, 168, 120, 0.2)` | `#6eddb5` | `0 0 8px rgba(15, 168, 120, 0.2)` |

### 2.3 Visual Hierarchy & Grounding Rules
- **Differentiated Urgency Surfaces**: Routine metrics use `radius-sm` (8px); high-priority alerts tighten to `radius-xs` (4px) with a prominent 3px solid `--accent-red` left severity strip and targeted glow.
- **Classification Stamp Badges**: Severity tags use `radius-xs` (4px) with uppercase tracking, distinguishing operational severity markers from rounded decorative status pills.
- **Evidentiary Grounding**: KPI metric cards provide explicit subtext signals detailing underlying distributions (e.g., breakdown across `HIGH` / `MEDIUM` / `LOW` alerts, or case linkage across Louvain syndicate rings) rather than isolated naked numbers.

---

## 3. Information Architecture & Navigation Structure

The application employs a **Collapsible Sidebar + Top Header** layout driven by **React Router v7** (`react-router-dom`), coupled with an authenticated route guard.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 🛡️ SentinelAI  | Digital Public Safety Intelligence  [SYSTEM OPERATIONAL] [👤 Analyst]  │
├──────────────┬─────────────────────────────────────────────────────────────────────────┤
│ [☰] Toggle   │                                                                         │
│ 📊 Dashboard │  MAIN WORKSPACE VIEW (React Router v7)                                  │
│ 📥 Queue     │                                                                         │
│ ☁️ Intake    │  - /            : Executive KPI metrics, risk curves, typologies        │
│ 🛑 Watchlist │  - /queue       : Priority incident queue, triage drawer, SVG/graph     │
│ ⚙️ Arch      │  - /intake      : Multi-modal evidence ingest (audio, OCR, narrative)   │
│              │  - /watchlist   : Fraud registry (phone, UPI, bank), provenance         │
│ [Agent Core] │  - /architecture: Transparent 4-agent math, LangGraph, explainability   │
└──────────────┴─────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Primary Application Routes
1. **`LoginPage` (unauthenticated guard)**:
   - Secure authentication gate for analysts via `POST /auth/login` (credentials entered interactively; no hardcoded defaults).
   - Manages JWT tokens in `localStorage` via `frontend/src/context/AuthContext.jsx`.
2. **`DashboardPage` (`/`)**:
   - Command Center & SOC operations overview for triage analysts (`GET /command-center`, `GET /stats`).
   - Live KPI cards: Total Cases, High-Risk Threats, Confirmed Syndicates, and queue/ring breakdowns.
   - Interactive charts using **Recharts**: Risk score distribution histogram, intake trends, and fraud typology distribution.
3. **`QueuePage` (`/queue`)**:
   - Primary operational triage workspace.
   - Status filters (`All`, `Submitted`, `In Review`, `Confirmed`, `Rejected`) and severity filters.
   - Demo scenario and synthetic dataset batch loaders (`POST /demo/seed`, `POST /demo/seed-batch`, enabled when `ENABLE_DEMO_ENDPOINTS=true`).
   - Deep-dive slide-over modal: `frontend/src/components/Queue/CaseDetailModal.jsx`.
4. **`IntakePage` (`/intake`)**:
   - Multi-modal evidence intake workspace for new incident reports.
   - Accepts victim narratives, structured transaction details (UPI VPA, bank, IFSC, amount), call recording audio files (`.mp3`, `.wav`), and scam screenshots (`.png`, `.jpg`).
   - Dispatches requests directly to the LangGraph pipeline (`POST /cases`) and handles `409 Conflict` duplicate evidence notices cleanly.
5. **`WatchlistPage` (`/watchlist`)**:
   - Central directory of confirmed scam indicators (`phone`, `upi`, `bank_account`).
   - Displays enrollment source case ID, confirmation timestamp, and cross-case network count.
   - Provides direct manual analyst enrollment and deletion capabilities.
6. **`ArchitecturePage` (`/architecture`)**:
   - Auditable white-box transparency view explaining the deterministic `scorer.py` additive signal weights (`watchlist_match` up to `+40`, `authority_impersonation` up to `+30`, `urgency_fear` up to `+25`, `typology` up to `+25` or `-60` for legitimate, `entity_link` `+15`/`+25`, financial scale `>= ₹1,00,000` `+5`, positive indicator baseline `+5`, clamped `[0, 100]`, tiers `HIGH >= 75` / `MEDIUM >= 45` / `LOW < 45`).
   - Details LangGraph pipeline transitions and active local LLM model reported by `GET /health/ready`.

---

## 4. Key Component Design Specifications

### 4.1 Global Header (`Header.jsx`)
- **Brand Title**: Shield badge (`🛡️ SentinelAI`) with tactical subtitle.
- **Sidebar Collapse Toggle**: Hamburger button with fluid rotation state.
- **Live System Health Pill**: Polling backend `GET /health/ready`:
  - Green (`SYSTEM OPERATIONAL`) when DB, LLM, and Storage components are fully ready.
  - Amber (`DEGRADED (HEURISTIC)`) if local LLM is offline or running deterministic fallbacks.
  - Red (`BACKEND OFFLINE`) on network or server failure.
- **Analyst Profile**: Displays `analyst` badge and explicit `Logout` action.

### 4.2 Collapsible Sidebar (`Sidebar.jsx`)
- Compact rail state (`72px`) and expanded state (`250px`).
- High-contrast Lucide icons for all views with active route indicator line.
- Footer status badge detailing the **Multi-Agent Core** (LangGraph, `faster-whisper` ASR, local Ollama `qwen2.5:3b`, Louvain community detection).

### 4.3 Executive Dashboard (`DashboardPage.jsx`)
- **Metric Cards (`StatCard.jsx`)**:
  - Total Active Cases (with sub-metrics for under review)
  - High-Priority Incidents (highlighted red border)
  - Confirmed Scam Rings (purple syndicate cluster count)
  - Additional queue/distribution metrics
- **Visual Analytics**:
  - Recharts bar chart for risk distribution tiers (`LOW`, `MEDIUM`, `HIGH`).
  - Typology breakdown pie/bar chart showing Digital Arrest, Customs Courier, SEBI Investment, etc.

### 4.4 Incident Queue & Triage (`QueuePage.jsx`)
- **Filter Pills**: Responsive filter tabs showing live badge counters.
- **Case Card (`.case-card`)**:
  - Header: Case ID, relative timestamp.
  - Prominent risk pill (`88/100 HIGH`) with pulse glow.
  - Fraud Typology tag and narrative excerpt.
  - Monospace entity chips with icons (`📞 Phone`, `💳 UPI`, `🏦 Bank`).
  - Syndicate Ring tag if linked to a Louvain community cluster.

### 4.5 Case Detail Modal (`CaseDetailModal.jsx` & `EntityGraphPanel.jsx`)
- **Action Controls**:
  - `[✓ Confirm Alert]`: Confirms case, auto-enrolls all linked entities onto the watchlist, triggers network re-scoring.
  - `[✗ Reject Alert]`: Flags false positive and archives case.
  - `[⚡ Re-Run Analysis]`: Re-triggers the LangGraph state machine.
- **Threat Fusion Scorecard (`ThreatFusionCard.jsx`)**:
  - Circular visual gauge with score breakdown and mathematical weights.
  - Natural language explanation generated by Ollama `qwen2.5:3b` (or deterministic heuristic fallback).
- **Module Intelligence Cards (`SignalCard.jsx`)**:
  - Voice Intelligence: Audio transcript, authority impersonation excerpt, coercion confidence bar.
  - Fraud Intelligence: Scam classification rationale, watchlist matches.
  - Graph Intelligence: Louvain ring community ID, shared entities count, geospatial routing.
- **Network Graph Visualizer (`EntityGraphPanel.jsx`)**:
  - Interactive SVG & ForceGraph bipartite visualizer showing Case and Entity nodes.
  - Color-coded: Blue (Case), Green (UPI), Orange (Phone), Purple (Bank Account).
  - Red glowing ring for entities currently enrolled on the fraud watchlist.

### 4.6 Multi-Modal Intake Form (`IntakePage.jsx`)
- Three structured sections: Narrative statement, financial transaction metadata, file dropzones.
- Live file extension checking and client-side validation.
- Animated multi-stage analysis progress bar upon submission.

### 4.7 Fraud Watchlist Registry (`WatchlistPage.jsx`)
- Category filter tabs: `All`, `UPI Addresses`, `Phone Numbers`, `Bank Accounts`.
- Monospace identifier values with one-click copy to clipboard.
- Case provenance tracking and active linked cases count.
- Modal for manual suspect enrollment by analysts.

---

## 5. Responsive Breakpoint Adaptations

| Breakpoint | Target Screen | Layout Adaptations |
| :--- | :--- | :--- |
| **`1440px+`** (Desktop XL) | High-res SOC command screens | 3-column incident queue; side-by-side graph and intelligence cards in detail view. |
| **`1024px – 1439px`** (Laptop) | Standard laptops / workstations | 2-column queue; stacked graph with full-width intelligence accordions. |
| **`768px – 1023px`** (Tablet) | Field tablets / iPad | Sidebar auto-collapses to icon rail; 1-column queue; full-screen modal drawer. |
| **`< 768px`** (Mobile) | Mobile fallback triage | Sidebar drawer, stacked KPI cards, compact case cards with condensed pills. |

---

## 6. Frontend Technology Stack & Directory Structure

- **Framework**: React 19 + Vite 8
- **Routing**: React Router v7 (`react-router-dom`)
- **Iconography**: `lucide-react` (cybersecurity/SOC vector icons)
- **Data Visualization**: `recharts` (analytical charts) & `react-force-graph-2d` (entity graph)
- **HTTP Client**: Axios with Bearer token authentication interceptors
- **Styling**: Vanilla CSS with custom CSS variables (high performance, zero layout shifts)
- **Local LLM Integration**: Ollama `qwen2.5:3b` with seamless deterministic heuristic fallback

```
d:/edi/frontend/
├── design.md                      <-- Complete frontend architecture specification
├── index.html                     <-- HTML5 entry point with Google Fonts
├── package.json                   <-- React 19, Vite 8, React Router v7, Lucide, Recharts
├── vite.config.js                 <-- Vite dev & build configuration
└── src/
    ├── main.jsx                   <-- React root DOM renderer
    ├── index.css                  <-- Global base resets
    ├── App.jsx                    <-- Router shell & AuthProvider wrapper
    ├── App.css                    <-- Central SOC design system & component styles
    ├── api/
    │   └── client.js              <-- Axios client, interceptors, and endpoint bindings
    ├── services/
    │   └── api.js                 <-- Specialized service layer
    ├── context/
    │   └── AuthContext.jsx        <-- Analyst authentication provider
    ├── hooks/
    │   └── useAuth.js             <-- Custom authentication hook
    └── components/
        ├── Layout/
        │   ├── AppLayout.jsx      <-- Main application layout with Sidebar + Header
        │   ├── Header.jsx         <-- Top bar with health monitor and user menu
        │   └── Sidebar.jsx        <-- Collapsible tactical navigation rail
        ├── Auth/
        │   └── LoginPage.jsx      <-- Analyst authentication screen
        ├── Dashboard/
        │   └── DashboardPage.jsx  <-- SOC overview with KPI cards and Recharts
        ├── Queue/
        │   ├── QueuePage.jsx      <-- Incident triage list with sorting & filters
        │   ├── CaseDetailModal.jsx<-- Deep-dive investigation modal
        │   ├── EntityGraphPanel.jsx<-- SVG / ForceGraph network visualizer
        │   ├── SignalCard.jsx     <-- Agent intelligence signal card
        │   └── ThreatFusionCard.jsx<-- Mathematical risk breakdown & LLM summary
        ├── Intake/
        │   └── IntakePage.jsx     <-- Multi-modal evidence ingestion form
        ├── Watchlist/
        │   └── WatchlistPage.jsx  <-- Fraud registry with enrollment modal
        ├── Architecture/
        │   └── ArchitecturePage.jsx<-- 4-agent pipeline & math formula inspector
        └── common/
            ├── StatCard.jsx       <-- Reusable KPI metric card
            ├── ConfidenceBar.jsx  <-- Visual confidence meter
            ├── LoadingSkeleton.jsx<-- Skeleton loading placeholder
            └── ErrorBoundary.jsx  <-- React error boundary
```

---

## 7. Implementation Checklist & Verification

- [x] High-contrast dark SOC aesthetic (`#070a13` canvas, cyan/blue intelligence accents)
- [x] Responsive collapsible sidebar navigation + persistent header
- [x] Client-side routing with React Router v7 (`/`, `/queue`, `/intake`, `/watchlist`, `/architecture`) + unauthenticated `LoginPage` guard
- [x] Dedicated single-analyst JWT authentication model (via `POST /auth/login`; optional env-seeded account in dev/test)
- [x] Executive Command Center & Dashboard with live KPI counters and Recharts analytics
- [x] Incident Queue with `HIGH` / `MEDIUM` / `LOW` severity badges, status filtering, and demo/batch seeders
- [x] Mathematical Threat Fusion scorecard with deterministic `scorer.py` contributions
- [x] Multi-agent intelligence breakdown (`faster-whisper` ASR, Scam Typology, Louvain Graph Rings)
- [x] Interactive bipartite case-entity network graph visualizer
- [x] Fraud Watchlist management with provenance and enrollment modals
- [x] Multi-modal evidence intake (narrative, transactions, audio, screenshots) with `409` duplicate feedback
- [x] Local Ollama `qwen2.5:3b` integration with automatic deterministic heuristic fallback
