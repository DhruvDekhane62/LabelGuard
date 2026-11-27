import uuid
from types import SimpleNamespace

import cv2
import fitz
import numpy as np
from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app
from app.services.extraction.ocr import OcrToken, extract_structured_fields
from app.services.extraction.pipeline import set_job_status
from app.services.extraction.symbol_detector import detect_symbols, render_symbol_icon
from app.services.extraction.udi_parser import parse_gs1_ai
from app.services.ingestion.pdf_renderer import render_label_to_image


def test_gs1_ai_parser_parenthesized_and_raw():
    p1 = parse_gs1_ai("(01)08712345678906(17)281130(10)B2291(21)SN9001")
    assert p1.gtin == "08712345678906"
    assert p1.expiry_date == "2028-11-30"
    assert p1.lot_number == "B2291"
    assert p1.serial_number == "SN9001"

    p2 = parse_gs1_ai("]C10108712345678906112601151728113010LOT77")
    assert p2.gtin == "08712345678906"
    assert p2.manufacture_date == "2026-01-15"
    assert p2.expiry_date == "2028-11-30"
    assert p2.lot_number == "LOT77"


def test_symbol_template_matching_detects_stamped_symbols(tmp_path):
    canvas = np.full((300, 500), 255, dtype=np.uint8)
    for idx, sym in enumerate(["STERILE", "SINGLE_USE", "LOT", "MD"]):
        icon = render_symbol_icon(sym, size=44)
        x = 30 + idx * 90
        y = 100
        canvas[y : y + 44, x : x + 44] = icon

    img_path = str(tmp_path / "symbols_test.png")
    cv2.imwrite(img_path, canvas)

    detected = detect_symbols(img_path)
    names = {d["symbol"] for d in detected}
    assert {"STERILE", "SINGLE_USE", "LOT", "MD"}.issubset(names)
    for d in detected:
        if d["symbol"] in {"STERILE", "SINGLE_USE", "LOT", "MD"}:
            assert d["confidence"] >= 0.9
            assert d["needs_human_check"] is False


def test_structured_field_extraction_and_language_detection():
    sample_text = (
        "StapleX Pro 60\n"
        "Manufacturer: Meridian MedTech GmbH\n"
        "Industriestr. 12, 80331 Munich, DE\n"
        "REF: STX-60  LOT: B2291  SN: 8821\n"
        "MFG: 2026-01-15  Use by: 2028-11-30\n"
        "STERILE EO  CE 0123  ISO 15223-1:2021\n"
        "Rx only. Single use. Do not reuse.\n"
        "(01)08712345678906(10)B2291(17)281130"
    )
    tokens = [OcrToken(text="08712345678906", conf=0.95, bbox={"x": 20, "y": 400, "w": 180, "h": 20})]
    barcodes = [
        {
            "symbology": "CODE128",
            "raw": "(01)08712345678906(10)B2291(17)281130",
            "bbox": {"x": 20, "y": 350, "w": 220, "h": 50},
            "gs1": {"gtin": "08712345678906", "lot_number": "B2291", "expiry_date": "2028-11-30"},
        }
    ]
    symbols = [{"symbol": "STERILE", "confidence": 0.98, "needs_human_check": False, "bbox": {"x": 280, "y": 400, "w": 44, "h": 44}}]

    fields, elements = extract_structured_fields(sample_text, tokens, barcodes, symbols)
    assert fields["udi_di"] == "08712345678906"
    assert fields["manufacturer"] == "Meridian MedTech GmbH"
    assert fields["manufacturer_address"] == "Industriestr. 12, 80331 Munich, DE"
    assert fields["model_no"] == "STX-60"
    assert fields["lot_number"] == "B2291"
    assert fields["manufacture_date"] == "2026-01-15"
    assert fields["expiry_date"] == "2028-11-30"
    assert fields["ce_mark"] == "CE 0123"
    assert fields["sterilization_method"] == "EO"
    assert fields["symbol_edition"] == "ISO 15223-1:2021"
    assert fields["detected_language"] == "en"
    assert any(el["source_field_ref"] == "udi_di" for el in elements)


def test_pdf_renderer_renders_300dpi_png(tmp_path):
    pdf_path = tmp_path / "sample_label.pdf"
    doc = fitz.open()
    page = doc.new_page(width=288, height=360)  # 4x5 inches
    page.insert_text((24, 48), "StapleX Pro 60 (01)08712345678906")
    doc.save(str(pdf_path))
    doc.close()

    rendered = render_label_to_image(str(pdf_path), str(tmp_path / "out"), dpi=300)
    assert rendered.endswith(".png")
    img = cv2.imread(rendered)
    assert img is not None
    # 4 inches * 300 dpi = 1200 px wide
    assert img.shape[1] >= 1150


def test_job_status_endpoint_and_rbac():
    viewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Viewer",
        email="viewer@labelguard.dev",
        role=SimpleNamespace(name="Viewer"),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: viewer
    try:
        client = TestClient(app)
        jid = str(uuid.uuid4())
        set_job_status(jid, {"job_id": jid, "status": "completed"})

        r_get = client.get(f"/api/v1/jobs/{jid}")
        assert r_get.status_code == 200
        assert r_get.json()["status"] == "completed"

        r_post = client.post(f"/api/v1/label-versions/{uuid.uuid4()}/extract")
        assert r_post.status_code == 403
    finally:
        app.dependency_overrides.clear()
