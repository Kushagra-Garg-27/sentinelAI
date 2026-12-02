"""
Graph Intelligence — Regex Entity Extractor and Normalizer.

Extracts and normalizes identifiers from evidence (architecture.md Section 5.4, FR-010).
Supported entity types (strictly enforced):
- phone: Indian mobile numbers (normalized to 10 digits)
- upi: UPI Virtual Payment Addresses (normalized to lowercase)
- bank_account: Bank account numbers
"""

import contextvars
import re
import unicodedata
from typing import Any, Literal

ALLOWED_ENTITY_TYPES: frozenset[str] = frozenset({"phone", "upi", "bank_account"})

EntityRole = Literal["suspect", "victim", "unknown"]
ROLE_PRIORITY: dict[str, int] = {"unknown": 0, "victim": 1, "suspect": 2}

# Maps structured transaction_data keys to CaseEntityLink.role
KEY_ROLE_MAP: dict[str, EntityRole] = {
    "beneficiary": "suspect",
    "beneficiary_account": "suspect",
    "beneficiary_entity": "suspect",
    "beneficiary_upi": "suspect",
    "payee": "suspect",
    "payee_account": "suspect",
    "payee_upi": "suspect",
    "receiver": "suspect",
    "receiver_entity": "suspect",
    "receiver_entity_id": "suspect",
    "destination": "suspect",
    "destination_entity": "suspect",
    "recipient": "suspect",
    "counterparty": "suspect",
    "counterparty_entity": "suspect",
    "suspect": "suspect",
    "suspect_phone": "suspect",
    "suspect_upi": "suspect",
    "suspect_account": "suspect",
    "remitter": "victim",
    "remitter_account": "victim",
    "remitter_upi": "victim",
    "payer": "victim",
    "payer_account": "victim",
    "payer_upi": "victim",
    "sender": "victim",
    "sender_entity": "victim",
    "sender_entity_id": "victim",
    "sender_account": "victim",
    "victim": "victim",
    "victim_phone": "victim",
    "victim_upi": "victim",
    "victim_account": "victim",
}

# Non-speculative stoplist for false-positive / placeholder identifiers the extractor can emit
STOPLIST: frozenset[str] = frozenset({
    "0000000000",
    "1111111111",
    "6666666666",
    "7777777777",
    "8888888888",
    "9999999999",
    "000000000000",
    "111111111111",
    "999999999999",
    "user@bank",
    "name@bank",
    "example@upi",
    "test@upi",
})

# Regex patterns for Indian financial cybercrime identifiers
PHONE_REGEX = re.compile(r"(?<!\d)(?:(?:\+91|91|0)[\-\s]?)?([6-9]\d{9})\b")
UPI_REGEX = re.compile(r"\b([a-zA-Z0-9.\-_]{2,256}@[a-zA-Z0-9.\-_]{2,64})\b")
ACCOUNT_REGEX = re.compile(
    r"(?:a/c|account|acct|acc| खाता)\s*(?:no\.?|number)?\s*[:\-\s]?\s*([0-9]{9,18})\b",
    re.IGNORECASE,
)
IFSC_REGEX = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")

# Closed digit-word vocabulary containing only forms observed in >=5-token miss runs (Item 6.1)
DIGIT_WORD_VOCAB: dict[str, str] = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}
_DIGIT_WORD_TOKEN_PATTERN = r"(?:" + "|".join(DIGIT_WORD_VOCAB.keys()) + r")"
_DIGIT_WORD_RUN_REGEX = re.compile(
    rf"(?<![A-Za-z0-9_])({_DIGIT_WORD_TOKEN_PATTERN}(?:[\s,.\-]+{_DIGIT_WORD_TOKEN_PATTERN}){{8,}})(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

_last_extraction_meta: contextvars.ContextVar[dict[str, int] | None] = contextvars.ContextVar(
    "_last_extraction_meta",
    default=None,
)


def get_last_extraction_meta() -> dict[str, int]:
    """Return normalized-run counts from the most recent entity extraction call."""
    return dict(_last_extraction_meta.get() or {"normalized_runs": 0})


def _normalize_digits_and_word_runs(text: str) -> tuple[str, int]:
    """Convert Unicode decimal digits to ASCII and collapse >=9 digit-word runs to ASCII digits."""
    if not text:
        return "", 0
    normalized_runs = 0

    normalized_runs = 0

    # 1. Convert any non-ASCII Unicode decimal digit (e.g. Devanagari ०–९) to ASCII
    chars: list[str] = []
    in_non_ascii_dec = False
    for ch in text:
        if not ch.isascii() and ch.isdecimal():
            chars.append(str(unicodedata.decimal(ch)))
            if not in_non_ascii_dec:
                normalized_runs += 1
                in_non_ascii_dec = True
        else:
            chars.append(ch)
            in_non_ascii_dec = False
    ascii_digit_text = "".join(chars)

    # 2. Convert contiguous runs of >=9 spelled digit words separated by space/comma/hyphen/period
    def _replace_run(match: re.Match[str]) -> str:
        nonlocal normalized_runs
        tokens = re.findall(r"[A-Za-z]+", match.group(1).lower())
        if len(tokens) < 9:
            return match.group(0)
        normalized_runs += 1
        return "".join(DIGIT_WORD_VOCAB[t] for t in tokens)

    final_text = _DIGIT_WORD_RUN_REGEX.sub(_replace_run, ascii_digit_text)
    return final_text, normalized_runs


# Regex patterns for synthetic evaluation identifiers (PRD / Synthetic Dataset)
SYN_PHONE_REGEX = re.compile(r"\b(SYN_PHONE_\w+)\b", re.IGNORECASE)
SYN_UPI_REGEX = re.compile(r"\b(SYN_UPI_\w+)\b", re.IGNORECASE)
SYN_BANK_REGEX = re.compile(r"\b(SYN_BANK_\w+|SYN_ACC_\w+)\b", re.IGNORECASE)


def normalize_phone(raw: str) -> str:
    """Normalize phone number to standard 10-digit format, preserving synthetic IDs."""
    raw_str = str(raw).strip()
    if raw_str.upper().startswith("SYN_PHONE_"):
        return raw_str.upper()
    digits = re.sub(r"\D", "", raw_str)
    if len(digits) > 10 and (digits.startswith("91") or digits.startswith("0")):
        return digits[-10:]
    return digits[-10:] if len(digits) >= 10 else digits


def normalize_upi(raw: str) -> str:
    """Normalize UPI ID to clean lowercase string."""
    return str(raw).strip().lower()


def normalize_account(raw: str) -> str:
    """Normalize bank account digits or synthetic bank account identifier."""
    raw_str = str(raw).strip()
    if raw_str.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
        return raw_str.upper()
    return re.sub(r"\s+", "", raw_str)


_NON_UPI_EMAIL_TLDS = (
    ".com",
    ".ai",
    ".org",
    ".net",
    ".edu",
    ".gov.in",
    ".nic.in",
    ".org.in",
    ".co.in",
    ".ac.in",
    ".io",
)
_NON_UPI_LOCAL_PREFIXES = ("noreply@", "donotreply@", "do-not-reply@", "mailer-daemon@")
_KNOWN_UPI_HANDLES = ("okaxis", "okhdfcbank", "oksbi", "paytm", "ybl", "ibl", "axl")

_EXPLICIT_ACCOUNT_KEYS = {
    "account_number",
    "beneficiary_account",
    "account",
    "bank_account",
    "remitter_account",
    "sender_account",
    "payee_account",
    "payer_account",
    "suspect_account",
    "victim_account",
}
_EXPLICIT_PHONE_KEYS = {"phone", "mobile", "victim_phone", "suspect_phone"}
_EXPLICIT_UPI_KEYS = {
    "upi_id",
    "vpa",
    "beneficiary_upi",
    "payee_upi",
    "remitter_upi",
    "payer_upi",
    "victim_upi",
    "suspect_upi",
}


def is_stoplisted(etype: str, value: str) -> bool:
    """Return True when a normalized identifier is a known non-identifying placeholder."""
    lower = value.strip().lower()
    if not lower or lower in STOPLIST:
        return True
    if etype in {"phone", "bank_account"} and lower.isdigit() and len(set(lower)) == 1:
        return True
    return bool(etype == "upi" and lower.startswith(_NON_UPI_LOCAL_PREFIXES))


def _add_entity(
    role_map: dict[tuple[str, str], EntityRole],
    etype: str,
    value: str,
    role: EntityRole = "unknown",
) -> None:
    """Insert or upgrade an extracted entity preserving strict type/stoplist rules."""
    if etype not in ALLOWED_ENTITY_TYPES:
        return
    clean_val = value.strip()
    if is_stoplisted(etype, clean_val):
        return
    key = (etype, clean_val)
    prev = role_map.get(key)
    if prev is None or ROLE_PRIORITY.get(role, 0) > ROLE_PRIORITY.get(prev, 0):
        role_map[key] = role


def _extract_upi_if_valid(
    upi_str: str, role_map: dict[tuple[str, str], EntityRole], role: EntityRole = "unknown"
) -> None:
    lower = normalize_upi(upi_str)
    if "@" not in lower:
        return
    _, handle = lower.split("@", 1)
    # Email addresses carry a dot-separated domain in the handle (e.g. name@gmail.com);
    # real UPI VPA handles (e.g. name@okhdfcbank) do not contain dots.
    if "." in handle:
        return
    if not any(lower.endswith(tld) for tld in _NON_UPI_EMAIL_TLDS) or any(
        bank in lower for bank in _KNOWN_UPI_HANDLES
    ):
        _add_entity(role_map, "upi", lower, role)


def _extract_from_text(
    text: str,
    role_map: dict[tuple[str, str], EntityRole],
    role: EntityRole = "unknown",
    stats: dict[str, int] | None = None,
) -> None:
    """Extract normalized entities from text while excluding account spans from phone matches."""
    if not text or not text.strip():
        return

    # UPI extraction uses raw un-normalized text only (never digit/word normalized)
    for match in UPI_REGEX.finditer(text):
        _extract_upi_if_valid(match.group(1), role_map, role)
    for match in SYN_UPI_REGEX.finditer(text):
        _add_entity(role_map, "upi", normalize_upi(match.group(1)), role)

    # Normalize Unicode decimal digits and >=9 spelled digit-word runs for phone and bank_account
    norm_text, run_count = _normalize_digits_and_word_runs(text)
    if stats is not None and run_count:
        stats["normalized_runs"] = stats.get("normalized_runs", 0) + run_count

    account_spans: list[tuple[int, int]] = []
    for match in ACCOUNT_REGEX.finditer(norm_text):
        norm_acc = normalize_account(match.group(1))
        if len(norm_acc) >= 9:
            _add_entity(role_map, "bank_account", norm_acc, role)
            account_spans.append((match.start(1), match.end(1)))

    for match in SYN_BANK_REGEX.finditer(norm_text):
        _add_entity(role_map, "bank_account", normalize_account(match.group(1)), role)

    for match in PHONE_REGEX.finditer(norm_text):
        p_start, p_end = match.start(1), match.end(1)
        if any(a_start <= p_start and p_end <= a_end for a_start, a_end in account_spans):
            continue
        norm_p = normalize_phone(match.group(1))
        if len(norm_p) == 10:
            _add_entity(role_map, "phone", norm_p, role)

    for match in SYN_PHONE_REGEX.finditer(norm_text):
        _add_entity(role_map, "phone", normalize_phone(match.group(1)), role)


def _walk_transaction_data(
    node: Any,
    role_map: dict[tuple[str, str], EntityRole],
    inherited_role: EntityRole = "unknown",
    stats: dict[str, int] | None = None,
) -> None:
    """Recursively walk dict/list transaction_data payloads at arbitrary depth."""
    if isinstance(node, list):
        for item in node:
            _walk_transaction_data(item, role_map, inherited_role=inherited_role, stats=stats)
        return

    if isinstance(node, str):
        _extract_from_text(node, role_map, role=inherited_role, stats=stats)
        return

    if not isinstance(node, dict):
        return

    for k, v in node.items():
        key_lower = str(k).strip().lower()
        field_role: EntityRole = KEY_ROLE_MAP.get(key_lower, inherited_role)

        if key_lower in _EXPLICIT_ACCOUNT_KEYS and isinstance(v, (str, int)) and not isinstance(v, bool):
            norm_raw, run_count = _normalize_digits_and_word_runs(str(v))
            if stats is not None and run_count:
                stats["normalized_runs"] = stats.get("normalized_runs", 0) + run_count
            norm_acc = normalize_account(norm_raw)
            if len(norm_acc) >= 9 or norm_acc.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
                _add_entity(role_map, "bank_account", norm_acc, field_role)
            continue

        if key_lower in _EXPLICIT_PHONE_KEYS and isinstance(v, (str, int)) and not isinstance(v, bool):
            norm_raw, run_count = _normalize_digits_and_word_runs(str(v))
            if stats is not None and run_count:
                stats["normalized_runs"] = stats.get("normalized_runs", 0) + run_count
            norm_p = normalize_phone(norm_raw)
            if len(norm_p) == 10 or norm_p.upper().startswith("SYN_PHONE_"):
                _add_entity(role_map, "phone", norm_p, field_role)
            continue

        if key_lower in _EXPLICIT_UPI_KEYS and isinstance(v, str):
            if "@" in v or v.upper().startswith("SYN_UPI_"):
                if v.strip().upper().startswith("SYN_UPI_"):
                    _add_entity(role_map, "upi", normalize_upi(v), field_role)
                else:
                    _extract_upi_if_valid(v, role_map, field_role)
            continue

        _walk_transaction_data(v, role_map, inherited_role=field_role, stats=stats)


def _walk_ifsc(node: Any, found: set[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _walk_ifsc(item, found)
    elif isinstance(node, dict):
        for v in node.values():
            _walk_ifsc(v, found)
    elif isinstance(node, str):
        for match in IFSC_REGEX.finditer(node):
            found.add(match.group(1).upper())


def extract_ifsc_codes(
    complaint_text: str | None = None,
    transcript: str | None = None,
    transaction_data: Any | None = None,
    ocr_text: str | None = None,
) -> list[str]:
    """Extract normalized 11-character Indian IFSC codes as case attributes (not Entity rows)."""
    found: set[str] = set()
    for part in (complaint_text, transcript, ocr_text):
        if part:
            for match in IFSC_REGEX.finditer(part):
                found.add(match.group(1).upper())
    if transaction_data is not None:
        _walk_ifsc(transaction_data, found)
    return sorted(found)


def extract_entities_with_meta(
    complaint_text: str | None = None,
    transcript: str | None = None,
    transaction_data: Any | None = None,
    entities_hint: list[dict[str, Any]] | None = None,
    ocr_text: str | None = None,
) -> tuple[list[dict[str, str]], dict[str, int]]:
    """Extract entities with roles and return normalized-run telemetry counts."""
    role_map: dict[tuple[str, str], EntityRole] = {}
    stats: dict[str, int] = {"normalized_runs": 0}

    # 0. Ingest explicit entity hints if provided (e.g. from dataset or structured API)
    if entities_hint and isinstance(entities_hint, list):
        for item in entities_hint:
            if isinstance(item, dict):
                etype = str(item.get("type", "")).lower()
                eval_ = str(item.get("value", ""))
                raw_role = str(item.get("role", "unknown")).lower()
                hint_role: EntityRole = raw_role if raw_role in ROLE_PRIORITY else "unknown"  # type: ignore[assignment]
                if etype == "phone" and eval_:
                    _add_entity(role_map, "phone", normalize_phone(eval_), hint_role)
                elif etype == "upi" and eval_:
                    _add_entity(role_map, "upi", normalize_upi(eval_), hint_role)
                elif etype == "bank_account" and eval_:
                    _add_entity(role_map, "bank_account", normalize_account(eval_), hint_role)

    # 1. Recursively extract from structured transaction data (dict or list at any depth)
    if transaction_data is not None:
        _walk_transaction_data(transaction_data, role_map, inherited_role="unknown", stats=stats)

    # 2. Extract from unstructured text (complaint, transcript, and OCR text)
    combined_text = "\n".join(p for p in (complaint_text, transcript, ocr_text) if p)
    if combined_text.strip():
        _extract_from_text(combined_text, role_map, role="unknown", stats=stats)

    _last_extraction_meta.set(stats)
    entities = [
        {"type": t, "value": v, "role": role_map[(t, v)]}
        for (t, v) in sorted(role_map.keys())
    ]
    return entities, stats


def extract_entities_from_case(
    complaint_text: str | None = None,
    transcript: str | None = None,
    transaction_data: Any | None = None,
    entities_hint: list[dict[str, Any]] | None = None,
    ocr_text: str | None = None,
) -> list[dict[str, str]]:
    """
    Extract all unique normalized entities (phone, upi, bank_account) with roles
    from case text, OCR text, structured transaction data (dict or list at any depth),
    and optional explicit entity hints. IFSC codes are excluded from entities.
    """
    entities, _ = extract_entities_with_meta(
        complaint_text=complaint_text,
        transcript=transcript,
        transaction_data=transaction_data,
        entities_hint=entities_hint,
        ocr_text=ocr_text,
    )
    return entities

