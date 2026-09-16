# SentinelAI Frontend — Design System & Architecture Specification (`design.md`)

## 1. Executive Summary & Design Philosophy

**SentinelAI** is an AI-powered cybercrime decision-support intelligence platform built for financial fraud analysts, law enforcement investigators, and bank compliance teams.

### Core Design Principles
1. **Intelligence Operations Command Aesthetic**:
   - Sleek, deep-space dark palette (`#0a0e1a` base) inspired by modern cybersecurity incident response and SOC (Security Operations Center) platforms.
   - High-contrast visual hierarchy enabling instantaneous assessment of threat level, fraud typology, and operational priority.
2. **"Don't Make the Analyst Think" (Triage-First Hierarchy)**:
   - Primary visual weight is anchored on **Auditable Risk Score (0–100)** and **Priority Tier (CRITICAL / HIGH / MEDIUM / LOW)**.
   - Evidence excerpts and linguistic coercion signals are highlighted with verbatim quotes so analysts can make instant, defensible decisions.
3. **Human-in-the-Loop Transparency**:
   - AI never acts autonomously on punitive or financial decisions. The UI prominently houses dual primary actions: `[Confirm Alert]` and `[Reject Alert]`.
   - Explanations are directly linked to underlying data sources (Voice transcript, OCR extracted text, Transaction metadata, Louvain graph rings).
4. **Tactical Micro-Interactions**:
   - Smooth glassmorphic surfaces (`backdrop-filter: blur(12px)`), radiant accent glows, crisp border lines, and reactive feedback states during multi-stage AI analysis execution.

---

## 2. Design Tokens & Visual Style Guide

All styles are centralized in [`frontend/src/App.css`](file:///d:/edi/frontend/src/App.css) utilizing native CSS Custom Properties (`:root`).

### 2.1 Color Palette
```css
:root {
  /* Background Hierarchy */
  --bg-primary: #0a0e1a;          /* Deepest canvas background */
  --bg-secondary: #111827;        /* Secondary panels, header, sidebars */
  --bg-card: #1a2236;             /* Card surfaces, modals, containers */
  --bg-card-hover: #1f2a42;       /* Hover elevation */

  /* Text Hierarchy */
  --text-primary: #e5e7eb;        /* High-emphasis body and headings */
  --text-secondary: #9ca3af;      /* Secondary metadata and field labels */
  --text-muted: #6b7280;          /* Captions, timestamps, disabled items */
  --text-accent: #60a5fa;         /* Interactive links and primary highlights */

  /* Semantic Intelligence Accents */
  --accent-blue: #3b82f6;         /* Primary brand, info, network nodes */
  --accent-blue-glow: rgba(59, 130, 246, 0.15);
  --accent-green: #10b981;        /* Low risk, legitimate, confirmed action */
  --accent-green-glow: rgba(16, 185, 129, 0.15);
  --accent-amber: #f59e0b;        /* Medium risk, review pending, warning */
  --accent-red: #ef4444;          /* Critical risk, digital arrest, fraud alert */
  --accent-purple: #8b5cf6;       /* Louvain graph clusters, syndicate rings */

  /* Borders & Dividers */
  --border-subtle: rgba(255, 255, 255, 0.08);
  --border-hover: rgba(255, 255, 255, 0.16);

  /* Border Radii */
  --radius-sm: 6px;               /* Badges, chips, small buttons */
  --radius-md: 10px;              /* Standard cards, inputs, buttons */
  --radius-lg: 16px;              /* Large modals, detail drawers */

  /* Typography */
  --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
}
```

### 2.2 Priority Tier Color Coding
| Tier | Score Range | Background | Text Color | Glow / Border |
| :--- | :---: | :---: | :---: | :--- |
| **CRITICAL** | 85–100 | `rgba(239, 68, 68, 0.15)` | `#ef4444` | `0 0 12px rgba(239, 68, 68, 0.4)` |
| **HIGH** | 70–84 | `rgba(249, 115, 22, 0.15)` | `#f97316` | `0 0 10px rgba(249, 115, 22, 0.3)` |
| **MEDIUM** | 40–69 | `rgba(245, 158, 11, 0.15)` | `#f59e0b` | `0 0 8px rgba(245, 158, 11, 0.25)` |
| **LOW** | 0–39 | `rgba(16, 185, 129, 0.15)` | `#10b981` | `0 0 8px rgba(16, 185, 129, 0.2)` |

---

## 3. Information Architecture & Navigation

The application is structured into a persistent **Global Header**, **Primary Workspace Tabs**, and an interactive **Slide-over Case Detail Drawer**.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 🛡️ SentinelAI  |  AI Intelligence Operations Center     [System Online] [👤 Analyst1] │
├────────────────────────────────────────────────────────────────────────────────────────┤
│  [📋 Incident Queue (12)]   [📥 Ingest Evidence]   [🛑 Watchlist]   [📐 Architecture]   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│                               WORKSPACE VIEW AREA                                      │
│                                                                                        │
│  - Incident Queue: Filterable case cards, priority sorting, demo seeder                │
│  - Ingest Evidence: Multi-modal form (audio, screenshot, transaction data)             │
│  - Watchlist: Confirmed fraud identifiers, cross-case stats, analyst entry form        │
│  - Architecture: 4-agent intelligence pipeline breakdown & auditable math scoring      │
│                                                                                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Primary Navigation Tabs
1. **`queue` (Incident Queue & Triage)**:
   - Central triage view displaying active cases sorted by `risk_score DESC` then `submitted_at DESC`.
   - Filter bar: `All Cases`, `Submitted`, `In Review`, `Confirmed`, `Rejected`.
   - Action triggers: `⚡ Load Demo Scenario` (one-click scenario generation) and `Batch Seeding`.
2. **`intake` (Evidence Ingest & Normalization)**:
   - Primary intake portal for live victims and complaints.
   - Accepts multi-modal inputs: Complaint narrative text, structured transaction fields (amount, UPI, bank, beneficiary), audio call recordings (.mp3, .wav), screenshot images (.png, .jpg).
3. **`watchlist` (Fraud Watchlist Registry)**:
   - Searchable, filterable directory of confirmed cybercrime identifiers (`phone`, `upi`, `bank_account`).
   - Displays enrollment provenance (`confirmed_by_case_id`) and dynamic case connectivity (`total_linked_cases`).
   - Operational controls: Authenticated analysts can directly enroll or remove entries.
4. **`architecture` (Platform Transparency & Auditable Specs)**:
   - Deep-dive documentation viewer directly inside the application for auditors, compliance officers, and analysts.
   - Explains the mathematical threat fusion weighting formula and explainable AI bounds.

---

## 4. Key Component Design Specifications

### 4.1 Global Header (`.app-header`)
- **Brand Title**: Shield emblem (`🛡️ SentinelAI`) with clean uppercase subtitle.
- **System Health Indicator**: Live dot pulse (Green `#10b981` when FastAPI backend is healthy; Red `#ef4444` on failure).
- **User Identity Chip**: Displays current analyst name, role badge (`ANALYST`), and a `Sign Out` button.

### 4.2 Incident Queue (`.queue-container`)
- **Summary Metrics Bar**:
  - Total Active Cases
  - Critical Incidents Counter
  - Confirmed Rings Counter
  - Average Processing Time
- **Filter Pills**: Pill-shaped status toggles with active indicator glow.
- **Case Cards (`.case-card`)**:
  - **Header**: Case reference number (e.g. `Case #c99dc005`), submission relative timestamp.
  - **Risk Gauge**: Prominent circular/pill score badge (`100/100 HIGH`) with semantic color matching.
  - **Typology Chip**: Scam category label (e.g., `Digital Arrest`, `Customs Courier Scam`, `SEBI Investment Fraud`).
  - **Narrative Snippet**: 2-line truncated complaint text.
  - **Extracted Entity Chips**: Monospace pills with icons (`📞 9810011223`, `💳 syn_upi_7101`, `🏦 SYN_BANK_7102`).
  - **Fraud Ring Cluster Flag**: Highlighted purple tag (`🔗 Fraud Ring Cluster #e8bb43a4 (3 Cases)`) when Louvain community detection connects the case to a multi-victim syndicate.

### 4.3 Case Detail Modal / Drawer (`.modal-overlay`, `.case-detail-container`)
A full-featured slide-over view for deep case inspection and decision execution:
1. **Action Bar**:
   - `[✓ Confirm Alert]`: High-priority primary button. Marks case confirmed, permanently enrolls linked entities onto watchlist, and triggers automated re-scoring of all connected network cases.
   - `[✗ Reject Alert]`: Marks incident as false positive or legitimate control.
   - `[⚡ Re-Run Analysis]`: Re-executes the 4 intelligence modules against updated models or watchlists.
2. **Threat Fusion Scorecard**:
   - Large radial visual score display (`Score: 88/100`).
   - Mathematical formula breakdown card showing contribution weights:
     $$\text{Risk} = 0.35 \times W + 0.25 \times C + 0.20 \times A + 0.20 \times G$$
   - Evidence-grounded natural language explanation generated by Qwen3-8B.
3. **Module Intelligence Breakdown Cards**:
   - **Voice Intelligence (`.module-card`)**: Full multilingual transcript (English, Hindi, Hinglish), detected authority impersonation excerpt, urgency/coercion markers with confidence meters.
   - **Fraud Intelligence (`.module-card`)**: Scam typology classifier rationale, deterministic watchlist match telemetry.
   - **Graph Intelligence (`.module-card`)**: Louvain community ring ID, cross-case linkage statistics, geospatial circle mapping (telecom circle and bank headquarters).
4. **Interactive Network Graph Visualizer (`.graph-viewport`)**:
   - Custom SVG bipartite graph representation.
   - Hexagonal blue nodes for **Cases**; Circular nodes for **Entities** (Green for UPI, Orange for Phone, Purple for Bank Account).
   - Watchlist entities are accented with glowing crimson borders.
   - Connecting lines highlight shared entity paths across cases.

### 4.4 Evidence Intake Form (`.intake-form`)
- **Card-based Sectioning**:
  - Section 1: Complaint Narrative & Victim Statement (rich textarea).
  - Section 2: Financial Transaction Metadata (inputs for amount, UPI VPA, beneficiary bank, IFSC).
  - Section 3: Multi-modal File Dropzones (Audio call recordings, screenshot images).
- **Validation & Progress States**:
  - Live file size & extension checking.
  - Submit button transitions to animated progress indicator: `[Ingesting Evidence & Running AI Analysis...]`.

### 4.5 Fraud Watchlist View (`.watchlist-container`)
- **Type Filter Tabs**: `All Identifiers`, `UPI Addresses`, `Phone Numbers`, `Bank Accounts`.
- **Data Table**:
  - Monospace entity value with one-click copy icon.
  - Type badge with distinctive icon.
  - Enrollment timestamp and provenance source (`Case #...`).
  - Active network connectivity (`Linked Cases: 3`).
  - Analyst `Delete` action button.
- **Analyst Enrollment Modal**: Fast keyboard-accessible modal to enroll suspect accounts manually.

---

## 5. Responsive Design & Layout Specifications

| Breakpoint | Target Devices | Layout Adaptations |
| :--- | :--- | :--- |
| **`1440px+`** (Desktop XL) | High-res monitors, SOC command walls | 3-column incident queue grid; side-by-side graph and intelligence cards in detail view. |
| **`1024px – 1439px`** (Laptop) | Standard laptops and analyst workstations | 2-column queue grid; stacked graph with collapsible intelligence drawers. |
| **`768px – 1023px`** (Tablet) | Field tablets, iPad Pro | Single column queue; header nav collapses to sliding tab strip; modal takes full width. |
| **`< 768px`** (Mobile fallback)| Smartphones, emergency triage | Fluid column stack, compact case cards with minimized graphs and vertical tables. |

---

## 6. Micro-Interactions & Animation Guidelines

1. **Card Hover Elevation**:
   ```css
   .case-card {
     transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1),
                 box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1),
                 border-color 0.2s ease;
   }
   .case-card:hover {
     transform: translateY(-2px);
     box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
     border-color: var(--border-hover);
   }
   ```
2. **Pulse Animation for Live Alerts & Health**:
   - System health dot features subtle pulse animation:
   ```css
   @keyframes pulse-glow {
     0%, 100% { opacity: 1; transform: scale(1); }
     50% { opacity: 0.6; transform: scale(1.15); }
   }
   ```
3. **Modal Entrance**:
   - Backdrop blurs with `backdrop-filter: blur(8px)`.
   - Drawer slides smoothly from bottom or center with ease-out cubic curve (`cubic-bezier(0.16, 1, 0.3, 1)`).

---

## 7. Frontend Technology Stack & Directory Structure

- **Framework**: React 19 + Vite 6
- **Styling**: Pure Vanilla CSS with centralized tokens (maximum performance, zero hydration overhead, no framework lock-in)
- **HTTP Client**: Axios with Bearer token request/response interceptors
- **Icons**: Inline SVG / Unicode tactical emojis for ultra-fast rendering with zero external font bloat

```
d:/edi/frontend/
├── design.md              <-- This comprehensive design specification
├── index.html             <-- HTML5 entry with Inter font preloading
├── package.json           <-- React 19, Vite, Axios dependencies
├── vite.config.js         <-- Fast HMR development server configuration
└── src/
    ├── main.jsx           <-- React root mount point
    ├── index.css          <-- Base document styles and typography resets
    ├── App.jsx            <-- Primary dashboard UI, state management, views
    ├── App.css            <-- Central design system tokens and component styles
    └── api/
        └── client.js      <-- Centralized Axios client & API endpoints
```

---

## 8. Summary Checklist for Frontend Polish

- [x] High-contrast dark theme SOC aesthetic
- [x] Clear risk score and priority tier visual hierarchy
- [x] Human-in-the-loop decision buttons (`Confirm Alert` / `Reject Alert`)
- [x] Explainable natural language threat summary
- [x] Multi-case Louvain fraud ring cluster tags
- [x] Interactive bipartite case-entity graph visualizer
- [x] Mobile and tablet responsive breakpoint adaptations
- [x] One-click demo scenario & synthetic dataset integration
