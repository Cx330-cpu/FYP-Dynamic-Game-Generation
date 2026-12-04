"""
Layer A deterministic rules of the SharedValidator (IMP-602).

All rules read plain WorldSnapshot dicts (model_dump(mode="json")) and never mutate them.
They return `Finding`s; validator.py attributes them to operations, assigns stable ids and
converts them to v1.2.1 ConflictRecords.

- Referential integrity (`check_references`): missing, wrong-domain and unavailable
  targets, distinguishing required fields, inactive referrers and history references.
  Content cycles are legal and never reported here.
- Engine compatibility (`check_bundle_capabilities`, `check_candidate_capabilities`):
  the candidate may only use what the real EngineCapabilities declare. Empty lists mean
  "the engine has none"; nothing is filled in by default.
- World-state integrity (`check_state_integrity`): computed from the actual S1 -> candidate
  difference, not from what operations claim to touch.

Rules are identical for every caller; there is no architecture parameter.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, replace
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from app.contracts import ConflictCategory, ConflictSeverity, ContentUpdateBundle, EngineCapabilities, EvidenceStatus, PatchOp
from app.core.json_compare import json_type_aware_diff
from app.services.references import (
    DOMAINS,
    condition_predicates,
    entity_index,
    extract_references,
    iter_conditions,
    iter_effects,
)

LAYER_DET = "LAYER_A_DETERMINISTIC"
LAYER_FUNC = "LAYER_A_FUNCTIONAL"
UNAVAILABLE_STATUSES = ("inactive", "removed")
BLOCKING, WARNING, INFO = ConflictSeverity.BLOCKING, ConflictSeverity.WARNING, ConflictSeverity.INFO


@dataclass(frozen=True)
class Finding:
    category: ConflictCategory
    subtype: str
    severity: ConflictSeverity
    layer: str
    constraint: str
    evidence: str
    entities: Tuple[str, ...] = ()
    field_path: Optional[str] = None
    operations: Tuple[str, ...] = ()
    adjustments: Tuple[str, ...] = ()
    tasks: Tuple[str, ...] = ()
    evidence_status: EvidenceStatus = EvidenceStatus.DETERMINISTICALLY_PROVEN
    epistemic_note: Optional[str] = None
    stage: str = ""
    details: Dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    def location_key(self) -> str:
        """Stable locator independent of attribution, severity and wording."""
        basis = [self.constraint, self.subtype, sorted(self.entities), self.field_path or ""]
        return "sha256:" + hashlib.sha256(json.dumps(basis, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    def fingerprint(self) -> str:
        basis = [self.location_key(), sorted(self.operations), sorted(self.adjustments)]
        return "sha256:" + hashlib.sha256(json.dumps(basis, sort_keys=True).encode("utf-8")).hexdigest()

    def with_(self, **kw: Any) -> "Finding":
        return replace(self, **kw)


def _status(snapshot: Mapping[str, Any], domain: str, eid: str) -> Optional[str]:
    ent = snapshot.get("content_definitions", {}).get(domain, {}).get(eid)
    return ent.get("status", "active") if isinstance(ent, Mapping) else None


# --------------------------------------------------------------------------- references


def _local_target_exists(snapshot: Mapping[str, Any], target_domain: str, target_id: str, scope: Optional[str]) -> Tuple[bool, str]:
    defs = snapshot.get("content_definitions", {})
    if target_domain == "dialogue_node":
        return target_id in (defs.get("dialogues", {}).get(scope, {}).get("nodes") or {}), f"dialogue '{scope}' nodes"
    if target_domain == "poi_anchor":
        return target_id in (defs.get("regions", {}).get(scope, {}).get("poi_anchors") or {}), f"region '{scope}' poi_anchors"
    if target_domain == "region_exit":
        return target_id in (defs.get("regions", {}).get(scope, {}).get("exits") or {}), f"region '{scope}' exits"
    if target_domain == "quest_objective":
        return target_id in (defs.get("quests", {}).get(scope, {}).get("objectives") or {}), f"quest '{scope}' objectives"
    return False, target_domain


def check_references(snapshot: Mapping[str, Any]) -> List[Finding]:
    out: List[Finding] = []
    idx = entity_index(snapshot)
    for ref in extract_references(snapshot):
        if ref.kind == "history":
            continue  # history may legally name removed, dead or deactivated entities
        if ref.source_domain in DOMAINS:
            referrer_status = _status(snapshot, ref.source_domain, ref.source_id)
            referrer_active = referrer_status == "active"
        else:
            referrer_status, referrer_active = "runtime", True
        entities = tuple(e for e in (ref.source_id, ref.target_id) if e)
        if not ref.target_id:
            continue
        if ref.target_domain in ("dialogue_node", "poi_anchor", "region_exit", "quest_objective"):
            if ref.scope is None:
                continue  # the scope reference itself is reported separately when missing
            ok, where = _local_target_exists(snapshot, ref.target_domain, ref.target_id, ref.scope)
            if not ok:
                out.append(
                    Finding(
                        ConflictCategory.STRUCTURAL, "DANGLING_LOCAL_REFERENCE", BLOCKING if referrer_active else WARNING, LAYER_DET,
                        f"{ref.target_domain}_exists",
                        f"{ref.field_path} = '{ref.target_id}' is not among {where}",
                        entities, ref.field_path, stage="referential_integrity",
                    )
                )
            continue
        if ref.target_id not in idx or ref.target_domain not in idx[ref.target_id]:
            wrong = idx.get(ref.target_id)
            subtype = "WRONG_DOMAIN_REFERENCE" if wrong else "DANGLING_REFERENCE"
            evidence = (
                f"{ref.field_path} = '{ref.target_id}' must be a {ref.target_domain} id but it is defined in {wrong}"
                if wrong else f"{ref.field_path} = '{ref.target_id}' does not exist in {ref.target_domain}"
            )
            note = None if referrer_active else f"referrer status is '{referrer_status}', so the reference is not used by active content"
            out.append(
                Finding(
                    ConflictCategory.STRUCTURAL, subtype, BLOCKING if referrer_active else WARNING, LAYER_DET,
                    f"{ref.target_domain}_reference_resolves", evidence, entities, ref.field_path,
                    epistemic_note=note, stage="referential_integrity",
                )
            )
            continue
        target_status = _status(snapshot, ref.target_domain, ref.target_id)
        if referrer_active and target_status in UNAVAILABLE_STATUSES:
            out.append(
                Finding(
                    ConflictCategory.STRUCTURAL, "REFERENCE_TO_UNAVAILABLE_ENTITY", BLOCKING if ref.required else WARNING, LAYER_DET,
                    f"{ref.target_domain}_reference_target_available",
                    f"active {ref.source_domain} '{ref.source_id}' uses {ref.field_path} = '{ref.target_id}', whose status is '{target_status}'",
                    entities, ref.field_path,
                    epistemic_note=None if ref.required else "optional association; kept as a warning",
                    stage="referential_integrity",
                )
            )
    return out


# --------------------------------------------------------------------------- engine compatibility


def check_bundle_capabilities(bundle: ContentUpdateBundle, caps: EngineCapabilities) -> List[Finding]:
    """Operation-level capability check; runs on the parsed bundle even if patching fails."""
    out: List[Finding] = []
    allowed = set(caps.allowed_patch_ops)
    for i, op in enumerate(bundle.operations):
        if op.op == PatchOp.NOOP:
            continue  # declares no change and needs no engine capability
        if op.op.value not in allowed:
            out.append(
                Finding(
                    ConflictCategory.STRUCTURAL, "ENGINE_PATCH_OP_UNSUPPORTED", BLOCKING, LAYER_DET, "patch_op_in_engine_capabilities",
                    f"operation {op.op_id} uses op '{op.op.value}' on {op.domain.value}.{op.target_id}; "
                    f"EngineCapabilities.allowed_patch_ops = {sorted(allowed)}",
                    (op.target_id,), f"bundle.operations[{i}].op", (op.op_id,), (), (op.task_id,), stage="bundle_engine_compatibility",
                )
            )
    if bundle.runtime_adjustments and not allowed:
        for i, adj in enumerate(bundle.runtime_adjustments):
            out.append(
                Finding(
                    ConflictCategory.STRUCTURAL, "ENGINE_RUNTIME_ADJUSTMENT_UNSUPPORTED", BLOCKING, LAYER_DET,
                    "runtime_adjustment_requires_engine_patch_applier",
                    f"runtime adjustment {adj.adjustment_id} writes '{adj.path}', but EngineCapabilities.allowed_patch_ops is empty: "
                    "the engine declares no patch applier",
                    (), f"bundle.runtime_adjustments[{i}].path", (), (adj.adjustment_id,), (adj.task_id,),
                    epistemic_note="v1.2.1 has no dedicated capability for runtime adjustments; interpretation pending researcher confirmation",
                    stage="bundle_engine_compatibility",
                )
            )
    return out


def check_candidate_capabilities(snapshot: Mapping[str, Any], caps: EngineCapabilities) -> List[Finding]:
    out: List[Finding] = []
    defs = snapshot.get("content_definitions", {})

    def unsupported(subtype: str, constraint: str, eid: str, path: str, value: Any, allowed: Sequence[str]) -> None:
        out.append(
            Finding(
                ConflictCategory.STRUCTURAL, subtype, BLOCKING, LAYER_DET, constraint,
                f"{path} = '{value}' is not supported by the engine (allowed: {sorted(allowed)})",
                (eid,), path, stage="engine_compatibility",
            )
        )

    for rid, reg in defs.get("regions", {}).items():
        if reg.get("tile_theme") not in caps.valid_tile_themes:
            unsupported("ENGINE_TILE_THEME_UNSUPPORTED", "tile_theme_in_engine_capabilities", rid,
                        f"content_definitions.regions.{rid}.tile_theme", reg.get("tile_theme"), caps.valid_tile_themes)
    for nid, npc in defs.get("npcs", {}).items():
        if npc.get("archetype_prefab") not in caps.valid_npc_prefabs:
            unsupported("ENGINE_NPC_PREFAB_UNSUPPORTED", "npc_prefab_in_engine_capabilities", nid,
                        f"content_definitions.npcs.{nid}.archetype_prefab", npc.get("archetype_prefab"), caps.valid_npc_prefabs)
    for iid, item in defs.get("items", {}).items():
        if item.get("archetype_prefab") not in caps.valid_item_prefabs:
            unsupported("ENGINE_ITEM_PREFAB_UNSUPPORTED", "item_prefab_in_engine_capabilities", iid,
                        f"content_definitions.items.{iid}.archetype_prefab", item.get("archetype_prefab"), caps.valid_item_prefabs)
    for eid, enc in defs.get("encounters", {}).items():
        for i, grp in enumerate(enc.get("enemies") or []):
            if grp.get("archetype_prefab") not in caps.valid_enemy_prefabs:
                unsupported("ENGINE_ENEMY_PREFAB_UNSUPPORTED", "enemy_prefab_in_engine_capabilities", eid,
                            f"content_definitions.encounters.{eid}.enemies[{i}].archetype_prefab", grp.get("archetype_prefab"), caps.valid_enemy_prefabs)
    for dom, eid, path, cond in iter_conditions(snapshot):
        for pred in sorted(set(condition_predicates(cond))):
            if pred not in caps.allowed_condition_predicates:
                unsupported("ENGINE_CONDITION_PREDICATE_UNSUPPORTED", "condition_predicate_in_engine_capabilities", eid,
                            f"{path}.predicate", pred, caps.allowed_condition_predicates)
    for dom, eid, path, eff in iter_effects(snapshot):
        if isinstance(eff, Mapping) and eff.get("op") not in caps.allowed_effect_ops:
            unsupported("ENGINE_EFFECT_OP_UNSUPPORTED", "effect_op_in_engine_capabilities", eid,
                        f"{path}.op", eff.get("op"), caps.allowed_effect_ops)
    return out


# --------------------------------------------------------------------------- world-state integrity

_MISSING = object()


def _get(root: Any, *keys: str) -> Any:
    cur = root
    for k in keys:
        if not isinstance(cur, Mapping) or k not in cur:
            return _MISSING
        cur = cur[k]
    return cur


def _changed(a: Any, b: Any) -> bool:
    if a is _MISSING or b is _MISSING:
        return a is not b
    return bool(json_type_aware_diff(a, b, limit=1))


IMMUTABLE_RUNTIME_DOMAINS = ("npc_runtime", "quest_runtime", "encounter_runtime", "faction_affinity")


def immutable_entity_ids(s1: Mapping[str, Any]) -> Set[str]:
    hist = s1.get("world_history", {})
    ids = set(hist.get("immutable_history_ids") or [])
    for ev in hist.get("recent_events") or []:
        ids.update(ev.get("immutable_entity_refs") or [])
    for qid, qrt in (s1.get("runtime_state", {}).get("quest_runtime") or {}).items():
        if qrt.get("state") in ("completed", "failed"):
            ids.add(qid)
    return ids


def check_state_integrity(s1: Mapping[str, Any], cand: Mapping[str, Any]) -> List[Finding]:
    out: List[Finding] = []

    def block(subtype: str, constraint: str, evidence: str, entities: Iterable[str], path: str) -> None:
        out.append(Finding(ConflictCategory.WORLD_STATE, subtype, BLOCKING, LAYER_DET, constraint, evidence,
                           tuple(entities), path, stage="world_state_integrity"))

    if _changed(s1.get("world_history", {}), cand.get("world_history", {})):
        diffs = json_type_aware_diff(s1.get("world_history", {}), cand.get("world_history", {}), path="world_history", limit=5)
        block("IMMUTABLE_HISTORY_VIOLATION", "world_history_unchanged",
              f"candidate world_history differs from S1 at {[d.path for d in diffs]}", (), diffs[0].path if diffs else "world_history")

    s1_ps, c_ps = _get(s1, "runtime_state", "player_state"), _get(cand, "runtime_state", "player_state")
    if isinstance(s1_ps, Mapping):
        for key in sorted(set(s1_ps) | set(c_ps if isinstance(c_ps, Mapping) else {})):
            a, b = _get(s1_ps, key), _get(c_ps, key)
            if _changed(a, b):
                block("PLAYER_OUTCOME_OVERRIDE", "committed_player_state_unchanged",
                      f"runtime_state.player_state.{key} is a Godot-committed player outcome: S1 {a if a is not _MISSING else '<absent>'!r} "
                      f"-> candidate {b if b is not _MISSING else '<absent>'!r}", ("player",), f"runtime_state.player_state.{key}")

    for eid, ert in (_get(s1, "runtime_state", "encounter_runtime") or {}).items():
        if ert.get("defeated") is True and _get(cand, "runtime_state", "encounter_runtime", eid, "defeated") is not True:
            block("DEFEATED_ENCOUNTER_REVERSAL", "defeated_encounters_stay_defeated",
                  f"encounter '{eid}' is defeated in S1 but not in the candidate", (eid,), f"runtime_state.encounter_runtime.{eid}.defeated")

    for nid, nrt in (_get(s1, "runtime_state", "npc_runtime") or {}).items():
        if nrt.get("alive") is False:
            after = _get(cand, "runtime_state", "npc_runtime", nid, "alive")
            if after is not False:
                block("DEAD_NPC_REVIVAL" if after is True else "DEAD_NPC_FACT_DELETED", "dead_npcs_stay_dead",
                      f"NPC '{nid}' is dead in S1; candidate alive = {after if after is not _MISSING else '<absent>'!r}",
                      (nid,), f"runtime_state.npc_runtime.{nid}.alive")

    for qid, qrt in (_get(s1, "runtime_state", "quest_runtime") or {}).items():
        c_qrt = _get(cand, "runtime_state", "quest_runtime", qid)
        if qrt.get("state") in ("completed", "failed") and (not isinstance(c_qrt, Mapping) or c_qrt.get("state") != qrt.get("state")):
            block("QUEST_OUTCOME_REVERSAL", "completed_or_failed_quests_keep_state",
                  f"quest '{qid}' is '{qrt.get('state')}' in S1; candidate state = {c_qrt.get('state') if isinstance(c_qrt, Mapping) else '<absent>'!r}",
                  (qid,), f"runtime_state.quest_runtime.{qid}.state")
        done = set(qrt.get("completed_objectives") or [])
        c_done = set(c_qrt.get("completed_objectives") or []) if isinstance(c_qrt, Mapping) else set()
        if done - c_done:
            block("COMPLETED_OBJECTIVE_REVERSAL", "completed_objectives_not_removed",
                  f"quest '{qid}' loses completed objectives {sorted(done - c_done)}", (qid,), f"runtime_state.quest_runtime.{qid}.completed_objectives")

    for key, value in (_get(s1, "runtime_state", "world_flags") or {}).items():
        after = _get(cand, "runtime_state", "world_flags", key)
        if _changed(value, after):
            block("COMMITTED_WORLD_FLAG_OVERRIDE", "existing_world_flags_unchanged",
                  f"world flag '{key}' is committed runtime state: S1 {value!r} -> candidate {after if after is not _MISSING else '<absent>'!r}",
                  (key,), f"runtime_state.world_flags.{key}")

    s1_defs, c_defs = s1.get("content_definitions", {}), cand.get("content_definitions", {})
    for eid in sorted(immutable_entity_ids(s1)):
        for dom in DOMAINS:
            before, after = _get(s1_defs, dom, eid), _get(c_defs, dom, eid)
            if before is _MISSING and after is _MISSING:
                continue
            if _changed(before, after):
                block("IMMUTABLE_ENTITY_MODIFIED", "immutable_history_entities_unchanged",
                      f"{dom}.{eid} is an immutable historical entity (history reference or completed/failed quest) and the candidate "
                      f"{'creates' if before is _MISSING else 'removes' if after is _MISSING else 'modifies'} it",
                      (eid,), f"content_definitions.{dom}.{eid}")
        # MI-001: runtime adjustments must not mutate an immutable historical entity either
        for rt_dom in IMMUTABLE_RUNTIME_DOMAINS:
            before, after = _get(s1, "runtime_state", rt_dom, eid), _get(cand, "runtime_state", rt_dom, eid)
            if (before is not _MISSING or after is not _MISSING) and _changed(before, after):
                block("IMMUTABLE_ENTITY_RUNTIME_MODIFIED", "immutable_history_entities_runtime_unchanged",
                      f"runtime_state.{rt_dom}.{eid} belongs to an immutable historical entity and the candidate "
                      f"changes it: S1 {before if before is not _MISSING else '<absent>'!r} -> candidate "
                      f"{after if after is not _MISSING else '<absent>'!r}",
                      (eid,), f"runtime_state.{rt_dom}.{eid}")
    return out
