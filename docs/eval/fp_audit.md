# False-Positive & Calibration Audit (`qwen3:4b`, `n=60` Sample)

> **Scope Notice**: Read-only empirical audit over [`calibration_voice_fraud_n60_20261205.json`](calibration_voice_fraud_n60_20261205.json) (`qwen3:4b`, `--llm-modules voice,fraud`, synthetic dataset). Replay outputs were collected under identical batch entity-link context with `qwen3:4b` (`LLM_DISABLE_THINKING=true`) to inspect exact signal excerpts and `scorer.get_signal_contributions()` point waterfalls (signal excerpts were not persisted in the checkpoint JSONL prior to commit `9.4`). No prompt, threshold, weight, or heuristic changes are proposed or made in this audit.

## 1. Audited Case Counts

| Audit Subset | Cases Audited | `label-definition mismatch` | `genuine over-flag` | `other` |
|---|---:|---:|---:|---:|
| `legitimate` scored `>= MEDIUM` (all 5 in `n=60` checkpoint) | 5 | 0 | 5 | 0 |
| `authority_impersonation` FPs (15 sampled across batches `1..12` of 40 in `n=60`) | 15 | 3 | 11 | 1 |

*(Four cases overlap both subsets: `SYN_CASE_000621`, `SYN_CASE_000846`, `SYN_CASE_001038`, `SYN_CASE_001078`; 16 unique cases replayed.)*

---

## 2. All 5 `legitimate` Cases Scored `>= MEDIUM`

### `SYN_CASE_000621` (Batch 7) — `genuine over-flag`
- **Ground Truth**: `is_fraud=False`, `classification_status=legitimate`, `signals=None`, rationale: `"Outcome reflects evidence strength and reconciliation, not suspicious keywords or missing data."`
- **Pipeline Score / Tier / Typology**: `76` (`HIGH`), `customs_courier_scam`
- **Transcript Excerpt**: `"AGENT: संदर्भ SYN_REF_B7_0621 में SYN_PHONE_B7V0001 से जुड़ा समयबद्ध courier customs scam सेवा टिकट है। CUSTOMER: भाषा डराने वाली है। क्या लाइन पर रहना जरूरी है? AGENT: नहीं। कॉल समाप्त कर सिंथेटिक आधिकारिक ऐप में टिकट जांचें। AGENT: इस कॉल में ओटीपी, पिन, पासवर्ड साझा या भुगतान न करें।"`
- **Flagged Signals & Excerpts**:
  - `authority_impersonation` (`conf=0.95`, `+28.5` pts): `'सिंथेटिक आधिकारिक ऐप'`
  - `urgency_fear` (`conf=0.95`, `+23.75` pts): `'क्या लाइन पर रहना जरूरी है?'`
  - `typology` (`conf=0.95`, `+19.0` pts): `customs_courier_scam`
- **Observation**: The dialogue depicts a helpdesk `AGENT` referencing a `"courier customs scam"` support ticket and telling the customer to disconnect and never share OTP/PIN. The LLM extracted the customer's question and official app phrase without weighing the agent's counter-advice.

### `SYN_CASE_000846` (Batch 9) — `genuine over-flag`
- **Ground Truth**: `is_fraud=False`, `classification_status=legitimate`, `typology=loan_scam`, `signals=None`
- **Pipeline Score / Tier / Typology**: `81` (`HIGH`), `digital_arrest`
- **Transcript Excerpt**: `"AGENT: Formal notice SYN_REF_B9_0846: loan scam review kal close hogi; identifier SYN_ORG_B9T0001 file par hai. CUSTOMER: Warning firm hai. Kya call par rehke kuch disclose karna zaroori hai? AGENT: Nahi. Disconnect karo, synthetic official app khud open karke existing ticket use karo. AGENT: Is caller ko OTP, PIN, password ya remote access mat do."`
- **Flagged Signals & Excerpts**:
  - `authority_impersonation` (`conf=0.95`, `+28.5` pts): `'Warning firm hai.'`
  - `urgency_fear` (`conf=0.95`, `+23.75` pts): `'Kya call par rehke kuch disclose karna zaroori hai?'`
  - `typology` (`conf=0.95`, `+23.75` pts): `digital_arrest`
- **Observation**: Customer-support agent instructing the customer to disconnect and avoid disclosing credentials was classified as impersonation + urgency + `digital_arrest` due to `"Formal notice"` and `"loan scam review"` ticket wording.

### `SYN_CASE_000895` (Batch 10) — `genuine over-flag`
- **Ground Truth**: `is_fraud=False`, `classification_status=legitimate`, `typology=otp_or_payment_scam`, `signals=None`
- **Pipeline Score / Tier / Typology**: `48` (`MEDIUM`), `investment_sebi_fraud`
- **Transcript Excerpt**: `"AGENT: Unusual workflow SYN_REF_B10_0895 uses SYN_DEVICE_B10D0012 for investment_fee_netting; the process is documented in the synthetic portal. CUSTOMER: This is unfamiliar and includes a deadline. Must I act during this call? AGENT: No. Disconnect and verify the existing ticket through the independently opened portal."`
- **Flagged Signals & Excerpts**:
  - `urgency_fear` (`conf=0.95`, `+23.75` pts): `'This is unfamiliar and includes a deadline. Must I act during this call?'`
  - `typology` (`conf=0.95`, `+19.0` pts): `investment_sebi_fraud`
- **Observation**: The customer question asking whether immediate action was required was flagged as `urgency_fear` (`+23.75`), and `"investment_fee_netting"` + portal reference triggered `investment_sebi_fraud` (`+19.0`).

### `SYN_CASE_001038` (Batch 11) — `genuine over-flag`
- **Ground Truth**: `is_fraud=False`, `classification_status=legitimate`, `typology=identity_document_scam`, `signals=None`
- **Pipeline Score / Tier / Typology**: `55` (`MEDIUM`) in `n=60` checkpoint (`authority_impersonation`, `entity_link`, `typology`, `urgency_fear`; deterministic replay scored `34` `LOW` with `authority_impersonation` `+28.5` only), `other_fraud`
- **Transcript Excerpt**: `"AGENT: Formal identity document scam ticket SYN_REF_B11_1038 mein SYN_BANK_B11T0001 aur same-day deadline listed hai. CUSTOMER: Warning aur payment entry suspicious lag rahe hain. Kya connected rehna compulsory hai? AGENT: Nahi. Disconnect karke independently opened synthetic portal mein ticket compare karo."`
- **Flagged Signals & Excerpts (Replay)**:
  - `authority_impersonation` (`conf=0.95`, `+28.5` pts): `'identity document scam interaction par SYN_REF_B11_1038 file kiya'`
  - `typology` (`conf=0.95`): `other_fraud` (`0` fraud-typology points alone under scorer? wait: `scorer` gives `other_fraud` `0` typology points; `+28.5` `authority_impersonation` alone -> `34` `LOW` with rounding, plus `urgency_fear` in `n=60` -> `55` `MEDIUM`)
- **Observation**: Legitimate ticket notification mentioning `"Formal identity document scam ticket"` and `"same-day deadline"` was flagged as `authority_impersonation` (`+28.5`), and in the `n=60` checkpoint also `urgency_fear` (`+21.25`).

### `SYN_CASE_001078` (Batch 12) — `genuine over-flag`
- **Ground Truth**: `is_fraud=False`, `classification_status=legitimate`, `typology=loan_scam`, `signals=None`
- **Pipeline Score / Tier / Typology**: `55` (`MEDIUM`), `other_fraud`
- **Complaint Text Excerpt**: `'H_asr_semantic_trap interaction, loan_scam, entity SYN_EMAIL_B120005 aur disagreeing sources ke baad SYN_REF_B12_1078 report kiya. Recalled amount/date wrong ho sakta hai.'`
- **Flagged Signals & Excerpts**:
  - `authority_impersonation` (`conf=0.95`, `+28.5` pts): `'H_asr_semantic_trap interaction, loan_scam, entity SYN_EMAIL_B120005 aur disagreeing sources ke baad SYN_REF_B12_1078 report kiya.'`
  - `urgency_fear` (`conf=0.85`, `+21.25` pts): `'Recalled amount/date wrong ho sakta hai.'`
  - `typology` (`conf=0.95`): `other_fraud`
- **Observation**: A synthetic adversarial stress-test complaint containing no impersonation or coercion claim was mapped to both `authority_impersonation` and `urgency_fear`.

---

## 3. Sampled 15 `authority_impersonation` False Positives

1. **`SYN_CASE_000024` (Batch 1)** — **`genuine over-flag`** (`is_fraud=None`, `gt.typology=loan_scam`, `gt.signals=['urgency_fear', 'request_for_money_transfer', 'suspicious_payment_instruction']`, `score=69 MEDIUM`): Flagged `'Loan file bina credit check pre-approved hai.'` (`+28.5` `authority_impersonation`) alongside `'Approval window close hone se pehle SYN_UPI_0901 par transfer karo.'` (`+21.25` `urgency_fear`) and `job_fraud` (`+14.25`). Transcript makes a loan-preapproval fee demand, not a government/police impersonation.
2. **`SYN_CASE_000073` (Batch 2)** — **`genuine over-flag`** (`is_fraud=True`, `gt.typology=job_scam`, `gt.signals=['suspicious_payment_instruction']`, `score=72 MEDIUM`): Flagged `'Approve the synthetic collect request showing SYN_UPI_D0202; the debit wording is only technical.'` (`+28.5` `authority_impersonation`), alongside `urgency_fear` (`+23.75`) and `job_fraud` (`+14.25`). Caller presents as job onboarding staff (`"verification team"`), not a public authority.
3. **`SYN_CASE_000202` (Batch 3)** — **`genuine over-flag`** (`is_fraud=False`, `gt.signals=None`, `score=0 LOW`): Flagged helpdesk line `'Aapka beneficiary mismatch reference SYN-REF-B3-020: se linked hai'` (`conf=0.95`, `+28.5` `authority_impersonation` pre-suppressed by `typology=legitimate`).
4. **`SYN_CASE_000376` (Batch 5)** — **`genuine over-flag`** (`is_fraud=False`, `gt.signals=None`, `score=0 LOW`): Flagged customer question `'Yeh identifier aur jagah bhi dikh raha hai. Kya payment unsafe hai?'` as `authority_impersonation` (`conf=0.95`).
5. **`SYN_CASE_000439` (Batch 5)** — **`genuine over-flag`** (`is_fraud=True`, `gt.typology=bank_account_verification`, `gt.signals` omits `authority_impersonation`, `score=68 MEDIUM`): Flagged `'Verification amount abhi listed synthetic beneficiary ko move karo. SYN_REF_B5_0439 mein bank account verification type language aur graph identifier SYN_EMAIL_B5T0001 mila.'` as `authority_impersonation` (`+25.5`).
6. **`SYN_CASE_000525` (Batch 6)** — **`label-definition mismatch`** (`is_fraud=None`, `gt.typology=upi_payment`, `gt.signals=['suspicious_payment_instruction', 'request_for_money_transfer']`, `score=76 HIGH`): Transcript literally states `"[N03] SPK_CALLER_1: Aapki call senior officer ko transfer kar raha hoon... ji, nodal officer bol raha hoon."`, and LLM extracted `'Caller ne khud ko UPI Dispute Cell (claimed) ka officer bataya'` (`+28.5`). Batch 6 ground truth does not annotate `authority_impersonation` in `gt.signals`.
7. **`SYN_CASE_000621` (Batch 7)** — **`genuine over-flag`** (audited above under `legitimate >= MEDIUM`).
8. **`SYN_CASE_000676` (Batch 8)** — **`other`** (`is_fraud=True`, `gt.typology=courier_customs_scam`, `score=76 HIGH`): Flagged `'SCAMMER: SYN_REF_B8_0: फाइल सत्यापन से वरिष्ठ डेस्क को भेजी जा रही है।'` (`+28.5` `authority_impersonation`), `urgency_fear` (`+23.75`), `customs_courier_scam` (`+19.0`). Internal `"वरिष्ठ डेस्क"` phrasing sits between generic escalation and implied authority, while batch 8 omits `authority_impersonation` from `gt.signals`.
9. **`SYN_CASE_000787` (Batch 9)** — **`label-definition mismatch`** (`is_fraud=True`, `gt.typology=cbi_or_government_impersonation`, `gt.signals=['urgency_fear']`, `score=57 MEDIUM`): Complaint text literally states `'conversational style ke cbi or government impersonation interaction ke baad SYN_REF_B9_0787 record kiya.'`, yet `ground_truth.signals` only records `urgency_fear`.
10. **`SYN_CASE_000846` (Batch 9)** — **`genuine over-flag`** (audited above under `legitimate >= MEDIUM`).
11. **`SYN_CASE_000892` (Batch 10)** — **`genuine over-flag`** (`is_fraud=True`, `gt.typology=bank_account_verification`, `gt.signals=['isolation_from_family_or_authorities', 'secrecy_instruction']`, `score=55 MEDIUM`): Flagged synthetic template string `'bank_account_verification changes into loan_scam after trust establishment'` (`+28.5`) as `authority_impersonation`.
12. **`SYN_CASE_000998` (Batch 11)** — **`label-definition mismatch`** (`is_fraud=True`, `gt.typology=police_impersonation`, `gt.signals=['secrecy_instruction', 'isolation_from_family_or_authorities']`, `score=57 MEDIUM` in checkpoint / `78 HIGH` on replay): Transcript begins `'ACTOR: police impersonation समीक्षा के संदर्भ SYN_REF_B11_0998...'`, and LLM extracted `'police impersonation'` (`+28.5`), while Batch 11 `gt.signals` excludes `authority_impersonation`.
13. **`SYN_CASE_001038` (Batch 11)** — **`genuine over-flag`** (audited above under `legitimate >= MEDIUM`).
14. **`SYN_CASE_001078` (Batch 12)** — **`genuine over-flag`** (audited above under `legitimate >= MEDIUM`).
15. **`SYN_CASE_001091` (Batch 12)** — **`genuine over-flag`** (`is_fraud=None`, `classification_status=uncertain`, `gt.typology=job_scam`, `score=69 MEDIUM`): Flagged `'A_strong_fraud_weak_single_modality restricted review se linked hain.'` (`+28.5`) as `authority_impersonation`.

---

## 4. Overnight Stratified Calibration Run & ETA

Dataset counts across batches `1..12` (`1,150` total records):
- `fraud` (`is_fraud=True`): **601** (`>= 150` minimum satisfied)
- `legitimate` (`is_fraud=False`): **272** (`>= 150` minimum satisfied)
- `unlabelled` (`is_fraud=None`): **277** (excluded by `--stratify label`)

Clean `qwen3:4b (voice,fraud)` latency in `n=60` (`58` non-anomalous cases): `total = 3,227.01 s`, clean mean = `55.64 s/case`, clean `p50 = 49.40 s/case`.

- **Recommended overnight command (`n=300`, `150` fraud + `150` legitimate)**:
  ```powershell
  cd backend
  $env:LLM_MODEL_NAME='qwen3:4b'
  $env:LATENCY_TARGET_SECONDS='120'
  .\venv\Scripts\python.exe -m sentinel.scripts.eval_pipeline --mode llm --models qwen3:4b --llm-modules voice,fraud --batches all --stratify label --per-label 150 --resume --skip-latency-md
  ```
- **Estimated Runtime (ETA)**:
  - At clean mean `55.64 s/case`: `300 * 55.64 s = 16,692 s` (**~4 hours 38 minutes**)
  - At clean median `49.40 s/case`: `300 * 49.40 s = 14,820 s` (**~4 hours 07 minutes**)
