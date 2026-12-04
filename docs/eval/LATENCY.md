# SentinelAI Live LLM Latency & Quality Benchmark

Generated: `2026-12-04 17:21:13Z` | Sample Size: `30` (`seed=42`, batches `3,5,6,9,11`)

> **Scope Note**: Results apply to this machine only (`sentinelai_dataset/` synthetic cases).

## Hardware & Runtime Environment

| Property | Value |
|---|---|
| CPU | AMD Ryzen 5 5625U with Radeon Graphics (6 cores / 12 threads) |
| RAM | 15.34GB |
| GPU / Display | AMD Radeon (TM) Graphics |
| OS | Windows 11 |
| Ollama Version | `ollama version is 0.40.21` |
| Target Pass Rule | `p95 <= 90s` AND `first_try_valid >= 95.00%` |

## Model Latency, Reliability & Quality Comparison

| Config / Model | p50 (s) | p95 (s) | Max (s) | Voice p50 (ms) | Fraud p50 (ms) | Fusion p50 (ms) | Tok/s (med) | 1st-Try Valid | Retry | Fallback | Truncated | Grounding | Top Not Named | Typology Acc | Auth P / R | Urg P / R | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `heuristic (matched sample)` | 0.0248 | 0.0363 | 0.0382 | 0.9 | 2.46 | 0.56 | — | — | — | — | — | 100.00% | 0 | 63.33% (n=30) | 40.0% / 66.7% (TP=4,FP=6,FN=2) | 28.6% / 25.0% (TP=2,FP=5,FN=6) | — |
| `qwen2.5:3b` | 34.6769 | 46.7535 | 56.8652 | 11707.12 | 12477.76 | 8632.11 | 8.27 | 98.89% | 0.00% | 1.11% | 0.00% | 96.67% | 4 | 60.00% (n=30) | 50.0% / 100.0% (TP=6,FP=6,FN=0) | 19.1% / 50.0% (TP=4,FP=17,FN=4) | **PASS** |
| `qwen3:4b` | 57.8538 | 93.7495 | 117.9337 | 23052.11 | 18611.37 | 15257.33 | 5.96 | 100.00% | 0.00% | 0.00% | 0.00% | 100.00% | 0 | 80.00% (n=30) | 26.1% / 100.0% (TP=6,FP=17,FN=0) | 35.3% / 75.0% (TP=6,FP=11,FN=2) | **FAIL** |

## `ollama ps` Snapshot

```text
NAME          ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL               
qwen2.5:3b    357c53fb659c    2.2 GB    100% CPU     4096       llamacpp    29 minutes from now    
qwen3:4b      359d7dd4bcda    3.2 GB    100% CPU     4096       llamacpp    9 minutes from now
NAME        ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL               
qwen3:4b    359d7dd4bcda    3.2 GB    100% CPU     4096       llamacpp    29 minutes from now
```
