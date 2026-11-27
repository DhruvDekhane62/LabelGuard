"""Artwork diff service: ORB alignment (resize fallback), SSIM redline, text/barcode/layout diff."""

from __future__ import annotations

import difflib
import os
import uuid
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim


@dataclass
class ComputedDiff:
    ssim_score: float
    redline_image_path: str | None
    text_changes: list[dict[str, Any]]
    barcode_changes: list[dict[str, Any]]
    layout_changes: list[dict[str, Any]]


def _align_images(old_img: np.ndarray, new_img: np.ndarray) -> np.ndarray:
    """Align old_img onto new_img geometry via ORB + homography, falling back to resize."""
    h_new, w_new = new_img.shape[:2]
    gray_old = cv2.cvtColor(old_img, cv2.COLOR_BGR2GRAY)
    gray_new = cv2.cvtColor(new_img, cv2.COLOR_BGR2GRAY)

    try:
        orb = cv2.ORB_create(1000)
        kp1, des1 = orb.detectAndCompute(gray_old, None)
        kp2, des2 = orb.detectAndCompute(gray_new, None)
        if des1 is not None and des2 is not None and len(kp1) >= 12 and len(kp2) >= 12:
            matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = sorted(matcher.match(des1, des2), key=lambda m: m.distance)
            good = matches[:60]
            if len(good) >= 12:
                src_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                if H is not None and mask is not None and int(mask.sum()) >= 10:
                    # Reject degenerate warps
                    det = float(np.linalg.det(H[:2, :2]))
                    if 0.25 < abs(det) < 4.0:
                        return cv2.warpPerspective(old_img, H, (w_new, h_new))
    except Exception:
        pass

    return cv2.resize(old_img, (w_new, h_new), interpolation=cv2.INTER_AREA)


def compute_word_text_diff(old_text: str, new_text: str) -> list[dict[str, Any]]:
    old_words = (old_text or "").split()
    new_words = (new_text or "").split()
    sm = difflib.SequenceMatcher(None, old_words, new_words)
    changes: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        changes.append(
            {
                "type": tag,
                "old": " ".join(old_words[i1:i2]),
                "new": " ".join(new_words[j1:j2]),
            }
        )
    return changes


def compute_barcode_diff(
    old_fields: dict[str, Any],
    new_fields: dict[str, Any],
    old_elements: list[dict[str, Any]],
    new_elements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    old_bc = old_fields.get("barcode_udi") or old_fields.get("udi_di")
    new_bc = new_fields.get("barcode_udi") or new_fields.get("udi_di")
    if old_bc != new_bc:
        changes.append({"field": "barcode_udi", "old": old_bc, "new": new_bc, "change": "value_changed"})

    old_box = next((e.get("bbox") for e in old_elements if e.get("element_type") == "barcode"), None)
    new_box = next((e.get("bbox") for e in new_elements if e.get("element_type") == "barcode"), None)
    if old_box and new_box:
        dx = int(new_box.get("x", 0)) - int(old_box.get("x", 0))
        dy = int(new_box.get("y", 0)) - int(old_box.get("y", 0))
        dw = int(new_box.get("w", 0)) - int(old_box.get("w", 0))
        dh = int(new_box.get("h", 0)) - int(old_box.get("h", 0))
        if any(abs(d) > 3 for d in (dx, dy, dw, dh)):
            changes.append(
                {
                    "field": "barcode_bbox",
                    "change": "geometry_changed",
                    "delta": {"dx": dx, "dy": dy, "dw": dw, "dh": dh},
                }
            )
    return changes


def compute_layout_diff(
    old_elements: list[dict[str, Any]],
    new_elements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    old_map = {(e.get("element_type"), e.get("field_name")): e for e in old_elements if e.get("field_name")}
    new_map = {(e.get("element_type"), e.get("field_name")): e for e in new_elements if e.get("field_name")}
    changes: list[dict[str, Any]] = []

    for key in sorted(set(old_map) | set(new_map), key=lambda k: (str(k[0]), str(k[1]))):
        o = old_map.get(key)
        n = new_map.get(key)
        if o and not n:
            changes.append({"element_type": key[0], "field_name": key[1], "change": "removed", "old_bbox": o.get("bbox")})
        elif n and not o:
            changes.append({"element_type": key[0], "field_name": key[1], "change": "added", "new_bbox": n.get("bbox")})
        elif o and n:
            ob = o.get("bbox") or {}
            nb = n.get("bbox") or {}
            dx = int(nb.get("x", 0)) - int(ob.get("x", 0))
            dy = int(nb.get("y", 0)) - int(ob.get("y", 0))
            dw = int(nb.get("w", 0)) - int(ob.get("w", 0))
            dh = int(nb.get("h", 0)) - int(ob.get("h", 0))
            if any(abs(d) > 4 for d in (dx, dy, dw, dh)):
                changes.append(
                    {
                        "element_type": key[0],
                        "field_name": key[1],
                        "change": "moved_or_resized",
                        "delta": {"dx": dx, "dy": dy, "dw": dw, "dh": dh},
                        "old_bbox": ob,
                        "new_bbox": nb,
                    }
                )
    return changes


def compute_artwork_diff(
    old_image_path: str | None,
    new_image_path: str | None,
    old_text: str,
    new_text: str,
    old_fields: dict[str, Any],
    new_fields: dict[str, Any],
    old_elements: list[dict[str, Any]],
    new_elements: list[dict[str, Any]],
    output_dir: str,
) -> ComputedDiff:
    text_changes = compute_word_text_diff(old_text, new_text)
    barcode_changes = compute_barcode_diff(old_fields, new_fields, old_elements, new_elements)
    layout_changes = compute_layout_diff(old_elements, new_elements)

    ssim_score = 1.0
    redline_path: str | None = None

    if old_image_path and new_image_path and os.path.exists(old_image_path) and os.path.exists(new_image_path):
        old_img = cv2.imread(old_image_path)
        new_img = cv2.imread(new_image_path)
        if old_img is not None and new_img is not None:
            aligned_old = _align_images(old_img, new_img)
            gray_old = cv2.cvtColor(aligned_old, cv2.COLOR_BGR2GRAY)
            gray_new = cv2.cvtColor(new_img, cv2.COLOR_BGR2GRAY)

            score, _ = ssim(gray_old, gray_new, full=True)
            ssim_score = round(float(score), 4)

            abs_diff = cv2.absdiff(gray_old, gray_new)
            _, mask = cv2.threshold(abs_diff, 28, 255, cv2.THRESH_BINARY)
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
            dilated = cv2.dilate(mask, kernel, iterations=2)
            contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            overlay = new_img.copy()
            redline = new_img.copy()
            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                if w * h < 40:
                    continue
                cv2.rectangle(overlay, (x, y), (x + w, y + h), (90, 107, 255), -1)
                cv2.rectangle(redline, (x, y), (x + w, y + h), (60, 75, 255), 2)

            blended = cv2.addWeighted(overlay, 0.18, redline, 0.82, 0)
            os.makedirs(output_dir, exist_ok=True)
            redline_path = os.path.join(output_dir, f"redline_{uuid.uuid4().hex}.png")
            cv2.imwrite(redline_path, blended)

    return ComputedDiff(
        ssim_score=ssim_score,
        redline_image_path=redline_path,
        text_changes=text_changes,
        barcode_changes=barcode_changes,
        layout_changes=layout_changes,
    )
