import uuid
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class FindingOut(BaseModel):
    id: uuid.UUID
    label_version_id: uuid.UUID
    rule_id: str
    severity: str
    status: str
    element_id: Optional[uuid.UUID]
    message: str
    evidence: dict[str, Any]
    detected_by: str
    created_at: datetime
    updated_at: datetime
    rule_title: Optional[str] = None
    regulation: Optional[str] = None
    clause: Optional[str] = None
    fix_hint: Optional[str] = None

    model_config = {"from_attributes": True}


class FindingPatch(BaseModel):
    status: Literal["Open", "Accepted", "Rejected", "Escalated", "Resolved"]
    comment: Optional[str] = None


class TransitionRequest(BaseModel):
    action: Literal[
        "submit_review",
        "approve",
        "release",
        "reject",
        "escalate",
        "Draft",
        "Review",
        "Approved",
        "Released",
    ]
    comment: Optional[str] = Field(default=None, max_length=1000)


class ApprovalOut(BaseModel):
    id: uuid.UUID
    label_version_id: uuid.UUID
    from_state: str
    to_state: str
    actor_id: uuid.UUID
    actor_name: Optional[str] = None
    comment: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id: uuid.UUID
    seq: int
    actor_type: str
    actor_id: Optional[str]
    action: str
    entity_type: str
    entity_id: Optional[str]
    payload: dict[str, Any]
    prev_hash: str
    hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditVerifyOut(BaseModel):
    valid: bool
    total_records: int
    broken_at_seq: Optional[int]
    details: Optional[str]
