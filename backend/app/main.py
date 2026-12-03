"""
Minimal FastAPI application (MOD-L2-01, IMP-601 scope).

Only health and contract-version endpoints exist. /v1/world/update, /v1/validate and
any generation or repair endpoint belong to later tasks and are intentionally absent.
"""
from __future__ import annotations

from fastapi import FastAPI

from app.core.version import CONTRACT_VERSION, version_info

BACKEND_MODE = "contracts_only"

app = FastAPI(
    title="FYP Dynamic Game Generation Backend",
    version="0.1.0",
    description="Unified Contract v1.2.0 backend. IMP-601: contracts, PatchProcessor and canonical hash only.",
)


@app.get("/v1/health")
def health() -> dict:
    return {"status": "ok", "contract_version": CONTRACT_VERSION, "backend_mode": BACKEND_MODE}


@app.get("/v1/contracts/version")
def contracts_version() -> dict:
    return version_info()
