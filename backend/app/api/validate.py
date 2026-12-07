"""
POST /v1/validate (IMP-501, 05_godot_backend_protocol.md).

Deterministic validation of one ContentUpdateBundle against the WorldContext exported by
Godot. No LLM is called and nothing is generated, repaired or committed: the response is an
envelope that Godot's AtomicPatchApplier re-checks before it stages and commits anything.

Request body (strict JSON, parsed with the production boundary parser):
    {"world_context": WorldContext, "bundle": ContentUpdateBundle, "provenance": {...}}
The protocol lists world_snapshot + bundle + engine_capabilities; WorldContext carries
exactly the snapshot and the capabilities (plus the triggering observation), which is the
input contract of the Shared Validator.

Envelope bindings Godot verifies: bundle_sha256 (canonical JSON of the bundle as received),
capabilities_sha256 (canonical JSON of the capabilities as received), base_world_version /
base_state_hash (the S1 the report was produced against) and candidate_state_hash plus the
full candidate_world, which Godot must reproduce with its own projection.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.services.validation_envelope import validation_envelope
from app.core.version import CONTRACT_VERSION
from app.services.raw_json import JsonBoundaryError, parse_json_text
from app.services.validator import REAL_RUNTIME_CAPABILITIES, ValidationConfig, validate_update

router = APIRouter()

MAX_REQUEST_BYTES = 4_000_000
PROVENANCE_LABELS = ("MANUAL_TEST_BUNDLE", "SYNTHETIC_ADVERSARIAL_BUNDLE")
VALIDATION_MODE = "DETERMINISTIC_SHARED_VALIDATOR_NO_LLM"


def _bad_request(code: str, message: str, status: int = 400) -> JSONResponse:
    return JSONResponse(status_code=status, content={"contract_version": CONTRACT_VERSION, "error": code, "message": message})


def build_envelope(world_context: Dict[str, Any], bundle: Any, provenance: Dict[str, Any]) -> Dict[str, Any]:
    result = validate_update(world_context, bundle, capability_profile=REAL_RUNTIME_CAPABILITIES, config=ValidationConfig())
    return validation_envelope(world_context, bundle, provenance, result, "/v1/validate", VALIDATION_MODE)


@router.post("/v1/validate")
async def validate_endpoint(request: Request) -> JSONResponse:
    body = await request.body()
    if len(body) > MAX_REQUEST_BYTES:
        return _bad_request("REQUEST_TOO_LARGE", f"body exceeds {MAX_REQUEST_BYTES} bytes", 413)
    try:
        parsed = parse_json_text(body, expected_top_level=dict, allow_code_fence=False, max_bytes=MAX_REQUEST_BYTES).value
    except JsonBoundaryError as exc:
        return _bad_request(exc.code, exc.message)
    unknown = sorted(set(parsed) - {"world_context", "bundle", "provenance"})
    if unknown:
        return _bad_request("UNKNOWN_REQUEST_FIELD", f"unexpected fields: {unknown}")
    if not isinstance(parsed.get("world_context"), dict) or "bundle" not in parsed:
        return _bad_request("MISSING_REQUEST_FIELD", "world_context (object) and bundle are required")
    provenance = parsed.get("provenance") or {}
    if not isinstance(provenance, dict) or provenance.get("label") not in PROVENANCE_LABELS:
        return _bad_request("INVALID_PROVENANCE", f"provenance.label must be one of {list(PROVENANCE_LABELS)}")
    envelope = build_envelope(parsed["world_context"], parsed["bundle"], provenance)
    return JSONResponse(status_code=200, content=envelope)
