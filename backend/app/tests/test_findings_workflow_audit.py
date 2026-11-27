import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app
from app.services.audit.hash_chain import (
    GENESIS_HASH,
    build_hash_payload,
    compute_record_hash,
)
from app.services.workflow.state_machine import (
    IllegalTransitionError,
    apply_workflow_transition,
)


def test_workflow_valid_and_illegal_transitions():
    # Happy path: Draft -> Review -> Approved -> Released
    r1 = apply_workflow_transition("Draft", "submit_review")
    assert r1.to_state == "Review"

    r2 = apply_workflow_transition("Review", "approve")
    assert r2.to_state == "Approved"

    r3 = apply_workflow_transition("Approved", "release")
    assert r3.to_state == "Released"

    # Reject returns to Draft and clears escalation
    r_rej = apply_workflow_transition("Review", "reject", current_escalated=True)
    assert r_rej.to_state == "Draft"
    assert r_rej.escalated is False

    # Escalate sets flag
    r_esc = apply_workflow_transition("Review", "escalate")
    assert r_esc.to_state == "Review"
    assert r_esc.escalated is True

    # Illegal transitions
    for cur, act in [
        ("Draft", "approve"),
        ("Draft", "release"),
        ("Review", "release"),
        ("Released", "reject"),
        ("Released", "Draft"),
        ("Released", "escalate"),
    ]:
        with pytest.raises(IllegalTransitionError):
            apply_workflow_transition(cur, act)


def test_hash_chain_and_tamper_detection():
    t1 = datetime(2026, 11, 27, 10, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 27, 10, 1, 0, tzinfo=timezone.utc)

    b1 = build_hash_payload("user", "u1", "create_product", "product", "p1", {"name": "StapleX"}, t1)
    h1 = compute_record_hash(GENESIS_HASH, b1)

    b2 = build_hash_payload("system", None, "validate_label_version", "label_version", "lv1", {"findings_count": 2}, t2)
    h2 = compute_record_hash(h1, b2)

    assert len(h1) == 64
    assert len(h2) == 64
    assert h1 != h2

    # Tamper b1 payload -> hash no longer matches h1
    tampered_b1 = build_hash_payload("user", "u1", "create_product", "product", "p1", {"name": "StapleX-TAMPERED"}, t1)
    assert compute_record_hash(GENESIS_HASH, tampered_b1) != h1


def test_findings_workflow_and_tamper_rbac():
    viewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Viewer",
        email="viewer@labelguard.dev",
        role=SimpleNamespace(name="Viewer"),
        is_active=True,
    )
    reviewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Reviewer",
        email="reviewer@labelguard.dev",
        role=SimpleNamespace(name="Reviewer"),
        is_active=True,
    )

    client = TestClient(app)

    # Viewer cannot validate, update finding, transition, or simulate tamper
    app.dependency_overrides[get_current_user] = lambda: viewer
    try:
        assert client.post(f"/api/v1/label-versions/{uuid.uuid4()}/validate").status_code == 403
        assert client.patch(f"/api/v1/findings/{uuid.uuid4()}", json={"status": "Accepted"}).status_code == 403
        assert client.post(f"/api/v1/label-versions/{uuid.uuid4()}/transition", json={"action": "approve"}).status_code == 403
        assert client.post("/api/v1/audit/simulate-tamper").status_code == 403
    finally:
        app.dependency_overrides.clear()

    # Reviewer cannot simulate tamper (Admin-only)
    app.dependency_overrides[get_current_user] = lambda: reviewer
    try:
        assert client.post("/api/v1/audit/simulate-tamper").status_code == 403
    finally:
        app.dependency_overrides.clear()
