import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    model_no: str = Field(..., min_length=1, max_length=100)
    manufacturer: str = Field(..., min_length=1, max_length=255)
    device_class: str = Field(..., min_length=1, max_length=32)
    udi_di: str = Field(..., min_length=4, max_length=64)
    gudid_ref: Optional[str] = None
    sterile: bool = False
    single_use: bool = False
    shelf_life_months: Optional[int] = None
    master_data: dict[str, Any] = Field(default_factory=dict)
    is_synthetic: bool = True


class ProductOut(BaseModel):
    id: uuid.UUID
    name: str
    model_no: str
    manufacturer: str
    device_class: str
    udi_di: str
    gudid_ref: Optional[str]
    sterile: bool
    single_use: bool
    shelf_life_months: Optional[int]
    master_data: dict[str, Any]
    is_synthetic: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class MarketOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    regulation_set: str
    required_languages: list[str]

    model_config = {"from_attributes": True}


class LanguageOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str

    model_config = {"from_attributes": True}
