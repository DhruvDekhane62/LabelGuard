"""Deterministic template-based fallback when OpenAI API is unavailable or guardrail rejects output."""

from __future__ import annotations

from typing import Any


def build_template_finding_suggestion(
    *,
    rule_id: str,
    clause: str,
    fix_hint: str,
    evidence: dict[str, Any],
    master_data: dict[str, Any],
    product_attrs: dict[str, Any],
    reason: str = "AI unavailable",
) -> dict[str, str]:
    expected = evidence.get("expected") or evidence.get("expected_check_digit")
    extracted = evidence.get("extracted") or evidence.get("actual_check_digit")

    detail = fix_hint.strip()
    if expected is not None and extracted is not None:
        detail = f"{detail} Replace '{extracted}' with '{expected}'."
    elif expected is not None:
        detail = f"{detail} Expected master value: '{expected}'."
    elif "manufacturer_address" in rule_id.lower() or "mfr" in rule_id.lower():
        addr = master_data.get("manufacturer_address")
        if addr:
            detail = f"{detail} Master address: {addr}."

    return {
        "suggestion_text": detail,
        "rationale": (
            f"Deterministic template suggestion derived from rule {rule_id} "
            f"({clause}) and product master data. Nothing changes until a human Reviewer/Admin approves."
        ),
        "confidence_note": f"Suggestion (template, {reason})",
        "model": "deterministic-template-v1",
        "source": "template_fallback",
    }


def build_template_translation_check(
    *,
    source_text: str,
    target_text: str,
    source_lang: str,
    target_lang: str,
    reason: str = "AI unavailable",
) -> dict[str, Any]:
    src_low = source_text.casefold()
    tgt_low = target_text.casefold()

    glossary = [
        ("single use", {"de": ["einmaligen gebrauch", "einmalgebrauch"], "fr": ["usage unique"], "es": ["un solo uso"], "en": ["single use"]}),
        ("sterile", {"de": ["steril"], "fr": ["stérile", "sterile"], "es": ["estéril", "esteril"], "en": ["sterile"]}),
        ("use by", {"de": ["verwendbar bis"], "fr": ["utiliser avant"], "es": ["fecha de caducidad"], "en": ["use by"]}),
        ("do not reuse", {"de": ["nicht wiederverwenden", "einmaligen gebrauch"], "fr": ["ne pas réutiliser", "usage unique"], "es": ["no reutilizar", "un solo uso"], "en": ["do not reuse", "do not re-use"]}),
    ]

    mismatches: list[str] = []
    for key_en, lang_map in glossary:
        if key_en in src_low:
            expected_terms = lang_map.get(target_lang.lower(), [])
            if expected_terms and not any(t in tgt_low for t in expected_terms):
                mismatches.append(f"'{key_en}' missing target-language equivalent ({expected_terms[0]})")

    if not target_text.strip():
        mismatches.append("Target label text is empty.")

    consistent = len(mismatches) == 0
    suggestion_text = (
        f"Key regulated phrases between {source_lang.upper()} and {target_lang.upper()} appear aligned."
        if consistent
        else "Potential translation gaps detected: " + "; ".join(mismatches) + "."
    )

    return {
        "consistent": consistent,
        "suggestion_text": suggestion_text,
        "rationale": "Checked via deterministic multilingual medical-labeling glossary fallback.",
        "confidence_note": f"Suggestion (template, {reason})",
        "missing_or_mismatched_terms": mismatches,
        "model": "deterministic-template-v1",
        "source": "template_fallback",
    }


def build_template_diff_summary(
    *,
    text_changes: list[dict[str, Any]],
    barcode_changes: list[dict[str, Any]],
    layout_changes: list[dict[str, Any]],
    ssim_score: float,
    reason: str = "AI unavailable",
) -> dict[str, str]:
    parts = [f"Visual similarity (SSIM): {ssim_score:.4f}."]
    if text_changes:
        parts.append(f"{len(text_changes)} text change segment(s) detected.")
    if barcode_changes:
        parts.append(f"{len(barcode_changes)} barcode/UDI change(s) detected.")
    if layout_changes:
        parts.append(f"{len(layout_changes)} layout bounding-box shift(s) detected.")
    if not (text_changes or barcode_changes or layout_changes):
        parts.append("No text, barcode, or layout element differences detected.")

    return {
        "suggestion_text": " ".join(parts),
        "rationale": "Deterministic diff summary derived from SSIM, word diff, barcode, and layout outputs.",
        "confidence_note": f"Suggestion (template, {reason})",
        "model": "deterministic-template-v1",
        "source": "template_fallback",
    }
