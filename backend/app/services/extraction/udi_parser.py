"""GS1 Application Identifier (AI) parser for medical device UDI strings."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


def _format_gs1_date(yymmdd: str) -> str:
    """Convert GS1 YYMMDD to ISO YYYY-MM-DD (handles day '00' as end/first of month)."""
    if len(yymmdd) != 6 or not yymmdd.isdigit():
        return yymmdd
    yy = int(yymmdd[0:2])
    mm = yymmdd[2:4]
    dd = yymmdd[4:6]
    if dd == "00":
        dd = "01"
    year = 2000 + yy if yy < 80 else 1900 + yy
    return f"{year:04d}-{mm}-{dd}"


@dataclass
class GS1ParsedData:
    raw: str
    gtin: str | None = None
    expiry_date: str | None = None
    manufacture_date: str | None = None
    lot_number: str | None = None
    serial_number: str | None = None
    extra_ais: dict[str, str] = field(default_factory=dict)


def parse_gs1_ai(raw: str) -> GS1ParsedData:
    """Parse parenthesized or raw GS1 AI strings into structured fields."""
    text = (raw or "").strip()
    if text.startswith(("]C1", "]d2", "]Q3")):
        text = text[3:]

    parsed = GS1ParsedData(raw=raw)

    # Parenthesized format: (01)08712345678906(17)281130(10)B2291(21)SN001
    paren_matches = list(re.finditer(r"\((\d{2,4})\)([^\(]+)", text))
    if paren_matches:
        for m in paren_matches:
            ai, val = m.group(1), m.group(2).strip()
            if ai == "01":
                parsed.gtin = val[:14]
            elif ai == "17":
                parsed.expiry_date = _format_gs1_date(val[:6])
            elif ai == "11":
                parsed.manufacture_date = _format_gs1_date(val[:6])
            elif ai == "10":
                parsed.lot_number = val
            elif ai == "21":
                parsed.serial_number = val
            else:
                parsed.extra_ais[ai] = val
        return parsed

    # Unparenthesized GS1 stream (e.g. 01087123456789061728113010B2291)
    idx = 0
    s = text.replace("\x1d", "|")
    while idx < len(s):
        if s[idx] == "|":
            idx += 1
            continue
        ai2 = s[idx : idx + 2]
        if ai2 == "01" and len(s) >= idx + 16:
            parsed.gtin = s[idx + 2 : idx + 16]
            idx += 16
        elif ai2 == "17" and len(s) >= idx + 8:
            parsed.expiry_date = _format_gs1_date(s[idx + 2 : idx + 8])
            idx += 8
        elif ai2 == "11" and len(s) >= idx + 8:
            parsed.manufacture_date = _format_gs1_date(s[idx + 2 : idx + 8])
            idx += 8
        elif ai2 == "10":
            end = s.find("|", idx + 2)
            if end == -1:
                parsed.lot_number = s[idx + 2 :]
                break
            parsed.lot_number = s[idx + 2 : end]
            idx = end + 1
        elif ai2 == "21":
            end = s.find("|", idx + 2)
            if end == -1:
                parsed.serial_number = s[idx + 2 :]
                break
            parsed.serial_number = s[idx + 2 : end]
            idx = end + 1
        else:
            break

    return parsed
