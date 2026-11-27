"""Pydantic validation and anti-hallucination guardrails for bounded AI Assist."""

from __future__ import annotations

import re
from typing import List

from pydantic import BaseModel, Field


class AISuggestionPayload(BaseModel):
    suggestion_text: str = Field(..., min_length=5, max_length=2000)
    rationale: str = Field(..., min_length=5, max_length=2000)
    confidence_note: str = Field(default="Suggestion: nothing changes until a person approves.", max_length=255)
    referenced_rule_ids: List[str] = Field(default_factory=list)
    referenced_clauses: List[str] = Field(default_factory=list)


class TranslationCheckPayload(BaseModel):
    consistent: bool
    suggestion_text: str = Field(..., min_length=5, max_length=2000)
    rationale: str = Field(..., min_length=5, max_length=2000)
    missing_or_mismatched_terms: List[str] = Field(default_factory=list)
    confidence_note: str = Field(default="Suggestion: nothing changes until a person approves.", max_length=255)


RULE_ID_PATTERN = re.compile(r"\b[A-Z]{2,}(?:-[A-Z0-9.]+)+-\d{2}\b")
CLAUSE_PATTERN = re.compile(
    r"(?:21\s*CFR\s*\d+(?:\.\d+)?(?:\([a-z0-9]+\))*|EU\s*MDR\s*2017/745|Annex\s*[IVX]+(?:,\s*Chapter\s*[IVX]+)?(?:,\s*\d+(?:\.\d+)*)?|ISO\s*15223-1(?::\d{4})?)",
    re.IGNORECASE,
)


def validate_ai_finding_output(
    raw_json_or_dict: str | dict,
    *,
    allowed_rule_id: str,
    allowed_clause: str,
) -> AISuggestionPayload:
    """Validate structured JSON output and reject any unprovided rule IDs or clauses."""
    if isinstance(raw_json_or_dict, str):
        parsed = AISuggestionPayload.model_validate_json(raw_json_or_dict)
    else:
        parsed = AISuggestionPayload.model_validate(raw_json_or_dict)

    allowed_rule_upper = allowed_rule_id.strip().upper()
    allowed_clause_low = allowed_clause.strip().lower()

    # Check explicit referenced_rule_ids list
    for rid in parsed.referenced_rule_ids:
        if rid.strip().upper() != allowed_rule_upper:
            raise ValueError(f"AI cited unknown rule ID '{rid}' (only '{allowed_rule_id}' allowed)")

    # Scan free-text fields for fabricated Rule IDs
    combined_text = f"{parsed.suggestion_text}\n{parsed.rationale}"
    for found_rid in RULE_ID_PATTERN.findall(combined_text):
        if found_rid.upper() != allowed_rule_upper:
            raise ValueError(f"AI text cited unknown rule ID '{found_rid}' (only '{allowed_rule_id}' allowed)")

    # Check explicit referenced_clauses and free-text clause citations
    for cl in parsed.referenced_clauses:
        cl_low = cl.strip().lower()
        if cl_low and cl_low not in allowed_clause_low and allowed_clause_low not in cl_low:
            raise ValueError(f"AI cited unprovided clause '{cl}'")

    for found_clause in CLAUSE_PATTERN.findall(combined_text):
        fc_low = found_clause.strip().lower()
        if fc_low not in allowed_clause_low:
            raise ValueError(f"AI text cited unprovided regulation clause '{found_clause}'")

    return parsed
