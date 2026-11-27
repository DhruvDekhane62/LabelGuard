"""OpenCV preprocessing, Tesseract OCR, and structured medical-label field extraction."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

from app.services.extraction.udi_parser import parse_gs1_ai

logger = logging.getLogger(__name__)


@dataclass
class OcrToken:
    text: str
    conf: float
    bbox: dict[str, int]


@dataclass
class OcrOutput:
    full_text: str
    tokens: list[OcrToken] = field(default_factory=list)
    ocr_engine: str = "tesseract"


def preprocess_image(image_bgr: np.ndarray) -> np.ndarray:
    """Grayscale -> denoise -> subtle deskew -> adaptive threshold."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=8)

    # Deskew small rotation angles using foreground pixel coordinates
    coords = np.column_stack(np.where(denoised < 200))
    if len(coords) > 50:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        if 0.3 < abs(angle) < 15.0:
            h, w = denoised.shape[:2]
            mat = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
            denoised = cv2.warpAffine(
                denoised, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )

    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    return thresh


def run_ocr(image_path: str) -> OcrOutput:
    """Run Tesseract image_to_data with bounding boxes; degrade gracefully if binary missing."""
    img = cv2.imread(image_path)
    if img is None:
        return OcrOutput(full_text="", tokens=[], ocr_engine="none")

    try:
        import pytesseract
    except Exception as exc:
        logger.warning("pytesseract import failed: %s", exc)
        return OcrOutput(full_text="", tokens=[], ocr_engine="unavailable")

    processed = preprocess_image(img)
    try:
        data = pytesseract.image_to_data(
            processed,
            output_type=pytesseract.Output.DICT,
            config="--psm 6",
        )
    except Exception as exc:
        logger.warning("Tesseract execution unavailable (%s); returning empty OCR output.", exc)
        return OcrOutput(full_text="", tokens=[], ocr_engine="unavailable")

    tokens: list[OcrToken] = []
    lines_map: dict[tuple[int, int, int], list[str]] = {}
    n = len(data.get("text", []))
    for i in range(n):
        word = (data["text"][i] or "").strip()
        if not word:
            continue
        conf_raw = float(data["conf"][i]) if str(data["conf"][i]) not in {"-1", ""} else 0.0
        bbox = {
            "x": int(data["left"][i]),
            "y": int(data["top"][i]),
            "w": int(data["width"][i]),
            "h": int(data["height"][i]),
        }
        tokens.append(OcrToken(text=word, conf=round(max(0.0, conf_raw) / 100.0, 3), bbox=bbox))
        key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
        lines_map.setdefault(key, []).append(word)

    full_text = "\n".join(" ".join(words) for _, words in sorted(lines_map.items()))
    return OcrOutput(full_text=full_text, tokens=tokens, ocr_engine="tesseract")


def _find_token_bbox(tokens: list[OcrToken], needle: str) -> dict[str, int]:
    if not needle or not tokens:
        return {"x": 20, "y": 20, "w": 180, "h": 30}
    parts = [p.casefold() for p in needle.split()[:3] if p]
    for tok in tokens:
        t_low = tok.text.casefold()
        if any(p in t_low or t_low in p for p in parts if len(p) >= 2):
            return tok.bbox
    return {"x": 20, "y": 20, "w": 180, "h": 30}


def _detect_language(text: str) -> str:
    low = text.casefold()
    if any(w in low for w in ("einmaligen gebrauch", "hersteller", "verwendbar bis", "gebrauchsanweisung")):
        return "de"
    if any(w in low for w in ("usage unique", "fabricant", "utiliser avant", "mode d'emploi")):
        return "fr"
    if any(w in low for w in ("un solo uso", "fabricante", "fecha de caducidad", "instrucciones")):
        return "es"
    if any(ord(ch) in range(0x0900, 0x0980) for ch in text):
        return "hi"
    return "en"


def extract_structured_fields(
    text: str,
    tokens: list[OcrToken],
    barcode_results: list[dict[str, Any]],
    symbol_results: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Parse structured medical-device label fields and element bounding boxes."""
    fields: dict[str, Any] = {}
    elements: list[dict[str, Any]] = []

    # 1. Barcode & GS1 UDI
    if barcode_results:
        first_bc = barcode_results[0]
        fields["barcode_udi"] = first_bc["raw"]
        gs1 = first_bc.get("gs1") or {}
        if gs1.get("gtin"):
            fields["barcode_gtin"] = gs1["gtin"]
        if gs1.get("lot_number"):
            fields["lot_number"] = gs1["lot_number"]
        if gs1.get("expiry_date"):
            fields["barcode_expiry_date"] = gs1["expiry_date"]
        if gs1.get("manufacture_date"):
            fields["barcode_manufacture_date"] = gs1["manufacture_date"]
        elements.append(
            {
                "element_type": "barcode",
                "field_name": "barcode_udi",
                "value": first_bc["raw"],
                "bbox": first_bc["bbox"],
                "confidence": 0.99,
                "source_field_ref": "udi_di",
            }
        )

    # 2. Human-readable UDI
    udi_match = re.search(r"(\(01\)\s*\d{8,14}(?:\(\d{2,4}\)[^\s\n]+)*)", text)
    if udi_match:
        hri_udi = udi_match.group(1).strip()
        parsed_hri = parse_gs1_ai(hri_udi)
        fields["udi_di"] = parsed_hri.gtin or hri_udi
        fields["udi_hri"] = hri_udi
        if parsed_hri.lot_number and "lot_number" not in fields:
            fields["lot_number"] = parsed_hri.lot_number
    else:
        gtin_match = re.search(r"(?:UDI(?:-DI)?[:\s]+)(\d{8,14})", text, re.IGNORECASE)
        if gtin_match:
            fields["udi_di"] = gtin_match.group(1)

    if fields.get("udi_di"):
        elements.append(
            {
                "element_type": "udi",
                "field_name": "udi_di",
                "value": fields["udi_di"],
                "bbox": _find_token_bbox(tokens, fields["udi_di"]),
                "confidence": 0.95,
                "source_field_ref": "udi_di",
            }
        )

    # 3. Manufacturer & Address
    mfr_match = re.search(r"(?:Manufacturer|Mfr|Hersteller|Fabricant)[:\s]+([^\n]+)", text, re.IGNORECASE)
    if mfr_match:
        fields["manufacturer"] = mfr_match.group(1).strip()
    addr_match = re.search(r"(?:Address|Addr)[:\s]+([^\n]+)", text, re.IGNORECASE)
    if addr_match:
        fields["manufacturer_address"] = addr_match.group(1).strip()
    elif fields.get("manufacturer"):
        # Check if line following Manufacturer looks like an address (has digits + comma)
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        for i, ln in enumerate(lines):
            if fields["manufacturer"].lower() in ln.lower() and i + 1 < len(lines):
                nxt = lines[i + 1]
                if re.search(r"\d+", nxt) and ("," in nxt or len(nxt) > 12) and not nxt.upper().startswith(("REF", "LOT", "SN", "USE", "MFG", "EXP", "RX", "CE", "UDI")):
                    fields["manufacturer_address"] = nxt
                    break

    if fields.get("manufacturer") or fields.get("manufacturer_address"):
        elements.append(
            {
                "element_type": "address",
                "field_name": "manufacturer_address",
                "value": fields.get("manufacturer_address") or fields.get("manufacturer", ""),
                "bbox": _find_token_bbox(tokens, fields.get("manufacturer", "")),
                "confidence": 0.90,
                "source_field_ref": "manufacturer",
            }
        )

    # 4. Authorised Rep, REF, LOT, SN
    ec_rep = re.search(r"(?:EC\s*REP|Authorized Rep|Authorised Rep)[:\s]+([^\n]+)", text, re.IGNORECASE)
    if ec_rep:
        fields["authorized_rep"] = ec_rep.group(1).strip()

    ref_m = re.search(r"\bREF[:\s]+([A-Za-z0-9\-_.]+)", text, re.IGNORECASE)
    if ref_m:
        fields["model_no"] = ref_m.group(1).strip()
        elements.append(
            {
                "element_type": "text",
                "field_name": "model_no",
                "value": fields["model_no"],
                "bbox": _find_token_bbox(tokens, fields["model_no"]),
                "confidence": 0.94,
                "source_field_ref": "model_no",
            }
        )

    lot_m = re.search(r"\bLOT[:\s]+([A-Za-z0-9\-_.]+)", text, re.IGNORECASE)
    if lot_m:
        fields["lot_number"] = lot_m.group(1).strip()

    sn_m = re.search(r"\bSN[:\s]+([A-Za-z0-9\-_.]+)", text, re.IGNORECASE)
    if sn_m:
        fields["serial_number"] = sn_m.group(1).strip()

    # 5. Dates (Manufacture Date & Use-by / Expiry Date)
    mfg_m = re.search(r"(?:MFG|Mfg Date|Manufactured)[:\s]+(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", text, re.IGNORECASE)
    if mfg_m:
        fields["manufacture_date"] = mfg_m.group(1).strip()

    exp_m = re.search(r"(?:Use\s*by|EXP|Expiry)[:\s]+(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", text, re.IGNORECASE)
    if exp_m:
        fields["expiry_date"] = exp_m.group(1).strip()
        elements.append(
            {
                "element_type": "date",
                "field_name": "expiry_date",
                "value": fields["expiry_date"],
                "bbox": _find_token_bbox(tokens, fields["expiry_date"]),
                "confidence": 0.93,
                "source_field_ref": "shelf_life_months",
            }
        )

    # 6. Regulatory Markings, Sterilization, Symbol Edition, Warnings, Language
    ce_m = re.search(r"\b(CE\s*\d{4}|UKCA)\b", text)
    if ce_m:
        fields["ce_mark"] = ce_m.group(1).strip()

    ster_m = re.search(r"STERILE\s*([A-Za-z]+)", text, re.IGNORECASE)
    if ster_m:
        fields["sterilization_method"] = ster_m.group(1).upper()

    ed_m = re.search(r"(ISO\s*15223-1:\d{4})", text, re.IGNORECASE)
    if ed_m:
        fields["symbol_edition"] = ed_m.group(1).upper()

    if re.search(r"(Rx\s*only|Single\s*use|Do\s*not\s*re-?use)", text, re.IGNORECASE):
        warn_lines = [
            ln.strip()
            for ln in text.splitlines()
            if re.search(r"(Rx\s*only|Single\s*use|Do\s*not|package is damaged)", ln, re.IGNORECASE)
        ]
        fields["warnings"] = " | ".join(warn_lines)
        elements.append(
            {
                "element_type": "warning",
                "field_name": "warnings",
                "value": fields["warnings"],
                "bbox": _find_token_bbox(tokens, warn_lines[0] if warn_lines else "Single"),
                "confidence": 0.92,
                "source_field_ref": "single_use",
            }
        )

    fields["detected_language"] = _detect_language(text)

    # 7. Detected ISO symbols
    fields["symbols_detected"] = [s["symbol"] for s in symbol_results]
    for sym in symbol_results:
        elements.append(
            {
                "element_type": "symbol",
                "field_name": f"symbol_{sym['symbol'].lower()}",
                "value": f"{sym['symbol']} ({'needs human check' if sym['needs_human_check'] else 'detected'})",
                "bbox": sym["bbox"],
                "confidence": sym["confidence"],
                "source_field_ref": "sterile" if sym["symbol"] == "STERILE" else "single_use" if sym["symbol"] == "SINGLE_USE" else None,
            }
        )

    return fields, elements
