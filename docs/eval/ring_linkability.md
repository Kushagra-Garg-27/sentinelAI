# Ring Linkability & Control-Case Simulation

Generated: 2026-12-02 10:52:41Z (read-only measurement, heuristic mode `llm_enabled=False`, production extractor/clustering unchanged).

## 1. Per-Batch Ground-Truth Ring Linkability

| Batch | Label Field | Total Groups | linkable | chain_linkable | not_linkable | Exact | Partial | Missed |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `graph_expectations.expected_cluster` | 6 | 4 | 0 | 2 | 0 | 4 | 2 |
| 2 | `graph_expectations.expected_cluster` | 6 | 6 | 0 | 0 | 0 | 6 | 0 |
| 4 | `graph_expectations.expected_cluster` | 4 | 0 | 0 | 4 | 0 | 0 | 4 |
| 5 | `graph_expectations.expected_cluster` | 25 | 8 | 1 | 16 | 0 | 9 | 16 |
| 7 | `graph_expectations.expected_cluster` | 4 | 2 | 0 | 2 | 0 | 2 | 2 |
| 8 | `graph_expectations.expected_cluster` | 4 | 1 | 0 | 3 | 0 | 1 | 3 |
| 9 | `graph_expectations.cluster` | 4 | 1 | 0 | 3 | 0 | 1 | 3 |
| 10 | `graph_expectations.cluster` | 5 | 0 | 0 | 5 | 0 | 0 | 5 |
| 11 | `graph_expectations.cluster` | 5 | 0 | 0 | 5 | 0 | 0 | 5 |
| 12 | `graph_expectations.cluster` | 4 | 0 | 0 | 4 | 0 | 0 | 4 |
| **Total** | — | **67** | **22** | **1** | **44** | **0** | **23** | **44** |

## 2. Upper Bound on Dataset Ring Recovery

- **Full-ring connected in evidence (exact-group upper bound)**: **0 / 67**.
- **Partially linkable in evidence (`linkable` + `chain_linkable` upper bound)**: **23 / 67 (34.33%)** (`22` direct/multi-component + `1` multi-hop chain).
- **Production recovery of evidence-connected subcomponents**: **23 / 23 (100.00%)**.

### Non-Exact Linkable / Chain-Linkable Groups

| Batch | Expected Group | Class | Outcome | Members (n / unclustered) | Actual Cluster UUID(s) | Cause |
|---:|---|---|---|---:|---|---|
| 1 | `SYN_CLUSTER_0001` | `linkable` | `partial` | 6 (3 unclustered): SYN_CASE_000021, SYN_CASE_000022, SYN_CASE_000023, SYN_CASE_000024, SYN_CASE_000025, SYN_CASE_000026 | `7e6cd27e` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 1 | `SYN_CLUSTER_0002` | `linkable` | `partial` | 4 (1 unclustered): SYN_CASE_000027, SYN_CASE_000028, SYN_CASE_000029, SYN_CASE_000030 | `4f21593f` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 1 | `SYN_CLUSTER_0003` | `linkable` | `partial` | 4 (2 unclustered): SYN_CASE_000036, SYN_CASE_000038, SYN_CASE_000040, SYN_CASE_000042 | `463921b5` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 1 | `SYN_CLUSTER_0004` | `linkable` | `partial` | 4 (2 unclustered): SYN_CASE_000044, SYN_CASE_000046, SYN_CASE_000048, SYN_CASE_000050 | `724c2196` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 2 | `DEV_BENIGN_MESH` | `linkable` | `partial` | 12 (7 unclustered): SYN_CASE_000075, SYN_CASE_000076, SYN_CASE_000077, SYN_CASE_000078, SYN_CASE_000079, SYN_CASE_000080, SYN_CASE_000081, SYN_CASE_000082, SYN_CASE_000083, SYN_CASE_000084, SYN_CASE_000085, SYN_CASE_000086 | `0366ae94`, `3c2ae016` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 2 | `DEV_BRIDGED_DUAL` | `linkable` | `partial` | 12 (5 unclustered): SYN_CASE_000063, SYN_CASE_000064, SYN_CASE_000065, SYN_CASE_000066, SYN_CASE_000067, SYN_CASE_000068, SYN_CASE_000069, SYN_CASE_000070, SYN_CASE_000071, SYN_CASE_000072, SYN_CASE_000073, SYN_CASE_000074 | `951eb6a8`, `c67ec720` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 2 | `DEV_CHAIN_TAIL` | `linkable` | `partial` | 12 (10 unclustered): SYN_CASE_000051, SYN_CASE_000052, SYN_CASE_000053, SYN_CASE_000054, SYN_CASE_000055, SYN_CASE_000056, SYN_CASE_000057, SYN_CASE_000058, SYN_CASE_000059, SYN_CASE_000060, SYN_CASE_000061, SYN_CASE_000062 | `aad7c59c` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 2 | `DEV_WEAK_LADDER` | `linkable` | `partial` | 12 (6 unclustered): SYN_CASE_000087, SYN_CASE_000088, SYN_CASE_000089, SYN_CASE_000090, SYN_CASE_000091, SYN_CASE_000092, SYN_CASE_000093, SYN_CASE_000094, SYN_CASE_000095, SYN_CASE_000096, SYN_CASE_000097, SYN_CASE_000098 | `1d6a8e26`, `6e3e4139` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 2 | `TEST_BOW_TIE` | `linkable` | `partial` | 12 (6 unclustered): SYN_CASE_000136, SYN_CASE_000137, SYN_CASE_000138, SYN_CASE_000139, SYN_CASE_000140, SYN_CASE_000141, SYN_CASE_000142, SYN_CASE_000143, SYN_CASE_000144, SYN_CASE_000145, SYN_CASE_000146, SYN_CASE_000147 | `0f98d28c`, `1063edfa`, `658af8d3` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 2 | `VAL_CYCLE_CHORD` | `linkable` | `partial` | 12 (6 unclustered): SYN_CASE_000121, SYN_CASE_000122, SYN_CASE_000123, SYN_CASE_000124, SYN_CASE_000125, SYN_CASE_000126, SYN_CASE_000127, SYN_CASE_000128, SYN_CASE_000129, SYN_CASE_000130, SYN_CASE_000131, SYN_CASE_000132 | `6446b452`, `d8cadffb`, `eda849d4` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_CLEA_1` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000354, SYN_CASE_000356, SYN_CASE_000357, SYN_CASE_000358, SYN_CASE_000368 | `ddc022a9` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_CLEA_2` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000372, SYN_CASE_000374, SYN_CASE_000375, SYN_CASE_000391, SYN_CASE_000393 | `fc276b35` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_CLEA_3` | `linkable` | `partial` | 4 (1 unclustered): SYN_CASE_000396, SYN_CASE_000399, SYN_CASE_000411, SYN_CASE_000420 | `50582ff7` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_ENTI_1` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000359, SYN_CASE_000362, SYN_CASE_000369, SYN_CASE_000371, SYN_CASE_000387 | `21e87ed1` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_GRAP_1` | `chain_linkable` | `partial` | 8 (3 unclustered): SYN_CASE_000361, SYN_CASE_000364, SYN_CASE_000366, SYN_CASE_000373, SYN_CASE_000376, SYN_CASE_000381, SYN_CASE_000382, SYN_CASE_000384 | `7ba6d91b` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_MULT_2` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000392, SYN_CASE_000394, SYN_CASE_000395, SYN_CASE_000401, SYN_CASE_000404 | `0d9756cd` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_DEV_MULT_3` | `linkable` | `partial` | 4 (2 unclustered): SYN_CASE_000405, SYN_CASE_000407, SYN_CASE_000415, SYN_CASE_000418 | `9d78b447` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_TES_MULT_1` | `linkable` | `partial` | 3 (1 unclustered): SYN_CASE_000441, SYN_CASE_000446, SYN_CASE_000449 | `29e1f6d9` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 5 | `B5_VAL_MULT_1` | `linkable` | `partial` | 3 (1 unclustered): SYN_CASE_000426, SYN_CASE_000427, SYN_CASE_000433 | `81bb97e4` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 7 | `B7_DEV_GC1` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000551, SYN_CASE_000552, SYN_CASE_000564, SYN_CASE_000566, SYN_CASE_000579 | `a5652f86` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 7 | `B7_DEV_GC2` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000586, SYN_CASE_000591, SYN_CASE_000599, SYN_CASE_000605, SYN_CASE_000613 | `5eb32601` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 8 | `B8_DEV_G3` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000689, SYN_CASE_000690, SYN_CASE_000691, SYN_CASE_000695, SYN_CASE_000697 | `36330049` | other (incomplete evidence overlap: unlinked/disjoint members) |
| 9 | `B9_DEV_G1` | `linkable` | `partial` | 5 (3 unclustered): SYN_CASE_000751, SYN_CASE_000759, SYN_CASE_000791, SYN_CASE_000815, SYN_CASE_000817 | `eae17831` | other (incomplete evidence overlap: unlinked/disjoint members) |

## 3. Batch 3 False-Positive Controls Ending in a Cluster

| Case ID | Score | Tier | Cause | Cluster Members |
|---|---:|---|---|---|
| `SYN_CASE_000151` | 0 | `LOW` | `dataset-planted shared id` | SYN_CASE_000151, SYN_CASE_000155 |
| `SYN_CASE_000155` | 20 | `LOW` | `dataset-planted shared id` | SYN_CASE_000151, SYN_CASE_000155 |
| `SYN_CASE_000175` | 37 | `LOW` | `dataset-planted shared id` | SYN_CASE_000173, SYN_CASE_000175 |

## 4. Legitimate-Typology Control Simulation (Options A, B, C)

| Batch | Option | HIGH | MEDIUM | LOW | Notes |
|---:|---|---:|---:|---:|---|
| 3 | A (Current) | 0 | 4 | 96 | clustered cases with predicted typology='legitimate': 0 |
| 3 | B (Suppress entity_link if legit) | 0 | 4 | 96 | clustered cases with predicted typology='legitimate': 0 |
| 3 | C (Exclude legit from clustering) | 0 | 4 | 96 | clustered cases with predicted typology='legitimate': 0 |
| 5 | A (Current) | 6 | 27 | 67 | clustered cases with predicted typology='legitimate': 0 |
| 5 | B (Suppress entity_link if legit) | 6 | 27 | 67 | clustered cases with predicted typology='legitimate': 0 |
| 5 | C (Exclude legit from clustering) | 6 | 27 | 67 | clustered cases with predicted typology='legitimate': 0 |
