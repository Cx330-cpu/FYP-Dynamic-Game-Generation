"""Wire representation of a single shared validator result and its engine bindings."""
import hashlib
from typing import Any, Optional

from app.core.hashing import canonical_json_bytes
from app.core.version import CONTRACT_VERSION


def _digest(value: Any) -> Optional[str]:
    try:
        return "sha256:" + hashlib.sha256(canonical_json_bytes(value)).hexdigest()
    except Exception:  # noqa: BLE001 - an uncanonicalizable input simply has no digest
        return None


def validation_envelope(world_context, bundle, provenance, result, endpoint, mode):
    """Serialize one shared verdict, preserving the input and the isolated projection."""
    report = result.validation_report
    pr = result.patch_result
    snapshot = world_context.get("world_snapshot", {}) if isinstance(world_context, dict) else {}
    candidate = result.candidate_world.model_dump(mode="json", exclude_unset=True) if result.candidate_world is not None else None
    return {
        "contract_version": CONTRACT_VERSION,
        "endpoint": endpoint,
        "validation_mode": mode,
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
        "semantic_validation": result.semantic or "NOT_EXECUTED: no semantic validator configured",
        "conflict_traces": [trace.model_dump(mode="json") for trace in result.conflict_traces],
        "functional": result.functional,
        "config_fingerprint": result.config_fingerprint,
        "provenance": provenance,
    }
