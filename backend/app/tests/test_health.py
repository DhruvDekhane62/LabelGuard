from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_structure(monkeypatch):
    monkeypatch.setattr("app.api.v1.health.check_db_health", lambda: True)
    monkeypatch.setattr("app.api.v1.health.check_redis_health", lambda: True)

    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["checks"]["postgres"] == "ok"
    assert data["checks"]["redis"] == "ok"
    assert "X-Request-ID" in resp.headers
