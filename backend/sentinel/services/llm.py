"""
SentinelAI — Centralized LLM Client & Prompting Infrastructure.

Interfaces with self-hosted Qwen3-8B via Ollama (architecture.md Section 13).
Includes deterministic rule-based heuristic fallback when Ollama is offline,
ensuring uninterrupted local testing and evaluation.
"""

import asyncio
import contextvars
import json
import logging
import re
import time
import weakref
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from sentinel.config import get_settings

logger = logging.getLogger("sentinel.llm")
settings = get_settings()

_last_ollama_check_time = 0.0
_last_ollama_check_url = ""
_last_ollama_check_model = ""
_ollama_online = False
_ollama_model_available = False

_last_llm_failure_reason: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "_last_llm_failure_reason",
    default=None,
)
_last_llm_prompt_truncated: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "_last_llm_prompt_truncated",
    default=False,
)
_last_llm_metrics: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "_last_llm_metrics",
    default=None,
)
_last_llm_call_trace: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "_last_llm_call_trace",
    default=None,
)
_llm_semaphores: weakref.WeakKeyDictionary[
    asyncio.AbstractEventLoop, tuple[int, asyncio.Semaphore]
] = weakref.WeakKeyDictionary()


def get_last_llm_failure_reason() -> str | None:
    """Return the failure reason recorded by the most recent generate_completion call in this context."""
    return _last_llm_failure_reason.get()


def get_last_llm_prompt_truncated() -> bool:
    """Return True if the most recent Ollama response reported prompt_eval_count >= 0.98 * num_ctx."""
    return _last_llm_prompt_truncated.get()


def get_last_llm_metrics() -> dict[str, Any] | None:
    """Return token/latency telemetry recorded by the most recent Ollama call in this context."""
    return _last_llm_metrics.get()


def get_last_llm_call_trace() -> dict[str, Any] | None:
    """Return attempt/retry/truncation trace recorded by the most recent Ollama call."""
    return _last_llm_call_trace.get()


def clear_last_llm_failure_reason() -> None:
    """Reset the context-local LLM failure reason, prompt truncation flag, and telemetry."""
    _last_llm_failure_reason.set(None)
    _last_llm_prompt_truncated.set(False)
    _last_llm_metrics.set(None)
    _last_llm_call_trace.set(None)


TRUNCATION_MARKER = "[…truncated…]"


def truncate_llm_input(
    text: str, max_chars: int | None = None
) -> tuple[str, dict[str, Any]]:
    """
    Truncate long transcript/complaint input at the end with TRUNCATION_MARKER.
    Returns (truncated_text, {"input_truncated": bool, "original_chars": int, "used_chars": int}).
    """
    cleaned = text.strip()
    orig_chars = len(cleaned)
    limit = (
        int(max_chars)
        if max_chars is not None
        else int(getattr(get_settings(), "llm_max_input_chars", 6000))
    )
    if orig_chars <= limit:
        return cleaned, {
            "input_truncated": False,
            "original_chars": orig_chars,
            "used_chars": orig_chars,
        }
    if limit <= len(TRUNCATION_MARKER):
        used = cleaned[: max(0, limit)]
    else:
        used = cleaned[: limit - len(TRUNCATION_MARKER)] + TRUNCATION_MARKER
    return used, {
        "input_truncated": True,
        "original_chars": orig_chars,
        "used_chars": len(used),
    }


def _get_llm_semaphore(limit: int) -> asyncio.Semaphore:
    """Return a per-event-loop semaphore bounding concurrent Ollama requests."""
    effective_limit = max(1, int(limit or 1))
    loop = asyncio.get_running_loop()
    entry = _llm_semaphores.get(loop)
    if entry is None or entry[0] != effective_limit:
        sem = asyncio.Semaphore(effective_limit)
        _llm_semaphores[loop] = (effective_limit, sem)
        return sem
    return entry[1]


def reset_ollama_status_cache() -> None:
    """Clear the cached Ollama health status."""
    global _last_ollama_check_time, _last_ollama_check_url, _last_ollama_check_model, _ollama_online, _ollama_model_available
    _last_ollama_check_time = 0.0
    _last_ollama_check_url = ""
    _last_ollama_check_model = ""
    _ollama_online = False
    _ollama_model_available = False


def strip_think_tags(text: str) -> str:
    """Remove Qwen3-style <think>...</think> reasoning blocks before parsing."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()


def _should_disable_thinking(active_settings: Any) -> bool:
    """Return True when thinking suppression ('think': False) should be sent for this model."""
    fields_set = getattr(active_settings, "model_fields_set", set())
    if "llm_disable_thinking" in fields_set:
        return bool(active_settings.llm_disable_thinking)
    model_name = str(getattr(active_settings, "llm_model_name", "")).strip().lower()
    if model_name.startswith("qwen3"):
        return True
    return bool(getattr(active_settings, "llm_disable_thinking", False))


def _extract_json_dict(raw_response: str) -> dict[str, Any]:
    """Parse JSON object directly or from markdown fenced block."""
    try:
        parsed = json.loads(raw_response)
        if not isinstance(parsed, dict):
            raise json.JSONDecodeError("Expected JSON object", raw_response, 0)
        return parsed
    except json.JSONDecodeError:
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_response, re.DOTALL)
        if match:
            parsed = json.loads(match.group(1))
            if isinstance(parsed, dict):
                return parsed
        raise


def _model_tag_present(models_payload: Any, target_model: str) -> bool:
    """Return True if configured model tag appears in Ollama GET /api/tags models list."""
    if not isinstance(models_payload, list):
        return False
    target = target_model.strip().lower()
    if not target:
        return False
    for entry in models_payload:
        if not isinstance(entry, dict):
            continue
        for key in ("name", "model"):
            val = str(entry.get(key) or "").strip().lower()
            if val == target:
                return True
    return False


async def check_ollama_health(
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[bool, bool]:
    """Return (reachable, model_available) by probing Ollama /api/tags."""
    global _last_ollama_check_time, _last_ollama_check_url, _last_ollama_check_model, _ollama_online, _ollama_model_available
    active_settings = get_settings()
    if not getattr(active_settings, "llm_enabled", True):
        return False, False
    base_url = active_settings.ollama_base_url.rstrip("/")
    model_name = active_settings.llm_model_name
    now = time.time()

    if (
        transport is None
        and _last_ollama_check_url == base_url
        and _last_ollama_check_model == model_name
        and (now - _last_ollama_check_time < 10.0)
    ):
        return _ollama_online, _ollama_model_available

    _last_ollama_check_time = now
    _last_ollama_check_url = base_url
    _last_ollama_check_model = model_name
    url = f"{base_url}/api/tags"
    try:
        client_kwargs: dict[str, Any] = {"timeout": 0.5}
        if transport is not None:
            client_kwargs["transport"] = transport
        async with httpx.AsyncClient(**client_kwargs) as client:
            resp = await client.get(url)
            _ollama_online = resp.status_code == 200
            if _ollama_online:
                try:
                    tags_data = resp.json()
                    _ollama_model_available = _model_tag_present(
                        tags_data.get("models") if isinstance(tags_data, dict) else [],
                        model_name,
                    )
                except ValueError:
                    _ollama_model_available = False
            else:
                _ollama_model_available = False
            return _ollama_online, _ollama_model_available
    except (httpx.HTTPError, ValueError):
        _ollama_online = False
        _ollama_model_available = False
        return False, False


async def check_ollama_alive(
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """Fast check with 0.5s timeout to determine if Ollama server is responding."""
    reachable, _ = await check_ollama_health(transport=transport)
    return reachable


async def generate_completion(
    prompt: str,
    system_prompt: str = "",
    require_json: bool = True,
    schema_model: type[BaseModel] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    num_predict: int | None = None,
) -> dict[str, Any] | str | None:
    """
    Send prompt to self-hosted Ollama instance if online.
    Uses Pydantic model_json_schema() when schema_model is provided, deterministic
    options (temperature=0, seed=settings.llm_seed), Qwen3 think suppression,
    <think> tag stripping, bounded concurrency semaphore, and 1 retry on malformed JSON
    or schema validation failure (no retry on done_reason == 'length').
    Returns None on offline/error/timeout/truncation.
    """
    clear_last_llm_failure_reason()
    active_settings = get_settings()
    if not getattr(active_settings, "llm_enabled", True):
        _last_llm_failure_reason.set("llm_offline")
        return None

    semaphore = _get_llm_semaphore(getattr(active_settings, "llm_max_concurrency", 1))
    async with semaphore:
        if not await check_ollama_alive(transport=transport):
            _last_llm_failure_reason.set("llm_offline")
            return None

        active_settings = get_settings()
        timeout_sec = int(getattr(active_settings, "llm_timeout_seconds", 180))
        keep_alive = getattr(active_settings, "llm_keep_alive", "30m")
        num_ctx = int(getattr(active_settings, "llm_num_ctx", 4096))

        url = f"{active_settings.ollama_base_url.rstrip('/')}/api/generate"
        options_dict: dict[str, Any] = {
            "temperature": 0,
            "seed": active_settings.llm_seed,
            "num_ctx": num_ctx,
        }
        if num_predict is not None:
            options_dict["num_predict"] = int(num_predict)

        payload: dict[str, Any] = {
            "model": active_settings.llm_model_name,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "keep_alive": keep_alive,
            "options": options_dict,
        }
        if schema_model is not None:
            payload["format"] = schema_model.model_json_schema()
            require_json = True
        elif require_json:
            payload["format"] = "json"

        if _should_disable_thinking(active_settings):
            payload["think"] = False

        max_attempts = 2 if (require_json or schema_model is not None) else 1
        client_kwargs: dict[str, Any] = {"timeout": timeout_sec}
        if transport is not None:
            client_kwargs["transport"] = transport

        for attempt in range(max_attempts):
            try:
                async with httpx.AsyncClient(**client_kwargs) as client:
                    response = await client.post(url, json=payload)
            except httpx.TimeoutException as exc:
                logger.warning("Ollama request timed out after %ss: %s", timeout_sec, exc)
                _last_llm_failure_reason.set("llm_timeout")
                return None
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("Ollama request error: %s", exc)
                _last_llm_failure_reason.set("llm_error")
                return None

            if response.status_code != 200:
                logger.warning("Ollama returned HTTP %s: %s", response.status_code, response.text[:200])
                _last_llm_failure_reason.set("llm_error")
                return None

            try:
                data = response.json()
            except ValueError as exc:
                logger.warning("Invalid HTTP JSON envelope from Ollama: %s", exc)
                if attempt + 1 < max_attempts:
                    continue
                _last_llm_failure_reason.set("llm_invalid_output")
                return None

            prompt_eval_count = data.get("prompt_eval_count")
            if (
                isinstance(prompt_eval_count, (int, float))
                and prompt_eval_count >= 0.98 * num_ctx
            ):
                _last_llm_prompt_truncated.set(True)

            eval_count_raw = data.get("eval_count")
            eval_duration_ns = data.get("eval_duration")
            eval_count_val = (
                int(eval_count_raw) if isinstance(eval_count_raw, (int, float)) else None
            )
            prompt_eval_val = (
                int(prompt_eval_count)
                if isinstance(prompt_eval_count, (int, float))
                else None
            )
            eval_duration_ms = (
                round(float(eval_duration_ns) / 1_000_000.0, 2)
                if isinstance(eval_duration_ns, (int, float)) and float(eval_duration_ns) >= 0
                else None
            )
            tokens_per_second = (
                round(eval_count_val / (float(eval_duration_ns) / 1_000_000_000.0), 2)
                if (
                    eval_count_val is not None
                    and isinstance(eval_duration_ns, (int, float))
                    and float(eval_duration_ns) > 0
                )
                else None
            )
            done_reason = str(data.get("done_reason") or "").strip().lower()
            _last_llm_metrics.set({
                "eval_count": eval_count_val,
                "prompt_eval_count": prompt_eval_val,
                "eval_duration_ms": eval_duration_ms,
                "tokens_per_second": tokens_per_second,
            })
            trace_dict = {
                "attempts": attempt + 1,
                "first_try_valid": False,
                "retried": attempt > 0,
                "output_truncated": done_reason == "length",
                "prompt_truncated": bool(_last_llm_prompt_truncated.get()),
            }
            _last_llm_call_trace.set(trace_dict)

            if done_reason == "length":
                logger.warning("Ollama generation hit num_predict budget (done_reason='length'); falling back without retry.")
                _last_llm_failure_reason.set("llm_output_truncated")
                return None

            raw_response = strip_think_tags(str(data.get("response", "")))
            if not require_json:
                trace_dict["first_try_valid"] = attempt == 0
                _last_llm_call_trace.set(trace_dict)
                return raw_response

            try:
                parsed = _extract_json_dict(raw_response)
                if schema_model is not None:
                    validated = schema_model.model_validate(parsed)
                    trace_dict["first_try_valid"] = attempt == 0
                    _last_llm_call_trace.set(trace_dict)
                    return validated.model_dump()
                trace_dict["first_try_valid"] = attempt == 0
                _last_llm_call_trace.set(trace_dict)
                return parsed
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                logger.warning(
                    "LLM structured output attempt %d/%d failed validation (%s): %s",
                    attempt + 1,
                    max_attempts,
                    type(exc).__name__,
                    raw_response[:200],
                )
                if attempt + 1 < max_attempts:
                    continue
                _last_llm_failure_reason.set("llm_invalid_output")
                return None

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

