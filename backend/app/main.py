"""Local validation and asynchronous G1 world updates."""
from __future__ import annotations

from fastapi import FastAPI

from app.api.validate import router as validate_router
from app.api.world_update import lifespan, router as update_router
from app.core.version import CONTRACT_VERSION, version_info

BACKEND_MODE = "contracts_validation_and_g1"

app = FastAPI(
    title="FYP Dynamic Game Generation Backend",
    version="0.3.0",
    lifespan=lifespan,
    description="Unified Contract v1.2.1 backend: contracts, PatchProcessor, canonical hash and asynchronous G1 checkpoints.",
)
app.include_router(validate_router)
app.include_router(update_router)


@app.get("/v1/health")
def health() -> dict:
    return {"status": "ok", "contract_version": CONTRACT_VERSION, "backend_mode": BACKEND_MODE}


@app.get("/v1/contracts/version")
def contracts_version() -> dict:
    return version_info()
