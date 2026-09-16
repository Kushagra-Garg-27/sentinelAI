"""
Voice Intelligence — Whisper Audio Transcriber.

Implements multilingual speech-to-text transcription (architecture.md Section 5.2, FR-004).
Supports code-switched Hindi-English speech common in Indian digital arrest scams.
"""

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
        logger.info("OpenAI Whisper package not installed in environment. Using fallback transcription mode.")
        return None
    except Exception as exc:
        logger.warning(f"Could not load Whisper model: {exc}")
        return None


async def transcribe_audio(audio_file_path: str | Path | None) -> str | None:
    """
    Transcribe speech from an audio file.

    Returns transcript string or None if file cannot be transcribed.
    """
    if not audio_file_path:
        return None

    path = Path(audio_file_path)
    if not path.exists():
        logger.warning(f"Audio file not found: {path}")
        return None

    model = get_whisper_model()
    if model is not None:
        try:
            logger.info(f"Transcribing audio file: {path.name}")
            result = model.transcribe(str(path), language=None)  # Auto-detect language (Hindi/English/code-switch)
            transcript = result.get("text", "").strip()
            logger.info(f"Transcription complete ({len(transcript)} chars).")
            return transcript
        except Exception as exc:
            logger.error(f"Whisper transcription failed on {path}: {exc}")
            return f"[Transcription error: {exc}]"

    # Fallback placeholder when Whisper engine is not active
    return f"[Audio evidence captured: {path.name}. ASR engine offline in current environment.]"
