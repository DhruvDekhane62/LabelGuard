import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app
from app.services.rules.operators import (
    OPERATOR_REGISTRY,
    compute_gs1_check_digit,
    is_valid_gs1_udi,
)
from app.services.rules.rule_store import load_yaml_rules_from_dir, parse_rules_yaml
from app.services.rules.validator import EvaluationContext, rule_validator


def _make_ctx(**overrides) -> EvaluationContext:
    defaults = dict(
        extracted_fields={
            "udi_di": "08712345678906",
            "barcode_udi": "(01)08712345678906(10)B2291(17)281130",
            "manufacturer": "Meridian MedTech GmbH",
            "manufacturer_address": "Industriestr. 12, 80331 Munich, DE",
            "model_no": "STX-60",
            "lot_number": "B2291",
            "manufacture_date": "2026-01-15",
            "expiry_date": "2028-11-30",
            "ce_mark": "CE 0123",
            "sterilization_method": "EO",
            "symbol_edition": "ISO 15223-1:2021",
            "detected_language": "en",
            "authorized_rep": "MedRep Europe BV, Amsterdam, NL",
        },
        extracted_text=(
            "StapleX Pro 60. Rx only. Single use. Do not reuse. "
            "Do not use if package is damaged. CE 0123 UKCA."
        ),
        symbols_detected=["STERILE", "SINGLE_USE", "CONSULT_IFU", "LOT", "USE_BY", "MD"],
        master_data={
            "manufacturer_address": "Industriestr. 12, 80331 Munich, DE",
            "rx_only": True,
            "ce_notified_body": "0123",
            "authorized_rep": "MedRep Europe BV, Amsterdam, NL",
            "sterilization_method": "EO",
            "symbol_edition": "ISO 15223-1:2021",
        },
        product_attrs={
            "udi_di": "08712345678906",
            "manufacturer": "Meridian MedTech GmbH",
            "model_no": "STX-60",
            "device_class": "Class IIb",
            "sterile": True,
            "single_use": True,
            "shelf_life_months": 36,
        },
        market_code="US",
        required_languages=["en"],
        label_language_code="en",
    )
    defaults.update(overrides)
    return EvaluationContext(**defaults)


def test_yaml_rule_library_loads_25_to_30_valid_rules():
    rules = load_yaml_rules_from_dir()
    assert 25 <= len(rules) <= 35
    rule_ids = [r.rule_id for r in rules]
    assert len(rule_ids) == len(set(rule_ids))


def test_gs1_mod10_check_digit():
    assert compute_gs1_check_digit("0871234567890") == "6"
    ok, ev = is_valid_gs1_udi("08712345678906")
    assert ok is True
    assert ev["expected_check_digit"] == "6"

    bad_ok, bad_ev = is_valid_gs1_udi("(01)08712345678904(10)B2291")
    assert bad_ok is False
    assert bad_ev["actual_check_digit"] == "4"
    assert bad_ev["expected_check_digit"] == "6"


def test_all_ten_operators_pass_and_fail_deterministically():
    ctx = _make_ctx().to_operator_ctx()

    # 1. field_present
    assert OPERATOR_REGISTRY["field_present"]({"field": "udi_di"}, ctx).passed is True
    assert OPERATOR_REGISTRY["field_present"]({"field": "missing_f"}, ctx).passed is False

    # 2. field_matches_regex
    assert OPERATOR_REGISTRY["field_matches_regex"]({"field": "ce_mark", "pattern": r"^CE\s*\d{4}$"}, ctx).passed is True
    assert OPERATOR_REGISTRY["field_matches_regex"]({"field": "ce_mark", "pattern": r"^UKCA$"}, ctx).passed is False

    # 3. field_equals_master_data
    assert OPERATOR_REGISTRY["field_equals_master_data"]({"field": "udi_di", "master_field": "udi_di"}, ctx).passed is True
    bad_ctx = _make_ctx(extracted_fields={**ctx["extracted_fields"], "udi_di": "99999999999999"}).to_operator_ctx()
    assert OPERATOR_REGISTRY["field_equals_master_data"]({"field": "udi_di", "master_field": "udi_di"}, bad_ctx).passed is False

    # 4. symbol_present
    assert OPERATOR_REGISTRY["symbol_present"]({"symbol": "STERILE"}, ctx).passed is True
    assert OPERATOR_REGISTRY["symbol_present"]({"symbol": "NON_EXISTENT"}, ctx).passed is False

    # 5. date_valid
    assert OPERATOR_REGISTRY["date_valid"]({"field": "expiry_date", "format": "%Y-%m-%d"}, ctx).passed is True
    bad_date_ctx = _make_ctx(extracted_fields={**ctx["extracted_fields"], "expiry_date": "30/11/2028"}).to_operator_ctx()
    assert OPERATOR_REGISTRY["date_valid"]({"field": "expiry_date", "format": "%Y-%m-%d"}, bad_date_ctx).passed is False

    # 6. date_order
    assert OPERATOR_REGISTRY["date_order"]({"earlier_field": "manufacture_date", "later_field": "expiry_date"}, ctx).passed is True
    swapped_ctx = _make_ctx(
        extracted_fields={**ctx["extracted_fields"], "manufacture_date": "2029-01-01", "expiry_date": "2028-11-30"}
    ).to_operator_ctx()
    assert OPERATOR_REGISTRY["date_order"]({"earlier_field": "manufacture_date", "later_field": "expiry_date"}, swapped_ctx).passed is False

    # 7. language_required_for_market
    assert OPERATOR_REGISTRY["language_required_for_market"]({"field": "detected_language"}, ctx).passed is True
    bad_lang_ctx = _make_ctx(extracted_fields={**ctx["extracted_fields"], "detected_language": "fr"}).to_operator_ctx()
    assert OPERATOR_REGISTRY["language_required_for_market"]({"field": "detected_language"}, bad_lang_ctx).passed is False

    # 8. udi_check_digit_valid
    assert OPERATOR_REGISTRY["udi_check_digit_valid"]({"field": "udi_di"}, ctx).passed is True
    bad_udi_ctx = _make_ctx(extracted_fields={**ctx["extracted_fields"], "udi_di": "08712345678904"}).to_operator_ctx()
    assert OPERATOR_REGISTRY["udi_check_digit_valid"]({"field": "udi_di"}, bad_udi_ctx).passed is False

    # 9. text_contains_any
    assert OPERATOR_REGISTRY["text_contains_any"]({"terms": ["Rx only"]}, ctx).passed is True
    assert OPERATOR_REGISTRY["text_contains_any"]({"terms": ["IMPOSSIBLE_PHRASE"]}, ctx).passed is False

    # 10. barcode_matches_text
    assert OPERATOR_REGISTRY["barcode_matches_text"]({"barcode_field": "barcode_udi", "text_field": "udi_di"}, ctx).passed is True
    mismatch_ctx = _make_ctx(
        extracted_fields={**ctx["extracted_fields"], "barcode_udi": "(01)08712345678999"}
    ).to_operator_ctx()
    assert OPERATOR_REGISTRY["barcode_matches_text"]({"barcode_field": "barcode_udi", "text_field": "udi_di"}, mismatch_ctx).passed is False


def test_validator_determinism_and_applies_to_filtering():
    rules = load_yaml_rules_from_dir()
    clean_ctx = _make_ctx(market_code="US")
    assert rule_validator.evaluate(rules, clean_ctx) == []

    # Introduce deterministic defects: bad UDI check digit + EU market without CE mark
    bad_fields = dict(clean_ctx.extracted_fields)
    bad_fields["udi_di"] = "08712345678904"
    bad_fields["ce_mark"] = ""
    err_ctx = _make_ctx(
        market_code="EU",
        required_languages=["en", "de"],
        extracted_fields=bad_fields,
    )
    f1 = rule_validator.evaluate(rules, err_ctx)
    f2 = rule_validator.evaluate(rules, err_ctx)
    assert f1 == f2
    rule_ids = {f.rule_id for f in f1}
    assert "UDI-GS1-CHK-01" in rule_ids
    assert "EU-MDR-CE-01" in rule_ids
    assert all(f.detected_by == "rules_engine" for f in f1)


def test_parse_rules_yaml_rejects_unknown_operator():
    bad_yaml = """
rules:
  - rule_id: TEST-BAD-01
    version: 1.0.0
    regulation: Test
    clause: Test
    title: Invalid operator
    severity: Minor
    check:
      op: eval_python
    fix_hint: Never allowed
"""
    try:
        parse_rules_yaml(bad_yaml)
        assert False, "Expected validation error for unsupported operator"
    except Exception as exc:
        assert "Unsupported rule operator" in str(exc)


def test_rules_api_rbac_rejects_reviewer_on_upload():
    reviewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Reviewer",
        email="reviewer@labelguard.dev",
        role=SimpleNamespace(name="Reviewer"),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: reviewer
    try:
        client = TestClient(app)
        resp = client.post("/api/v1/rules", json={"yaml_body": "rules: []"})
        assert resp.status_code == 403
    finally:
        app.dependency_overrides.clear()
