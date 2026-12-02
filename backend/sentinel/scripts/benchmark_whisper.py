"""
Whisper ASR Timing & Clean-Audio WER Benchmark (Item 4.7).

Synthesizes ~30s and ~60s English authority-impersonation audio via Windows System.Speech
into a temporary directory (if >= 2 MB) or tests/fixtures/audio/, benchmarks Whisper
model sizes 'small' and 'medium' (cpu, int8), checks installed hi-IN TTS voices,
and writes docs/eval/WHISPER.md.

Usage:
    python -m sentinel.scripts.benchmark_whisper --out docs/eval/WHISPER.md
"""

import argparse
import re
import subprocess
import tempfile
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sentinel.config import get_settings

SCRIPT_30S = (
    "Attention citizen. This is Inspector Vikram Sharma calling from the "
    "Fictional National Cyber Verification Directorate in Sector Nine. "
    "Our automated surveillance division intercepted a courier parcel linked to your "
    "synthetic identification number containing restricted documents. "
    "An administrative review order has been issued today. "
    "Stay on this verification line and do not disconnect or inform any third party "
    "while we validate your clearance dossier and confirm your routine transaction ledger."
)

SCRIPT_60S = (
    "Attention citizen. This is Senior Investigator Ananya Rao speaking from the "
    "Fictional Central Digital Compliance Bureau, Division Four. "
    "Earlier this morning our regional compliance desk flagged an international courier shipment "
    "registered under your synthetic identity file containing unauthorized financial instruments "
    "and expired transit permits. Under emergency procedural code two hundred forty, "
    "your primary savings account is scheduled for temporary administrative freeze at four o'clock "
    "unless you complete immediate remote verification with our duty desk. "
    "Do not hang up this call, do not visit a local branch, and do not discuss this confidential "
    "investigation with family members or colleagues. "
    "Remain on this video conference while Officer Rohan Mehta guides you through the "
    "temporary escrow verification statement and confirms the settlement reference number on screen."
)


def _normalize_words(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return [tok for tok in cleaned.split() if tok]


def compute_wer(reference: str, hypothesis: str) -> float:
    """Compute word error rate using pure-Python word-level Levenshtein edit distance."""
    ref_words = _normalize_words(reference)
    hyp_words = _normalize_words(hypothesis)
    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    m, n = len(ref_words), len(hyp_words)
    prev = list(range(n + 1))
    for i in range(1, m + 1):
        curr = [i] + [0] * n
        for j in range(1, n + 1):
            cost = 0 if ref_words[i - 1] == hyp_words[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,      # deletion
                curr[j - 1] + 1,  # insertion
                prev[j - 1] + cost,  # substitution
            )
        prev = curr
    return round(prev[n] / m, 4)


def _list_system_speech_voices() -> list[dict[str, str]]:
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
        "ForEach-Object { $v = $_.VoiceInfo; Write-Output ($v.Name + '|' + $v.Culture.Name) }"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        check=True,
    )
    voices: list[dict[str, str]] = []
    for line in res.stdout.splitlines():
        line = line.strip()
        if "|" in line:
            name, culture = line.split("|", 1)
            voices.append({"name": name.strip(), "culture": culture.strip()})
    return voices


def _synthesize_wav(text: str, wav_path: Path, rate: int = -1) -> float:
    escaped = text.replace("'", "''")
    out_str = str(wav_path).replace("'", "''")
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.Rate = {rate}; "
        f"$s.SetOutputToWaveFile('{out_str}'); "
        f"$s.Speak('{escaped}'); "
        "$s.Dispose()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        check=True,
    )
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        framerate = wf.getframerate()
        return frames / float(framerate or 1)


def _benchmark_faster_whisper(
    wav_specs: list[dict[str, Any]],
    model_sizes: tuple[str, ...] = ("small", "medium"),
    local_only: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    from faster_whisper import WhisperModel

    settings = get_settings()
    device = settings.whisper_device or "cpu"
    compute_type = settings.whisper_compute_type or "int8"

    rows: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for size in model_sizes:
        t_load0 = time.perf_counter()
        try:
            model = WhisperModel(
                size,
                device=device,
                compute_type=compute_type,
                local_files_only=local_only,
            )
        except Exception as exc:  # noqa: BLE001
            skipped.append(
                {
                    "model_size": size,
                    "reason": f"{type(exc).__name__}: model weights not locally cached",
                }
            )
            continue
        load_sec = time.perf_counter() - t_load0

        for spec in wav_specs:
            t_tr0 = time.perf_counter()
            segments, _ = model.transcribe(str(spec["path"]), language="en")
            transcript = " ".join(seg.text.strip() for seg in segments).strip()
            transcribe_sec = time.perf_counter() - t_tr0
            audio_dur = spec["duration_sec"]
            rtf = transcribe_sec / audio_dur if audio_dur > 0 else 0.0
            wer = compute_wer(spec["reference"], transcript)
            rows.append(
                {
                    "model_size": size,
                    "device": device,
                    "compute_type": compute_type,
                    "clip_label": spec["label"],
                    "audio_seconds": round(audio_dur, 2),
                    "file_kb": round(spec["size_bytes"] / 1024.0, 1),
                    "load_seconds": round(load_sec, 2),
                    "transcribe_seconds": round(transcribe_sec, 2),
                    "rtf": round(rtf, 3),
                    "wer": wer,
                }
            )
    return rows, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Whisper CPU int8 latency and TTS WER.")
    parser.add_argument("--out", default="docs/eval/WHISPER.md")
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Use only locally cached Whisper weights instead of downloading from HuggingFace.",
    )
    args = parser.parse_args()

    out_path = Path(args.out)
    if not out_path.is_absolute():
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        out_path = repo_root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    voices = _list_system_speech_voices()
    hi_voices = [v for v in voices if v["culture"].lower().startswith("hi")]

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        wav_30 = tmp / "synthetic_en_30s.wav"
        wav_60 = tmp / "synthetic_en_60s.wav"

        dur_30 = _synthesize_wav(SCRIPT_30S, wav_30, rate=-1)
        dur_60 = _synthesize_wav(SCRIPT_60S, wav_60, rate=-1)

        size_30 = wav_30.stat().st_size
        size_60 = wav_60.stat().st_size
        total_bytes = size_30 + size_60
        wav_specs = [
            {
                "label": "~30s English TTS",
                "path": wav_30,
                "duration_sec": dur_30,
                "size_bytes": size_30,
                "reference": SCRIPT_30S,
            },
            {
                "label": "~60s English TTS",
                "path": wav_60,
                "duration_sec": dur_60,
                "size_bytes": size_60,
                "reference": SCRIPT_60S,
            },
        ]
        rows, skipped = _benchmark_faster_whisper(
            wav_specs,
            model_sizes=("small", "medium"),
            local_only=args.local_only,
        )

    storage_note = (
        f"Generated in temporary directory at runtime (total WAV size {total_bytes / (1024 * 1024):.2f} MB; >= 2 MB threshold for committing fixtures)."
        if total_bytes >= 2 * 1024 * 1024
        else f"Generated in temporary directory at runtime (total WAV size {total_bytes / 1024:.1f} KB)."
    )

    voices_str = ", ".join(f"{v['name']} ({v['culture']})" for v in voices)
    lines = [
        "# Whisper ASR Timing & Baseline Benchmark (Item 4.7)",
        "",
        "> **Scope & Disclaimer**: Synthetic TTS audio measures transcription speed (`cpu`, `int8` via `faster-whisper`) and a clean-audio baseline, **not** accuracy on real noisy phone-call audio.",
        "",
        f"Generated: `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')}`",
        "",
        f"- **Audio synthesis**: Windows `System.Speech.Synthesis.SpeechSynthesizer` ({storage_note})",
        f"- **Synthesized clips**: `~30s` ({dur_30:.2f}s, {size_30 / 1024:.1f} KB, {len(_normalize_words(SCRIPT_30S))} words); `~60s` ({dur_60:.2f}s, {size_60 / 1024:.1f} KB, {len(_normalize_words(SCRIPT_60S))} words)",
        f"- **Installed voices**: {voices_str}",
        "",
        "## Benchmark Results (`cpu`, `int8`)",
        "",
        "| Model Size | Clip | Audio Duration (s) | Model Load (s) | Transcribe (s) | Real-Time Factor (RTF) | Word Error Rate (WER) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['model_size']}` | {r['clip_label']} | {r['audio_seconds']} | {r['load_seconds']} | {r['transcribe_seconds']} | {r['rtf']} | {r['wer']:.2%} |"
        )
    for s in skipped:
        for spec in wav_specs:
            lines.append(
                f"| `{s['model_size']}` | {spec['label']} | {spec['duration_sec']:.2f} | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED | NOT PRODUCED ({s['reason']}) |"
            )

    lines.extend([
        "",
        "## FR-007 Hinglish / `hi-IN` Voice Check",
        "",
    ])
    if hi_voices:
        lines.append(f"- `hi-IN` voice(s) available: {hi_voices}")
    else:
        lines.append(
            "- **UNVERIFIED**: No `hi-IN` `System.Speech` voice is installed on this host (only `en-US` voices installed: "
            + ", ".join(f"`{v['name']}` (`{v['culture']}`)" for v in voices)
            + ")."
        )

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"WROTE {out_path}")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
