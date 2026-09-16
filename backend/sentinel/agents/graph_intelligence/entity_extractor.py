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
PHONE_REGEX = re.compile(r"(?:(?:\+91|91|0)[\-\s]?)?([6-9]\d{9})\b")
UPI_REGEX = re.compile(r"\b([a-zA-Z0-9.\-_]{2,256}@[a-zA-Z0-9.\-_]{2,64})\b")
ACCOUNT_REGEX = re.compile(r"(?:a/c|account|acct|acc| खाता)\s*(?:no\.?|number)?\s*[:\-\s]?\s*([0-9]{9,18})\b", re.IGNORECASE)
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


def extract_entities_from_case(
    complaint_text: str | None = None,
    transcript: str | None = None,
    transaction_data: Any | None = None,
    entities_hint: list[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """
    Extract all unique normalized entities (phone, upi, bank_account)
    from case text, structured transaction data, and optional explicit entity hints.
    Supports both real-world Indian formats and synthetic evaluation dataset formats.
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

    # 1. Extract from structured transaction data (dict or list of dicts)
    tx_list: list[dict[str, Any]] = []
    if isinstance(transaction_data, dict):
        tx_list = [transaction_data]
    elif isinstance(transaction_data, list):
        tx_list = [t for t in transaction_data if isinstance(t, dict)]

    for tx in tx_list:
        # Check destination_entity (used in synthetic dataset)
        dest_val = tx.get("destination_entity") or tx.get("destination") or tx.get("recipient")
        if dest_val and isinstance(dest_val, str):
            dest_clean = dest_val.strip()
            if dest_clean.upper().startswith("SYN_UPI_") or "@" in dest_clean:
                extracted.add(("upi", normalize_upi(dest_clean)))
            elif dest_clean.upper().startswith("SYN_PHONE_") or (dest_clean.isdigit() and len(dest_clean) == 10):
                extracted.add(("phone", normalize_phone(dest_clean)))
            elif dest_clean.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
                extracted.add(("bank_account", normalize_account(dest_clean)))

        # Explicit upi_id field
        upi_val = tx.get("upi_id") or tx.get("vpa")
        if upi_val and isinstance(upi_val, str):
            if "@" in upi_val or upi_val.upper().startswith("SYN_UPI_"):
                extracted.add(("upi", normalize_upi(upi_val)))

        # Explicit phone field
        phone_val = tx.get("phone") or tx.get("mobile")
        if phone_val:
            norm_p = normalize_phone(str(phone_val))
            if len(norm_p) == 10 or norm_p.upper().startswith("SYN_PHONE_"):
                extracted.add(("phone", norm_p))

        # Explicit account fields
        acc_val = (
            tx.get("account_number")
            or tx.get("beneficiary_account")
            or tx.get("account")
            or tx.get("bank_account")
        )
        if acc_val:
            norm_acc = normalize_account(str(acc_val))
            if len(norm_acc) >= 9 or norm_acc.upper().startswith(("SYN_BANK_", "SYN_ACC_")):
                extracted.add(("bank_account", norm_acc))

        # Check all string values in transaction dict for embedded identifiers
        for _, v in tx.items():
            if isinstance(v, str):
                for match in UPI_REGEX.findall(v):
                    extracted.add(("upi", normalize_upi(match)))
                for match in SYN_UPI_REGEX.findall(v):
                    extracted.add(("upi", normalize_upi(match)))
                for match in PHONE_REGEX.findall(v):
                    extracted.add(("phone", normalize_phone(match)))
                for match in SYN_PHONE_REGEX.findall(v):
                    extracted.add(("phone", normalize_phone(match)))
                for match in SYN_BANK_REGEX.findall(v):
                    extracted.add(("bank_account", normalize_account(match)))

    # 2. Extract from unstructured text (complaint and transcript)
    combined_text = f"{complaint_text or ''}\n{transcript or ''}"
    if combined_text.strip():
        # Phone numbers (real Indian 10-digit mobile)
        for match in PHONE_REGEX.finditer(combined_text):
            norm_p = normalize_phone(match.group(1))
            if len(norm_p) == 10:
                extracted.add(("phone", norm_p))

        # Synthetic phone identifiers
        for match in SYN_PHONE_REGEX.finditer(combined_text):
            extracted.add(("phone", normalize_phone(match.group(1))))

        # Real UPI IDs
        for match in UPI_REGEX.finditer(combined_text):
            upi_str = match.group(1)
            # Filter out email addresses that are not UPI handles
            if not any(upi_str.lower().endswith(tld) for tld in [".com", ".ai", ".org", ".net", ".edu"]):
                extracted.add(("upi", normalize_upi(upi_str)))
            elif any(bank in upi_str.lower() for bank in ["okaxis", "okhdfcbank", "oksbi", "paytm", "ybl", "ibl", "axl"]):
                extracted.add(("upi", normalize_upi(upi_str)))

        # Synthetic UPI IDs
        for match in SYN_UPI_REGEX.finditer(combined_text):
            extracted.add(("upi", normalize_upi(match.group(1))))

        # Bank accounts via keyword prefix
        for match in ACCOUNT_REGEX.finditer(combined_text):
            norm_acc = normalize_account(match.group(1))
            if len(norm_acc) >= 9:
                extracted.add(("bank_account", norm_acc))

        # Synthetic bank accounts
        for match in SYN_BANK_REGEX.finditer(combined_text):
            extracted.add(("bank_account", normalize_account(match.group(1))))

        # IFSC codes
        for match in IFSC_REGEX.finditer(combined_text):
            extracted.add(("bank_account", f"IFSC:{match.group(1).upper()}"))

    return [{"type": t, "value": v} for t, v in sorted(extracted)]

