import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DiffRequest(BaseModel):
    old_version_id: uuid.UUID
    new_version_id: uuid.UUID


class DiffOut(BaseModel):
    id: uuid.UUID
    old_version_id: uuid.UUID
    new_version_id: uuid.UUID
    text_changes: list[dict[str, Any]]
    barcode_changes: list[dict[str, Any]]
    layout_changes: list[dict[str, Any]]
    redline_image_path: Optional[str]
    redline_image_url: Optional[str] = None
    ssim_score: float
    created_at: datetime

    model_config = {"from_attributes": True}


class ImpactRequest(BaseModel):
    product_id: uuid.UUID
    changed_field: str = Field(..., min_length=1, max_length=64)
    new_value: Optional[str] = None


class ImpactOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    trigger_change: dict[str, Any]
    affected: list[dict[str, Any]]
    graph: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = {"from_attributes": True}
