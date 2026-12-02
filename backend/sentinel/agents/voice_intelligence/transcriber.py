"""
Voice Intelligence — Whisper Audio Transcriber.

Implements multilingual speech-to-text transcription (architecture.md Section 5.2, FR-004).
Supports code-switched Hindi-English speech common in Indian digital arrest scams.
"""

import asyncio
import logging
from pathlib import Path

from sentinel.config import get_settings

logger = logging.getLogger("sentinel.voice.transcriber")
settings = get_settings()

_whisper_model = None


def get_whisper_model():
    """Lazy load Whisper model if available."""
    global _whisper_model
    if _whisper_model is not None:
        return _whisper_model

    try:
        import whisper
        logger.info(f"Loading Whisper model '{settings.whisper_model_size}' on {settings.whisper_device}...")
        _whisper_model = whisper.load_model(
            settings.whisper_model_size,
            device=settings.whisper_device,
        )
        return _whisper_model
    except ImportError:
        logger.warning("OpenAI Whisper package not installed in environment; ASR unavailable.")
        return None
    except (OSError, ValueError, RuntimeError) as exc:
        logger.warning("Could not load Whisper model: %s", exc)
        return None


async def transcribe_audio_with_status(
    audio_file_path: str | Path | None,
) -> tuple[str | None, str | None]:
    """
    Transcribe speech from an audio file and report failure reason if ASR cannot run.

    Returns:
        tuple of (transcript_or_none, failure_reason_or_none).
    """
    if not audio_file_path:
        return None, None

    path = Path(audio_file_path)
    if not path.exists():
        logger.warning("Audio file not found: %s", path)
        return None, "audio_not_found"

    model = await asyncio.to_thread(get_whisper_model)
    if model is None:
        logger.warning("Whisper ASR engine offline; audio %s left untranscribed.", path.name)
        return None, "asr_unavailable"

    try:
        logger.info("Transcribing audio file: %s", path.name)
        result = await asyncio.to_thread(model.transcribe, str(path), language=None)
        transcript = result.get("text", "").strip()
        logger.info("Transcription complete (%d chars).", len(transcript))
        return transcript, None
    except (OSError, ValueError, RuntimeError) as exc:
        logger.error("Whisper transcription failed on %s: %s", path, exc)
        return None, f"asr_failed: {type(exc).__name__}"


async def transcribe_audio(audio_file_path: str | Path | None) -> str | None:
    """
    Transcribe speech from an audio file.

    Returns transcript string or None if file cannot be transcribed (never a placeholder string).
    """
    transcript, _ = await transcribe_audio_with_status(audio_file_path)
    return transcript
