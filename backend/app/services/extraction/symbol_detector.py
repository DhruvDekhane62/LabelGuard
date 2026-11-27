"""Programmatic ISO 15223-1 style symbol template generator & OpenCV matcher."""

from __future__ import annotations

import logging
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

SYMBOL_NAMES = [
    "STERILE",
    "SINGLE_USE",
    "CONSULT_IFU",
    "MANUFACTURER",
    "MFG_DATE",
    "USE_BY",
    "LOT",
    "REF",
    "MD",
]


def render_symbol_icon(symbol: str, size: int = 44) -> np.ndarray:
    """Programmatically draw an ISO 15223-1 style symbol icon as a grayscale numpy array."""
    img = Image.new("L", (size, size), color=255)
    draw = ImageDraw.Draw(img)
    pad = 3
    mid = size // 2
    font = ImageFont.load_default()
    sym = symbol.upper()

    if sym == "STERILE":
        draw.rectangle([pad, 8, size - pad, size - 8], outline=0, width=2)
        draw.text((pad + 4, mid - 5), "STERILE", fill=0, font=font)
    elif sym == "SINGLE_USE":
        draw.ellipse([pad, pad, size - pad, size - pad], outline=0, width=2)
        draw.text((mid - 3, mid - 6), "2", fill=0, font=font)
        draw.line([pad + 4, size - pad - 4, size - pad - 4, pad + 4], fill=0, width=2)
    elif sym == "CONSULT_IFU":
        draw.rectangle([pad + 2, pad + 6, mid - 1, size - pad - 4], outline=0, width=2)
        draw.rectangle([mid + 1, pad + 6, size - pad - 2, size - pad - 4], outline=0, width=2)
        draw.text((mid - 2, pad + 1), "i", fill=0, font=font)
    elif sym == "MANUFACTURER":
        # Factory silhouette
        pts = [
            (pad, size - pad),
            (pad, mid),
            (mid - 4, pad + 10),
            (mid - 4, mid),
            (size - pad - 8, pad + 10),
            (size - pad - 8, pad + 4),
            (size - pad, pad + 4),
            (size - pad, size - pad),
        ]
        draw.polygon(pts, outline=0, width=2)
    elif sym == "MFG_DATE":
        draw.rectangle([pad + 2, pad + 6, size - pad - 2, size - pad - 2], outline=0, width=2)
        draw.line([pad + 2, pad + 14, size - pad - 2, pad + 14], fill=0, width=2)
        draw.text((pad + 6, mid), "MFG", fill=0, font=font)
    elif sym == "USE_BY":
        # Hourglass
        draw.polygon([(pad + 6, pad + 4), (size - pad - 6, pad + 4), (mid, mid)], outline=0, width=2)
        draw.polygon([(mid, mid), (pad + 6, size - pad - 4), (size - pad - 6, size - pad - 4)], fill=0, outline=0)
    elif sym == "LOT":
        draw.rectangle([pad, 8, size - pad, size - 8], outline=0, width=2)
        draw.text((mid - 9, mid - 5), "LOT", fill=0, font=font)
    elif sym == "REF":
        draw.rectangle([pad, 8, size - pad, size - 8], outline=0, width=2)
        draw.text((mid - 9, mid - 5), "REF", fill=0, font=font)
    elif sym == "MD":
        draw.rectangle([pad, 8, size - pad, size - 8], outline=0, width=2)
        draw.text((mid - 7, mid - 5), "MD", fill=0, font=font)

    return np.array(img, dtype=np.uint8)


def detect_symbols(
    image_path: str,
    extracted_text: str = "",
    confident_threshold: float = 0.72,
    uncertain_threshold: float = 0.56,
) -> list[dict[str, Any]]:
    """Detect ISO 15223-1 symbols using multi-scale OpenCV template matching."""
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return []

    h_img, w_img = img.shape[:2]
    detections: list[dict[str, Any]] = []

    for symbol in SYMBOL_NAMES:
        base_tpl = render_symbol_icon(symbol, size=44)
        best_score = -1.0
        best_bbox: dict[str, int] | None = None

        for scale in (0.75, 1.0, 1.25, 1.5, 2.0):
            tw = int(base_tpl.shape[1] * scale)
            th = int(base_tpl.shape[0] * scale)
            if tw >= w_img or th >= h_img or tw < 16 or th < 16:
                continue
            tpl = cv2.resize(base_tpl, (tw, th), interpolation=cv2.INTER_AREA)
            res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val > best_score:
                best_score = float(max_val)
                best_bbox = {
                    "x": int(max_loc[0]),
                    "y": int(max_loc[1]),
                    "w": tw,
                    "h": th,
                }

        if best_bbox and best_score >= uncertain_threshold:
            detections.append(
                {
                    "symbol": symbol,
                    "confidence": round(best_score, 4),
                    "needs_human_check": best_score < confident_threshold,
                    "bbox": best_bbox,
                    "method": "template_matching",
                }
            )

    return detections
