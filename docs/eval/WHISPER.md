# Whisper ASR Timing & Baseline Benchmark (Item 4.7)

> **Scope & Disclaimer**: Synthetic TTS audio measures transcription speed (`cpu`, `int8` via `faster-whisper`) and a clean-audio baseline, **not** accuracy on real noisy phone-call audio.

Generated: `2026-12-02 09:13:09Z`

- **Audio synthesis**: Windows `System.Speech.Synthesis.SpeechSynthesizer` (Generated in temporary directory at runtime (total WAV size 3.85 MB; >= 2 MB threshold for committing fixtures).)
- **Synthesized clips**: `~30s` (32.93s, 1418.3 KB, 69 words); `~60s` (58.66s, 2526.1 KB, 124 words)
- **Installed voices**: Microsoft David Desktop (en-US), Microsoft Zira Desktop (en-US)

## Benchmark Results (`cpu`, `int8`)

| Model Size | Clip | Audio Duration (s) | Model Load (s) | Transcribe (s) | Real-Time Factor (RTF) | Word Error Rate (WER) |
|---|---|---:|---:|---:|---:|---:|
| `small` | ~30s English TTS | 32.93 | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED (IncompleteSnapshotError: model weights not locally cached) |
| `small` | ~60s English TTS | 58.66 | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED (IncompleteSnapshotError: model weights not locally cached) |
| `medium` | ~30s English TTS | 32.93 | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED (LocalEntryNotFoundError: model weights not locally cached) |
| `medium` | ~60s English TTS | 58.66 | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED (LocalEntryNotFoundError: model weights not locally cached) |

## FR-007 Hinglish / `hi-IN` Voice Check

- **UNVERIFIED**: No `hi-IN` `System.Speech` voice is installed on this host (only `en-US` voices installed: `Microsoft David Desktop` (`en-US`), `Microsoft Zira Desktop` (`en-US`)).
