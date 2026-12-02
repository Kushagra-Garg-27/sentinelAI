"""
Voice Intelligence module — architecture.md Section 5.2.

Responsibilities:
- Transcribe submitted audio using Whisper (multilingual, code-switched Hindi-English).
- Detect linguistic fraud indicators using Qwen3-8B (or deterministic fallback).
- Return structured signals: authority_impersonation, urgency_fear with verbatim excerpts.
"""

from typing import Any

from sentinel.agents.voice_intelligence.signal_detector import (
    detect_voice_signals,
    detect_voice_signals_with_source,
    get_last_voice_llm_meta,
    get_last_voice_truncation_meta,
)
from sentinel.agents.voice_intelligence.transcriber import (
    get_last_asr_error_detail,
    transcribe_audio,
    transcribe_audio_with_status,
)
from sentinel.models.case import Case
from sentinel.services.llm import get_last_llm_failure_reason


async def analyze_voice_with_meta(
    case: Case,
) -> tuple[str | None, list[dict[str, Any]], dict[str, Any]]:
    """
    Execute Voice Intelligence analysis for a Case and return module status metadata.

    Returns:
        tuple of (new_transcript, detected_signals, voice_module_status)
    """
    transcript = case.transcript
    asr_reason: str | None = None

    # Transcribe audio if audio file reference exists and transcript is empty
    if not transcript and case.audio_file_ref:
        transcript, asr_reason = await transcribe_audio_with_status(case.audio_file_ref)

    # Gather text for linguistic analysis (transcript and victim complaint text)
    analysis_text = ""
    if transcript:
        stripped = transcript.strip().lower()
        if stripped not in ["[no transcript available]", "[no speech detected]", "[error]", "[no audio]"]:
            analysis_text += transcript + " "
    if case.complaint_text:
        analysis_text += case.complaint_text

    signals: list[dict[str, Any]] = []
    detector_source = "deterministic"
    if analysis_text.strip():
        signals, detector_source = await detect_voice_signals_with_source(analysis_text)

    if asr_reason:
        module_status: dict[str, Any] = {
            "status": "failed",
            "reason": asr_reason,
            "detail": get_last_asr_error_detail(),
            "partial_analysis": True,
        }
    elif detector_source == "heuristic_fallback":
        fail_reason = get_last_llm_failure_reason()
        reason = (
            fail_reason
            if fail_reason in {"llm_timeout", "llm_output_truncated"}
            else "llm_offline_heuristic_fallback"
        )
        module_status = {
            "status": "degraded",
            "reason": reason,
            "partial_analysis": False,
        }
    else:
        module_status = {
            "status": "ok",
            "reason": None,
            "partial_analysis": False,
        }

    trunc_meta = get_last_voice_truncation_meta()
    if trunc_meta and trunc_meta.get("input_truncated"):
        module_status["input_truncated"] = True
        module_status["original_chars"] = trunc_meta["original_chars"]
        module_status["used_chars"] = trunc_meta["used_chars"]

    llm_meta = get_last_voice_llm_meta()
    if llm_meta is not None:
        module_status["llm"] = llm_meta

    return transcript, signals, module_status


async def analyze_voice(case: Case) -> tuple[str | None, list[dict]]:
    """
    Execute Voice Intelligence analysis for a Case.

    Returns:
        tuple of (new_transcript, detected_signals)
    """
    transcript, signals, _ = await analyze_voice_with_meta(case)
    return transcript, signals


__all__ = [
    "analyze_voice",
    "analyze_voice_with_meta",
    "detect_voice_signals",
    "detect_voice_signals_with_source",
    "transcribe_audio",
    "transcribe_audio_with_status",
]
