"""
Minimal FastAPI application (MOD-L2-01).

IMP-601: health and contract-version endpoints. IMP-501 adds the deterministic
POST /v1/validate used by the Godot CheckpointClient (no LLM, nothing committed).
/v1/world/update and any generation or repair endpoint belong to IMP-701 and later
tasks and are intentionally absent.
"""
from __future__ import annotations

from fastapi import FastAPI

from app.api.validate import router as validate_router
from app.core.version import CONTRACT_VERSION, version_info

BACKEND_MODE = "contracts_and_deterministic_validation"

app = FastAPI(
    title="FYP Dynamic Game Generation Backend",
    version="0.2.0",
    description="Unified Contract v1.2.1 backend: contracts, PatchProcessor, canonical hash and deterministic /v1/validate.",
)
app.include_router(validate_router)


@app.get("/v1/health")
def health() -> dict:
    return {"status": "ok", "contract_version": CONTRACT_VERSION, "backend_mode": BACKEND_MODE}


@app.get("/v1/contracts/version")
def contracts_version() -> dict:
    return version_info()
