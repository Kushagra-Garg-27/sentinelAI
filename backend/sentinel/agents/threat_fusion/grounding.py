"""
Threat Fusion — Explanation Grounding Guard (rules §4.5, §22; PRD FR-016).

Verifies that LLM-generated threat explanations only cite identifiers,
transaction amounts, risk scores, and priority tiers present in structured evidence.
Soft warnings record unverified multi-word quoted spans without failing validation.
"""

import re
from typing import Any

from sentinel.agents.graph_intelligence.entity_extractor import (
    UPI_REGEX,
    extract_entities_from_case,
    normalize_account,
    normalize_phone,
    normalize_upi,
)
from sentinel.agents.threat_fusion.scorer import (
    explanation_names_top_signal,
    get_signal_contributions,
)

# Phone-like: optional +91/91/0 prefix followed by Indian 10-digit mobile
_PHONE_RE = re.compile(
    r"(?<![A-Za-z0-9*])(?:\+?91[\s\-]?|0[\s\-]?)?([6-9]\d{9})(?![A-Za-z0-9*])"
)
# UPI-like: shared single pattern with entity extractor
_UPI_RE = UPI_REGEX
# Account-like: 9-18 consecutive digits not bordered by digits or masking asterisks
_ACCOUNT_RE = re.compile(r"(?<![A-Za-z0-9*])(\d{9,18})(?![A-Za-z0-9*])")

# Currency amounts preceded by ₹ or word-boundary Rs / INR
_CURRENCY_RE = re.compile(
    r"(?:₹|\bRs\.?|\bINR)\s*([0-9][0-9,]*(?:\.[0-9]+)?)(?![A-Za-z0-9*])",
    re.IGNORECASE,
)

# Risk score mentions ("Risk Score: 85" or "85/100")
_SCORE_OUT_OF_100_RE = re.compile(r"\b(\d{1,3})\s*/\s*100\b")
_SCORE_LABELED_RE = re.compile(
    r"\brisk[\s\-_]*score\s*(?:is|of|:|=|\-|—)?\s*(\d{1,3})\b",
    re.IGNORECASE,
)

# Tier word adjacent to "priority" or "tier"
_TIER_AFTER_LABEL_RE = re.compile(
    r"\b(?:priority(?:\s+tier)?|tier)\s*(?:is|of|:|=|\-|—)?\s*(HIGH|MEDIUM|LOW)\b",
    re.IGNORECASE,
)
_TIER_BEFORE_LABEL_RE = re.compile(
    r"\b(HIGH|MEDIUM|LOW)\s+(?:priority(?:\s+tier)?|tier)\b",
    re.IGNORECASE,
)

# Double-quoted spans (straight or curly quotes)
_QUOTE_RE = re.compile(r'"([^"\n]+)"|“([^”\n]+)”')

_AMOUNT_KEYS = frozenset(
    {"amount", "tx_amount", "transaction_amount", "total_amount", "value", "inr"}
)


def _norm_ws_lower(value: str) -> str:
    return re.sub(r"\s+", "", value).lower()


def _is_grounded_identifier(candidate: str, known_values: set[str]) -> bool:
    """Return True if candidate matches or is a prefix/suffix of any normalized known value."""
    norm_cand = _norm_ws_lower(candidate)
    if not norm_cand:
        return False
    if norm_cand in known_values:
        return True
    return any(
        known.startswith(norm_cand) or known.endswith(norm_cand)
        for known in known_values
        if known
    )


def _strip_markdown_edge_asterisks(explanation: str, start: int, end: int) -> bool:
    """Return True if the matched span is embedded in a masked token containing '*'."""
    left = start
    while left > 0 and not explanation[left - 1].isspace():
        left -= 1
    right = end
    while right < len(explanation) and not explanation[right].isspace():
        right += 1
    token = explanation[left:right]
    # Trim standard surrounding markdown/punctuation wrappers first
    trimmed = token.strip("*_`\"'.,:;()[]{}")
    return "*" in trimmed


def _collect_tx_identifiers_and_amounts(
    node: Any,
    allowed_phones: set[str],
    allowed_upis: set[str],
    allowed_accounts: set[str],
    allowed_amounts: list[float],
    key_name: str | None = None,
) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            _collect_tx_identifiers_and_amounts(
                v,
                allowed_phones,
                allowed_upis,
                allowed_accounts,
                allowed_amounts,
                key_name=str(k).strip().lower(),
            )
    elif isinstance(node, list):
        for item in node:
            _collect_tx_identifiers_and_amounts(
                item,
                allowed_phones,
                allowed_upis,
                allowed_accounts,
                allowed_amounts,
                key_name=key_name,
            )
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        if key_name in _AMOUNT_KEYS or key_name is None:
            allowed_amounts.append(float(node))
        digits = str(int(node)) if float(node).is_integer() else str(node)
        if re.fullmatch(r"[6-9]\d{9}", digits):
            allowed_phones.add(normalize_phone(digits))
        if re.fullmatch(r"\d{9,18}", digits):
            allowed_accounts.add(normalize_account(digits))
    elif isinstance(node, str):
        raw = node.strip()
        if not raw:
            return
        if key_name in _AMOUNT_KEYS:
            cleaned_num = raw.replace(",", "")
            try:
                allowed_amounts.append(float(cleaned_num))
            except ValueError:
                pass
        for m in _PHONE_RE.finditer(raw):
            allowed_phones.add(normalize_phone(m.group(0)))
        for m in _UPI_RE.finditer(raw):
            allowed_upis.add(normalize_upi(m.group(1)))
        for m in _ACCOUNT_RE.finditer(raw):
            allowed_accounts.add(normalize_account(m.group(1)))
        if raw.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
            allowed_accounts.add(normalize_account(raw))
        elif raw.upper().startswith("SYN_PHONE_"):
            allowed_phones.add(normalize_phone(raw))
        elif raw.upper().startswith("SYN_UPI_"):
            allowed_upis.add(normalize_upi(raw))


def validate_explanation(
    explanation: str,
    structured_input: dict[str, Any],
) -> dict[str, Any]:
    """
    Validate an explanation string against structured case evidence.

    Returns:
        {"passed": bool, "violations": list[dict], "soft_warnings": list[dict]}
    """
    text = explanation or ""
    violations: list[dict[str, str]] = []
    soft_warnings: list[dict[str, str]] = []

    allowed_phones: set[str] = set()
    allowed_upis: set[str] = set()
    allowed_accounts: set[str] = set()
    known_entity_values: set[str] = set()
    allowed_amounts: list[float] = []

    # 1. Populate allowed identifiers from explicit entity list & extractor
    for ent in structured_input.get("entities") or []:
        if isinstance(ent, dict):
            etype = str(ent.get("type", "")).strip().lower()
            eval_ = str(ent.get("value", "")).strip()
        else:
            etype = str(getattr(ent, "type", "")).strip().lower()
            eval_ = str(getattr(ent, "value", "")).strip()
        if not eval_:
            continue
        known_entity_values.add(_norm_ws_lower(eval_))
        if etype == "phone":
            allowed_phones.add(normalize_phone(eval_))
        elif etype == "upi":
            allowed_upis.add(normalize_upi(eval_))
        elif etype == "bank_account":
            allowed_accounts.add(normalize_account(eval_))

    complaint_text = str(structured_input.get("complaint_text") or "")
    transcript = str(structured_input.get("transcript") or "")
    ocr_text = structured_input.get("ocr_text")
    tx_data = structured_input.get("transaction_data")
    signals = structured_input.get("signals") or []

    for ext in extract_entities_from_case(
        complaint_text=complaint_text,
        transcript=transcript,
        transaction_data=tx_data,
        ocr_text=ocr_text,
    ):
        known_entity_values.add(_norm_ws_lower(str(ext["value"])))
        if ext["type"] == "phone":
            allowed_phones.add(ext["value"])
        elif ext["type"] == "upi":
            allowed_upis.add(ext["value"])
        elif ext["type"] == "bank_account":
            allowed_accounts.add(ext["value"])

    _collect_tx_identifiers_and_amounts(
        tx_data,
        allowed_phones,
        allowed_upis,
        allowed_accounts,
        allowed_amounts,
    )

    for sig in signals:
        meta = sig.get("metadata") if isinstance(sig, dict) else None
        if isinstance(meta, dict):
            for k in ("entity", "entity_value"):
                val = meta.get(k)
                if not val:
                    continue
                sval = str(val).strip()
                known_entity_values.add(_norm_ws_lower(sval))
                if "@" in sval:
                    allowed_upis.add(normalize_upi(sval))
                elif re.fullmatch(r"(?:\+?91[\s\-]?|0[\s\-]?)?[6-9]\d{9}", sval):
                    allowed_phones.add(normalize_phone(sval))
                elif re.fullmatch(r"\d{9,18}", sval):
                    allowed_accounts.add(normalize_account(sval))

    all_known_values: set[str] = {
        _norm_ws_lower(v)
        for v in (allowed_phones | allowed_upis | allowed_accounts | known_entity_values)
        if v
    }

    # 2. Check phone-like spans (track spans so prefixed phones aren't double-counted as accounts)
    phone_spans: list[tuple[int, int]] = []
    for m in _PHONE_RE.finditer(text):
        if _strip_markdown_edge_asterisks(text, m.start(), m.end()):
            continue
        raw_match = m.group(0)
        norm = normalize_phone(raw_match)
        phone_spans.append((m.start(), m.end()))
        if not _is_grounded_identifier(norm, all_known_values) and not _is_grounded_identifier(
            raw_match, all_known_values
        ):
            violations.append({"kind": "ungrounded_phone", "value": raw_match.strip()})

    # 3. Check UPI-like spans
    for m in _UPI_RE.finditer(text):
        if _strip_markdown_edge_asterisks(text, m.start(), m.end()):
            continue
        raw_upi = m.group(1)
        norm_upi = normalize_upi(raw_upi)
        if not _is_grounded_identifier(norm_upi, all_known_values) and not _is_grounded_identifier(
            raw_upi, all_known_values
        ):
            violations.append({"kind": "ungrounded_upi", "value": raw_upi})

    # 4. Check account-like spans (9-18 digits not overlapping a phone match)
    for m in _ACCOUNT_RE.finditer(text):
        if _strip_markdown_edge_asterisks(text, m.start(), m.end()):
            continue
        if any(not (m.end() <= ps or m.start() >= pe) for ps, pe in phone_spans):
            continue
        raw_acc = m.group(1)
        norm_acc = normalize_account(raw_acc)
        if not _is_grounded_identifier(norm_acc, all_known_values) and not _is_grounded_identifier(
            raw_acc, all_known_values
        ):
            violations.append({"kind": "ungrounded_account", "value": raw_acc})

    # 5. Check currency amounts
    for m in _CURRENCY_RE.finditer(text):
        if _strip_markdown_edge_asterisks(text, m.start(1), m.end(1)):
            continue
        raw_num = m.group(1).replace(",", "")
        try:
            amt_val = float(raw_num)
        except ValueError:
            continue
        if not any(abs(amt_val - allowed) <= 0.01 for allowed in allowed_amounts):
            violations.append({"kind": "ungrounded_amount", "value": m.group(0).strip()})

    # 6. Check risk score citations
    expected_score = structured_input.get("risk_score")
    if expected_score is not None:
        expected_score_int = int(expected_score)
        seen_score_spans: list[tuple[int, int]] = []
        for regex in (_SCORE_OUT_OF_100_RE, _SCORE_LABELED_RE):
            for m in regex.finditer(text):
                if regex is _SCORE_LABELED_RE and any(
                    not (m.end() <= s or m.start() >= e) for s, e in seen_score_spans
                ):
                    continue
                seen_score_spans.append((m.start(), m.end()))
                found_score = int(m.group(1))
                if found_score != expected_score_int:
                    violations.append(
                        {"kind": "score_mismatch", "value": m.group(0).strip()}
                    )

    # 7. Check priority tier citations adjacent to "priority" / "tier"
    expected_tier = structured_input.get("priority_tier")
    if expected_tier:
        expected_tier_up = str(expected_tier).strip().upper()
        for regex in (_TIER_AFTER_LABEL_RE, _TIER_BEFORE_LABEL_RE):
            for m in regex.finditer(text):
                found_tier = m.group(1).upper()
                if found_tier != expected_tier_up:
                    violations.append(
                        {"kind": "tier_mismatch", "value": m.group(0).strip()}
                    )

    # 8. Soft warnings: quoted spans >= 4 words not in transcript/complaint/signal excerpts
    excerpt_parts = [transcript, complaint_text]
    for sig in signals:
        if isinstance(sig, dict) and sig.get("excerpt"):
            excerpt_parts.append(str(sig["excerpt"]))
    corpus_norm = " ".join(" ".join(excerpt_parts).lower().split())

    for m in _QUOTE_RE.finditer(text):
        quote = (m.group(1) or m.group(2) or "").strip()
        words = quote.split()
        if len(words) >= 4:
            quote_norm = " ".join(quote.lower().split())
            if quote_norm not in corpus_norm:
                soft_warnings.append({"kind": "unverified_quote", "value": quote})

    # 9. Soft warning (FR-016, LLM path only): check whether the top contributing signal is named
    if str(structured_input.get("explanation_source") or "") in {"llm", "llm+top_signal_appended"}:
        contribs = get_signal_contributions(signals)
        if contribs and not explanation_names_top_signal(text, contribs[0]):
            soft_warnings.append({"kind": "top_signal_not_named", "value": contribs[0]["label"]})

    return {
        "passed": len(violations) == 0,
        "violations": violations,
        "soft_warnings": soft_warnings,
    }
