"""
Formal v1.2.0 patch semantics (File 04 section 4.1), migrated from the Task 3.10
reference contracts/engine/patch_processor.py and validator.py.

- dict + dict: recursive key-by-key merge;
- list: atomic whole-array replacement (never index splicing);
- None: kept as an explicit null (nullable fields such as lock_item_id);
- "__DELETE__": removes the key;
- scalar: direct replacement.

The write-set helpers are shared with the future IMP-602 Validator so that conflict
rules exist in exactly one place.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

DELETE_SENTINEL = "__DELETE__"
REMOVED_ENTITY = "__REMOVED__"
_MISSING = object()


def recursive_merge(base: Any, patch: Any) -> Any:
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
    """Flatten nested dicts into dot-paths; lists and scalars are leaves, empty dicts are kept."""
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
    """True if the paths are equal or one is an ancestor of the other."""
    if path_a == path_b:
        return True
    return path_a.startswith(path_b + ".") or path_b.startswith(path_a + ".")


def get_by_dot_path(root: Any, dot_path: str) -> Tuple[bool, Any]:
    cur = root
    for part in dot_path.split(".") if dot_path else []:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def compute_state_diff(state_a: Dict[str, Any], state_b: Dict[str, Any]) -> Dict[str, Tuple[Any, Any]]:
    """Dot-path diff across content_definitions, runtime_state and world_history."""
    keys = ("content_definitions", "runtime_state", "world_history")
    flat_a = flatten_dot_paths({k: state_a.get(k, {}) for k in keys})
    flat_b = flatten_dot_paths({k: state_b.get(k, {}) for k in keys})
    diffs: Dict[str, Tuple[Any, Any]] = {}
    for k in sorted(set(flat_a) | set(flat_b)):
        va = flat_a.get(k, "__MISSING__")
        vb = flat_b.get(k, "__MISSING__")
        if va != vb or type(va) is not type(vb):
            diffs[k] = (va, vb)
    return diffs


@dataclass(frozen=True)
class WriteRecord:
    """One declared write: a full dot-path from the WorldSnapshot root and the value written there."""

    path: str
    value: Any
    writer_id: str
    writer_kind: str  # "operation" | "runtime_adjustment"
    task_id: str


def _value_at_relative_path(value: Any, relative: str) -> Any:
    found, sub = get_by_dot_path(value, relative)
    return sub if found else _MISSING


def writes_compatible(a: WriteRecord, b: WriteRecord) -> bool:
    """
    Two overlapping writes are compatible only if they agree:
    same path -> equal values; ancestor/descendant -> the ancestor value already
    contains exactly the descendant value at that sub-path.
    """
    if a.path == b.path:
        return a.value == b.value and type(a.value) is type(b.value)
    parent, child = (a, b) if b.path.startswith(a.path + ".") else (b, a)
    sub = _value_at_relative_path(parent.value, child.path[len(parent.path) + 1:])
    if sub is _MISSING:
        return False
    return sub == child.value and type(sub) is type(child.value)


def find_write_conflicts(writes: List[WriteRecord]) -> List[Tuple[WriteRecord, WriteRecord]]:
    """Pairs of writes from different writers on overlapping paths with incompatible values."""
    conflicts: List[Tuple[WriteRecord, WriteRecord]] = []
    seen = set()
    for i, a in enumerate(writes):
        for b in writes[i + 1:]:
            if a.writer_id == b.writer_id or not paths_overlap(a.path, b.path):
                continue
            if writes_compatible(a, b):
                continue
            key = (min(a.writer_id, b.writer_id), max(a.writer_id, b.writer_id), min(a.path, b.path), max(a.path, b.path))
            if key not in seen:
                seen.add(key)
                conflicts.append((a, b))
    return conflicts


def first_protected_overlap(path: str, protected_paths: List[str]) -> Optional[str]:
    for p in protected_paths:
        if paths_overlap(path, p):
            return p
    return None
