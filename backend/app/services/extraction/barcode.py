"""Barcode and QR decoding using pyzbar + OpenCV preprocessing."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

import cv2

from app.services.extraction.udi_parser import parse_gs1_ai

logger = logging.getLogger(__name__)


def decode_barcodes(image_path: str) -> list[dict[str, Any]]:
    """Decode barcodes/QR codes from an image and parse GS1 Application Identifiers."""
    try:
        from pyzbar import pyzbar
    except Exception as exc:
        logger.warning("pyzbar unavailable (missing libzbar native library?): %s", exc)
        return []

    img = cv2.imread(image_path)
    if img is None:
        return []

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    upscaled = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)

    seen: set[str] = set()
    results: list[dict[str, Any]] = []

    for scale, candidate in [(1.0, img), (1.0, gray), (1.0, thresh), (0.5, upscaled)]:
        try:
            decoded = pyzbar.decode(candidate)
        except Exception as exc:
            logger.warning("pyzbar decode failed: %s", exc)
            continue

        for sym in decoded:
            raw_data = sym.data.decode("utf-8", errors="replace").strip()
            if not raw_data or raw_data in seen:
                continue
            seen.add(raw_data)
            rect = sym.rect
            parsed = parse_gs1_ai(raw_data)
            results.append(
                {
                    "symbology": sym.type,
                    "raw": raw_data,
                    "bbox": {
                        "x": int(rect.left * scale),
                        "y": int(rect.top * scale),
                        "w": int(rect.width * scale),
                        "h": int(rect.height * scale),
                    },
                    "gs1": asdict(parsed),
                }
            )

    return results
