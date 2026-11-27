"""Deterministic rule validator.

Evaluates RuleDefinition entries against extracted label fields & product master data.
Never invokes AI or eval().
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.services.rules.operators import OPERATOR_REGISTRY
from app.services.rules.rule_store import RuleDefinition


@dataclass
class EvaluationContext:
    extracted_fields: dict[str, Any]
    extracted_text: str
    symbols_detected: list[str]
    master_data: dict[str, Any]
    product_attrs: dict[str, Any]
    market_code: str
    required_languages: list[str]
    label_language_code: str

    def to_operator_ctx(self) -> dict[str, Any]:
        master_all = {**self.master_data, **self.product_attrs}
        return {
            "extracted_fields": self.extracted_fields,
            "extracted_text": self.extracted_text,
            "symbols_detected": self.symbols_detected,
            "master_all": master_all,
            "market_code": self.market_code,
            "required_languages": self.required_languages,
            "label_language_code": self.label_language_code,
        }


@dataclass
class RuleFindingResult:
    rule_id: str
    version: str
    regulation: str
    clause: str
    severity: str
    title: str
    message: str
    fix_hint: str
    evidence: dict[str, Any] = field(default_factory=dict)
    field_name: str | None = None
    detected_by: str = "rules_engine"


SEVERITY_ORDER = {"Critical": 0, "Major": 1, "Minor": 2, "Info": 3}


def rule_applies(rule: RuleDefinition, ctx: EvaluationContext) -> bool:
    applies = rule.applies_to or {}
    if not applies:
        return True

    markets = applies.get("markets")
    if markets and ctx.market_code not in markets:
        return False

    device_classes = applies.get("device_classes")
    if device_classes and ctx.product_attrs.get("device_class") not in device_classes:
        return False

    if "sterile" in applies and bool(ctx.product_attrs.get("sterile")) != bool(applies["sterile"]):
        return False

    if "single_use" in applies and bool(ctx.product_attrs.get("single_use")) != bool(applies["single_use"]):
        return False

    if applies.get("rx_only") is True and not bool(ctx.master_data.get("rx_only")):
        return False

    if applies.get("has_shelf_life") is True and not ctx.product_attrs.get("shelf_life_months"):
        return False

    if applies.get("has_sterilization_method") is True and not ctx.master_data.get("sterilization_method"):
        return False

    if applies.get("requires_authorized_rep") is True and not ctx.master_data.get("authorized_rep"):
        return False

    return True


class RuleValidator:
    """Deterministic validator evaluating declarative rules against label context."""

    def evaluate(
        self,
        rules: list[RuleDefinition],
        ctx: EvaluationContext,
    ) -> list[RuleFindingResult]:
        findings: list[RuleFindingResult] = []
        op_ctx = ctx.to_operator_ctx()

        for rule in sorted(rules, key=lambda r: r.rule_id):
            if not rule.active:
                continue
            if not rule_applies(rule, ctx):
                continue

            check_dict = rule.check.model_dump()
            op_name = check_dict["op"]
            op_fn = OPERATOR_REGISTRY[op_name]
            result = op_fn(check_dict, op_ctx)

            if not result.passed:
                findings.append(
                    RuleFindingResult(
                        rule_id=rule.rule_id,
                        version=rule.version,
                        regulation=rule.regulation,
                        clause=rule.clause,
                        severity=rule.severity,
                        title=rule.title,
                        message=result.message,
                        fix_hint=rule.fix_hint,
                        evidence={
                            **result.evidence,
                            "clause": rule.clause,
                            "regulation": rule.regulation,
                            "fix_hint": rule.fix_hint,
                            "rule_version": rule.version,
                        },
                        field_name=result.field_name,
                        detected_by="rules_engine",
                    )
                )

        findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 99), f.rule_id))
        return findings


rule_validator = RuleValidator()
