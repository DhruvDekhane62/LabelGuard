import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class RuleOut(BaseModel):
    id: uuid.UUID
    rule_id: str
    version: str
    regulation: str
    clause: str
    severity: str
    title: str
    description: str
    yaml_body: str
    active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RuleListResponse(BaseModel):
    disclaimer: str = "Illustrative academic rule set. Verify against the official regulation text before real-world use."
    total: int
    rules: list[RuleOut]


class RulePatch(BaseModel):
    active: Optional[bool] = None
    severity: Optional[Literal["Critical", "Major", "Minor", "Info"]] = None
    yaml_body: Optional[str] = None


class RuleCreateRequest(BaseModel):
    yaml_body: str = Field(..., min_length=10)
