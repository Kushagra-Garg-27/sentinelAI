"""
Voice Intelligence module — architecture.md Section 5.2.

Responsibilities:
- Transcribe submitted audio using Whisper (multilingual, code-switched Hindi-English).
- Detect linguistic fraud indicators using Qwen3-8B (or deterministic fallback).
- Return structured signals: authority_impersonation, urgency_fear with verbatim excerpts.
"""

from sentinel.agents.voice_intelligence.signal_detector import detect_voice_signals
from sentinel.agents.voice_intelligence.transcriber import transcribe_audio
from sentinel.models.case import Case


async def analyze_voice(case: Case) -> tuple[str | None, list[dict]]:
    """
    Execute Voice Intelligence analysis for a Case.

    Returns:
        tuple of (new_transcript, detected_signals)
    """
    transcript = case.transcript

    # Transcribe audio if audio file reference exists and transcript is empty
    if not transcript and case.audio_file_ref:
        transcript = await transcribe_audio(case.audio_file_ref)

    # Gather text for linguistic analysis (transcript or victim complaint text)
    analysis_text = ""
    if transcript:
        stripped = transcript.strip().lower()
        if stripped not in ["[no transcript available]", "[no speech detected]", "[error]", "[no audio]"]:
            analysis_text += transcript + " "
    if case.complaint_text:
        analysis_text += case.complaint_text

    signals = []
    if analysis_text.strip():
        signals = await detect_voice_signals(analysis_text)

    return transcript, signals


__all__ = ["analyze_voice", "transcribe_audio", "detect_voice_signals"]
