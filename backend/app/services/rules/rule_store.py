"""Versioned YAML RuleStore with Pydantic validation, Postgres sync, and Redis caching."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.redis_client import get_redis
from app.models.compliance import RegulationRule
from app.services.rules.operators import OPERATOR_REGISTRY

logger = logging.getLogger(__name__)

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"
REDIS_ACTIVE_RULES_KEY = "labelguard:rules:active:v1"
REDIS_RULES_TTL = 300


class RuleCheckSchema(BaseModel):
    op: str
    model_config = {"extra": "allow"}

    @field_validator("op")
    @classmethod
    def check_op_supported(cls, v: str) -> str:
        if v not in OPERATOR_REGISTRY:
            raise ValueError(f"Unsupported rule operator '{v}'. Allowed: {sorted(OPERATOR_REGISTRY)}")
        return v


class RuleDefinition(BaseModel):
    rule_id: str = Field(..., min_length=3, max_length=80)
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    regulation: str = Field(..., min_length=2, max_length=120)
    clause: str = Field(..., min_length=2, max_length=255)
    title: str = Field(..., min_length=3, max_length=255)
    severity: Literal["Critical", "Major", "Minor", "Info"]
    description: str = ""
    applies_to: dict[str, Any] = Field(default_factory=dict)
    check: RuleCheckSchema
    fix_hint: str = Field(..., min_length=3)
    active: bool = True


class RuleFileSchema(BaseModel):
    rules: list[RuleDefinition]


def load_yaml_rules_from_dir(rules_dir: Path = RULES_DIR) -> list[RuleDefinition]:
    loaded: list[RuleDefinition] = []
    if not rules_dir.exists():
        return loaded
    for yaml_path in sorted(rules_dir.glob("*.yaml")):
        raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
        parsed = RuleFileSchema.model_validate(raw)
        loaded.extend(parsed.rules)
    return loaded


def parse_rules_yaml(yaml_text: str) -> list[RuleDefinition]:
    raw = yaml.safe_load(yaml_text)
    if isinstance(raw, list):
        raw = {"rules": raw}
    elif isinstance(raw, dict) and "rule_id" in raw and "rules" not in raw:
        raw = {"rules": [raw]}
    elif not isinstance(raw, dict):
        raise ValueError("YAML must contain a 'rules' list or a single rule mapping.")
    parsed = RuleFileSchema.model_validate(raw)
    return parsed.rules


class RuleStore:
    """Loads, validates, versions, and caches rules in PostgreSQL and Redis."""

    def invalidate_cache(self) -> None:
        try:
            get_redis().delete(REDIS_ACTIVE_RULES_KEY)
        except Exception as exc:
            logger.debug("Redis cache invalidation skipped: %s", exc)

    def sync_directory_to_db(self, db: Session, rules_dir: Path = RULES_DIR) -> int:
        defs = load_yaml_rules_from_dir(rules_dir)
        count = 0
        for rdef in defs:
            self.upsert_rule_definition(db, rdef, preserve_active=True)
            count += 1
        db.commit()
        self.invalidate_cache()
        return count

    def upsert_rule_definition(
        self,
        db: Session,
        rdef: RuleDefinition,
        preserve_active: bool = False,
    ) -> RegulationRule:
        existing = db.scalar(select(RegulationRule).where(RegulationRule.rule_id == rdef.rule_id))
        rule_dict = rdef.model_dump()

        if existing:
            prev_raw = yaml.safe_load(existing.yaml_body) or {}
            history = list(prev_raw.get("previous_versions", []))
            if existing.version != rdef.version:
                snapshot = {k: v for k, v in prev_raw.items() if k != "previous_versions"}
                if snapshot:
                    history.append(snapshot)
            rule_dict["previous_versions"] = history
            existing.version = rdef.version
            existing.regulation = rdef.regulation
            existing.clause = rdef.clause
            existing.severity = rdef.severity
            existing.title = rdef.title
            existing.description = rdef.description or rdef.fix_hint
            existing.yaml_body = yaml.safe_dump(rule_dict, sort_keys=False)
            if not preserve_active:
                existing.active = rdef.active
            return existing

        row = RegulationRule(
            rule_id=rdef.rule_id,
            version=rdef.version,
            regulation=rdef.regulation,
            clause=rdef.clause,
            severity=rdef.severity,
            title=rdef.title,
            description=rdef.description or rdef.fix_hint,
            yaml_body=yaml.safe_dump(rule_dict, sort_keys=False),
            active=rdef.active,
        )
        db.add(row)
        return row

    def get_active_rule_definitions(self, db: Session) -> list[RuleDefinition]:
        try:
            cached = get_redis().get(REDIS_ACTIVE_RULES_KEY)
            if cached:
                items = json.loads(cached)
                return [RuleDefinition.model_validate(item) for item in items]
        except Exception as exc:
            logger.debug("Redis read skipped: %s", exc)

        rows = db.scalars(
            select(RegulationRule)
            .where(RegulationRule.active.is_(True))
            .order_by(RegulationRule.rule_id)
        ).all()

        defs: list[RuleDefinition] = []
        for row in rows:
            parsed = yaml.safe_load(row.yaml_body) or {}
            parsed.pop("previous_versions", None)
            parsed["active"] = row.active
            defs.append(RuleDefinition.model_validate(parsed))

        try:
            get_redis().setex(
                REDIS_ACTIVE_RULES_KEY,
                REDIS_RULES_TTL,
                json.dumps([d.model_dump() for d in defs]),
            )
        except Exception as exc:
            logger.debug("Redis write skipped: %s", exc)

        return defs


rule_store = RuleStore()
