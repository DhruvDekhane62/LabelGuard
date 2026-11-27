import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app
from app.services.ai_assist.chain import (
    generate_diff_summary,
    generate_finding_suggestion,
    generate_translation_check,
)
from app.services.ai_assist.guardrails import validate_ai_finding_output


def test_ai_guardrails_rejects_unknown_rule_id_and_unprovided_clause():
    # Valid structured JSON citing only allowed rule_id and clause passes
    valid_payload = {
        "suggestion_text": "Update UDI-DI check digit from 6 to 4 per GS1 General Specifications.",
        "rationale": "Rule UDI-GS1-CHK-01 detected check digit mismatch.",
        "confidence_note": "Suggestion: nothing changes until a person approves.",
        "referenced_rule_ids": ["UDI-GS1-CHK-01"],
        "referenced_clauses": ["GS1 General Specifications, mod-10 check digit"],
    }
    parsed = validate_ai_finding_output(
        valid_payload,
        allowed_rule_id="UDI-GS1-CHK-01",
        allowed_clause="GS1 General Specifications, mod-10 check digit",
    )
    assert parsed.suggestion_text.startswith("Update UDI-DI")

    # Unknown rule ID in referenced_rule_ids -> rejected
    bad_rule_id = {**valid_payload, "referenced_rule_ids": ["FDA-999-FAKE-99"]}
    with pytest.raises(ValueError, match="unknown rule ID"):
        validate_ai_finding_output(
            bad_rule_id,
            allowed_rule_id="UDI-GS1-CHK-01",
            allowed_clause="GS1 General Specifications, mod-10 check digit",
        )

    # Hallucinated clause inside suggestion_text -> rejected
    bad_clause_text = {
        **valid_payload,
        "suggestion_text": "Per 21 CFR 801.999, change the label immediately.",
    }
    with pytest.raises(ValueError, match="unprovided regulation clause"):
        validate_ai_finding_output(
            bad_clause_text,
            allowed_rule_id="UDI-GS1-CHK-01",
            allowed_clause="GS1 General Specifications, mod-10 check digit",
        )


def test_ai_fallback_mode_without_api_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()

    res = generate_finding_suggestion(
        rule_id="UDI-GS1-CHK-01",
        clause="GS1 General Specifications, mod-10 check digit",
        fix_hint="Recalculate the GTIN check digit.",
        evidence={"extracted": "4", "expected": "6"},
        element_value="08712345678904",
        master_data={"manufacturer_address": "Munich, DE"},
        product_attrs={"udi_di": "08712345678906"},
    )
    assert res["source"] == "template_fallback"
    assert "template" in res["confidence_note"].lower()
    assert "6" in res["suggestion_text"]

    tr = generate_translation_check(
        source_text="Single use. Sterile.",
        target_text="Steril.",
        source_lang="en",
        target_lang="de",
    )
    assert tr["source"] == "template_fallback"
    assert tr["consistent"] is False

    ds = generate_diff_summary(
        text_changes=[{"type": "replace", "old": "a", "new": "b"}],
        barcode_changes=[],
        layout_changes=[],
        ssim_score=0.92,
    )
    assert ds["source"] == "template_fallback"
    assert "0.9200" in ds["suggestion_text"]


def test_ai_suggestion_patch_rejects_viewer():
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
        resp = client.patch(
            f"/api/v1/ai/suggestions/{uuid.uuid4()}",
            json={"status": "Accepted"},
        )
        assert resp.status_code == 403
    finally:
        app.dependency_overrides.clear()
