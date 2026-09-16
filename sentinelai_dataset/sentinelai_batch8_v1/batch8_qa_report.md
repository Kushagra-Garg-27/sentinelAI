# Batch 8 QA report

Validation: **passed**

```json
{
  "case_count": 100,
  "typologies": {
    "cbi_or_government_impersonation": 8,
    "courier_customs_scam": 7,
    "kyc_verification": 8,
    "police_impersonation": 8,
    "upi_payment_scam": 7,
    "job_scam": 6,
    "bank_account_verification": 8,
    "investment_or_trading_scam": 7,
    "account_compromise": 5,
    "identity_document_scam": 6,
    "digital_arrest": 10,
    "loan_scam": 7,
    "utility_bill_or_service_scam": 5,
    "otp_or_payment_scam": 7,
    "other_or_unknown": 1
  },
  "languages": {
    "hi": 30,
    "hinglish": 50,
    "en": 20
  },
  "outcomes": {
    "fraudulent": 75,
    "uncertain": 10,
    "legitimate": 15
  },
  "difficulty": {
    "adversarial": 25,
    "difficult": 40,
    "easy": 10,
    "moderate": 25
  },
  "evidence": {
    "complaint_text": 100,
    "audio": 82,
    "transaction": 58,
    "screenshot": 12
  },
  "graph_linked": 20,
  "entity_resolution": 10,
  "incomplete": 12,
  "confusion": 15,
  "novel": 10,
  "gold": 10,
  "unique_entities": 126,
  "relationships": 141,
  "transactions": 61,
  "prior_cases_compared": 550,
  "prior_entity_reuse": 0,
  "prior_transaction_reuse": 0,
  "entity_leakage": 0,
  "relationship_leakage": 0,
  "template_leakage": 0,
  "exact_duplicates": 0,
  "near_duplicates": 0,
  "cross_batch_flags": 0
}
```

Anti-shortcut audit passed for all cases. Batch 9 was not generated.
