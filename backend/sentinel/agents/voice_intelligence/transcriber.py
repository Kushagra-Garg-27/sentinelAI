"""
Voice Intelligence — Whisper Audio Transcriber.

Implements multilingual speech-to-text transcription via faster-whisper
(architecture.md Section 5.2, FR-004, FR-007).
Supports code-switched Hindi-English speech common in Indian digital arrest scams.
"""

import asyncio
import logging
from pathlib import Path
from typing import Any

from sentinel.config import get_settings

logger = logging.getLogger("sentinel.voice.transcriber")

_whisper_model: Any = None
_last_asr_error_detail: str | None = None


def get_last_asr_error_detail() -> str | None:
    """Return the exception class name of the most recent ASR error, if any."""
    return _last_asr_error_detail


def reset_whisper_model() -> None:
    """Reset the cached WhisperModel singleton (intended for tests)."""
    global _whisper_model, _last_asr_error_detail
    _whisper_model = None
    _last_asr_error_detail = None


def get_whisper_model() -> Any:
    """Lazy-load faster_whisper.WhisperModel singleton, returning None cleanly if unavailable."""
    global _whisper_model, _last_asr_error_detail
    if _whisper_model is not None:
        return _whisper_model

    active_settings = get_settings()
    try:
        from faster_whisper import WhisperModel

        logger.info(
            "Loading faster-whisper model '%s' on %s (%s, local_files_only=%s)...",
            active_settings.whisper_model_size,
            active_settings.whisper_device,
            active_settings.whisper_compute_type,
            active_settings.whisper_local_files_only,
        )
        _whisper_model = WhisperModel(
            active_settings.whisper_model_size,
            device=active_settings.whisper_device,
            compute_type=active_settings.whisper_compute_type,
            local_files_only=active_settings.whisper_local_files_only,
        )
        _last_asr_error_detail = None
        return _whisper_model
    except Exception as exc:  # noqa: BLE001 - catch ImportError/HF cache/runtime errors safely
        _last_asr_error_detail = type(exc).__name__
        logger.warning("faster-whisper ASR unavailable (%s): %s", _last_asr_error_detail, exc)
        return None


def _decode_audio_pyav_compat(path_str: str) -> Any:
    """Decode audio to 16 kHz mono float32 ndarray without PyAV's deprecated metadata_errors kwarg."""
    import av
    import numpy as np

    resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks: list[Any] = []
    with av.open(path_str, mode="r") as container:
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray().reshape(-1))
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def _transcribe_sync(model: Any, path_str: str, language: str | None) -> str:
    """Run synchronous faster-whisper transcription and join segment text in worker thread."""
    try:
        result = model.transcribe(path_str, language=language)
    except TypeError as exc:
        if "metadata_errors" not in str(exc):
            raise
        audio_arr = _decode_audio_pyav_compat(path_str)
        result = model.transcribe(audio_arr, language=language)
    if isinstance(result, dict):
        return str(result.get("text") or "").strip()
    segments = result[0] if isinstance(result, tuple) and len(result) >= 1 else result
    parts = [
        str(getattr(seg, "text", "")).strip()
        for seg in segments
        if str(getattr(seg, "text", "")).strip()
    ]
    return " ".join(parts).strip()


async def transcribe_audio_with_status(
    audio_file_path: str | Path | None,
) -> tuple[str | None, str | None]:
    """
    Transcribe speech from an audio file and report failure reason if ASR cannot run.

    Returns:
        tuple of (transcript_or_none, failure_reason_or_none).
    """
    global _last_asr_error_detail
    if not audio_file_path:
        return None, None

    path = Path(audio_file_path)
    if not path.exists():
        _last_asr_error_detail = "FileNotFoundError"
        logger.warning("Audio file not found: %s", path)
        return None, "audio_not_found"

    _last_asr_error_detail = None
    model = await asyncio.to_thread(get_whisper_model)
    if model is None:
        logger.warning("Whisper ASR engine offline; audio %s left untranscribed.", path.name)
        return None, "asr_unavailable"

    active_settings = get_settings()
    language = active_settings.whisper_language or None
    try:
        logger.info("Transcribing audio file: %s", path.name)
        transcript = await asyncio.to_thread(_transcribe_sync, model, str(path), language)
        logger.info("Transcription complete (%d chars).", len(transcript))
        _last_asr_error_detail = None
        return transcript, None
    except Exception as exc:  # noqa: BLE001 - surface runtime ASR failure without crashing pipeline
        _last_asr_error_detail = type(exc).__name__
        logger.error("Whisper transcription failed on %s (%s): %s", path, _last_asr_error_detail, exc)
        return None, f"asr_failed: {_last_asr_error_detail}"


async def transcribe_audio(audio_file_path: str | Path | None) -> str | None:
    """
    Transcribe speech from an audio file.

    Returns transcript string or None if file cannot be transcribed (never a placeholder string).
    """
    transcript, _ = await transcribe_audio_with_status(audio_file_path)
    return transcript
