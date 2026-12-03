"""Minimal FastAPI application tests (no API keys, no LLM)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "contract_version": "1.2.0", "backend_mode": "contracts_only"}


def test_contract_version():
    r = client.get("/v1/contracts/version")
    assert r.status_code == 200
    assert r.json() == {
        "contract_version": "1.2.0",
        "schema_version": "1.2.0",
        "schema_dialect": "https://json-schema.org/draft/2020-12/schema",
    }


def test_no_premature_endpoints():
    paths = {route.path for route in app.routes}
    assert "/v1/world/update" not in paths
    assert "/v1/validate" not in paths
    assert client.post("/v1/world/update", json={}).status_code in (404, 405)


def test_starts_without_credentials(monkeypatch):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    import importlib

    import app.main as main_module

    reloaded = importlib.reload(main_module)
    assert TestClient(reloaded.app).get("/v1/health").status_code == 200
