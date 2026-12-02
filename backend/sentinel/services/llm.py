"""
SentinelAI — Centralized LLM Client & Prompting Infrastructure.

Interfaces with self-hosted Qwen3-8B via Ollama (architecture.md Section 13).
Includes deterministic rule-based heuristic fallback when Ollama is offline,
ensuring uninterrupted local testing and evaluation.
"""

import json
import logging
import re
import time
from typing import Any

import httpx

from sentinel.config import get_settings

logger = logging.getLogger("sentinel.llm")
settings = get_settings()

_last_ollama_check_time = 0.0
_ollama_online = False


async def check_ollama_alive() -> bool:
    """Fast check with 0.5s timeout to determine if Ollama server is responding."""
    global _last_ollama_check_time, _ollama_online
    now = time.time()
    # Cache status for 10 seconds to avoid repeating connection attempts
    if now - _last_ollama_check_time < 10.0:
        return _ollama_online

    _last_ollama_check_time = now
    url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=0.5) as client:
            resp = await client.get(url)
            _ollama_online = resp.status_code == 200
            return _ollama_online
    except Exception:
        _ollama_online = False
        return False


async def generate_completion(
    prompt: str,
    system_prompt: str = "",
    require_json: bool = True,
) -> dict[str, Any] | str | None:
    """
    Send prompt to self-hosted Ollama Qwen3-8B instance if online.
    Returns parsed JSON dictionary if require_json=True, else string response.
    Returns None if Ollama is unreachable.
    """
    if not await check_ollama_alive():
        return None

    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    payload = {
        "model": settings.llm_model_name,
        "prompt": prompt,
        "system": system_prompt,
        "stream": False,
    }
    if require_json:
        payload["format"] = "json"

    try:
        async with httpx.AsyncClient(timeout=settings.llm_request_timeout) as client:
            response = await client.post(url, json=payload)
            if response.status_code == 200:
                data = response.json()
                raw_response = data.get("response", "").strip()
                if require_json:
                    try:
                        return json.loads(raw_response)
                    except json.JSONDecodeError:
                        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_response, re.DOTALL)
                        if match:
                            return json.loads(match.group(1))
                        logger.warning(f"Failed to parse JSON from Ollama response: {raw_response[:200]}")
                        return None
                return raw_response
            else:
                logger.warning(f"Ollama returned HTTP {response.status_code}: {response.text}")
                return None
    except Exception as exc:
        logger.warning(f"Ollama request error: {exc}")
        return None


# ── Heuristic Fallbacks (when Ollama is offline) ───────────────

AUTHORITY_KEYWORDS = [
    # English
    "police", "cbi", "crime branch", "customs", "rbi", "enforcement directorate",
    "ed", "cyber cell", "inspector", "dsp", "officer", "warrant", "arrest warrant",
    "court", "magistrate", "supreme court", "high court", "trai", "telecom department",
    "dcp", "acp", "narcotics", "ncb", "mha", "criminal inquiry", "inquiry",
    # Hindi / Hinglish
    "पुलिस", "अधिकारी", "सीबीआई", "जांच", "अदालत", "वारंट", "शिकायत", "थाना", "अफसर",
    "daroga", "thana", "adhikari", "jaanch", "kanoon", "arrest"
]

URGENCY_KEYWORDS = [
    # English
    "immediately", "immediate arrest", "within 2 hours", "within 1 hour", "urgent",
    "do not disconnect", "keep the call active", "skype call", "video call",
    "confidential", "secret", "national security", "frozen", "account frozen",
    "transfer money now", "verification fee", "clearance charges", "bail amount",
    "arrested", "digital arrest", "stay in the room", "do not tell anyone", "penalty",
    # Hindi / Hinglish
    "डर", "तुरंत", "कॉल मत काटिए", "किसी को मत बताइए", "दबाव", "जेल", "खतरा", "ब्लॉक",
    "जब्त", "सुरक्षा राशि", "turant", "call mat katiye", "mat bataiye", "rukhiye", "khatra"
]


def _match_keyword(kw: str, text: str) -> bool:
    """Match keyword on word boundaries or substring containment for non-ASCII terms."""
    if any(ord(c) > 127 for c in kw):
        return kw.lower() in text.lower()
    pattern = rf"\b{re.escape(kw)}\b"
    return bool(re.search(pattern, text, re.IGNORECASE))


def detect_voice_signals_fallback(text: str) -> list[dict[str, Any]]:
    """
    Deterministic rule-based extraction for authority impersonation and urgency/fear signals
    used when local Ollama is unavailable.
    """
    signals = []
    text_lower = text.lower()

    # 1. Authority impersonation detection with word-boundary matching
    auth_matches = [kw for kw in AUTHORITY_KEYWORDS if _match_keyword(kw, text_lower)]
    if auth_matches:
        sentences = re.split(r"[.!?\n।]+", text)
        matched_sentence = ""
        for s in sentences:
            if any(_match_keyword(kw, s) for kw in auth_matches):
                matched_sentence = s.strip()
                break
        confidence = min(0.95, 0.65 + len(auth_matches) * 0.08)
        signals.append({
            "type": "authority_impersonation",
            "confidence": round(confidence, 2),
            "excerpt": matched_sentence or f"Referenced: {', '.join(auth_matches[:3])}",
            "source": "heuristic_fallback",
            "model": None,
            "metadata": {"matched_terms": auth_matches, "engine": "heuristic_fallback"},
        })

    # 2. Urgency and fear framing detection
    urgency_matches = [kw for kw in URGENCY_KEYWORDS if _match_keyword(kw, text_lower)]
    if urgency_matches:
        sentences = re.split(r"[.!?\n।]+", text)
        matched_sentence = ""
        for s in sentences:
            if any(_match_keyword(kw, s) for kw in urgency_matches):
                matched_sentence = s.strip()
                break
        confidence = min(0.95, 0.60 + len(urgency_matches) * 0.08)
        signals.append({
            "type": "urgency_fear",
            "confidence": round(confidence, 2),
            "excerpt": matched_sentence or f"Urgent demand: {', '.join(urgency_matches[:3])}",
            "source": "heuristic_fallback",
            "model": None,
            "metadata": {"matched_terms": urgency_matches, "engine": "heuristic_fallback"},
        })

    return signals


def _fallback_typology(
    typology_label: str, confidence: float, rationale: str
) -> dict[str, Any]:
    return {
        "typology_label": typology_label,
        "confidence": confidence,
        "rationale": rationale,
        "source": "heuristic_fallback",
        "model": None,
        "engine": "heuristic_fallback",
    }


def classify_typology_fallback(text: str) -> dict[str, Any]:
    """
    Deterministic typology classification against fixed taxonomy (architecture.md Section 5.3).
    Evaluates specific scam typologies in order of distinctiveness.
    """
    text_lower = text.lower()

    # 1. Sextortion (highly distinct intimate/blackmail markers)
    if any(_match_keyword(k, text_lower) for k in ["sextortion", "intimate", "nude", "blackmail", "extortion"]):
        return _fallback_typology(
            "sextortion",
            0.92,
            "Evidence involves recording or threats related to intimate material followed by extortion demands.",
        )

    # 2. Digital Arrest & Law Enforcement Impersonation
    has_law_enforcement = any(_match_keyword(k, text_lower) for k in [
        "police", "cbi", "crime branch", "ed", "enforcement directorate", "cyber crime", "police officer",
        "पुलिस", "सीबीआई", "जांच", "criminal inquiry", "arrest warrant", "वारंट"
    ])
    has_coercion_or_digital_custody = any(_match_keyword(k, text_lower) for k in [
        "digital arrest", "skype", "skype call", "video call", "do not disconnect", "कॉल मत काटिए",
        "किसी को मत बताइए", "stay in room", "सुरक्षा राशि", "bail amount", "narcotics", "drugs seized"
    ])
    if any(_match_keyword(k, text_lower) for k in ["digital arrest", "डिजिटल अरेस्ट"]) or (has_law_enforcement and has_coercion_or_digital_custody):
        return _fallback_typology(
            "digital_arrest",
            0.94,
            "Evidence indicates impersonation of law enforcement with threats of arrest or digital custody.",
        )

    # 3. Customs / Courier parcel scam
    if any(_match_keyword(k, text_lower) for k in ["fedex", "courier", "customs clearance", "dhl", "illegal parcel", "कस्टम्स", "पार्सल"]):
        return _fallback_typology(
            "customs_courier_scam",
            0.88,
            "Evidence indicates fraudulent claims of an intercepted package containing illegal contraband.",
        )

    # 4. Investment / SEBI trading fraud
    if any(_match_keyword(k, text_lower) for k in ["sebi", "trading group", "guaranteed profit", "institutional shares", "crypto", "trading account", "मुनाफा"]):
        return _fallback_typology(
            "investment_sebi_fraud",
            0.88,
            "Evidence indicates unauthorized investment scheme claiming high guaranteed returns.",
        )

    # 5. Lottery scam
    if any(_match_keyword(k, text_lower) for k in ["lottery", "kbc", "prize winner", "lucky draw", "lottery prize", "लॉटरी", "इनाम"]):
        return _fallback_typology(
            "lottery_scam",
            0.86,
            "Evidence indicates fictitious prize/lottery notification requiring advance fee deposit.",
        )

    # 6. Part-time Job / Task fraud
    if any(_match_keyword(k, text_lower) for k in ["telegram task", "youtube like", "daily salary", "part-time job", "work from home", "नौकरी"]):
        return _fallback_typology(
            "job_fraud",
            0.86,
            "Evidence indicates part-time work-from-home task scam with prepaid deposit escalation.",
        )

    # 7. Legitimate banking or routine interaction
    if any(_match_keyword(k, text_lower) for k in ["routine", "statement", "statement request", "monthly bank statement", "customer care", "branch visit", "inquire", "genuine"]):
        return _fallback_typology(
            "legitimate",
            0.80,
            "Evidence appears consistent with regular banking or non-fraudulent communication.",
        )

    # Fallback to law enforcement impersonation if only law enforcement mentioned
    if has_law_enforcement:
        return _fallback_typology(
            "digital_arrest",
            0.85,
            "Evidence indicates impersonation of police or government investigative authorities.",
        )

    return _fallback_typology(
        "other_fraud",
        0.60,
        "Suspicious fraudulent characteristics detected that do not match fixed primary typologies.",
    )

