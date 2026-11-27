"""pgvector similarity lookup for similar past findings (graceful skip when no API key)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.compliance import Finding
from app.models.label import LabelElement

logger = logging.getLogger(__name__)


def compute_embedding(text: str) -> list[float] | None:
    settings = get_settings()
    if not settings.OPENAI_API_KEY.strip() or not text.strip():
        return None
    try:
        from langchain_openai import OpenAIEmbeddings

        emb = OpenAIEmbeddings(
            api_key=settings.OPENAI_API_KEY,
            model=settings.OPENAI_EMBEDDING_MODEL,
        )
        return emb.embed_query(text[:4000])
    except Exception as exc:
        logger.warning("Embedding computation skipped: %s", exc)
        return None


def find_similar_past_findings(
    db: Session,
    finding: Finding,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Return similar past findings via pgvector cosine similarity if available, else rule-ID match."""
    settings = get_settings()
    if (
        settings.OPENAI_API_KEY.strip()
        and finding.element_id is not None
        and db.bind
        and db.bind.dialect.name == "postgresql"
    ):
        el = db.get(LabelElement, finding.element_id)
        if el and el.value:
            if el.embedding is None:
                el.embedding = compute_embedding(el.value)
                if el.embedding is not None:
                    db.flush()
            if el.embedding is not None:
                try:
                    stmt = (
                        select(Finding, LabelElement)
                        .join(LabelElement, Finding.element_id == LabelElement.id)
                        .where(Finding.id != finding.id, LabelElement.embedding.is_not(None))
                        .order_by(LabelElement.embedding.cosine_distance(el.embedding))
                        .limit(limit)
                    )
                    rows = db.execute(stmt).all()
                    return [
                        {
                            "finding_id": str(f.id),
                            "rule_id": f.rule_id,
                            "status": f.status,
                            "message": f.message,
                            "similarity_mode": "pgvector",
                        }
                        for f, _ in rows
                    ]
                except Exception as exc:
                    logger.debug("pgvector similarity query skipped: %s", exc)

    # Graceful fallback: match past findings with the same rule_id
    rows = db.scalars(
        select(Finding)
        .where(Finding.rule_id == finding.rule_id, Finding.id != finding.id)
        .order_by(Finding.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "finding_id": str(f.id),
            "rule_id": f.rule_id,
            "status": f.status,
            "message": f.message,
            "similarity_mode": "rule_id_fallback",
        }
        for f in rows
    ]
