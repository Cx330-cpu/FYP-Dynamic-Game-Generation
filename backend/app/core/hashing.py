"""
Canonical world-state hashing (Unified Contract v1.2.0, SDS section 3 / File 04 section 4).

This module is the single hash implementation of the backend.

Hash basis (everything else, including contract_version, schema_version, meta and
state_hash itself, is excluded):
    world_version, state_stage, content_definitions, runtime_state, world_history

Canonical form:
    - dict keys converted to str and sorted recursively (Python code-point order);
    - list order preserved;
    - bool / null / str unchanged;
    - floats rounded to 6 decimal places; a result that is integral (GDScript 10.0,
      or 4e-7 -> 0.0) is emitted as int, otherwise with Python's shortest repr;
    - NaN / +-Infinity rejected (not representable in standard JSON);
    - UTF-8, ensure_ascii=False, separators (",", ":");
    - digest = "sha256:" + lowercase hex SHA-256.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, Mapping

HASH_BASIS_FIELDS = ("world_version", "state_stage", "content_definitions", "runtime_state", "world_history")
DEFAULT_STATE_STAGE = "S1_POST_PLAYER_ACTION"
HASH_PREFIX = "sha256:"


class CanonicalizationError(ValueError):
    """Raised when a value cannot be represented in the canonical JSON form."""


def _normalize_numeric(obj: Any) -> Any:
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return obj
    if isinstance(obj, int):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise CanonicalizationError(f"non-finite number {obj!r} cannot be canonicalised")
        rounded = round(obj, 6)
        if rounded.is_integer():
            return int(rounded)
        return rounded
    if isinstance(obj, (list, tuple)):
        return [_normalize_numeric(x) for x in obj]
    if isinstance(obj, Mapping):
        return {str(k): _normalize_numeric(v) for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))}
    raise CanonicalizationError(f"unsupported type {type(obj).__name__} in canonical payload")


def canonical_json_bytes(payload: Any) -> bytes:
    """Serialise a payload to canonical UTF-8 JSON bytes (sorted keys, no whitespace)."""
    normalized = _normalize_numeric(payload)
    text = json.dumps(normalized, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return text.encode("utf-8")


def hash_basis(world_snapshot_dict: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "world_version": world_snapshot_dict.get("world_version"),
        "state_stage": world_snapshot_dict.get("state_stage", DEFAULT_STATE_STAGE),
        "content_definitions": world_snapshot_dict.get("content_definitions", {}),
        "runtime_state": world_snapshot_dict.get("runtime_state", {}),
        "world_history": world_snapshot_dict.get("world_history", {}),
    }


def canonicalize_world_state(world_snapshot_dict: Mapping[str, Any]) -> str:
    """Return the canonical JSON text that is hashed for a WorldSnapshot-shaped dict."""
    return canonical_json_bytes(hash_basis(world_snapshot_dict)).decode("utf-8")


def compute_world_state_hash(world_snapshot_dict: Mapping[str, Any]) -> str:
    """Compute "sha256:<hex>" over the semantic world-state fields only. Never mutates the input."""
    digest = hashlib.sha256(canonical_json_bytes(hash_basis(world_snapshot_dict))).hexdigest()
    return f"{HASH_PREFIX}{digest}"


def verify_world_state_hash(world_snapshot_dict: Mapping[str, Any]) -> bool:
    """True if the dict's own state_hash equals the recomputed canonical hash."""
    claimed = world_snapshot_dict.get("state_hash")
    return isinstance(claimed, str) and claimed == compute_world_state_hash(world_snapshot_dict)
