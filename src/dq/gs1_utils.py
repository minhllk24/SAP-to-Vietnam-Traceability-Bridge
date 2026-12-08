"""Pure GS1 identifier validation & normalization utilities (TCVN 13274:2020).

Provides Mod-10 check-digit verification and strict format checks for:
- GTIN-13 / GTIN-14 (normalized to 14-char string preserving leading zeros)
- GLN-13 (Global Location Number)
- SSCC-18 (Serial Shipping Container Code — GS1 AI 00)
- Batch / Lot Number (GS1 AI 10: 1..20 alphanumeric/hyphen chars)
"""

from __future__ import annotations

import re

_BATCH_AI10_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,20}$")


def compute_mod10_check_digit(payload: str) -> str:
    """Compute the GS1 standard Mod-10 check digit for a digit-only payload.

    Weights alternate 3, 1, 3, 1... starting from the rightmost digit of payload.

    Args:
        payload: Numeric string excluding the check digit.

    Returns:
        Single character check digit ('0'..'9').

    Raises:
        ValueError: If payload is empty or contains non-digit characters.
    """
    if not payload or not payload.isascii() or not payload.isdigit():
        raise ValueError(f"GS1 Mod-10 payload must be a non-empty digit string, got: {payload!r}")
    total = sum(
        int(ch) * (3 if idx % 2 == 1 else 1)
        for idx, ch in enumerate(reversed(payload), start=1)
    )
    return str((10 - (total % 10)) % 10)


def is_valid_mod10(code: str) -> bool:
    """Return True iff code is an ASCII digit string (>= 2 digits) passing GS1 Mod-10."""
    if not isinstance(code, str):
        return False
    cleaned = code.strip()
    if len(cleaned) < 2 or not cleaned.isascii() or not cleaned.isdigit():
        return False
    return compute_mod10_check_digit(cleaned[:-1]) == cleaned[-1]


def normalize_gtin14(raw_ean: str) -> str:
    """Normalize a 13- or 14-digit GTIN/EAN string to a fixed 14-char string.

    GTIN-13 values are left-padded with a single leading '0'.

    Args:
        raw_ean: Raw GTIN-13 or GTIN-14 string.

    Returns:
        14-character numeric string.

    Raises:
        ValueError: If raw_ean is not a 13- or 14-digit ASCII numeric string.
    """
    if not isinstance(raw_ean, str):
        raise ValueError(f"GTIN must be a string, got: {type(raw_ean).__name__}")
    cleaned = raw_ean.strip()
    if len(cleaned) not in (13, 14) or not cleaned.isascii() or not cleaned.isdigit():
        raise ValueError(f"GTIN must be 13 or 14 ASCII digits, got: {raw_ean!r}")
    return cleaned.zfill(14)


def is_valid_gtin(raw_ean: str) -> bool:
    """Return True iff raw_ean is a 13- or 14-digit numeric string with valid Mod-10."""
    if not isinstance(raw_ean, str):
        return False
    cleaned = raw_ean.strip()
    if len(cleaned) not in (13, 14):
        return False
    return is_valid_mod10(cleaned)


def is_valid_gln13(gln: str) -> bool:
    """Return True iff gln is an exact 13-digit numeric string with valid Mod-10."""
    if not isinstance(gln, str):
        return False
    cleaned = gln.strip()
    if len(cleaned) != 13:
        return False
    return is_valid_mod10(cleaned)


def is_valid_sscc18(sscc: str) -> bool:
    """Return True iff sscc is an exact 18-digit numeric string with valid Mod-10."""
    if not isinstance(sscc, str):
        return False
    cleaned = sscc.strip()
    if len(cleaned) != 18:
        return False
    return is_valid_mod10(cleaned)


def is_valid_batch_ai10(charg: str) -> bool:
    """Return True iff charg matches GS1 AI (10) rules: 1..20 chars [A-Za-z0-9-]."""
    if not isinstance(charg, str):
        return False
    return bool(_BATCH_AI10_PATTERN.match(charg))
