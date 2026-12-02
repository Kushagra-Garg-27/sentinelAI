"""
Voice Intelligence — Linguistic Signal Detector.

Detects authority impersonation and urgency/fear indicators using prompted Qwen3-8B
(architecture.md Section 5.2, FR-005, FR-006).
Constrained to quote verbatim excerpts for explainability by construction.
"""

import contextvars
import logging
from typing import Any, Literal

from pydantic import BaseModel, Field

from sentinel.config import get_settings
from sentinel.services.llm import (
    clear_last_llm_failure_reason,
    detect_voice_signals_fallback,
    generate_completion,
    get_last_llm_metrics,
    get_last_llm_prompt_truncated,
    truncate_llm_input,
)

logger = logging.getLogger("sentinel.voice.detector")

_last_voice_truncation_meta: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "_last_voice_truncation_meta",
    default=None,
)
_last_voice_llm_meta: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "_last_voice_llm_meta",
    default=None,
)


def get_last_voice_truncation_meta() -> dict[str, Any] | None:
    """Return input truncation metadata from the last detect_voice_signals_with_source call."""
    return _last_voice_truncation_meta.get()


def get_last_voice_llm_meta() -> dict[str, Any] | None:
    """Return LLM token/latency telemetry from the last detect_voice_signals_with_source call."""
    return _last_voice_llm_meta.get()


class VoiceSignalLLMItem(BaseModel):
    """Schema for a single linguistic signal returned by the LLM."""

    type: Literal["authority_impersonation", "urgency_fear"]
    confidence: float = Field(ge=0.0, le=1.0)
    excerpt: str


class VoiceSignalsLLMResponse(BaseModel):
    """Structured JSON schema passed to Ollama for Voice Intelligence."""

    signals: list[VoiceSignalLLMItem]

SYSTEM_PROMPT = """You are SentinelAI Voice Intelligence, a forensic linguistic analyzer for cybercrime investigations.
Your task is to analyze transcripts or victim statements and detect linguistic fraud indicators.
You must output strictly valid JSON matching the following schema:
{
  "signals": [
    {
      "type": "authority_impersonation" | "urgency_fear",
      "confidence": 0.0 - 1.0,
      "excerpt": "exact verbatim quote from the text that proves this indicator"
    }
  ]
}
Do not invent facts. Every excerpt MUST be an exact quote from the provided text.
If an indicator is not present, do not include it in the signals array."""


VOICE_ANALYSIS_PROMPT = """Analyze the following statement/transcript from a cybercrime case:

---
{text}
---

Detect if either or both of these linguistic fraud indicators are present:
1. "authority_impersonation": Claiming to be police, CBI, ED, customs, RBI, court magistrate, TRAI, or issuing arrest warrants.
2. "urgency_fear": Threatening immediate arrest, demanding secrecy, ordering the victim not to disconnect or tell anyone, demanding immediate fund transfer to clear charges.

Output strictly JSON:"""


async def detect_voice_signals_with_source(text: str) -> tuple[list[dict[str, Any]], str]:
    """
    Analyze transcript text and return structured signals with source/model metadata.

    Returns:
        tuple of (signals, source_mode) where source_mode is "llm" or "heuristic_fallback".
    """
    if not text or not text.strip():
        _last_voice_truncation_meta.set(None)
        _last_voice_llm_meta.set(None)
        return [], "deterministic"

    settings = get_settings()
    truncated_text, trunc_meta = truncate_llm_input(
        text, getattr(settings, "llm_max_input_chars", 6000)
    )
    prompt = VOICE_ANALYSIS_PROMPT.format(text=truncated_text)
    clear_last_llm_failure_reason()
    response = await generate_completion(
        prompt=prompt,
        system_prompt=SYSTEM_PROMPT,
        require_json=True,
        schema_model=VoiceSignalsLLMResponse,
        num_predict=getattr(settings, "llm_num_predict_voice", 400),
    )
    if get_last_llm_prompt_truncated():
        trunc_meta["input_truncated"] = True
    _last_voice_truncation_meta.set(trunc_meta)
    _last_voice_llm_meta.set(get_last_llm_metrics())

    if isinstance(response, dict) and "signals" in response:
        raw_signals = response["signals"]
        validated_signals = []
        if isinstance(raw_signals, list):
            for s in raw_signals:
                if not isinstance(s, dict):
                    continue
                stype = s.get("type")
                if stype in ["authority_impersonation", "urgency_fear"]:
                    conf = float(s.get("confidence", 0.75))
                    if conf >= 0.40:
                        excerpt = str(s.get("excerpt", "")).strip()
                        validated_signals.append({
                            "type": stype,
                            "confidence": max(0.0, min(1.0, conf)),
                            "excerpt": excerpt,
                            "source": "llm",
                            "model": settings.llm_model_name,
                            "metadata": {"engine": settings.llm_model_name},
                        })
        if validated_signals:
            existing_types = {s["type"] for s in validated_signals}
            for fb in detect_voice_signals_fallback(text):
                if fb["type"] not in existing_types:
                    validated_signals.append(fb)
            logger.info("Detected %d voice signals (hybrid LLM + heuristic).", len(validated_signals))
            return validated_signals, "llm"
        if isinstance(raw_signals, list):
            # Valid empty LLM output for benign text: still check heuristic fallback only if signals exist
            fallback_signals = detect_voice_signals_fallback(text)
            if fallback_signals:
                return fallback_signals, "heuristic_fallback"
            return [], "llm"

    logger.info("Using deterministic linguistic heuristic fallback for voice signal detection.")
    return detect_voice_signals_fallback(text), "heuristic_fallback"


async def detect_voice_signals(text: str) -> list[dict[str, Any]]:
    """
    Analyze transcript text and return structured signals with verbatim quotes.
    """
    signals, _ = await detect_voice_signals_with_source(text)
    return signals
