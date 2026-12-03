"""
Validation of JSON exported by the Godot runtime (IMP-401) against the production
Unified Contract (v1.2.1; v1.2.0 labels are accepted on input).

Each document is checked four ways:
- Pydantic validation of the raw JSON (strict models, extra fields forbidden);
- silent normalisation: the raw JSON is compared with the model dump
  (`exclude_unset=True`, by alias) using the JSON-type-aware diff, so a value that
  validates only after coercion or whitespace stripping is reported;
- for WorldSnapshots, the Godot `state_hash` is recomputed by the production hash;
- the Godot exchange boundary (app.core.exchange) and the contract_version label.

Since v1.2.1 the NPC prefab, predicate, effect-op and patch-op lists may be empty.
A WorldContext whose only errors are other empty EngineCapabilities lists (still
min_length=1 in v1.2.1) is PARTIAL, not PASS, and the exact Pydantic errors are returned.

Statuses: PASS, PARTIAL, FAIL.
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Mapping, Optional, Tuple, Type

from pydantic import BaseModel, ValidationError

from app.contracts.world import PlayerObservation, WorldContext, WorldSnapshot
from app.core.exchange import godot_exchange_violations
from app.core.hashing import CanonicalizationError, compute_world_state_hash
from app.core.json_compare import json_type_aware_diff
from app.core.version import SUPPORTED_CONTRACT_VERSIONS

PASS, PARTIAL, FAIL = "PASS", "PARTIAL", "FAIL"
S0_STAGE = "S0_PRE_PLAYER_ACTION"
S1_STAGE = "S1_POST_PLAYER_ACTION"
# Runtime-state values the Godot registry diffs as a whole rather than per leaf.
ATOMIC_DELTA_SUFFIXES = (".inventory", ".position")
CAPABILITY_GAP_FIELDS = (
    "valid_tile_themes",
    "valid_npc_prefabs",
    "valid_enemy_prefabs",
    "valid_item_prefabs",
    "allowed_condition_predicates",
    "allowed_effect_ops",
    "allowed_patch_ops",
    "immutable_paths",
)


def load_json_strict(text: str) -> Any:
    """Parse JSON keeping integers exact and rejecting NaN/Infinity tokens."""

    def reject(token: str) -> Any:
        raise ValueError(f"non-standard JSON constant {token}")

    return json.loads(text, parse_constant=reject)


def _error_list(exc: ValidationError) -> List[Dict[str, Any]]:
    out = []
    for err in exc.errors(include_url=False):
        value = err.get("input")
        if not (value is None or isinstance(value, (bool, int, str)) or (isinstance(value, float) and math.isfinite(value))):
            value = f"<{type(value).__name__}>" if not isinstance(value, (list, dict)) or len(value) else value
        out.append({"loc": ".".join(str(p) for p in err["loc"]), "type": err["type"], "msg": err["msg"], "input": value})
    return out


def _model_check(model: Type[BaseModel], raw: Any) -> Tuple[Optional[BaseModel], List[Dict[str, Any]], List[Dict[str, Any]]]:
    try:
        obj = model.model_validate(raw)
    except ValidationError as exc:
        return None, _error_list(exc), []
    dumped = obj.model_dump(mode="json", by_alias=True, exclude_unset=True)
    diffs = [d.as_dict() for d in json_type_aware_diff(raw, dumped)]
    return obj, [], diffs


def _boundary_checks(raw: Any, version_fields: Tuple[str, ...]) -> Tuple[Dict[str, Any], bool]:
    exchange = [v.as_dict() for v in godot_exchange_violations(raw)]
    versions = {f: raw.get(f) for f in version_fields} if isinstance(raw, Mapping) else {}
    versions_ok = all(v in SUPPORTED_CONTRACT_VERSIONS for v in versions.values())
    return {"exchange_violations": exchange, "versions": versions, "versions_supported": versions_ok}, not exchange and versions_ok


def validate_world_snapshot(raw: Any, expected_stage: Optional[str] = None) -> Dict[str, Any]:
    _, errors, diffs = _model_check(WorldSnapshot, raw)
    boundary, boundary_ok = _boundary_checks(raw, ("contract_version", "schema_version"))
    result: Dict[str, Any] = {"document": "WorldSnapshot", "pydantic_errors": errors, "normalization_diffs": diffs, **boundary}
    hash_check: Dict[str, Any] = {"claimed": raw.get("state_hash") if isinstance(raw, Mapping) else None}
    try:
        hash_check["recomputed"] = compute_world_state_hash(raw)
        hash_check["match"] = hash_check["recomputed"] == hash_check["claimed"]
    except (CanonicalizationError, TypeError, AttributeError) as exc:
        hash_check.update(recomputed=None, match=False, error=str(exc))
    result["hash"] = hash_check
    stage_ok = expected_stage is None or (isinstance(raw, Mapping) and raw.get("state_stage") == expected_stage)
    result["stage"] = {"expected": expected_stage, "actual": raw.get("state_stage") if isinstance(raw, Mapping) else None, "ok": stage_ok}
    result["status"] = PASS if not errors and not diffs and hash_check["match"] and stage_ok and boundary_ok else FAIL
    return result


def validate_player_observation(raw: Any) -> Dict[str, Any]:
    _, errors, diffs = _model_check(PlayerObservation, raw)
    boundary, boundary_ok = _boundary_checks(raw, ())
    return {"document": "PlayerObservation", "pydantic_errors": errors, "normalization_diffs": diffs, **boundary,
            "status": PASS if not errors and not diffs and boundary_ok else FAIL}


def _is_capability_gap(err: Dict[str, Any]) -> bool:
    parts = err["loc"].split(".")
    return len(parts) == 2 and parts[0] == "engine_capabilities" and parts[1] in CAPABILITY_GAP_FIELDS and err["type"] == "too_short"


def validate_world_context(raw: Any) -> Dict[str, Any]:
    """Full WorldContext validation plus per-component results for the PARTIAL case."""
    _, errors, diffs = _model_check(WorldContext, raw)
    boundary, boundary_ok = _boundary_checks(raw, ("contract_version",))
    result: Dict[str, Any] = {"document": "WorldContext", "pydantic_errors": errors, "normalization_diffs": diffs, **boundary}
    if not isinstance(raw, Mapping):
        result["status"] = FAIL
        return result
    components = {
        "world_snapshot": validate_world_snapshot(raw.get("world_snapshot")),
        "player_observation": validate_player_observation(raw.get("player_observation")),
    }
    result["components"] = components
    gap_errors = [e for e in errors if _is_capability_gap(e)]
    other_errors = [e for e in errors if not _is_capability_gap(e)]
    result["capability_gap_errors"] = gap_errors
    result["other_errors"] = other_errors
    components_ok = all(c["status"] == PASS for c in components.values())
    if not errors and not diffs and components_ok and boundary_ok:
        result["status"] = PASS
    elif errors and not other_errors and not diffs and components_ok and boundary_ok:
        result["status"] = PARTIAL
        result["partial_reason"] = (
            "EngineCapabilities lists that the contract still requires to be non-empty are empty; "
            "every other part of the WorldContext validates"
        )
    else:
        result["status"] = FAIL
    return result


def runtime_deltas(s0_runtime: Mapping[str, Any], s1_runtime: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Leaf-level runtime_state diff using the same path rules as the Godot WorldRegistry."""
    out: Dict[str, Dict[str, Any]] = {}

    def walk(prefix: str, a: Any, b: Any) -> None:
        if isinstance(a, Mapping) and isinstance(b, Mapping) and not prefix.endswith(ATOMIC_DELTA_SUFFIXES):
            for k in sorted(set(a) | set(b)):
                walk(f"{prefix}.{k}", a.get(k), b.get(k))
            return
        if json_type_aware_diff(a, b):
            out[prefix] = {"from": a, "to": b}

    walk("runtime_state", s0_runtime, s1_runtime)
    return out


def check_transition(s0: Mapping[str, Any], observation: Mapping[str, Any], s1: Mapping[str, Any]) -> Dict[str, Any]:
    """S0 -> PlayerObservation -> S1 consistency of one committed player action."""
    checks: Dict[str, bool] = {}
    before, after = observation.get("world_version_before"), observation.get("world_version_after")
    checks["s0_version_is_before"] = s0.get("world_version") == before
    checks["s1_version_is_after"] = s1.get("world_version") == after
    checks["version_increments_by_one"] = isinstance(before, int) and isinstance(after, int) and after == before + 1
    checks["s0_stage"] = s0.get("state_stage") == S0_STAGE
    checks["s1_stage"] = s1.get("state_stage") == S1_STAGE
    recomputed = runtime_deltas(s0.get("runtime_state", {}), s1.get("runtime_state", {}))
    claimed = observation.get("committed_state_deltas", {})
    checks["deltas_match_recomputed"] = not json_type_aware_diff(claimed, recomputed)
    checks["deltas_non_empty"] = bool(claimed)
    events0 = s0.get("world_history", {}).get("recent_events", [])
    events1 = s1.get("world_history", {}).get("recent_events", [])
    last = events1[-1] if events1 else {}
    checks["history_appends_one_event"] = events1[:-1] == events0 and len(events1) == len(events0) + 1
    checks["history_event_matches_observation"] = (
        last.get("world_version") == after and last.get("type") == observation.get("action_type")
        and last.get("region_id") == observation.get("region_id") and last.get("summary") == observation.get("summary")
    )
    checks["content_definitions_unchanged"] = not json_type_aware_diff(s0.get("content_definitions"), s1.get("content_definitions"))
    return {"checks": checks, "recomputed_deltas": recomputed, "status": PASS if all(checks.values()) else FAIL}


def check_context_consistency(context: Mapping[str, Any], s1: Mapping[str, Any], observation: Mapping[str, Any]) -> Dict[str, Any]:
    checks = {
        "snapshot_equals_s1": not json_type_aware_diff(context.get("world_snapshot"), s1),
        "observation_equals_export": not json_type_aware_diff(context.get("player_observation"), observation),
        "observation_after_is_snapshot_version": observation.get("world_version_after") == s1.get("world_version"),
    }
    return {"checks": checks, "status": PASS if all(checks.values()) else FAIL}
