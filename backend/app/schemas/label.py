import uuid
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class LabelCreate(BaseModel):
    product_id: uuid.UUID
    market_id: uuid.UUID
    language_id: uuid.UUID
    label_type: Literal["unit_carton", "pouch", "IFU", "implant_card"]


class LabelVersionSummary(BaseModel):
    id: uuid.UUID
    version_no: str
    state: str
    file_hash: str
    escalated: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class LabelOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    market_id: uuid.UUID
    language_id: uuid.UUID
    label_type: str
    product_name: Optional[str] = None
    market_code: Optional[str] = None
    language_code: Optional[str] = None
    versions: list[LabelVersionSummary] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


class LabelElementOut(BaseModel):
    id: uuid.UUID
    element_type: str
    field_name: Optional[str]
    value: str
    bbox: dict[str, Any]
    confidence: Optional[float]
    source_field_ref: Optional[str]
    rule_id_ref: Optional[str]

    model_config = {"from_attributes": True}


class LabelVersionOut(BaseModel):
    id: uuid.UUID
    label_id: uuid.UUID
    version_no: str
    file_path: str
    rendered_image_path: Optional[str]
    image_url: Optional[str] = None
    file_hash: str
    extracted_text: str
    extracted_fields: dict[str, Any]
    state: str
    escalated: bool
    created_by: Optional[uuid.UUID]
    created_at: datetime
    elements: list[LabelElementOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}
