"""
Contract-aware two-phase `$tmp_*` resolution (File 04 section 4.2).

Phase 1 registers every `$tmp_*` created by a `create` operation and maps it to a
stable ID. Phase 2 rewrites only fields that the v1.2.0 contracts declare as entity
IDs, so narrative text is never touched. No topological sort is used, so legal
content cycles (A references B, B references A) resolve naturally.

Differences from the Task 3.10 reference `resolve_temp_ids_two_phase`:
- the reference rewrote any string value or dict key that fully matched the pattern;
  this version rewrites declared ID fields only and reports leftovers elsewhere as warnings;
- runtime-adjustment path segments that hold entity IDs are resolved
  (e.g. `npc_runtime.$tmp_guard.alive`), which the reference did not do;
- malformed `$tmp_` IDs, stable-ID collisions and collisions with S1 are reported;
- `temp_id_map` entries without a matching `create`, malformed permanent IDs and
  `$tmp_*` references placed in an ID field of a different domain are rejected.

Stable IDs are unique across all domains (an ID may not be reused by another domain).
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from app.contracts import TEMP_ID_PATTERN, ContentUpdateBundle, PatchOp

TEMP_PREFIX = "$tmp_"
# Permanent IDs are used as dot-path segments, so '.', '$', whitespace and upper case are excluded.
STABLE_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,127}$")


# --- Declarative map of ID-bearing fields (mirrors app/contracts/world.py) ---

class _Id:
    """A string field holding an ID of entities in `domain`."""

    def __init__(self, domain: str) -> None:
        self.domain = domain


class _ListOf:
    def __init__(self, item: Any) -> None:
        self.item = item


class _DictOf:
    """Dict whose values follow `value`; keys are free-form (e.g. node or exit names)."""

    def __init__(self, value: Any) -> None:
        self.value = value


class _IdKeyedDict:
    """Dict whose keys are IDs of entities in `domain` and whose values follow `value` (None = opaque)."""

    def __init__(self, domain: str, value: Any = None) -> None:
        self.domain = domain
        self.value = value


REGION, NPC, ITEM = _Id("regions"), _Id("npcs"), _Id("items")
DIALOGUE, QUEST, ENCOUNTER = _Id("dialogues"), _Id("quests"), _Id("encounters")
CONDITION: Dict[str, Any] = {"item_id": ITEM, "region_id": REGION, "encounter_id": ENCOUNTER, "npc_id": NPC}
CONDITION["conditions"] = _ListOf(CONDITION)
EFFECT: Dict[str, Any] = {"item_id": ITEM, "npc_id": NPC, "encounter_id": ENCOUNTER, "region_id": REGION}

DOMAIN_ID_FIELDS: Dict[str, Dict[str, Any]] = {
    "regions": {
        "id": REGION,
        "exits": _DictOf({"target_region_id": REGION, "lock_item_id": ITEM, "unlock_condition": CONDITION}),
    },
    "npcs": {
        "id": NPC,
        "home_region_id": REGION,
        "active_dialogue_id": DIALOGUE,
        "inventory_stock": _ListOf(ITEM),
        "relationships": _IdKeyedDict("npcs"),
    },
    "items": {"id": ITEM, "effects": _ListOf(EFFECT)},
    "dialogues": {
        "id": DIALOGUE,
        "speaker_npc_id": NPC,
        "nodes": _DictOf({"choices": _ListOf({"condition": CONDITION, "effects": _ListOf(EFFECT)})}),
    },
    "quests": {
        "id": QUEST,
        "giver_npc_id": NPC,
        "objectives": _DictOf({"completion_condition": CONDITION}),
        "rewards": {"items": _ListOf(ITEM)},
        "prerequisite_quest_ids": _ListOf(QUEST),
        "failure_condition": CONDITION,
    },
    "encounters": {"id": ENCOUNTER, "region_id": REGION, "leader_npc_id": NPC, "loot_table": _ListOf(ITEM)},
    "world_events": {
        "id": _Id("world_events"),
        "affected_region_ids": _ListOf(REGION),
        "affected_npc_ids": _ListOf(NPC),
        "trigger_condition": CONDITION,
        "effects": _ListOf(EFFECT),
    },
}

RUNTIME_ID_FIELDS: Dict[str, Any] = {
    "player_state": {
        "current_region_id": REGION,
        "equipped_weapon_id": ITEM,
        "inventory": _IdKeyedDict("items"),
    },
    "npc_runtime": _IdKeyedDict("npcs", {"region_id": REGION}),
    "quest_runtime": _IdKeyedDict("quests"),
    "encounter_runtime": _IdKeyedDict("encounters"),
}

Resolver = Callable[[str, str], str]


def _walk(value: Any, spec: Any, resolve: Resolver) -> Any:
    """Return a copy of `value` with every ID position described by `spec` resolved."""
    if spec is None:
        return copy.deepcopy(value)
    if isinstance(spec, _Id):
        return resolve(value, spec.domain) if isinstance(value, str) else copy.deepcopy(value)
    if isinstance(spec, _ListOf):
        return [_walk(v, spec.item, resolve) for v in value] if isinstance(value, list) else copy.deepcopy(value)
    if isinstance(spec, _DictOf):
        return {k: _walk(v, spec.value, resolve) for k, v in value.items()} if isinstance(value, dict) else copy.deepcopy(value)
    if isinstance(spec, _IdKeyedDict):
        if not isinstance(value, dict):
            return copy.deepcopy(value)
        return {resolve(k, spec.domain): _walk(v, spec.value, resolve) for k, v in value.items()}
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            return copy.deepcopy(value)
        return {k: _walk(v, spec.get(k), resolve) for k, v in value.items()}
    return copy.deepcopy(value)


def _resolve_runtime_path(segments: List[str], resolve: Resolver) -> Tuple[List[str], Any]:
    """Resolve ID segments of a runtime path; return (resolved segments, ID spec of the value at the path)."""
    out: List[str] = []
    spec: Any = RUNTIME_ID_FIELDS
    for seg in segments:
        if isinstance(spec, _IdKeyedDict):
            out.append(resolve(seg, spec.domain))
            spec = spec.value
        elif isinstance(spec, _DictOf):
            out.append(seg)
            spec = spec.value
        elif isinstance(spec, dict):
            out.append(seg)
            spec = spec.get(seg)
        else:
            out.append(seg)
            spec = None
    return out, spec


def _find_temp_strings(value: Any, path: str = "") -> List[Tuple[str, str]]:
    """All full-match `$tmp_*` strings (values or keys) left anywhere in `value`."""
    found: List[Tuple[str, str]] = []
    if isinstance(value, str):
        if TEMP_ID_PATTERN.match(value):
            found.append((path, value))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            found.extend(_find_temp_strings(v, f"{path}[{i}]"))
    elif isinstance(value, dict):
        for k, v in value.items():
            p = f"{path}.{k}" if path else str(k)
            if isinstance(k, str) and TEMP_ID_PATTERN.match(k):
                found.append((p, k))
            found.extend(_find_temp_strings(v, p))
    return found


@dataclass(frozen=True)
class TempIdIssue:
    code: str
    message: str
    op_id: Optional[str] = None
    adjustment_id: Optional[str] = None
    path: Optional[str] = None


@dataclass(frozen=True)
class TempIdRegistration:
    temp_id: str
    stable_id: str
    domain: str
    op_id: str
    source: str  # "bundle_temp_id_map" | "generated"


@dataclass
class TempIdResolution:
    resolved_bundle: Optional[ContentUpdateBundle]
    temp_id_map: Dict[str, str]
    registrations: List[TempIdRegistration] = field(default_factory=list)
    errors: List[TempIdIssue] = field(default_factory=list)
    warnings: List[TempIdIssue] = field(default_factory=list)


def generate_stable_id(domain: str, temp_id: str) -> str:
    return temp_id.replace(TEMP_PREFIX, f"{domain[:-1]}_gen_", 1)


def resolve_temp_ids(
    bundle: ContentUpdateBundle,
    existing_ids: Optional[Dict[str, Set[str]]] = None,
) -> TempIdResolution:
    """
    Two-phase resolution. `existing_ids` maps domain -> IDs already present in S1 and is
    used to reject generated IDs that would collide with permanent entities.
    Never mutates `bundle`.
    """
    existing_ids = existing_ids or {}
    errors: List[TempIdIssue] = []
    warnings: List[TempIdIssue] = []
    registrations: List[TempIdRegistration] = []

    temp_map: Dict[str, str] = {}
    for tid, stable in bundle.temp_id_map.items():
        if not TEMP_ID_PATTERN.match(tid):
            errors.append(TempIdIssue("INVALID_TEMP_ID", f"temp_id_map key '{tid}' does not match {TEMP_ID_PATTERN.pattern}", path=f"temp_id_map.{tid}"))
            continue
        if not STABLE_ID_PATTERN.match(stable):
            errors.append(
                TempIdIssue(
                    "INVALID_TEMP_ID_MAPPING",
                    f"temp_id_map['{tid}'] must map to a permanent ID matching {STABLE_ID_PATTERN.pattern}, got '{stable}'",
                    path=f"temp_id_map.{tid}",
                )
            )
            continue
        temp_map[tid] = stable

    # Phase 1 - registration
    created_by: Dict[str, str] = {}
    temp_domain: Dict[str, str] = {}
    permanent_creates: Dict[str, Tuple[str, str]] = {}
    for op in bundle.operations:
        tid = op.target_id
        dom = op.domain.value
        if tid.startswith(TEMP_PREFIX):
            if not TEMP_ID_PATTERN.match(tid):
                errors.append(TempIdIssue("INVALID_TEMP_ID", f"target_id '{tid}' does not match {TEMP_ID_PATTERN.pattern}", op_id=op.op_id))
                continue
            if op.op != PatchOp.CREATE:
                continue
            if tid in created_by:
                errors.append(TempIdIssue("DUPLICATE_TEMP_ID", f"{tid} created by both {created_by[tid]} and {op.op_id}", op_id=op.op_id))
                continue
            created_by[tid] = op.op_id
            temp_domain[tid] = dom
            source = "bundle_temp_id_map" if tid in temp_map else "generated"
            stable = temp_map.get(tid) or generate_stable_id(dom, tid)
            temp_map[tid] = stable
            registrations.append(TempIdRegistration(tid, stable, dom, op.op_id, source))
        elif op.op == PatchOp.CREATE:
            permanent_creates[tid] = (dom, op.op_id)

    for tid in bundle.temp_id_map:
        if tid in temp_map and tid not in created_by:
            errors.append(
                TempIdIssue(
                    "TEMP_ID_MAPPING_WITHOUT_CREATE",
                    f"temp_id_map declares '{tid}' -> '{temp_map[tid]}' but no create operation registers {tid}",
                    path=f"temp_id_map.{tid}",
                )
            )
            del temp_map[tid]

    existing_owner = {sid: dom for dom, ids in existing_ids.items() for sid in ids}
    stable_owner: Dict[str, TempIdRegistration] = {}
    for reg in registrations:
        if reg.stable_id in stable_owner:
            first = stable_owner[reg.stable_id]
            errors.append(
                TempIdIssue(
                    "DUPLICATE_STABLE_ID",
                    f"{reg.temp_id} ({reg.domain}) and {first.temp_id} ({first.domain}) both map to '{reg.stable_id}'",
                    op_id=reg.op_id,
                )
            )
        else:
            stable_owner[reg.stable_id] = reg
        if reg.stable_id in existing_owner:
            errors.append(
                TempIdIssue(
                    "TEMP_ID_COLLIDES_WITH_EXISTING",
                    f"{reg.temp_id} -> {reg.stable_id} already exists in S1 {existing_owner[reg.stable_id]}",
                    op_id=reg.op_id,
                )
            )
        if reg.stable_id in permanent_creates:
            dom, op_id = permanent_creates[reg.stable_id]
            errors.append(
                TempIdIssue("DUPLICATE_STABLE_ID", f"{reg.temp_id} -> {reg.stable_id} collides with permanent create {op_id} ({dom})", op_id=reg.op_id)
            )

    # Phase 2 - resolution of declared ID fields
    unresolved: List[Tuple[str, Optional[str], Optional[str]]] = []
    mismatched: List[Tuple[str, str, Optional[str], Optional[str]]] = []

    def make_resolver(op_id: Optional[str] = None, adjustment_id: Optional[str] = None) -> Resolver:
        def resolve(value: str, expected_domain: str) -> str:
            if not value.startswith(TEMP_PREFIX):
                return value
            if value in temp_map:
                if temp_domain.get(value, expected_domain) != expected_domain:
                    mismatched.append((value, expected_domain, op_id, adjustment_id))
                return temp_map[value]
            unresolved.append((value, op_id, adjustment_id))
            return value
        return resolve

    raw = bundle.model_dump(mode="json")
    for op_raw in raw["operations"]:
        resolver = make_resolver(op_id=op_raw["op_id"])
        op_raw["target_id"] = resolver(op_raw["target_id"], op_raw["domain"])
        op_raw["patch"] = _walk(op_raw["patch"], DOMAIN_ID_FIELDS[op_raw["domain"]], resolver)
        for p, s in _find_temp_strings(op_raw["patch"], "patch"):
            if s not in {u[0] for u in unresolved}:
                warnings.append(TempIdIssue("TEMP_ID_IN_NON_ID_FIELD", f"'{s}' at {p} is not a contract ID field and was not rewritten", op_id=op_raw["op_id"], path=p))

    for adj_raw in raw["runtime_adjustments"]:
        resolver = make_resolver(adjustment_id=adj_raw["adjustment_id"])
        path = adj_raw["path"]
        prefix = "runtime_state."
        segments = (path[len(prefix):] if path.startswith(prefix) else path).split(".")
        resolved_segments, value_spec = _resolve_runtime_path(segments, resolver)
        adj_raw["path"] = (prefix if path.startswith(prefix) else "") + ".".join(resolved_segments)
        adj_raw["value"] = _walk(adj_raw["value"], value_spec, resolver)
        for p, s in _find_temp_strings(adj_raw["value"], "value"):
            if s not in {u[0] for u in unresolved}:
                warnings.append(TempIdIssue("TEMP_ID_IN_NON_ID_FIELD", f"'{s}' at {p} is not a contract ID field and was not rewritten", adjustment_id=adj_raw["adjustment_id"], path=p))

    seen_unresolved = set()
    for value, op_id, adj_id in unresolved:
        if (value, op_id, adj_id) in seen_unresolved:
            continue
        seen_unresolved.add((value, op_id, adj_id))
        errors.append(TempIdIssue("UNRESOLVED_TEMP_ID", f"{value} is referenced without a matching create operation or temp_id_map entry", op_id=op_id, adjustment_id=adj_id))

    seen_mismatch = set()
    for value, expected, op_id, adj_id in mismatched:
        if (value, expected, op_id, adj_id) in seen_mismatch:
            continue
        seen_mismatch.add((value, expected, op_id, adj_id))
        errors.append(
            TempIdIssue(
                "TEMP_ID_DOMAIN_MISMATCH",
                f"{value} is created in {temp_domain[value]} but referenced where a {expected} ID is required",
                op_id=op_id,
                adjustment_id=adj_id,
            )
        )

    raw["temp_id_map"] = dict(sorted(temp_map.items()))
    resolved = ContentUpdateBundle.model_validate(raw) if not errors else None
    return TempIdResolution(resolved, dict(temp_map), registrations, errors, warnings)
