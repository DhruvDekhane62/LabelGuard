"""LangChain + OpenAI bounded AI Assist chain with Redis caching, rate limiting, and fallback."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.redis_client import get_redis
from app.services.ai_assist.fallback import (
    build_template_diff_summary,
    build_template_finding_suggestion,
    build_template_translation_check,
)
from app.services.ai_assist.guardrails import (
    AISuggestionPayload,
    TranslationCheckPayload,
    validate_ai_finding_output,
)
from app.services.ai_assist.prompts import (
    DIFF_SUMMARY_PROMPT,
    FINDING_SUGGESTION_PROMPT,
    TRANSLATION_CHECK_PROMPT,
)

logger = logging.getLogger(__name__)

AI_CACHE_TTL = 1800
AI_RATE_LIMIT_PER_MIN = 30
_LOCAL_RATE_BUCKET: dict[str, int] = {}


class DiffSummaryPayload(BaseModel):
    suggestion_text: str = Field(..., min_length=5, max_length=2000)
    rationale: str = Field(..., min_length=5, max_length=2000)
    confidence_note: str = Field(default="Suggestion: nothing changes until a person approves.", max_length=255)


def check_ai_rate_limit(actor_key: str, limit: int = AI_RATE_LIMIT_PER_MIN) -> bool:
    """Return True if under rate limit; False if exceeded."""
    redis_key = f"labelguard:ai:rl:{actor_key}"
    try:
        r = get_redis()
        count = r.incr(redis_key)
        if count == 1:
            r.expire(redis_key, 60)
        return int(count) <= limit
    except Exception:
        cur = _LOCAL_RATE_BUCKET.get(actor_key, 0) + 1
        _LOCAL_RATE_BUCKET[actor_key] = cur
        return cur <= limit


def _cache_get(key: str) -> dict[str, Any] | None:
    try:
        raw = get_redis().get(key)
        if raw:
            return json.loads(raw)
    except Exception:
        pass
    return None


def _cache_set(key: str, data: dict[str, Any]) -> None:
    try:
        get_redis().setex(key, AI_CACHE_TTL, json.dumps(data))
    except Exception:
        pass


def _make_cache_key(prefix: str, payload: dict[str, Any]) -> str:
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    return f"labelguard:ai:cache:{prefix}:{digest}"


def _build_llm():
    settings = get_settings()
    if not settings.OPENAI_API_KEY.strip():
        return None
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        api_key=settings.OPENAI_API_KEY,
        model=settings.OPENAI_MODEL,
        temperature=0.1,
        max_retries=1,
        timeout=20,
    )


def generate_finding_suggestion(
    *,
    rule_id: str,
    clause: str,
    fix_hint: str,
    evidence: dict[str, Any],
    element_value: str,
    master_data: dict[str, Any],
    product_attrs: dict[str, Any],
) -> dict[str, str]:
    """Generate a bounded Suggestion for a deterministic finding, with strict guardrails & fallback."""
    cache_key = _make_cache_key(
        "finding",
        {
            "rule_id": rule_id,
            "clause": clause,
            "fix_hint": fix_hint,
            "evidence": evidence,
            "element_value": element_value,
            "master_data": master_data,
        },
    )
    cached = _cache_get(cache_key)
    if cached:
        return cached

    llm = _build_llm()
    if llm is None:
        return build_template_finding_suggestion(
            rule_id=rule_id,
            clause=clause,
            fix_hint=fix_hint,
            evidence=evidence,
            master_data=master_data,
            product_attrs=product_attrs,
            reason="AI unavailable",
        )

    try:
        structured = llm.with_structured_output(AISuggestionPayload)
        chain = FINDING_SUGGESTION_PROMPT | structured
        raw_out: AISuggestionPayload = chain.invoke(
            {
                "rule_id": rule_id,
                "clause": clause,
                "fix_hint": fix_hint,
                "evidence": json.dumps(evidence, default=str),
                "element_value": element_value or "(not extracted)",
                "master_data": json.dumps({**product_attrs, **master_data}, default=str),
            }
        )
        validated = validate_ai_finding_output(
            raw_out.model_dump(),
            allowed_rule_id=rule_id,
            allowed_clause=clause,
        )
        result = {
            "suggestion_text": validated.suggestion_text,
            "rationale": validated.rationale,
            "confidence_note": "Suggestion: nothing changes until a person approves.",
            "model": get_settings().OPENAI_MODEL,
            "source": "openai",
        }
        _cache_set(cache_key, result)
        return result
    except Exception as exc:
        logger.warning("OpenAI finding suggestion failed/rejected (%s); using template fallback.", exc)
        return build_template_finding_suggestion(
            rule_id=rule_id,
            clause=clause,
            fix_hint=fix_hint,
            evidence=evidence,
            master_data=master_data,
            product_attrs=product_attrs,
            reason="AI unavailable or guardrail fallback",
        )


def generate_translation_check(
    *,
    source_text: str,
    target_text: str,
    source_lang: str,
    target_lang: str,
) -> dict[str, Any]:
    cache_key = _make_cache_key(
        "translation",
        {
            "source_text": source_text,
            "target_text": target_text,
            "source_lang": source_lang,
            "target_lang": target_lang,
        },
    )
    cached = _cache_get(cache_key)
    if cached:
        return cached

    llm = _build_llm()
    if llm is None:
        return build_template_translation_check(
            source_text=source_text,
            target_text=target_text,
            source_lang=source_lang,
            target_lang=target_lang,
        )

    try:
        structured = llm.with_structured_output(TranslationCheckPayload)
        chain = TRANSLATION_CHECK_PROMPT | structured
        out: TranslationCheckPayload = chain.invoke(
            {
                "source_text": source_text,
                "target_text": target_text,
                "source_lang": source_lang,
                "target_lang": target_lang,
            }
        )
        result = {
            "consistent": out.consistent,
            "suggestion_text": out.suggestion_text,
            "rationale": out.rationale,
            "missing_or_mismatched_terms": out.missing_or_mismatched_terms,
            "confidence_note": "Suggestion: nothing changes until a person approves.",
            "model": get_settings().OPENAI_MODEL,
            "source": "openai",
        }
        _cache_set(cache_key, result)
        return result
    except Exception as exc:
        logger.warning("OpenAI translation check failed (%s); using template fallback.", exc)
        return build_template_translation_check(
            source_text=source_text,
            target_text=target_text,
            source_lang=source_lang,
            target_lang=target_lang,
        )


def generate_diff_summary(
    *,
    text_changes: list[dict[str, Any]],
    barcode_changes: list[dict[str, Any]],
    layout_changes: list[dict[str, Any]],
    ssim_score: float,
) -> dict[str, str]:
    cache_key = _make_cache_key(
        "diff_summary",
        {
            "text_changes": text_changes,
            "barcode_changes": barcode_changes,
            "layout_changes": layout_changes,
            "ssim_score": ssim_score,
        },
    )
    cached = _cache_get(cache_key)
    if cached:
        return cached

    llm = _build_llm()
    if llm is None:
        return build_template_diff_summary(
            text_changes=text_changes,
            barcode_changes=barcode_changes,
            layout_changes=layout_changes,
            ssim_score=ssim_score,
        )

    try:
        structured = llm.with_structured_output(DiffSummaryPayload)
        chain = DIFF_SUMMARY_PROMPT | structured
        out: DiffSummaryPayload = chain.invoke(
            {
                "ssim_score": ssim_score,
                "text_changes": json.dumps(text_changes, default=str),
                "barcode_changes": json.dumps(barcode_changes, default=str),
                "layout_changes": json.dumps(layout_changes, default=str),
            }
        )
        result = {
            "suggestion_text": out.suggestion_text,
            "rationale": out.rationale,
            "confidence_note": "Suggestion: nothing changes until a person approves.",
            "model": get_settings().OPENAI_MODEL,
            "source": "openai",
        }
        _cache_set(cache_key, result)
        return result
    except Exception as exc:
        logger.warning("OpenAI diff summary failed (%s); using template fallback.", exc)
        return build_template_diff_summary(
            text_changes=text_changes,
            barcode_changes=barcode_changes,
            layout_changes=layout_changes,
            ssim_score=ssim_score,
        )
