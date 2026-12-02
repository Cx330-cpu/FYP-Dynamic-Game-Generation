"""
contracts/engine/validator.py — Shared Deterministic & Functional Validator (Layer A).
Closes Audit P0-001 (immutable history via create/runtime_adjustments),
P0-002 (dead NPC revival via runtime_adjustments),
P0-005 (iterative lock-key fixpoint BFS + target NPC reachability),
P1-002 (nested dot-path write conflicts),
P1-005 (mandatory provenance),
P2-002 (deduplicated read_write_overlaps).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from contracts.models.common import (
    ConflictCategory,
    ConflictSeverity,
    EvidenceStatus,
    PatchOp,
    ValidationMode,
)
from contracts.models.coordination import ContentUpdateBundle
from contracts.models.validation_repair import (
    ConflictRecord,
    ReadWriteOverlap,
    ValidationCheckSummary,
    ValidationReport,
)
from contracts.models.world import EngineCapabilities, WorldSnapshot

from .patch_processor import (
    apply_bundle_to_candidate,
    flatten_dot_paths,
    get_by_dot_path,
    paths_overlap,
    resolve_temp_ids_two_phase,
)


def _extract_condition_refs(cond: Optional[Dict[str, Any]]) -> Tuple[Set[str], Set[str], Set[str]]:
    """Extract (region_ids, item_ids, npc_ids) referenced inside a declarative condition tree."""
    regions, items, npcs = set(), set(), set()
    if not isinstance(cond, dict):
        return regions, items, npcs
    if cond.get("region_id"):
        regions.add(cond["region_id"])
    if cond.get("item_id"):
        items.add(cond["item_id"])
    if cond.get("npc_id"):
        npcs.add(cond["npc_id"])
    for sub in cond.get("conditions") or []:
        r, i, n = _extract_condition_refs(sub)
        regions |= r
        items |= i
        npcs |= n
    return regions, items, npcs


def _iterative_lock_key_reachability(
    cand: Dict[str, Any],
    max_steps: int = 200,
) -> Tuple[Set[str], Set[str], bool]:
    """
    Bounded iterative lock/key fixpoint BFS (closes Audit P0-005).
    - Starts from player_state.current_region_id and player_state.inventory items.
    - Unlocks exits when exit.locked is False OR exit.lock_item_id is in obtainable_items.
    - Collects items from active encounters' loot_table and active NPCs' inventory_stock in reachable regions.
    Returns (reachable_regions, obtainable_items, inconclusive_budget_hit).
    """
    defs = cand.get("content_definitions", {})
    rt = cand.get("runtime_state", {})
    regions = defs.get("regions", {})
    encounters = defs.get("encounters", {})
    npcs = defs.get("npcs", {})
    npc_rt = rt.get("npc_runtime", {})

    start_region = rt.get("player_state", {}).get("current_region_id")
    if not start_region or start_region not in regions or regions[start_region].get("status") != "active":
        return set(), set(), False

    reachable: Set[str] = {start_region}
    obtainable_items: Set[str] = {
        item_id for item_id, qty in rt.get("player_state", {}).get("inventory", {}).items() if qty and qty > 0
    }

    steps = 0
    changed = True
    while changed:
        changed = False
        steps += 1
        if steps > max_steps:
            return reachable, obtainable_items, True

        # Collect obtainable items in currently reachable active regions
        for enc_id, enc in encounters.items():
            if enc.get("status") == "active" and enc.get("region_id") in reachable:
                for it in enc.get("loot_table", []):
                    if it not in obtainable_items:
                        obtainable_items.add(it)
                        changed = True
        for npc_id, npc in npcs.items():
            n_rt = npc_rt.get(npc_id, {})
            loc = n_rt.get("region_id", npc.get("home_region_id"))
            if npc.get("status") == "active" and n_rt.get("alive", True) and loc in reachable:
                for it in npc.get("inventory_stock", []):
                    if it not in obtainable_items:
                        obtainable_items.add(it)
                        changed = True

        # Expand reachable regions through unlocked exits or exits whose lock_item_id is obtainable
        for reg_id in list(reachable):
            reg = regions.get(reg_id, {})
            for _, ex in reg.get("exits", {}).items():
                dst = ex.get("target_region_id")
                if not dst or dst not in regions or regions[dst].get("status") != "active":
                    continue
                locked = bool(ex.get("locked", False))
                key_id = ex.get("lock_item_id")
                if (not locked) or (key_id and key_id in obtainable_items):
                    if dst not in reachable:
                        reachable.add(dst)
                        changed = True

    return reachable, obtainable_items, False


def validate_candidate_bundle(
    world_s1: WorldSnapshot,
    bundle: ContentUpdateBundle,
    capabilities: EngineCapabilities,
    injected_semantic_conflicts: Optional[List[ConflictRecord]] = None,
    semantic_mode: ValidationMode = ValidationMode.MOCK_SEMANTIC,
    search_budget_steps: int = 200,
) -> ValidationReport:
    """
    Runs full Layer A Deterministic + Functional Validation (and attaches Layer B semantic records if provided).
    Does NOT mutate world_s1 or bundle.
    """
    conflicts: List[ConflictRecord] = []
    checks: List[ValidationCheckSummary] = []
    conf_seq = 1

    def add_conflict(
        category: ConflictCategory,
        subtype: str,
        layer: str,
        violated_constraint: str,
        evidence: str,
        entities: Optional[List[str]] = None,
        ops: Optional[List[str]] = None,
        adjs: Optional[List[str]] = None,
        tasks: Optional[List[str]] = None,
        severity: ConflictSeverity = ConflictSeverity.BLOCKING,
    ) -> None:
        nonlocal conf_seq
        conflicts.append(
            ConflictRecord(
                conflict_id=f"CONF-{conf_seq:03d}",
                category=category,
                subtype=subtype,
                severity=severity,
                detection_layer=layer,  # type: ignore[arg-type]
                detection_mode=ValidationMode.REAL_DETERMINISTIC,
                evidence_status=EvidenceStatus.DETERMINISTICALLY_PROVEN,
                involved_entities=entities or [],
                involved_operations=ops or [],
                involved_adjustments=adjs or [],
                related_tasks=tasks or [],
                violated_constraint=violated_constraint,
                evidence=evidence,
            )
        )
        conf_seq += 1

    # 1. Structural & Version / Temp ID Resolution
    resolved_bundle, _, temp_errors = resolve_temp_ids_two_phase(bundle)
    struct_ok = True
    if bundle.base_world_version != world_s1.world_version or bundle.base_state_hash != world_s1.state_hash:
        struct_ok = False
        add_conflict(
            ConflictCategory.WORLD_STATE,
            "STALE_WORLD_VERSION",
            "LAYER_A_DETERMINISTIC",
            "bundle_matches_s1_version_and_hash",
            f"Bundle ({bundle.base_world_version}, {bundle.base_state_hash}) != S1 ({world_s1.world_version}, {world_s1.state_hash})",
        )
    for err in temp_errors:
        struct_ok = False
        add_conflict(
            ConflictCategory.STRUCTURAL,
            "TEMP_ID_ERROR",
            "LAYER_A_DETERMINISTIC",
            "all_temp_ids_unique_and_resolved",
            err,
        )
    checks.append(
        ValidationCheckSummary(
            layer="LAYER_A_DETERMINISTIC",
            check_name="structural_and_temp_id_resolution",
            passed=struct_ok,
            mode=ValidationMode.REAL_DETERMINISTIC,
        )
    )

    # 2. Immutable History & Player Outcome Protection (closes P0-001 & P0-002 across ALL ops + runtime_adjustments)
    s1_dict = world_s1.model_dump(mode="json")
    immutable_history_ids: Set[str] = set(world_s1.world_history.immutable_history_ids)
    for ev in world_s1.world_history.recent_events:
        immutable_history_ids.update(ev.immutable_entity_refs)
    # Completed quests in S1 are immutable historical facts
    for qid, qrt in world_s1.runtime_state.quest_runtime.items():
        if qrt.state == "completed":
            immutable_history_ids.add(qid)
    # Dead NPCs in S1 cannot be revived
    dead_npcs_s1: Set[str] = {
        nid for nid, nrt in world_s1.runtime_state.npc_runtime.items() if not nrt.alive
    }
    # Defeated encounters in S1 cannot be un-defeated
    defeated_encounters_s1: Set[str] = {
        eid for eid, ert in world_s1.runtime_state.encounter_runtime.items() if ert.defeated
    }
    immutable_paths = set(capabilities.immutable_paths)

    hist_ok = True
    for op in resolved_bundle.operations:
        if op.op != PatchOp.NOOP and op.target_id in immutable_history_ids:
            hist_ok = False
            add_conflict(
                ConflictCategory.WORLD_STATE,
                "IMMUTABLE_HISTORY_VIOLATION",
                "LAYER_A_DETERMINISTIC",
                "immutable_history_protected",
                f"Operation {op.op_id} ({op.op.value}) targets immutable historical entity '{op.target_id}'.",
                entities=[op.target_id],
                ops=[op.op_id],
                tasks=[op.task_id],
            )
        if op.target_id in dead_npcs_s1 and op.patch.get("status") == "active" and op.op in (PatchOp.CREATE, PatchOp.UPDATE):
            # Modifying status to active or reviving a dead NPC
            if op.patch.get("alive") is True or op.op == PatchOp.CREATE:
                hist_ok = False
                add_conflict(
                    ConflictCategory.WORLD_STATE,
                    "PLAYER_OUTCOME_REVERSAL",
                    "LAYER_A_DETERMINISTIC",
                    "dead_npcs_in_s1_cannot_be_revived",
                    f"Operation {op.op_id} attempts to revive dead NPC '{op.target_id}'.",
                    entities=[op.target_id],
                    ops=[op.op_id],
                    tasks=[op.task_id],
                )

    for adj in resolved_bundle.runtime_adjustments:
        full_rt_path = f"runtime_state.{adj.path}" if not adj.path.startswith("runtime_state.") else adj.path
        # Check immutable path prefix/ancestor overlap (prevents parent object override!)
        for imm in immutable_paths:
            if paths_overlap(full_rt_path, imm) or paths_overlap(adj.path, imm):
                hist_ok = False
                add_conflict(
                    ConflictCategory.WORLD_STATE,
                    "IMMUTABLE_PATH_VIOLATION",
                    "LAYER_A_DETERMINISTIC",
                    "immutable_paths_protected",
                    f"RuntimeAdjustment {adj.adjustment_id} path '{adj.path}' overlaps immutable path '{imm}'.",
                    adjs=[adj.adjustment_id],
                    tasks=[adj.task_id],
                )
        # Check immutable history entity references inside runtime_adjustments (P0-001)
        parts = adj.path.split(".")
        if len(parts) >= 2 and parts[1] in immutable_history_ids:
            hist_ok = False
            add_conflict(
                ConflictCategory.WORLD_STATE,
                "IMMUTABLE_HISTORY_VIOLATION",
                "LAYER_A_DETERMINISTIC",
                "immutable_history_protected_in_runtime_adjustments",
                f"RuntimeAdjustment {adj.adjustment_id} mutates immutable entity '{parts[1]}' via '{adj.path}'.",
                entities=[parts[1]],
                adjs=[adj.adjustment_id],
                tasks=[adj.task_id],
            )
        # Check dead NPC revival via runtime_adjustments (P0-002)
        if parts[0] == "npc_runtime" and len(parts) >= 2 and parts[1] in dead_npcs_s1:
            if (len(parts) == 3 and parts[2] == "alive" and adj.value is True) or (
                len(parts) == 2 and isinstance(adj.value, dict) and adj.value.get("alive") is True
            ):
                hist_ok = False
                add_conflict(
                    ConflictCategory.WORLD_STATE,
                    "PLAYER_OUTCOME_REVERSAL",
                    "LAYER_A_DETERMINISTIC",
                    "dead_npcs_cannot_be_revived_via_runtime_adjustments",
                    f"RuntimeAdjustment {adj.adjustment_id} attempts to revive dead NPC '{parts[1]}' (alive=True).",
                    entities=[parts[1]],
                    adjs=[adj.adjustment_id],
                    tasks=[adj.task_id],
                )
        # Check defeated encounter reversal
        if parts[0] == "encounter_runtime" and len(parts) >= 2 and parts[1] in defeated_encounters_s1:
            if (len(parts) == 3 and parts[2] == "defeated" and adj.value is False) or (
                len(parts) == 2 and isinstance(adj.value, dict) and adj.value.get("defeated") is False
            ):
                hist_ok = False
                add_conflict(
                    ConflictCategory.WORLD_STATE,
                    "PLAYER_OUTCOME_REVERSAL",
                    "LAYER_A_DETERMINISTIC",
                    "defeated_encounters_cannot_be_reversed",
                    f"RuntimeAdjustment {adj.adjustment_id} attempts to reset defeated encounter '{parts[1]}'.",
                    entities=[parts[1]],
                    adjs=[adj.adjustment_id],
                    tasks=[adj.task_id],
                )

    checks.append(
        ValidationCheckSummary(
            layer="LAYER_A_DETERMINISTIC",
            check_name="immutable_history_and_player_outcome_protection",
            passed=hist_ok,
            mode=ValidationMode.REAL_DETERMINISTIC,
        )
    )

    # 3. Nested Write Conflict Detection across Operations & Runtime Adjustments (closes P1-002)
    write_ok = True
    # Track canonical write paths: (scope_key, dot_path) -> (writer_id, value, task_id, entity_id)
    recorded_writes: List[Tuple[str, str, str, Any, str, str]] = []
    for op in resolved_bundle.operations:
        if op.op == PatchOp.NOOP:
            continue
        scope_key = f"content_definitions.{op.domain.value}.{op.target_id}"
        if op.op in (PatchOp.REMOVE, PatchOp.DEACTIVATE):
            recorded_writes.append((scope_key, "status", op.op_id, "inactive" if op.op == PatchOp.DEACTIVATE else "__REMOVED__", op.task_id, op.target_id))
        flat = flatten_dot_paths(op.patch)
        for fp, val in flat.items():
            # Avoid duplicate ('status') for deactivate (also helps P2-002)
            if op.op == PatchOp.DEACTIVATE and fp == "status":
                continue
            recorded_writes.append((scope_key, fp, op.op_id, val, op.task_id, op.target_id))

    for adj in resolved_bundle.runtime_adjustments:
        if isinstance(adj.value, dict):
            for sub_p, sub_v in flatten_dot_paths(adj.value, adj.path).items():
                recorded_writes.append(("runtime_state", sub_p, adj.adjustment_id, sub_v, adj.task_id, adj.path.split(".")[0]))
        else:
            recorded_writes.append(("runtime_state", adj.path, adj.adjustment_id, adj.value, adj.task_id, adj.path.split(".")[0]))

    seen_conflict_pairs: Set[Tuple[str, str, str]] = set()
    for i in range(len(recorded_writes)):
        s1_k, p1, w1, v1, t1, e1 = recorded_writes[i]
        for j in range(i + 1, len(recorded_writes)):
            s2_k, p2, w2, v2, t2, e2 = recorded_writes[j]
            if w1 == w2 or s1_k != s2_k:
                continue
            if paths_overlap(p1, p2) and v1 != v2:
                pair_key = (s1_k, min(w1, w2), max(w1, w2))
                if pair_key not in seen_conflict_pairs:
                    seen_conflict_pairs.add(pair_key)
                    write_ok = False
                    add_conflict(
                        ConflictCategory.WRITE_CONFLICT,
                        "NESTED_OR_DIRECT_WRITE_CONFLICT",
                        "LAYER_A_DETERMINISTIC",
                        "no_conflicting_writes_on_overlapping_paths",
                        f"Conflicting writes on '{s1_k}': {w1} writes '{p1}'={v1!r} vs {w2} writes '{p2}'={v2!r}.",
                        entities=[e1],
                        ops=[w for w in (w1, w2) if w.startswith("op_")],
                        adjs=[w for w in (w1, w2) if not w.startswith("op_")],
                        tasks=sorted({t1, t2}),
                    )

    checks.append(
        ValidationCheckSummary(
            layer="LAYER_A_DETERMINISTIC",
            check_name="nested_write_conflict_detection",
            passed=write_ok,
            mode=ValidationMode.REAL_DETERMINISTIC,
        )
    )

    # 4. Project Candidate World & Check Referential Integrity + Runtime Capability Whitelists
    cand, apply_errors = apply_bundle_to_candidate(world_s1, resolved_bundle)
    ref_ok = True
    for err in apply_errors:
        if not err.startswith("STALE_WORLD") and not err.startswith("BASE_HASH"):
            ref_ok = False
            add_conflict(
                ConflictCategory.STRUCTURAL,
                "PATCH_APPLICATION_ERROR",
                "LAYER_A_DETERMINISTIC",
                "patch_applicable_to_s1",
                err,
            )

    defs = cand["content_definitions"]
    regions = defs.get("regions", {})
    npcs = defs.get("npcs", {})
    items = defs.get("items", {})
    dialogues = defs.get("dialogues", {})
    quests = defs.get("quests", {})
    encounters = defs.get("encounters", {})

    # Map entity_id -> creating/modifying op_ids for attribution
    entity_ops: Dict[str, List[str]] = {}
    for op in resolved_bundle.operations:
        entity_ops.setdefault(op.target_id, []).append(op.op_id)

    # Check prefabs / themes against EngineCapabilities
    cap_ok = True
    for rid, reg in regions.items():
        if reg.get("tile_theme") not in capabilities.valid_tile_themes:
            cap_ok = False
            add_conflict(
                ConflictCategory.STRUCTURAL,
                "INVALID_TILE_THEME",
                "LAYER_A_DETERMINISTIC",
                "tile_theme_in_engine_capabilities",
                f"Region '{rid}' uses unsupported tile_theme '{reg.get('tile_theme')}'.",
                entities=[rid],
                ops=entity_ops.get(rid, []),
            )
        for ex_id, ex in reg.get("exits", {}).items():
            dst = ex.get("target_region_id")
            if dst not in regions:
                ref_ok = False
                add_conflict(
                    ConflictCategory.STRUCTURAL,
                    "DANGLING_REFERENCE",
                    "LAYER_A_DETERMINISTIC",
                    "exit_target_region_exists",
                    f"Region '{rid}' exit '{ex_id}' points to nonexistent region '{dst}'.",
                    entities=[rid, dst],
                    ops=entity_ops.get(rid, []),
                )

    for nid, npc in npcs.items():
        if npc.get("archetype_prefab") not in capabilities.valid_npc_prefabs:
            cap_ok = False
            add_conflict(
                ConflictCategory.STRUCTURAL,
                "INVALID_PREFAB",
                "LAYER_A_DETERMINISTIC",
                "npc_prefab_in_engine_capabilities",
                f"NPC '{nid}' uses unsupported prefab '{npc.get('archetype_prefab')}'.",
                entities=[nid],
                ops=entity_ops.get(nid, []),
            )
        if npc.get("home_region_id") not in regions:
            ref_ok = False
            add_conflict(
                ConflictCategory.STRUCTURAL,
                "DANGLING_REFERENCE",
                "LAYER_A_DETERMINISTIC",
                "npc_home_region_exists",
                f"NPC '{nid}' references nonexistent home_region_id '{npc.get('home_region_id')}'.",
                entities=[nid, str(npc.get("home_region_id"))],
                ops=entity_ops.get(nid, []),
            )

    for qid, quest in quests.items():
        if quest.get("status") != "active":
            continue
        giver = quest.get("giver_npc_id")
        if giver not in npcs:
            ref_ok = False
            add_conflict(
                ConflictCategory.STRUCTURAL,
                "DANGLING_REFERENCE",
                "LAYER_A_DETERMINISTIC",
                "quest_giver_exists",
                f"Quest '{qid}' references nonexistent giver_npc_id '{giver}'.",
                entities=[qid, str(giver)],
                ops=entity_ops.get(qid, []),
            )
        for oid, obj in quest.get("objectives", {}).items():
            r_refs, i_refs, n_refs = _extract_condition_refs(obj.get("completion_condition"))
            for r in r_refs:
                if r not in regions:
                    ref_ok = False
                    add_conflict(
                        ConflictCategory.STRUCTURAL,
                        "DANGLING_REFERENCE",
                        "LAYER_A_DETERMINISTIC",
                        "quest_objective_region_exists",
                        f"Quest '{qid}' objective '{oid}' references nonexistent region '{r}'.",
                        entities=[qid, r],
                        ops=entity_ops.get(qid, []),
                    )
            for it in i_refs:
                if it not in items:
                    ref_ok = False
                    add_conflict(
                        ConflictCategory.STRUCTURAL,
                        "DANGLING_REFERENCE",
                        "LAYER_A_DETERMINISTIC",
                        "quest_objective_item_exists",
                        f"Quest '{qid}' objective '{oid}' references nonexistent item '{it}'.",
                        entities=[qid, it],
                        ops=entity_ops.get(qid, []),
                    )
            for n in n_refs:
                if n not in npcs:
                    ref_ok = False
                    add_conflict(
                        ConflictCategory.STRUCTURAL,
                        "DANGLING_REFERENCE",
                        "LAYER_A_DETERMINISTIC",
                        "quest_objective_npc_exists",
                        f"Quest '{qid}' objective '{oid}' references nonexistent npc '{n}'.",
                        entities=[qid, n],
                        ops=entity_ops.get(qid, []),
                    )

    for eid, enc in encounters.items():
        for en in enc.get("enemies", []):
            if en.get("archetype_prefab") not in capabilities.valid_enemy_prefabs:
                cap_ok = False
                add_conflict(
                    ConflictCategory.STRUCTURAL,
                    "INVALID_PREFAB",
                    "LAYER_A_DETERMINISTIC",
                    "enemy_prefab_in_engine_capabilities",
                    f"Encounter '{eid}' uses unsupported enemy prefab '{en.get('archetype_prefab')}'.",
                    entities=[eid],
                    ops=entity_ops.get(eid, []),
                )

    checks.append(
        ValidationCheckSummary(
            layer="LAYER_A_DETERMINISTIC",
            check_name="referential_integrity",
            passed=ref_ok,
            mode=ValidationMode.REAL_DETERMINISTIC,
        )
    )
    checks.append(
        ValidationCheckSummary(
            layer="LAYER_A_DETERMINISTIC",
            check_name="runtime_capability_compatibility",
            passed=cap_ok,
            mode=ValidationMode.REAL_DETERMINISTIC,
        )
    )

    # 5. Bounded Functional Reachability (closes Audit P0-005)
    reachable_regions, obtainable_items, inconclusive = _iterative_lock_key_reachability(
        cand, max_steps=search_budget_steps
    )
    func_ok = True
    npc_rt = cand.get("runtime_state", {}).get("npc_runtime", {})
    for qid, quest in quests.items():
        if quest.get("status") != "active":
            continue
        # Check quest giver reachability & alive
        giver = quest.get("giver_npc_id")
        if giver in npcs:
            g_rt = npc_rt.get(giver, {})
            g_loc = g_rt.get("region_id", npcs[giver].get("home_region_id"))
            if not g_rt.get("alive", True) or g_loc not in reachable_regions:
                func_ok = False
                add_conflict(
                    ConflictCategory.FUNCTIONAL,
                    "UNREACHABLE_OR_DEAD_QUEST_NPC",
                    "LAYER_A_FUNCTIONAL",
                    "active_quest_giver_alive_and_reachable",
                    f"Active quest '{qid}' giver '{giver}' is unreachable (region='{g_loc}') or dead.",
                    entities=[qid, giver],
                    ops=entity_ops.get(qid, []) + entity_ops.get(giver, []),
                )
        for oid, obj in quest.get("objectives", {}).items():
            if obj.get("optional"):
                continue
            r_refs, i_refs, n_refs = _extract_condition_refs(obj.get("completion_condition"))
            for r in r_refs:
                if r in regions and r not in reachable_regions:
                    func_ok = False
                    add_conflict(
                        ConflictCategory.FUNCTIONAL,
                        "UNREACHABLE_QUEST_REGION_OR_LOCK_DEADLOCK",
                        "LAYER_A_FUNCTIONAL",
                        "required_quest_region_reachable_via_lock_key_bfs",
                        f"Active quest '{qid}' objective '{oid}' requires region '{r}', which is unreachable from player start (possible inactive region or lock-key deadlock).",
                        entities=[qid, r],
                        ops=entity_ops.get(qid, []) + entity_ops.get(r, []),
                    )
            for it in i_refs:
                if it in items and it not in obtainable_items:
                    # Only flag if item is a key or quest_item with no obtainable source
                    if items[it].get("item_type") in ("key", "quest_item"):
                        func_ok = False
                        add_conflict(
                            ConflictCategory.FUNCTIONAL,
                            "UNOBTAINABLE_REQUIRED_ITEM",
                            "LAYER_A_FUNCTIONAL",
                            "required_key_or_quest_item_obtainable",
                            f"Active quest '{qid}' objective '{oid}' requires item '{it}' which is not in inventory or reachable loot/stock.",
                            entities=[qid, it],
                            ops=entity_ops.get(qid, []) + entity_ops.get(it, []),
                        )
            for n in n_refs:
                if n in npcs:
                    n_rt = npc_rt.get(n, {})
                    n_loc = n_rt.get("region_id", npcs[n].get("home_region_id"))
                    if not n_rt.get("alive", True) or n_loc not in reachable_regions:
                        func_ok = False
                        add_conflict(
                            ConflictCategory.FUNCTIONAL,
                            "UNREACHABLE_OR_DEAD_TARGET_NPC",
                            "LAYER_A_FUNCTIONAL",
                            "required_target_npc_alive_and_reachable",
                            f"Active quest '{qid}' objective '{oid}' targets NPC '{n}' who is unreachable (region='{n_loc}') or dead.",
                            entities=[qid, n],
                            ops=entity_ops.get(qid, []) + entity_ops.get(n, []),
                        )

    func_status = "UNKNOWN_INCONCLUSIVE" if inconclusive else ("PASSED" if func_ok else "FAILED")
    checks.append(
        ValidationCheckSummary(
            layer="LAYER_A_FUNCTIONAL",
            check_name="bounded_lock_key_and_npc_reachability",
            passed=func_ok and not inconclusive,
            mode=ValidationMode.REAL_DETERMINISTIC,
            inconclusive=inconclusive,
            details=f"Reachable regions={sorted(reachable_regions)}; obtainable items={len(obtainable_items)}",
        )
    )

    # 6. Deduplicated Read-Write Overlaps (closes P2-002)
    rw_overlaps: List[ReadWriteOverlap] = []
    seen_rw: Set[Tuple[str, str, str, str]] = set()
    written_entities: Dict[str, Set[Tuple[str, str]]] = {}
    for op in resolved_bundle.operations:
        if op.op == PatchOp.NOOP:
            continue
        fields = set(flatten_dot_paths(op.patch).keys())
        if op.op == PatchOp.DEACTIVATE:
            fields.add("status")
        for f in fields:
            written_entities.setdefault(op.target_id, set()).add((op.op_id, f))

    for op in resolved_bundle.operations:
        patch_str = str(op.patch)
        for ent_id, writers in written_entities.items():
            if ent_id == op.target_id:
                continue
            if ent_id in patch_str:
                for w_op_id, f_path in sorted(writers):
                    key = (ent_id, op.op_id, w_op_id, f_path)
                    if key not in seen_rw:
                        seen_rw.add(key)
                        rw_overlaps.append(
                            ReadWriteOverlap(
                                entity_id=ent_id,
                                reader_operation=op.op_id,
                                writer_operation=w_op_id,
                                field_path=f_path,
                                is_conflict=False,
                                note="RW overlap recorded as evidence only (not automatically a conflict).",
                            )
                        )

    # 7. Optional Layer B Semantic Conflicts (explicitly tagged with mode)
    semantic_status = "SKIPPED"
    if injected_semantic_conflicts is not None:
        conflicts.extend(injected_semantic_conflicts)
        has_sem_block = any(c.severity == ConflictSeverity.BLOCKING for c in injected_semantic_conflicts)
        semantic_status = "CONFLICTS_FOUND" if has_sem_block else ("MOCK_SIMULATED" if semantic_mode == ValidationMode.MOCK_SEMANTIC else "PASSED")
        checks.append(
            ValidationCheckSummary(
                layer="LAYER_B_SEMANTIC",
                check_name="semantic_conflict_check",
                passed=not has_sem_block,
                mode=semantic_mode,
            )
        )

    blocking = [c for c in conflicts if c.severity == ConflictSeverity.BLOCKING]
    det_blocking = [c for c in blocking if c.detection_layer != "LAYER_B_SEMANTIC"]

    return ValidationReport(
        report_id=f"val_{bundle.bundle_id}",
        bundle_id=bundle.bundle_id,
        world_version=world_s1.world_version,
        world_state_hash=world_s1.state_hash,
        overall_valid=(len(blocking) == 0 and not inconclusive),
        deterministic_valid=(len(det_blocking) == 0),
        functional_status=func_status,  # type: ignore[arg-type]
        semantic_status=semantic_status,  # type: ignore[arg-type]
        checks_executed=checks,
        conflicts=conflicts,
        read_write_overlaps=rw_overlaps,
    )
