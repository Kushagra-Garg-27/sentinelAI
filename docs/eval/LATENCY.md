# SentinelAI Live LLM Latency & Quality Benchmark

Generated: `2026-12-04 14:30:45Z` | Sample Size: `15` (`seed=42`, batches `3,5,6,9,11`)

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
| `heuristic (matched sample)` | 0.016 | 0.0262 | 0.0264 | 0.8 | 1.94 | 0.45 | — | — | — | — | — | 100.00% | 0 | 60.00% (n=15) | 33.3% / 100.0% | 33.3% / 25.0% | — |
| `qwen2.5:3b` | 76.7163 | 106.782 | 113.1301 | 11254.82 | 12164.56 | 49887.42 | 9.73 | 71.11% | 0.00% | 28.89% | 28.89% | 100.00% | 0 | 66.67% (n=15) | 33.3% / 100.0% | 20.0% / 50.0% | **FAIL** |
| `qwen3:4b` | 105.6297 | 141.76 | 170.3386 | 19463.83 | 16000.79 | 72203.08 | 7.2 | 64.44% | 0.00% | 35.56% | 33.33% | 100.00% | 0 | 86.67% (n=15) | 16.7% / 100.0% | 25.0% / 50.0% | **FAIL** |

## `ollama ps` Snapshot

```text
NAME          ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL               
qwen2.5:3b    357c53fb659c    2.2 GB    100% CPU     4096       llamacpp    29 minutes from now
NAME          ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL                   
qwen3:4b      359d7dd4bcda    3.2 GB    100% CPU     4096       llamacpp    29 minutes from now        
qwen2.5:3b    357c53fb659c    2.2 GB    100% CPU     4096       llamacpp    About a minute from now
```
