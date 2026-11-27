import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.main import app


def test_password_hashing_and_verification():
    pw = "LabelGuard2026!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_jwt_access_and_refresh_tokens():
    uid = str(uuid.uuid4())
    access = create_access_token(uid, "Reviewer", "reviewer@labelguard.dev")
    refresh = create_refresh_token(uid, "Reviewer")

    dec_access = decode_token(access)
    dec_refresh = decode_token(refresh)

    assert dec_access["sub"] == uid
    assert dec_access["role"] == "Reviewer"
    assert dec_access["type"] == "access"
    assert dec_refresh["type"] == "refresh"


def test_rbac_viewer_cannot_create_product():
    viewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Viewer User",
        email="viewer@labelguard.dev",
        role=SimpleNamespace(name="Viewer"),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: viewer
    try:
        client = TestClient(app)
        resp = client.post(
            "/api/v1/products",
            json={
                "name": "Test Device",
                "model_no": "TD-1",
                "manufacturer": "Test Co",
                "device_class": "Class IIa",
                "udi_di": "08712345678904",
            },
        )
        assert resp.status_code == 403
    finally:
        app.dependency_overrides.clear()
