# SentinelAI Synthetic Fraud Dataset — 50-Case Pilot

Defensive research dataset. Every person, organization, identifier, transaction, and event is fictional.

## Files
- `cases.jsonl` — 50 case records
- `entities.jsonl` — synthetic entity registry
- `relationships.jsonl` — case–entity and entity–entity edges
- `evidence_excerpts.jsonl` — evidence spans referenced by labels
- `dataset_metadata.json` — distributions and provenance
- `taxonomy.json` — controlled labels
- `quality_report.json` — requested pilot analysis and recommendations
- `validation_report.json` — automated validation findings

## Key guarantees
- No real phone, UPI, bank, email, identity, or transaction identifiers
- No SentinelAI numeric risk score, priority tier, or generated explanation
- Every signal points to an existing evidence excerpt
- Reused entities remain within a single dataset split
- Pilot segments: {'obvious': 10, 'ambiguous': 10, 'graph_linked': 10, 'conflicting': 5, 'novel': 5, 'mixed_general': 10}
- Language mix: {'hi': 15, 'en': 10, 'hinglish': 25}
- Validation: passed
