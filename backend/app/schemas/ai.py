import uuid
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class SuggestRequest(BaseModel):
    finding_id: uuid.UUID


class TranslationCheckRequest(BaseModel):
    label_version_id: Optional[uuid.UUID] = None
    source_text: str = Field(..., min_length=1)
    target_text: str = Field(..., min_length=1)
    source_lang: str = Field(default="en", max_length=16)
    target_lang: str = Field(default="de", max_length=16)


class DiffSummaryRequest(BaseModel):
    diff_id: uuid.UUID


class SuggestionPatch(BaseModel):
    status: Literal["Accepted", "Rejected"]
    suggestion_text: Optional[str] = Field(default=None, min_length=3, max_length=2000)


class AISuggestionOut(BaseModel):
    id: uuid.UUID
    finding_id: Optional[uuid.UUID]
    label_version_id: uuid.UUID
    suggestion_type: str
    label: str = "Suggestion"
    suggestion_text: str
    rationale: str
    model: str
    confidence_note: str
    status: str
    decided_by: Optional[uuid.UUID]
    source: str
    similar_findings: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}
