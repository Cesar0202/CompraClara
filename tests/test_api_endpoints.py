"""Integration tests for FastAPI backend endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_and_core_endpoints():
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    for endpoint in [
        "/api/v1/overview",
        "/api/v1/proveedores?page=1&page_size=5",
        "/api/v1/entidades?page=1&page_size=5",
        "/api/v1/contrataciones?page=1&page_size=5",
        "/api/v1/geografia",
        "/api/v1/anomalias?page=1&page_size=5",
        "/api/v1/observabilidad/runs",
        "/api/v1/observabilidad/quality",
    ]:
        resp = client.get(endpoint)
        assert resp.status_code == 200, f"Failed {endpoint}: {resp.text}"


def test_not_found_handling():
    assert client.get("/api/v1/proveedores/NON_EXISTENT_KEY_999").status_code == 404
    assert client.get("/api/v1/entidades/NON_EXISTENT_KEY_999").status_code == 404
