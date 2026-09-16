"""
SentinelAI orchestration package.

LangGraph workflow orchestration and state management (rules.md Section 14).

Intended flow:
    START → Ingestion & Normalization → Voice/Fraud/Graph Analysis
    → Structured Evidence → Threat Fusion → Report → Human Review
    → Confirm/Reject → Watchlist Update → END
"""
