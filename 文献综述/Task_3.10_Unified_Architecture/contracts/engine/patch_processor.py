"""
contracts/engine/patch_processor.py — Deterministic Patch Semantics, Two-Phase $tmp_*
Resolution (supporting legal object cycles), Dot-Path Conflict Detection, and
Pure-Function Candidate World Projection (S1 -> Candidate World).
Closes Task 3.6 Issue #3/#4, Audit P1-002, P2-003.
"""
from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Set, Tuple

from contracts.models.common import PatchOp, StateStage, TEMP_ID_PATTERN, compute_world_state_hash
from contracts.models.coordination import ContentUpdateBundle
from contracts.models.world import WorldSnapshot

DELETE_SENTINEL = "__DELETE__"


def recursive_merge(base: Any, patch: Any) -> Any:
    """
    Formal Patch Merge Semantics (Task 3.10.3 Section 11.7):
    - Dict + Dict: recursive key-by-key merge.
    - Key mapped to None (null) or '__DELETE__': deletes key if present (or sets nullable field to None when schema allows; for dictionary entries explicit null removes optional key or sets null cleanly).
      Specifically: if patch value is DELETE_SENTINEL, key is removed from dict; if patch value is None, key is set to None (preserving explicit nullable schema fields like lock_item_id: null, next_node: null).
    - List: atomic array replacement (never index-based partial splice).
    - Scalar: direct replacement.
    """
    if isinstance(base, dict) and isinstance(patch, dict):
        result = copy.deepcopy(base)
        for k, v in patch.items():
            if v == DELETE_SENTINEL:
                result.pop(k, None)
            elif k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = recursive_merge(result[k], v)
            else:
                result[k] = copy.deepcopy(v)
        return result
    return copy.deepcopy(patch)


def flatten_dot_paths(obj: Any, prefix: str = "") -> Dict[str, Any]:
    """Flatten nested dict into canonical dot-paths for nested write conflict & diff checks."""
    out: Dict[str, Any] = {}
    if isinstance(obj, dict):
        if not obj and prefix:
            out[prefix] = {}
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict) and v:
                out.update(flatten_dot_paths(v, p))
            else:
                out[p] = v
    else:
        out[prefix] = obj
    return out


def paths_overlap(path_a: str, path_b: str) -> bool:
    """True if path_a == path_b or one is an ancestor prefix of the other."""
    if path_a == path_b:
        return True
    return path_a.startswith(path_b + ".") or path_b.startswith(path_a + ".")


def set_by_dot_path(root: Dict[str, Any], dot_path: str, value: Any) -> None:
    parts = dot_path.split(".")
    cur = root
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            cur[part] = {}
        cur = cur[part]
    if value == DELETE_SENTINEL:
        cur.pop(parts[-1], None)
    else:
        cur[parts[-1]] = copy.deepcopy(value)


def get_by_dot_path(root: Dict[str, Any], dot_path: str) -> Tuple[bool, Any]:
    parts = dot_path.split(".")
    cur: Any = root
    for part in parts:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def _replace_temp_ids_in_obj(obj: Any, temp_id_map: Dict[str, str], unresolved: Set[str]) -> Any:
    if isinstance(obj, str):
        if TEMP_ID_PATTERN.match(obj):
            if obj in temp_id_map:
                return temp_id_map[obj]
            unresolved.add(obj)
        return obj
    if isinstance(obj, list):
        return [_replace_temp_ids_in_obj(x, temp_id_map, unresolved) for x in obj]
    if isinstance(obj, dict):
        return {
            _replace_temp_ids_in_obj(k, temp_id_map, unresolved): _replace_temp_ids_in_obj(v, temp_id_map, unresolved)
            for k, v in obj.items()
        }
    return obj


def resolve_temp_ids_two_phase(bundle: ContentUpdateBundle) -> Tuple[ContentUpdateBundle, Dict[str, str], List[str]]:
    """
    Two-phase $tmp_* resolution (supports legal object cycles without topological sort):
    Phase 1: Register all $tmp_* target_ids created in bundle and map to stable IDs.
    Phase 2: Rewrite all $tmp_* references in operations, patches, and runtime_adjustments.
    Returns (resolved_bundle, final_temp_id_map, errors).
    """
    errors: List[str] = []
    temp_map: Dict[str, str] = dict(bundle.temp_id_map)
    seen_creates: Dict[str, str] = {}

    # Phase 1: Register all created $tmp_* entities
    for op in bundle.operations:
        if TEMP_ID_PATTERN.match(op.target_id):
            if op.op == PatchOp.CREATE:
                if op.target_id in seen_creates:
                    errors.append(f"DUPLICATE_TEMP_ID: {op.target_id} created by both {seen_creates[op.target_id]} and {op.op_id}")
                    continue
                seen_creates[op.target_id] = op.op_id
                if op.target_id not in temp_map:
                    stable = op.target_id.replace("$tmp_", f"{op.domain.value[:-1]}_gen_", 1)
                    temp_map[op.target_id] = stable

    # Phase 2: Resolve all references across operations and runtime_adjustments
    raw = bundle.model_dump(mode="json")
    unresolved: Set[str] = set()
    raw["operations"] = _replace_temp_ids_in_obj(raw["operations"], temp_map, unresolved)
    raw["runtime_adjustments"] = _replace_temp_ids_in_obj(raw["runtime_adjustments"], temp_map, unresolved)
    raw["temp_id_map"] = temp_map

    for u in sorted(unresolved):
        errors.append(f"UNRESOLVED_TEMP_ID: {u} referenced without matching create operation or mapping")

    resolved_bundle = ContentUpdateBundle.model_validate(raw)
    return resolved_bundle, temp_map, errors


def apply_bundle_to_candidate(
    world_s1: WorldSnapshot,
    bundle: ContentUpdateBundle,
) -> Tuple[Dict[str, Any], List[str]]:
    """
    Pure-function projection: S1 + ContentUpdateBundle -> Candidate World dict (NEVER mutates S1).
    Updates state_stage to CANDIDATE_UNCOMMITTED and recomputes canonical SHA-256 state_hash (fixes P2-003).
    """
    errors: List[str] = []
    if bundle.base_world_version != world_s1.world_version:
        errors.append(
            f"STALE_WORLD_VERSION: bundle base_world_version={bundle.base_world_version} != S1 world_version={world_s1.world_version}"
        )
    if bundle.base_state_hash != world_s1.state_hash:
        errors.append(
            f"BASE_HASH_MISMATCH: bundle base_state_hash={bundle.base_state_hash} != S1 state_hash={world_s1.state_hash}"
        )

    resolved_bundle, _, temp_errors = resolve_temp_ids_two_phase(bundle)
    errors.extend(temp_errors)

    cand = copy.deepcopy(world_s1.model_dump(mode="json"))
    defs = cand["content_definitions"]

    for op in resolved_bundle.operations:
        dom = op.domain.value
        domain_map = defs.setdefault(dom, {})
        tid = op.target_id
        if op.op == PatchOp.NOOP:
            continue
        elif op.op == PatchOp.CREATE:
            if tid in domain_map:
                errors.append(f"CREATE_ALREADY_EXISTS: {dom}.{tid} already exists (op={op.op_id})")
                continue
            entity_obj = copy.deepcopy(op.patch)
            entity_obj.setdefault("id", tid)
            domain_map[tid] = entity_obj
        elif op.op == PatchOp.UPDATE:
            if tid not in domain_map:
                errors.append(f"UPDATE_TARGET_MISSING: {dom}.{tid} does not exist (op={op.op_id})")
                continue
            domain_map[tid] = recursive_merge(domain_map[tid], op.patch)
        elif op.op == PatchOp.DEACTIVATE:
            if tid not in domain_map:
                errors.append(f"DEACTIVATE_TARGET_MISSING: {dom}.{tid} does not exist (op={op.op_id})")
                continue
            merged_patch = copy.deepcopy(op.patch)
            merged_patch["status"] = "inactive"
            domain_map[tid] = recursive_merge(domain_map[tid], merged_patch)
        elif op.op == PatchOp.REMOVE:
            if tid not in domain_map:
                errors.append(f"REMOVE_TARGET_MISSING: {dom}.{tid} does not exist (op={op.op_id})")
                continue
            del domain_map[tid]

    rt = cand["runtime_state"]
    for adj in resolved_bundle.runtime_adjustments:
        set_by_dot_path(rt, adj.path, adj.value)

    cand["state_stage"] = StateStage.CANDIDATE_UNCOMMITTED.value
    cand["state_hash"] = compute_world_state_hash(cand)
    return cand, errors


def compute_state_diff(state_a: Dict[str, Any], state_b: Dict[str, Any]) -> Dict[str, Tuple[Any, Any]]:
    """Compute canonical dot-path diff across content_definitions and runtime_state."""
    flat_a = flatten_dot_paths({
        "content_definitions": state_a.get("content_definitions", {}),
        "runtime_state": state_a.get("runtime_state", {}),
        "world_history": state_a.get("world_history", {}),
    })
    flat_b = flatten_dot_paths({
        "content_definitions": state_b.get("content_definitions", {}),
        "runtime_state": state_b.get("runtime_state", {}),
        "world_history": state_b.get("world_history", {}),
    })
    diffs: Dict[str, Tuple[Any, Any]] = {}
    all_keys = set(flat_a.keys()) | set(flat_b.keys())
    for k in sorted(all_keys):
        va = flat_a.get(k, "__MISSING__")
        vb = flat_b.get(k, "__MISSING__")
        if va != vb:
            diffs[k] = (va, vb)
    return diffs
