"""
Graph Intelligence — Regex Entity Extractor and Normalizer.

Extracts and normalizes identifiers from evidence (architecture.md Section 5.4, FR-010).
Supported entity types:
- phone: Indian mobile numbers (normalized to 10 digits)
- upi: UPI Virtual Payment Addresses (normalized to lowercase)
- bank_account: Bank account numbers and IFSC identifiers
"""

import re
from typing import Any

# Regex patterns for Indian financial cybercrime identifiers
PHONE_REGEX = re.compile(r"(?<!\d)(?:(?:\+91|91|0)[\-\s]?)?([6-9]\d{9})\b")
UPI_REGEX = re.compile(r"\b([a-zA-Z0-9.\-_]{2,256}@[a-zA-Z0-9.\-_]{2,64})\b")
ACCOUNT_REGEX = re.compile(
    r"(?:a/c|account|acct|acc| खाता)\s*(?:no\.?|number)?\s*[:\-\s]?\s*([0-9]{9,18})\b",
    re.IGNORECASE,
)
IFSC_REGEX = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")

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


_NON_UPI_EMAIL_TLDS = (".com", ".ai", ".org", ".net", ".edu")
_KNOWN_UPI_HANDLES = ("okaxis", "okhdfcbank", "oksbi", "paytm", "ybl", "ibl", "axl")


def _extract_upi_if_valid(upi_str: str, extracted: set[tuple[str, str]]) -> None:
    lower = upi_str.lower()
    if not any(lower.endswith(tld) for tld in _NON_UPI_EMAIL_TLDS) or any(
        bank in lower for bank in _KNOWN_UPI_HANDLES
    ):
        extracted.add(("upi", normalize_upi(upi_str)))


_EXPLICIT_ACCOUNT_KEYS = {
    "account_number",
    "beneficiary_account",
    "account",
    "bank_account",
    "remitter_account",
    "sender_account",
}


def _extract_from_text(
    text: str,
    extracted: set[tuple[str, str]],
    include_ifsc: bool = False,
) -> None:
    """Extract normalized entities from text while excluding account spans from phone matches."""
    if not text or not text.strip():
        return

    account_spans: list[tuple[int, int]] = []
    for match in ACCOUNT_REGEX.finditer(text):
        norm_acc = normalize_account(match.group(1))
        if len(norm_acc) >= 9:
            extracted.add(("bank_account", norm_acc))
            account_spans.append((match.start(1), match.end(1)))

    for match in SYN_BANK_REGEX.finditer(text):
        extracted.add(("bank_account", normalize_account(match.group(1))))

    for match in UPI_REGEX.finditer(text):
        _extract_upi_if_valid(match.group(1), extracted)
    for match in SYN_UPI_REGEX.finditer(text):
        extracted.add(("upi", normalize_upi(match.group(1))))

    for match in PHONE_REGEX.finditer(text):
        p_start, p_end = match.start(1), match.end(1)
        if any(a_start <= p_start and p_end <= a_end for a_start, a_end in account_spans):
            continue
        norm_p = normalize_phone(match.group(1))
        if len(norm_p) == 10:
            extracted.add(("phone", norm_p))

    for match in SYN_PHONE_REGEX.finditer(text):
        extracted.add(("phone", normalize_phone(match.group(1))))

    if include_ifsc:
        for match in IFSC_REGEX.finditer(text):
            extracted.add(("bank_account", f"IFSC:{match.group(1).upper()}"))


def _walk_transaction_data(node: Any, extracted: set[tuple[str, str]]) -> None:
    """Recursively walk dict/list transaction_data payloads at arbitrary depth."""
    if isinstance(node, list):
        for item in node:
            _walk_transaction_data(item, extracted)
        return

    if isinstance(node, str):
        _extract_from_text(node, extracted, include_ifsc=False)
        return

    if not isinstance(node, dict):
        return

    # Explicit destination / counterparty entity shortcut
    dest_val = node.get("destination_entity") or node.get("destination") or node.get("recipient")
    if isinstance(dest_val, str) and dest_val.strip():
        dest_clean = dest_val.strip()
        if dest_clean.upper().startswith("SYN_UPI_") or "@" in dest_clean:
            extracted.add(("upi", normalize_upi(dest_clean)))
        elif dest_clean.upper().startswith("SYN_PHONE_") or (
            dest_clean.isdigit() and len(dest_clean) == 10
        ):
            extracted.add(("phone", normalize_phone(dest_clean)))
        elif dest_clean.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
            extracted.add(("bank_account", normalize_account(dest_clean)))

    # Explicit upi_id field
    upi_val = node.get("upi_id") or node.get("vpa")
    if isinstance(upi_val, str) and (
        "@" in upi_val or upi_val.upper().startswith("SYN_UPI_")
    ):
        extracted.add(("upi", normalize_upi(upi_val)))

    # Explicit phone field (scalar only)
    phone_val = node.get("phone") or node.get("mobile")
    if isinstance(phone_val, (str, int)) and not isinstance(phone_val, bool):
        norm_p = normalize_phone(str(phone_val))
        if len(norm_p) == 10 or norm_p.upper().startswith("SYN_PHONE_"):
            extracted.add(("phone", norm_p))

    # Explicit account fields (scalar only)
    acc_val = (
        node.get("account_number")
        or node.get("beneficiary_account")
        or node.get("account")
        or node.get("bank_account")
    )
    if isinstance(acc_val, (str, int)) and not isinstance(acc_val, bool):
        norm_acc = normalize_account(str(acc_val))
        if len(norm_acc) >= 9 or norm_acc.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
            extracted.add(("bank_account", norm_acc))

    # Recurse into values (skipping scalar explicit account keys so digits aren't misread as phone)
    for k, v in node.items():
        if k in _EXPLICIT_ACCOUNT_KEYS and isinstance(v, (str, int)) and not isinstance(v, bool):
            continue
        _walk_transaction_data(v, extracted)


def extract_entities_from_case(
    complaint_text: str | None = None,
    transcript: str | None = None,
    transaction_data: Any | None = None,
    entities_hint: list[dict[str, Any]] | None = None,
    ocr_text: str | None = None,
) -> list[dict[str, str]]:
    """
    Extract all unique normalized entities (phone, upi, bank_account)
    from case text, OCR text, structured transaction data (dict or list at any depth),
    and optional explicit entity hints.
    """
    extracted: set[tuple[str, str]] = set()

    # 0. Ingest explicit entity hints if provided (e.g. from dataset or structured API)
    if entities_hint and isinstance(entities_hint, list):
        for item in entities_hint:
            if isinstance(item, dict):
                etype = item.get("type", "").lower()
                eval_ = item.get("value", "")
                if etype in ["phone", "upi", "bank_account"] and eval_:
                    if etype == "phone":
                        extracted.add(("phone", normalize_phone(eval_)))
                    elif etype == "upi":
                        extracted.add(("upi", normalize_upi(eval_)))
                    elif etype == "bank_account":
                        extracted.add(("bank_account", normalize_account(eval_)))

    # 1. Recursively extract from structured transaction data (dict or list at any depth)
    if transaction_data is not None:
        _walk_transaction_data(transaction_data, extracted)

    # 2. Extract from unstructured text (complaint, transcript, and OCR text)
    combined_text = "\n".join(p for p in (complaint_text, transcript, ocr_text) if p)
    if combined_text.strip():
        _extract_from_text(combined_text, extracted, include_ifsc=True)

    return [{"type": t, "value": v} for t, v in sorted(extracted)]

