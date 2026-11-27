"""Programmatic synthetic medical-device label artwork & ground-truth generator."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFont

from app.services.extraction.symbol_detector import render_symbol_icon


@dataclass
class SyntheticLabelSpec:
    slug: str
    product_udi: str
    market_code: str
    language_code: str
    label_type: str
    version_no: str
    target_state: str
    # Fields printed on the synthetic label
    printed_udi: str
    barcode_udi: str
    manufacturer: str
    manufacturer_address: str | None
    model_no: str
    lot_number: str | None
    manufacture_date: str
    expiry_date: str
    ce_mark: str | None
    authorized_rep: str | None
    sterilization_method: str | None
    symbol_edition: str
    rx_only_text: bool
    single_use_text: bool
    package_damaged_text: bool
    ukca_text: bool
    symbols: list[str] = field(default_factory=list)
    expected_rule_ids: list[str] = field(default_factory=list)
    defect_summary: str = "Clean passing label"


def _make_barcode_image(payload: str) -> Image.Image:
    code128_cls = barcode.get_barcode_class("code128")
    # Clean payload characters safe for Code128
    clean = payload.replace("(", "").replace(")", "")
    bc = code128_cls(clean, writer=ImageWriter())
    img = bc.render({"module_width": 0.25, "module_height": 9.0, "quiet_zone": 2.0, "font_size": 7, "text_distance": 3.0})
    return img.convert("RGB")


def generate_label_png(spec: SyntheticLabelSpec, product_name: str, output_dir: str) -> tuple[str, str, dict[str, Any], list[dict[str, Any]]]:
    """Render a crisp 800x1040 synthetic label PNG and return (path, extracted_text, extracted_fields, elements)."""
    os.makedirs(output_dir, exist_ok=True)
    w, h = 800, 1040
    img = Image.new("RGB", (w, h), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    # Outer border & header band
    draw.rectangle([16, 16, w - 16, h - 16], outline=(20, 45, 55), width=3)
    draw.rectangle([16, 16, w - 16, 110], fill=(11, 53, 64))
    draw.text((36, 40), f"{product_name}", fill=(230, 244, 241), font=font)
    draw.text((36, 68), f"Synthetic Label ({spec.market_code} / {spec.language_code.upper()}) · v{spec.version_no} · {spec.label_type}", fill=(74, 222, 154), font=font)

    elements: list[dict[str, Any]] = []
    lines: list[str] = [product_name]

    # Manufacturer block
    y = 135
    draw.rectangle([32, y - 6, 480, y + 66], outline=(180, 195, 200), width=1)
    mfr_line = f"Manufacturer: {spec.manufacturer}"
    draw.text((42, y + 4), mfr_line, fill=(20, 20, 20), font=font)
    lines.append(mfr_line)
    if spec.manufacturer_address:
        draw.text((42, y + 24), spec.manufacturer_address, fill=(40, 40, 40), font=font)
        lines.append(spec.manufacturer_address)
    if spec.authorized_rep:
        rep_line = f"EC REP: {spec.authorized_rep}"
        draw.text((42, y + 44), rep_line, fill=(40, 40, 40), font=font)
        lines.append(rep_line)
    elements.append(
        {
            "element_type": "address",
            "field_name": "manufacturer_address",
            "value": spec.manufacturer_address or spec.manufacturer,
            "bbox": {"x": 32, "y": y - 6, "w": 448, "h": 72},
            "confidence": 0.96,
            "source_field_ref": "manufacturer_address",
        }
    )

    # REF / LOT / CE / Rx block
    y = 225
    ref_line = f"REF: {spec.model_no}"
    draw.text((36, y), ref_line, fill=(20, 20, 20), font=font)
    lines.append(ref_line)
    elements.append(
        {
            "element_type": "text",
            "field_name": "model_no",
            "value": spec.model_no,
            "bbox": {"x": 32, "y": y - 6, "w": 220, "h": 28},
            "confidence": 0.97,
            "source_field_ref": "model_no",
        }
    )

    if spec.lot_number:
        lot_line = f"LOT: {spec.lot_number}"
        draw.text((280, y), lot_line, fill=(20, 20, 20), font=font)
        lines.append(lot_line)

    if spec.ce_mark:
        draw.text((540, y), spec.ce_mark, fill=(11, 53, 64), font=font)
        lines.append(spec.ce_mark)
        elements.append(
            {
                "element_type": "text",
                "field_name": "ce_mark",
                "value": spec.ce_mark,
                "bbox": {"x": 532, "y": y - 6, "w": 110, "h": 28},
                "confidence": 0.95,
                "source_field_ref": "ce_notified_body",
            }
        )
    if spec.ukca_text:
        draw.text((660, y), "UKCA", fill=(11, 53, 64), font=font)
        lines.append("UKCA")

    # Warnings block
    y = 285
    draw.rectangle([32, y - 8, w - 32, y + 95], outline=(180, 195, 200), width=1)
    wy = y + 4
    warn_parts: list[str] = []
    if spec.rx_only_text:
        draw.text((42, wy), "Rx only", fill=(180, 30, 30), font=font)
        warn_parts.append("Rx only")
        lines.append("Rx only")
        wy += 22
    if spec.single_use_text:
        msg_su = (
            "Nur zum einmaligen Gebrauch."
            if spec.language_code == "de"
            else "Usage unique. Ne pas reutiliser."
            if spec.language_code == "fr"
            else "Un solo uso."
            if spec.language_code == "es"
            else "Single use. Do not reuse."
        )
        draw.text((42, wy), msg_su, fill=(20, 20, 20), font=font)
        warn_parts.append(msg_su)
        lines.append(msg_su)
        wy += 22
    if spec.package_damaged_text:
        msg_pkg = "Do not use if package is damaged."
        draw.text((42, wy), msg_pkg, fill=(20, 20, 20), font=font)
        warn_parts.append(msg_pkg)
        lines.append(msg_pkg)
        wy += 22
    if spec.sterilization_method:
        st_txt = f"STERILE {spec.sterilization_method}"
        draw.text((42, wy), st_txt, fill=(11, 53, 64), font=font)
        lines.append(st_txt)
    elements.append(
        {
            "element_type": "warning",
            "field_name": "warnings",
            "value": " | ".join(warn_parts) if warn_parts else "(none)",
            "bbox": {"x": 32, "y": y - 8, "w": w - 64, "h": 103},
            "confidence": 0.94,
            "source_field_ref": "single_use",
        }
    )

    # Dates block
    y = 415
    mfg_line = f"MFG: {spec.manufacture_date}"
    exp_line = f"Use by: {spec.expiry_date}"
    draw.text((36, y), mfg_line, fill=(20, 20, 20), font=font)
    draw.text((280, y), exp_line, fill=(20, 20, 20), font=font)
    draw.text((540, y), spec.symbol_edition, fill=(80, 90, 95), font=font)
    lines.extend([mfg_line, exp_line, spec.symbol_edition])
    elements.append(
        {
            "element_type": "date",
            "field_name": "expiry_date",
            "value": spec.expiry_date,
            "bbox": {"x": 270, "y": y - 6, "w": 220, "h": 28},
            "confidence": 0.95,
            "source_field_ref": "shelf_life_months",
        }
    )

    # ISO 15223-1 Symbols strip
    y = 480
    sx = 36
    for sym in spec.symbols:
        icon_arr = render_symbol_icon(sym, size=48)
        icon_pil = Image.fromarray(icon_arr).convert("RGB")
        img.paste(icon_pil, (sx, y))
        elements.append(
            {
                "element_type": "symbol",
                "field_name": f"symbol_{sym.lower()}",
                "value": f"{sym} (detected)",
                "bbox": {"x": sx, "y": y, "w": 48, "h": 48},
                "confidence": 0.98,
                "source_field_ref": "sterile" if sym == "STERILE" else "single_use" if sym == "SINGLE_USE" else None,
            }
        )
        sx += 72

    # Barcode + HRI UDI block
    y = 600
    try:
        bc_img = _make_barcode_image(spec.barcode_udi)
        bc_img = bc_img.resize((460, 140))
        img.paste(bc_img, (36, y))
    except Exception:
        draw.rectangle([36, y, 496, y + 140], outline=(20, 20, 20), width=2)
    hri_text = f"(01){spec.printed_udi}(10){spec.lot_number or 'NONE'}"
    draw.text((36, y + 152), hri_text, fill=(10, 10, 10), font=font)
    lines.append(hri_text)

    elements.append(
        {
            "element_type": "barcode",
            "field_name": "barcode_udi",
            "value": spec.barcode_udi,
            "bbox": {"x": 36, "y": y, "w": 460, "h": 140},
            "confidence": 0.99,
            "source_field_ref": "udi_di",
        }
    )
    elements.append(
        {
            "element_type": "udi",
            "field_name": "udi_di",
            "value": spec.printed_udi,
            "bbox": {"x": 36, "y": y + 148, "w": 460, "h": 26},
            "confidence": 0.97,
            "source_field_ref": "udi_di",
        }
    )

    out_path = str(Path(output_dir) / f"{spec.slug}.png")
    img.save(out_path)

    extracted_text = "\n".join(lines)
    extracted_fields: dict[str, Any] = {
        "udi_di": spec.printed_udi,
        "barcode_udi": spec.barcode_udi,
        "manufacturer": spec.manufacturer,
        "manufacturer_address": spec.manufacturer_address or "",
        "model_no": spec.model_no,
        "lot_number": spec.lot_number or "",
        "manufacture_date": spec.manufacture_date,
        "expiry_date": spec.expiry_date,
        "ce_mark": spec.ce_mark or ("UKCA" if spec.ukca_text else ""),
        "authorized_rep": spec.authorized_rep or "",
        "sterilization_method": spec.sterilization_method or "",
        "symbol_edition": spec.symbol_edition,
        "detected_language": spec.language_code,
        "symbols_detected": list(spec.symbols),
    }
    return out_path, extracted_text, extracted_fields, elements
