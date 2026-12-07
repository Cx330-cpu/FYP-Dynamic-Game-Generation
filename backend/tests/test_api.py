"""Minimal FastAPI application tests (no API keys, no LLM)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "contract_version": "1.2.1", "backend_mode": "contracts_validation_and_g1"}


def test_contract_version():
    r = client.get("/v1/contracts/version")
    assert r.status_code == 200
    assert r.json() == {
        "contract_version": "1.2.1",
        "schema_version": "1.2.1",
        "schema_dialect": "https://json-schema.org/draft/2020-12/schema",
    }


def test_world_update_routes():
    paths = set(app.openapi()["paths"])
    assert "/v1/world/update" in paths
    assert "/v1/validate" in paths
    assert client.post("/v1/world/update", json={}).status_code == 422


def test_starts_without_credentials(monkeypatch):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    import importlib

    import app.main as main_module

    reloaded = importlib.reload(main_module)
    assert TestClient(reloaded.app).get("/v1/health").status_code == 200
