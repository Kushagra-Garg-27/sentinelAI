"""
Fraud Intelligence — Typology Classifier.

Classifies evidence into a fixed scam taxonomy using prompted Qwen3-8B
(architecture.md Section 5.3, FR-008).
Fixed taxonomy:
- digital_arrest
- customs_courier_scam
- investment_sebi_fraud
- sextortion
- lottery_scam
- job_fraud
- legitimate
- other_fraud
"""

import logging
from typing import Any, Literal

from pydantic import BaseModel, Field

from sentinel.config import get_settings
from sentinel.services.llm import (
    classify_typology_fallback,
    clear_last_llm_failure_reason,
    generate_completion,
    get_last_llm_failure_reason,
    get_last_llm_metrics,
    get_last_llm_prompt_truncated,
    truncate_llm_input,
)

logger = logging.getLogger("sentinel.fraud.typology")

FIXED_TYPOLOGIES = [
    "digital_arrest",
    "customs_courier_scam",
    "investment_sebi_fraud",
    "sextortion",
    "lottery_scam",
    "job_fraud",
    "legitimate",
    "other_fraud",
]


class TypologyLLMResponse(BaseModel):
    """Structured JSON schema passed to Ollama for Fraud Typology classification."""

    typology_label: Literal[
        "digital_arrest",
        "customs_courier_scam",
        "investment_sebi_fraud",
        "sextortion",
        "lottery_scam",
        "job_fraud",
        "legitimate",
        "other_fraud",
    ]
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1)

SYSTEM_PROMPT = f"""You are SentinelAI Fraud Intelligence, an expert Indian cybercrime analyst.
Classify the submitted case evidence into exactly one of the following fixed typologies:
{', '.join(FIXED_TYPOLOGIES)}

Definitions & Precedence:
- digital_arrest: Victim is held on video/Skype call, threatened with arrest warrants by fake police/CBI officers, or subjected to "digital arrest" (even if an intercepted parcel or drugs is the initial pretext).
- customs_courier_scam: Demands for customs clearance or parcel delivery fees WITHOUT video call digital arrest or police confinement.
- investment_sebi_fraud: Fraudulent stock trading groups, institutional shares, SEBI advisory claims, high-return crypto schemes.
- sextortion: Video call blackmail with explicit/intimate recordings.
- lottery_scam: Fictitious lottery, KBC prize, lucky draw requiring fee.
- job_fraud: Part-time work-from-home, Telegram tasks, YouTube likes with prepaid deposit traps.
- legitimate: Routine banking inquiries, normal customer queries, no threats or demands for credentials/urgent money transfer.
- other_fraud: Cybercrime not matching the categories above.

Output strictly valid JSON matching this schema:
{{
  "typology_label": "one of the fixed typologies",
  "confidence": 0.0 - 1.0,
  "rationale": "one sentence explaining why this typology fits the evidence"
}}"""

TYPOLOGY_PROMPT = """Analyze the following case evidence and determine its fraud typology:

---
{text}
---

Output strictly JSON:"""


async def classify_typology(text: str) -> dict[str, Any]:
    """
    Classify case evidence into the fixed typology taxonomy.
    Uses configured Ollama LLM, falling back to deterministic classification when offline.
    """
    if not text or not text.strip():
        return {
            "typology_label": "other_fraud",
            "confidence": 0.50,
            "rationale": "Insufficient evidence provided for definitive classification.",
            "source": "heuristic_fallback",
            "model": None,
            "engine": "heuristic_fallback",
        }

    settings = get_settings()
    truncated_text, trunc_meta = truncate_llm_input(
        text, getattr(settings, "llm_max_input_chars", 6000)
    )
    prompt = TYPOLOGY_PROMPT.format(text=truncated_text)
    clear_last_llm_failure_reason()
    response = await generate_completion(
        prompt=prompt,
        system_prompt=SYSTEM_PROMPT,
        require_json=True,
        schema_model=TypologyLLMResponse,
        num_predict=getattr(settings, "llm_num_predict_typology", 200),
    )
    if get_last_llm_prompt_truncated():
        trunc_meta["input_truncated"] = True
    llm_meta = get_last_llm_metrics()

    if isinstance(response, dict) and "typology_label" in response:
        label = str(response.get("typology_label", "")).lower().strip()
        if label in FIXED_TYPOLOGIES:
            conf = float(response.get("confidence", 0.85))
            rationale = str(response.get("rationale", "")).strip()
            result: dict[str, Any] = {
                "typology_label": label,
                "confidence": max(0.0, min(1.0, conf)),
                "rationale": rationale,
                "source": "llm",
                "model": settings.llm_model_name,
                "engine": settings.llm_model_name,
            }
            if trunc_meta["input_truncated"]:
                result["input_truncated"] = True
                result["original_chars"] = trunc_meta["original_chars"]
                result["used_chars"] = trunc_meta["used_chars"]
            if llm_meta is not None:
                result["llm_metrics"] = llm_meta
            return result

    logger.info("Using deterministic heuristic fallback for fraud typology classification.")
    fallback = classify_typology_fallback(text)
    fail_reason = get_last_llm_failure_reason()
    if fail_reason in {"llm_timeout", "llm_output_truncated"}:
        fallback["fallback_reason"] = fail_reason
    if trunc_meta["input_truncated"]:
        fallback["input_truncated"] = True
        fallback["original_chars"] = trunc_meta["original_chars"]
        fallback["used_chars"] = trunc_meta["used_chars"]
    if llm_meta is not None:
        fallback["llm_metrics"] = llm_meta
    return fallback
