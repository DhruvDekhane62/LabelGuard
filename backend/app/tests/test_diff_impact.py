import os
import uuid
from types import SimpleNamespace

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app
from app.services.diff.artwork_diff import compute_artwork_diff
from app.services.impact.impact_graph import build_impact_graph_and_affected


def test_artwork_diff_computes_ssim_redline_and_all_change_types(tmp_path):
    old_img = np.full((300, 400, 3), 255, dtype=np.uint8)
    cv2.putText(old_img, "StapleX Pro v1.0", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2)
    cv2.rectangle(old_img, (20, 200), (180, 250), (0, 0, 0), 2)

    new_img = old_img.copy()
    cv2.putText(new_img, "CE 0123", (220, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2)

    old_p = str(tmp_path / "v1.png")
    new_p = str(tmp_path / "v2.png")
    cv2.imwrite(old_p, old_img)
    cv2.imwrite(new_p, new_img)

    res = compute_artwork_diff(
        old_image_path=old_p,
        new_image_path=new_p,
        old_text="StapleX Pro v1.0 Use by 30/11/2028",
        new_text="StapleX Pro v1.1 Use by 2028-11-30 CE 0123",
        old_fields={"barcode_udi": "(01)08712345678904"},
        new_fields={"barcode_udi": "(01)08712345678906"},
        old_elements=[{"element_type": "barcode", "field_name": "barcode_udi", "bbox": {"x": 20, "y": 200, "w": 160, "h": 50}}],
        new_elements=[{"element_type": "barcode", "field_name": "barcode_udi", "bbox": {"x": 20, "y": 215, "w": 160, "h": 50}}],
        output_dir=str(tmp_path / "out"),
    )

    assert 0.0 < res.ssim_score < 1.0
    assert res.redline_image_path and os.path.exists(res.redline_image_path)
    assert len(res.text_changes) >= 1
    assert any(c["field"] == "barcode_udi" for c in res.barcode_changes)
    assert any(c["change"] == "moved_or_resized" for c in res.layout_changes)


def test_impact_graph_finds_affected_labels_markets_and_languages():
    product = {
        "id": "p1",
        "name": "StapleX Pro 60",
        "model_no": "STX-60",
        "udi_di": "08712345678906",
    }
    labels = [
        {
            "id": "l1",
            "label_type": "unit_carton",
            "market_code": "US",
            "market_name": "United States",
            "language_code": "en",
            "language_name": "English",
            "versions": [
                {
                    "id": "lv1",
                    "version_no": "1.0",
                    "state": "Released",
                    "elements": [{"field_name": "manufacturer_address", "source_field_ref": "manufacturer"}],
                }
            ],
        },
        {
            "id": "l2",
            "label_type": "pouch",
            "market_code": "EU",
            "market_name": "European Union",
            "language_code": "de",
            "language_name": "German",
            "versions": [
                {
                    "id": "lv2",
                    "version_no": "1.1",
                    "state": "Review",
                    "elements": [{"field_name": "manufacturer_address", "source_field_ref": "manufacturer"}],
                }
            ],
        },
    ]

    out = build_impact_graph_and_affected(product, labels, "manufacturer_address")
    assert len(out["affected"]) == 2
    markets = {item["market_code"] for item in out["affected"]}
    assert markets == {"US", "EU"}
    assert len(out["graph"]["nodes"]) >= 6
    assert len(out["graph"]["edges"]) >= 6


def test_diff_and_impact_rbac_rejects_viewer():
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
        assert client.post("/api/v1/diff", json={"old_version_id": str(uuid.uuid4()), "new_version_id": str(uuid.uuid4())}).status_code == 403
        assert client.post("/api/v1/impact", json={"product_id": str(uuid.uuid4()), "changed_field": "udi_di"}).status_code == 403
    finally:
        app.dependency_overrides.clear()
