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

import hashlib
from typing import Any, Dict, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.hashing import canonical_json_bytes
from app.core.version import CONTRACT_VERSION
from app.services.raw_json import JsonBoundaryError, parse_json_text
from app.services.validator import REAL_RUNTIME_CAPABILITIES, ValidationConfig, validate_update

router = APIRouter()

MAX_REQUEST_BYTES = 4_000_000
PROVENANCE_LABELS = ("MANUAL_TEST_BUNDLE", "SYNTHETIC_ADVERSARIAL_BUNDLE")
VALIDATION_MODE = "DETERMINISTIC_SHARED_VALIDATOR_NO_LLM"


def _digest(value: Any) -> Optional[str]:
    try:
        return "sha256:" + hashlib.sha256(canonical_json_bytes(value)).hexdigest()
    except Exception:  # noqa: BLE001 - an uncanonicalizable input simply has no digest
        return None


def _bad_request(code: str, message: str, status: int = 400) -> JSONResponse:
    return JSONResponse(status_code=status, content={"contract_version": CONTRACT_VERSION, "error": code, "message": message})


def build_envelope(world_context: Dict[str, Any], bundle: Any, provenance: Dict[str, Any]) -> Dict[str, Any]:
    result = validate_update(world_context, bundle, capability_profile=REAL_RUNTIME_CAPABILITIES, config=ValidationConfig())
    report = result.validation_report
    pr = result.patch_result
    snapshot = world_context.get("world_snapshot", {}) if isinstance(world_context, dict) else {}
    candidate = result.candidate_world.model_dump(mode="json", exclude_unset=True) if result.candidate_world is not None else None
    return {
        "contract_version": CONTRACT_VERSION,
        "endpoint": "/v1/validate",
        "validation_mode": VALIDATION_MODE,
        "status": result.patch_status or (result.failure_class or "REJECTED_INVALID_INPUT"),
        "overall_valid": result.overall_valid,
        "failure_class": result.failure_class,
        "validation_report": report.model_dump(mode="json") if report is not None else None,
        "stages": [s.model_dump(mode="json") for s in result.stages],
        "input_errors": result.input_errors,
        "warnings": result.warnings,
        "bundle": bundle,
        "resolved_bundle": pr.resolved_bundle.model_dump(mode="json") if pr is not None and pr.resolved_bundle is not None else None,
        "temp_id_map": dict(pr.temp_id_map) if pr is not None else {},
        "candidate_world": candidate,
        "candidate_state_hash": pr.candidate_state_hash if pr is not None else None,
        "base_world_version": snapshot.get("world_version"),
        "base_state_hash": snapshot.get("state_hash"),
        "bundle_sha256": _digest(bundle),
        "capabilities_sha256": _digest(world_context.get("engine_capabilities")) if isinstance(world_context, dict) else None,
        "semantic_validation": "NOT_EXECUTED: no semantic validator is configured for /v1/validate (deterministic only)",
        "functional": result.functional,
        "config_fingerprint": result.config_fingerprint,
        "provenance": provenance,
    }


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
