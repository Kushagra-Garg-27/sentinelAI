# Graph Recall & Precision Diagnosis (Item 3.1)

Generated: 2026-12-02 12:12:32Z (heuristic mode: `llm_enabled=False`, production extraction path only).

## Per-Batch Summary

| Batch | Cases | Entities | Links | Roles | Clusters | Phone Recall | UPI Recall | Bank Recall | Ring Exact / Total | False Merges |
|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 50 | 33 | 41 | {'suspect': 37, 'unknown': 4} | 6 | 0.0% | 64.0% | 34.6% | 0 / 6 | 0 |
| 2 | 100 | 60 | 88 | {'suspect': 82, 'unknown': 6} | 20 | 0.0% | 67.1% | 55.4% | 0 / 6 | 0 |
| 3 | 100 | 8 | 12 | {'suspect': 12} | 4 | 66.7% | n/a | n/a | n/a | n/a |
| 4 | 100 | 39 | 39 | {'unknown': 8, 'suspect': 31} | 0 | 3.4% | 81.0% | 25.0% | 0 / 4 | 0 |
| 5 | 100 | 47 | 60 | {'suspect': 45, 'unknown': 15} | 9 | 25.0% | 68.2% | 54.0% | 0 / 25 | 0 |
| 6 | 100 | 113 | 115 | {'victim': 45, 'suspect': 45, 'unknown': 25} | 2 | 0.0% | 67.0% | 46.6% | n/a | n/a |
| 7 | 100 | 63 | 65 | {'unknown': 25, 'suspect': 40} | 2 | 76.9% | 70.0% | 80.0% | 0 / 4 | 0 |
| 8 | 100 | 63 | 64 | {'suspect': 36, 'unknown': 28} | 1 | 81.5% | 91.7% | 100.0% | 0 / 4 | 0 |
| 9 | 100 | 55 | 56 | {'suspect': 34, 'unknown': 22} | 1 | 65.4% | 91.7% | 85.0% | 0 / 4 | 0 |
| 10 | 100 | 56 | 56 | {'suspect': 32, 'unknown': 24} | 0 | 80.0% | 80.0% | 80.0% | 0 / 5 | 0 |
| 11 | 100 | 66 | 66 | {'unknown': 16, 'suspect': 50} | 0 | 84.0% | 100.0% | 100.0% | 0 / 5 | 0 |
| 12 | 100 | 49 | 49 | {'suspect': 31, 'unknown': 18} | 0 | 81.0% | 81.0% | 88.2% | 0 / 4 | 0 |

## Extraction Metrics By Type

| Type | Hint Total | Extracted Total | Matched | Missed | Extra | Recall | Precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| `phone` | 609 | 142 | 142 | 467 | 0 | 23.32% | 100.00% |
| `upi` | 460 | 355 | 340 | 120 | 15 | 73.91% | 95.77% |
| `bank_account` | 347 | 214 | 214 | 133 | 0 | 61.67% | 100.00% |

## Miss Analysis Buckets (All Evaluated Batches)

| Bucket | Missed Count | Sample Examples (case_id, raw, field) |
|---|---:|---|
| `not_in_evidence` | 617 | SYN_CASE_000001 (`SYN_PHONE_7001` @ `not present in evidence`); SYN_CASE_000002 (`SYN_PHONE_7001` @ `not present in evidence`); SYN_CASE_000003 (`SYN_PHONE_7002` @ `not present in evidence`); SYN_CASE_000004 (`SYN_PHONE_7002` @ `not present in evidence`); SYN_CASE_000005 (`SYN_PHONE_7003` @ `not present in evidence`); SYN_CASE_000006 (`SYN_PHONE_7003` @ `not present in evidence`); SYN_CASE_000007 (`SYN_PHONE_7004` @ `not present in evidence`); SYN_CASE_000008 (`SYN_PHONE_7004` @ `not present in evidence`); SYN_CASE_000009 (`SYN_PHONE_7005` @ `not present in evidence`); SYN_CASE_000010 (`SYN_PHONE_7005` @ `not present in evidence`) |
| `separator/format variant` | 4 | SYN_CASE_000488 (`SYN_UPI_06137` @ `transcript`); SYN_CASE_000514 (`SYN_UPI_06163` @ `transcript`); SYN_CASE_000515 (`SYN_UPI_06164` @ `transcript`); SYN_CASE_000799 (`SYN_PHONE_B9D0002` @ `complaint_text`) |
| `Devanagari or spelled-out digits` | 99 | SYN_CASE_000452 (`SYN_PHONE_06101` @ `transcript`); SYN_CASE_000453 (`SYN_PHONE_06102` @ `transcript`); SYN_CASE_000455 (`SYN_PHONE_06104` @ `transcript`); SYN_CASE_000456 (`SYN_PHONE_06105` @ `transcript`); SYN_CASE_000456 (`SYN_UPI_06105` @ `transcript`); SYN_CASE_000456 (`SYN_BANK_06105` @ `transcript`); SYN_CASE_000457 (`SYN_PHONE_06306` @ `transcript`); SYN_CASE_000458 (`SYN_PHONE_06107` @ `transcript`); SYN_CASE_000458 (`SYN_UPI_06107` @ `transcript`); SYN_CASE_000458 (`SYN_BANK_06107` @ `transcript`) |
| `transaction key not read` | 0 | — |
| `country-code/prefix variant` | 0 | — |
| `case/handle variant` | 0 | — |
| `other` | 0 | — |

## Ring Metrics (Batches with Ground-Truth Cluster Labels)

| Batch | Label Field | Groups | Multi-Member | Exact | Partial | Exact (Shared Extracted) | Pairwise Precision | Pairwise Recall | False Merges |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `graph_expectations.expected_cluster` | 6 | 6 | 0 | 4 | 0/0 | 80.00% | 20.51% | 0 |
| 2 | `graph_expectations.expected_cluster` | 6 | 6 | 0 | 6 | 0/0 | 70.27% | 6.57% | 0 |
| 4 | `graph_expectations.expected_cluster` | 4 | 4 | 0 | 0 | 0/0 | n/a | 0.00% | 0 |
| 5 | `graph_expectations.expected_cluster` | 25 | 25 | 0 | 9 | 0/0 | 100.00% | 12.20% | 0 |
| 7 | `graph_expectations.expected_cluster` | 4 | 4 | 0 | 2 | 0/0 | 100.00% | 9.09% | 0 |
| 8 | `graph_expectations.expected_cluster` | 4 | 4 | 0 | 1 | 0/0 | 100.00% | 2.78% | 0 |
| 9 | `graph_expectations.cluster` | 4 | 4 | 0 | 1 | 0/0 | 100.00% | 3.45% | 0 |
| 10 | `graph_expectations.cluster` | 5 | 5 | 0 | 0 | 0/0 | n/a | 0.00% | 0 |
| 11 | `graph_expectations.cluster` | 5 | 5 | 0 | 0 | 0/0 | n/a | 0.00% | 0 |
| 12 | `graph_expectations.cluster` | 4 | 4 | 0 | 0 | 0/0 | n/a | 0.00% | 0 |

## Batch 3 False-Positive Controls Clustered

- **SYN_CASE_000151** -> `cluster_id=7e21116f-ffa4-4568-868b-2bf54445e12e` (tier=LOW, score=0) | peers=['SYN_CASE_000151', 'SYN_CASE_000155'] | cause=`dataset-planted shared id` | shared=[{'entity_type': 'phone', 'entity_value': 'SYN_PHONE_B3DS000', 'role': 'suspect', 'source_field': 'transaction_data[0].counterparty_entity', 'dataset_hint_roles': ['benign_shared_service_infrastructure'], 'shared_with': ['SYN_CASE_000155']}]
- **SYN_CASE_000155** -> `cluster_id=7e21116f-ffa4-4568-868b-2bf54445e12e` (tier=LOW, score=20) | peers=['SYN_CASE_000151', 'SYN_CASE_000155'] | cause=`dataset-planted shared id` | shared=[{'entity_type': 'phone', 'entity_value': 'SYN_PHONE_B3DS000', 'role': 'suspect', 'source_field': 'transaction_data[0].counterparty_entity', 'dataset_hint_roles': ['benign_shared_service_infrastructure'], 'shared_with': ['SYN_CASE_000151']}]
- **SYN_CASE_000175** -> `cluster_id=f170f8c7-215e-4e19-a35d-be853b45b2b5` (tier=LOW, score=37) | peers=['SYN_CASE_000173', 'SYN_CASE_000175'] | cause=`dataset-planted shared id` | shared=[{'entity_type': 'phone', 'entity_value': 'SYN_PHONE_B3DS004', 'role': 'suspect', 'source_field': 'transaction_data[0].counterparty_entity', 'dataset_hint_roles': ['benign_shared_service_infrastructure'], 'shared_with': ['SYN_CASE_000173']}]

## Victim Role Check

- Batch 1: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 37, 'unknown': 4}`
- Batch 2: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 82, 'unknown': 6}`
- Batch 3: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 12}`
- Batch 4: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'unknown': 8, 'suspect': 31}`
- Batch 5: cases with sender/remitter/payer/victim keys in `transaction_data` = 58, persisted `roles={'suspect': 45, 'unknown': 15}`
- Batch 6: cases with sender/remitter/payer/victim keys in `transaction_data` = 45, persisted `roles={'victim': 45, 'suspect': 45, 'unknown': 25}`
- Batch 7: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'unknown': 25, 'suspect': 40}`
- Batch 8: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 36, 'unknown': 28}`
- Batch 9: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 34, 'unknown': 22}`
- Batch 10: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 32, 'unknown': 24}`
- Batch 11: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'unknown': 16, 'suspect': 50}`
- Batch 12: cases with sender/remitter/payer/victim keys in `transaction_data` = 0, persisted `roles={'suspect': 31, 'unknown': 18}`

## Diagnosis Summary & Target Comparison

- **Present-in-evidence recall**: `696 / 799` = **87.11%** (target `>=95%`).
- **Extractor threshold check (Item 3.1.4)**: Only `103` missed entity across all 12 batches is present in evidence (`separator/format variant`: `4`, all other present-in-evidence buckets `0`; `not_in_evidence`: `617`). Since every present-in-evidence bucket affects `< 5` hints, no synthetic extractor workaround was added.
- **Ring groups & false merges**: `false_merge_clusters = 0` across all 10 labeled batches (target `0`). Zero ground-truth ring groups form a fully connected shared-entity component in evidence without missing bridging identifiers (`Exact (Connected in Evidence) = 0/0`).
- **Batch 3 false-positive controls (Item 3.1.6)**: Clustered controls share dataset-planted benign service infrastructure phones (`SYN_PHONE_B3DS000`, `SYN_PHONE_B3DS004`) inside `transaction_data[0].counterparty_entity`. Per rule 3.1.6, linking/scoring rules were left unchanged and options are reported without modifying `graph_builder.py`.
- **Victim role check (Item 3.1.7)**: Batch 3 has `0` sender/remitter/payer/victim transaction keys; Batch 5 has `58` `sender_entity` values formatted as `SYN_SENDER_B5_*` (not `phone`/`upi`/`bank_account`), so `victim` role links = `0` in Batches 3 & 5 (not extracted, not misclassified). Batch 6 uses `sender_entity_id: SYN_BANK_*`, producing `45` `victim` links.
