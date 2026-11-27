"""Deterministic declarative rule operators.

No eval() and no AI calls are permitted inside this module.
Same inputs always produce the exact same boolean result and evidence dict.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable


@dataclass(frozen=True)
class OperatorResult:
    passed: bool
    message: str
    evidence: dict[str, Any]
    field_name: str | None = None


def extract_gtin_from_udi(raw: str) -> str:
    """Extract numeric GTIN/DI digits from either a raw GTIN or GS1 (01)... string."""
    s = str(raw or "").strip()
    m = re.search(r"\(01\)\s*(\d{8,14})", s)
    if m:
        return m.group(1)
    m2 = re.match(r"^01(\d{14})", s)
    if m2 and len(s) > 16:
        return m2.group(1)
    digits = re.sub(r"\D", "", s)
    return digits


def compute_gs1_check_digit(body_digits: str) -> str:
    """Compute GS1 mod-10 check digit from digits excluding the trailing check digit."""
    total = 0
    for idx, ch in enumerate(reversed(body_digits)):
        weight = 3 if idx % 2 == 0 else 1
        total += int(ch) * weight
    return str((10 - (total % 10)) % 10)


def is_valid_gs1_udi(raw: str) -> tuple[bool, dict[str, Any]]:
    gtin = extract_gtin_from_udi(raw)
    if len(gtin) not in {8, 12, 13, 14} or not gtin.isdigit():
        return False, {
            "extracted_gtin": gtin,
            "reason": "UDI-DI must be an 8, 12, 13, or 14-digit GS1 GTIN",
        }
    expected_cd = compute_gs1_check_digit(gtin[:-1])
    actual_cd = gtin[-1]
    return actual_cd == expected_cd, {
        "extracted_gtin": gtin,
        "actual_check_digit": actual_cd,
        "expected_check_digit": expected_cd,
    }


def op_field_present(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    field = str(check["field"])
    val = ctx["extracted_fields"].get(field)
    ok = val is not None and str(val).strip() != ""
    return OperatorResult(
        passed=ok,
        message=f"Field '{field}' is present." if ok else f"Required field '{field}' is missing or empty.",
        evidence={"field": field, "extracted": val},
        field_name=field,
    )


def op_field_matches_regex(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    field = str(check["field"])
    pattern = str(check["pattern"])
    val = str(ctx["extracted_fields"].get(field) or "").strip()
    ok = bool(val and re.match(pattern, val))
    return OperatorResult(
        passed=ok,
        message=(
            f"Field '{field}' matches pattern '{pattern}'."
            if ok
            else f"Field '{field}' value '{val or '(missing)'}' does not match required pattern '{pattern}'."
        ),
        evidence={"field": field, "extracted": val or None, "pattern": pattern},
        field_name=field,
    )


def op_field_equals_master_data(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    field = str(check["field"])
    master_field = str(check.get("master_field") or field)
    extracted = str(ctx["extracted_fields"].get(field) or "").strip()
    expected = str(ctx["master_all"].get(master_field) or "").strip()
    if not expected:
        return OperatorResult(
            passed=True,
            message=f"No master data value configured for '{master_field}'; check skipped.",
            evidence={"field": field, "extracted": extracted, "expected": None},
            field_name=field,
        )
    ok = extracted.casefold() == expected.casefold()
    return OperatorResult(
        passed=ok,
        message=(
            f"Field '{field}' matches product master data."
            if ok
            else f"Field '{field}' ('{extracted or '(missing)'}') does not match master data ('{expected}')."
        ),
        evidence={"field": field, "extracted": extracted or None, "expected": expected},
        field_name=field,
    )


def op_symbol_present(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    symbol = str(check["symbol"]).upper()
    detected = {str(s).upper() for s in ctx.get("symbols_detected", [])}
    ok = symbol in detected
    return OperatorResult(
        passed=ok,
        message=(
            f"ISO/MDR symbol '{symbol}' detected."
            if ok
            else f"Required symbol '{symbol}' was not detected on label artwork."
        ),
        evidence={"required_symbol": symbol, "detected_symbols": sorted(detected)},
        field_name=f"symbol_{symbol.lower()}",
    )


def op_date_valid(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    field = str(check["field"])
    fmt = str(check.get("format") or "%Y-%m-%d")
    val = str(ctx["extracted_fields"].get(field) or "").strip()
    if not val:
        return OperatorResult(
            passed=False,
            message=f"Date field '{field}' is missing.",
            evidence={"field": field, "extracted": None, "expected_format": fmt},
            field_name=field,
        )
    try:
        datetime.strptime(val, fmt)
        ok = True
    except ValueError:
        ok = False
    return OperatorResult(
        passed=ok,
        message=(
            f"Date field '{field}' is valid ({fmt})."
            if ok
            else f"Date field '{field}' value '{val}' is not in required format {fmt}."
        ),
        evidence={"field": field, "extracted": val, "expected_format": fmt},
        field_name=field,
    )


def _parse_any_date(val: str) -> datetime | None:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%y%m%d"):
        try:
            return datetime.strptime(val.strip(), fmt)
        except ValueError:
            continue
    return None


def op_date_order(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    earlier_field = str(check["earlier_field"])
    later_field = str(check["later_field"])
    earlier_raw = str(ctx["extracted_fields"].get(earlier_field) or "").strip()
    later_raw = str(ctx["extracted_fields"].get(later_field) or "").strip()
    if not earlier_raw or not later_raw:
        return OperatorResult(
            passed=True,
            message=f"Skipping date ordering because '{earlier_field}' or '{later_field}' is absent.",
            evidence={earlier_field: earlier_raw or None, later_field: later_raw or None},
            field_name=later_field,
        )
    d1 = _parse_any_date(earlier_raw)
    d2 = _parse_any_date(later_raw)
    if not d1 or not d2:
        return OperatorResult(
            passed=False,
            message=f"Could not parse '{earlier_field}' ('{earlier_raw}') or '{later_field}' ('{later_raw}') to verify chronological order.",
            evidence={earlier_field: earlier_raw, later_field: later_raw},
            field_name=later_field,
        )
    ok = d1 < d2
    return OperatorResult(
        passed=ok,
        message=(
            f"'{earlier_field}' precedes '{later_field}'."
            if ok
            else f"Date ordering error: '{earlier_field}' ({earlier_raw}) is not earlier than '{later_field}' ({later_raw})."
        ),
        evidence={earlier_field: earlier_raw, later_field: later_raw},
        field_name=later_field,
    )


def op_language_required_for_market(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    field = str(check.get("field") or "detected_language")
    label_lang = str(
        ctx["extracted_fields"].get(field) or ctx.get("label_language_code") or ""
    ).strip().lower()
    allowed = [str(x).lower() for x in ctx.get("required_languages", [])]
    market = ctx.get("market_code", "")
    if not allowed:
        return OperatorResult(
            passed=True,
            message=f"No language restriction configured for market '{market}'.",
            evidence={"market": market, "language": label_lang},
            field_name=field,
        )
    ok = label_lang in allowed
    return OperatorResult(
        passed=ok,
        message=(
            f"Language '{label_lang}' is permitted for market '{market}'."
            if ok
            else f"Language '{label_lang or '(unknown)'}' is not in permitted languages {allowed} for market '{market}'."
        ),
        evidence={"market": market, "extracted_language": label_lang, "permitted_languages": allowed},
        field_name=field,
    )


def op_udi_check_digit_valid(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    field = str(check.get("field") or "udi_di")
    raw = str(ctx["extracted_fields"].get(field) or "").strip()
    if not raw:
        return OperatorResult(
            passed=False,
            message=f"Cannot validate check digit: '{field}' is missing.",
            evidence={"field": field, "extracted": None},
            field_name=field,
        )
    ok, ev = is_valid_gs1_udi(raw)
    return OperatorResult(
        passed=ok,
        message=(
            f"GS1 mod-10 check digit is valid ({ev.get('extracted_gtin')})."
            if ok
            else f"UDI-DI check digit mismatch: got {ev.get('actual_check_digit')}, expected {ev.get('expected_check_digit')} for GTIN {ev.get('extracted_gtin')}."
        ),
        evidence=ev,
        field_name=field,
    )


def op_text_contains_any(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    terms = [str(t) for t in check.get("terms", [])]
    text = str(ctx.get("extracted_text") or "")
    text_lower = text.casefold()
    matched = [t for t in terms if t.casefold() in text_lower]
    ok = len(matched) > 0
    return OperatorResult(
        passed=ok,
        message=(
            f"Found required statement matching {matched}."
            if ok
            else f"None of the required phrases {terms} were found in the extracted label text."
        ),
        evidence={"expected_any": terms, "matched": matched},
        field_name="warnings",
    )


def op_barcode_matches_text(check: dict[str, Any], ctx: dict[str, Any]) -> OperatorResult:
    barcode_field = str(check.get("barcode_field") or "barcode_udi")
    text_field = str(check.get("text_field") or "udi_di")
    barcode_raw = str(ctx["extracted_fields"].get(barcode_field) or "").strip()
    text_raw = str(ctx["extracted_fields"].get(text_field) or "").strip()
    if not barcode_raw or not text_raw:
        return OperatorResult(
            passed=False,
            message="Both decoded barcode UDI and human-readable UDI text are required for comparison.",
            evidence={"barcode_udi": barcode_raw or None, "printed_udi": text_raw or None},
            field_name=barcode_field,
        )
    b_gtin = extract_gtin_from_udi(barcode_raw)
    t_gtin = extract_gtin_from_udi(text_raw)
    ok = bool(b_gtin and t_gtin and b_gtin == t_gtin)
    return OperatorResult(
        passed=ok,
        message=(
            f"Decoded barcode GTIN ({b_gtin}) matches printed UDI-DI."
            if ok
            else f"Barcode/text mismatch: barcode decoded '{b_gtin}' vs printed '{t_gtin}'."
        ),
        evidence={"barcode_raw": barcode_raw, "barcode_gtin": b_gtin, "printed_gtin": t_gtin},
        field_name=barcode_field,
    )


OPERATOR_REGISTRY: dict[str, Callable[[dict[str, Any], dict[str, Any]], OperatorResult]] = {
    "field_present": op_field_present,
    "field_matches_regex": op_field_matches_regex,
    "field_equals_master_data": op_field_equals_master_data,
    "symbol_present": op_symbol_present,
    "date_valid": op_date_valid,
    "date_order": op_date_order,
    "language_required_for_market": op_language_required_for_market,
    "udi_check_digit_valid": op_udi_check_digit_valid,
    "text_contains_any": op_text_contains_any,
    "barcode_matches_text": op_barcode_matches_text,
}
