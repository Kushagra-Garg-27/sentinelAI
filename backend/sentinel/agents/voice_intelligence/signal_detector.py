"""
Voice Intelligence — Linguistic Signal Detector.

Detects authority impersonation and urgency/fear indicators using prompted Qwen3-8B
(architecture.md Section 5.2, FR-005, FR-006).
Constrained to quote verbatim excerpts for explainability by construction.
"""

import logging
from typing import Any

from sentinel.services.llm import detect_voice_signals_fallback, generate_completion

logger = logging.getLogger("sentinel.voice.detector")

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


async def detect_voice_signals(text: str) -> list[dict[str, Any]]:
    """
    Analyze transcript text and return structured signals with verbatim quotes.
    Uses self-hosted Qwen3-8B via Ollama, falling back to deterministic extraction when offline.
    """
    if not text or not text.strip():
        return []

    # Try Qwen3-8B via Ollama
    prompt = VOICE_ANALYSIS_PROMPT.format(text=text.strip())
    response = await generate_completion(prompt=prompt, system_prompt=SYSTEM_PROMPT, require_json=True)

    if isinstance(response, dict) and "signals" in response:
        raw_signals = response["signals"]
        validated_signals = []
        for s in raw_signals:
            stype = s.get("type")
            if stype in ["authority_impersonation", "urgency_fear"]:
                conf = float(s.get("confidence", 0.75))
                if conf >= 0.40:
                    excerpt = s.get("excerpt", "").strip()
                    validated_signals.append({
                        "type": stype,
                        "confidence": max(0.0, min(1.0, conf)),
                        "excerpt": excerpt,
                        "metadata": {"engine": "qwen2.5:3b"},
                    })
        if validated_signals:
            # Hybrid augmentation: if heuristic detects blatant signals the LLM missed, include them
            existing_types = {s["type"] for s in validated_signals}
            for fb in detect_voice_signals_fallback(text):
                if fb["type"] not in existing_types:
                    validated_signals.append(fb)
            logger.info(f"Detected {len(validated_signals)} voice signals (hybrid LLM + heuristic).")
            return validated_signals

    # Fallback to deterministic heuristic extraction
    logger.info("Using deterministic linguistic heuristic fallback for voice signal detection.")
    return detect_voice_signals_fallback(text)
