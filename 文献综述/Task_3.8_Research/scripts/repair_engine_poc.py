#!/usr/bin/env python3
"""
Minimal Technical Proof of Concept (PoC) for Task 3.8 (RQ2):
- Deterministic World State Hashing & Canonical Snapshot Protection
- Shared Deterministic Validator (Structural, Referential, Write/Runtime-Adjustment Conflicts,
  Immutable History Protection, Player State Protection, Bounded Spatial/Objective Reachability)
- Explicit Dependency Graph Analysis (Candidate Inspection Scope vs Proposed Repair Scope)
- Scope Enforcement & Provenance-preserving Local Patch Application
- Bounded Iterative Repair Loop with Oscillation Detection & Atomic Candidate Isolation
- Preservation Metrics Calculator (EVCPR, CVOPR, UMR, Joint Success-Preservation Score)

NOTE: This module executes REAL deterministic validation, dependency analysis, scope enforcement,
patch application, and metric computation. Any LLM repair proposal passed into the loop is
explicitly supplied as a callable (Mock/Synthetic in unit tests; real LLM in future integration).
"""

import copy
import hashlib
import json
from collections import deque
from typing import Any, Callable, Dict, List, Optional, Set, Tuple


ALLOWED_OP_TYPES = {"create", "update", "deactivate", "remove", "no_op"}
PROTECTED_PLAYER_FIELDS = {"inventory", "completed_quests", "killed_npcs", "committed_actions"}


def compute_world_hash(world: Dict[str, Any]) -> str:
    """Compute canonical SHA-256 hash of authoritative world state (excluding state_hash itself)."""
    clone = {k: v for k, v in world.items() if k != "state_hash"}
    canonical = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_bundle_fingerprint(bundle: Dict[str, Any]) -> str:
    """
    Compute canonical SHA-256 fingerprint of a candidate bundle's semantic content
    (excluding repair_history metadata) so oscillation back to an earlier content state is detected.
    """
    stripped_ops = [
        {k: v for k, v in op.items() if k != "repair_history"}
        for op in bundle.get("operations", [])
    ]
    stripped_rts = [
        {k: v for k, v in rt.items() if k != "repair_history"}
        for rt in bundle.get("runtime_adjustments", [])
    ]
    semantic_view = {
        "base_world_version": bundle.get("base_world_version"),
        "operations": stripped_ops,
        "runtime_adjustments": stripped_rts,
    }
    canonical = json.dumps(semantic_view, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def is_effective_noop(bundle: Dict[str, Any]) -> bool:
    """
    Task 3.7 P0 #5 fix: No-op check MUST cover both operations AND runtime_adjustments.
    """
    ops = bundle.get("operations", [])
    rt_adjs = bundle.get("runtime_adjustments", [])
    has_non_noop_op = any(op.get("op_type") != "no_op" for op in ops)
    has_rt_adj = len(rt_adjs) > 0
    return (not has_non_noop_op) and (not has_rt_adj)


def _all_entity_ids(world: Dict[str, Any]) -> Set[str]:
    return set(world.get("entities", {}).keys())


def _extract_references_from_payload(payload: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Extract (field_path, target_entity_id) pairs from known reference fields."""
    refs: List[Tuple[str, str]] = []
    if not isinstance(payload, dict):
        return refs
    single_ref_fields = [
        "region_id", "location_id", "speaker_id", "target_region_id",
        "target_npc_id", "target_encounter_id", "target_item_id",
        "owner_id", "giver_npc_id", "reports_to"
    ]
    list_ref_fields = ["connected_regions", "required_items", "allies", "involved_npcs"]
    for f in single_ref_fields:
        val = payload.get(f)
        if isinstance(val, str) and val and val != "player":
            refs.append((f, val))
    for f in list_ref_fields:
        vals = payload.get(f)
        if isinstance(vals, list):
            for idx, v in enumerate(vals):
                if isinstance(v, str) and v and v != "player":
                    refs.append((f"{f}[{idx}]", v))
    objectives = payload.get("objectives")
    if isinstance(objectives, list):
        for idx, obj in enumerate(objectives):
            if isinstance(obj, dict):
                for rf in ["target_region_id", "target_encounter_id", "target_npc_id", "target_item_id"]:
                    v = obj.get(rf)
                    if isinstance(v, str) and v and v != "player":
                        refs.append((f"objectives[{idx}].{rf}", v))
    return refs


def apply_candidate_bundle(world_s1: Dict[str, Any], bundle: Dict[str, Any]) -> Dict[str, Any]:
    """
    Pure functional candidate projection: applies bundle onto a deep copy of S1.
    NEVER mutates authoritative world_s1.
    """
    cand = copy.deepcopy(world_s1)
    entities = cand.setdefault("entities", {})

    for op in bundle.get("operations", []):
        op_type = op.get("op_type")
        eid = op.get("entity_id")
        payload = op.get("payload") or {}
        if op_type == "no_op":
            continue
        elif op_type == "create":
            entities[eid] = copy.deepcopy(payload)
            entities[eid]["id"] = eid
        elif op_type == "update":
            if eid in entities:
                for k, v in payload.items():
                    entities[eid][k] = copy.deepcopy(v)
        elif op_type == "deactivate":
            if eid in entities:
                entities[eid]["status"] = "inactive"
                for k, v in payload.items():
                    entities[eid][k] = copy.deepcopy(v)
        elif op_type == "remove":
            if eid in entities:
                del entities[eid]

    for rt in bundle.get("runtime_adjustments", []):
        eid = rt.get("entity_id")
        field = rt.get("field")
        val = rt.get("value")
        if eid in entities and field:
            entities[eid][field] = copy.deepcopy(val)

    cand["world_version"] = world_s1["world_version"] + 1
    cand["state_hash"] = compute_world_hash(cand)
    return cand


def _check_spatial_reachability(cand_world: Dict[str, Any]) -> Set[str]:
    """BFS over active regions starting from player's current region."""
    entities = cand_world.get("entities", {})
    start_region = cand_world.get("player_state", {}).get("current_region_id")
    if not start_region or start_region not in entities:
        return set()
    if entities[start_region].get("status", "active") != "active":
        return set()
    visited: Set[str] = {start_region}
    queue = deque([start_region])
    while queue:
        cur = queue.popleft()
        for nxt in entities[cur].get("connected_regions", []):
            if nxt in entities and nxt not in visited:
                if entities[nxt].get("status", "active") == "active":
                    visited.add(nxt)
                    queue.append(nxt)
    return visited


def validate_candidate_bundle(
    world_s1: Dict[str, Any],
    bundle: Dict[str, Any],
    semantic_conflicts: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Shared Layer A Deterministic & Bounded Functional Validator.
    Optional `semantic_conflicts` represents Layer B (clearly tagged as MOCK_SEMANTIC or LLM_SEMANTIC_CRITIC).
    Returns (validation_report, conflict_records).
    """
    conflicts: List[Dict[str, Any]] = []
    checks_executed: List[Dict[str, Any]] = []
    warnings: List[str] = []
    rw_overlaps: List[Dict[str, Any]] = []
    cid_counter = 1

    def add_conflict(
        category: str,
        sub_category: str,
        severity: str,
        detection_method: str,
        involved_entities: List[str],
        involved_ops: List[str],
        related_tasks: List[str],
        related_agents: List[str],
        violated_constraint: str,
        summary: str,
        facts: List[str],
        field_paths: Optional[List[str]] = None,
        repair_eligibility: str = "REPAIRABLE",
    ) -> None:
        nonlocal cid_counter
        conflicts.append({
            "conflict_id": f"CONF-{cid_counter:03d}",
            "category": category,
            "sub_category": sub_category,
            "severity": severity,
            "evidence_status": "DETERMINISTICALLY_PROVEN",
            "detection_method": detection_method,
            "world_version": world_s1["world_version"],
            "involved_entities": sorted(set(involved_entities)),
            "involved_operations": sorted(set(involved_ops)),
            "related_tasks": sorted(set(related_tasks)),
            "related_agents": sorted(set(related_agents)),
            "violated_constraint": violated_constraint,
            "evidence": {
                "summary": summary,
                "facts": facts,
                "field_paths": field_paths or [],
                "uncertainty_note": None,
            },
            "repair_eligibility": repair_eligibility,
        })
        cid_counter += 1

    # 1. Version & Hash Check (State Integrity)
    expected_hash = compute_world_hash(world_s1)
    ver_ok = (
        bundle.get("base_world_version") == world_s1.get("world_version")
        and bundle.get("base_state_hash") == expected_hash
    )
    if not ver_ok:
        add_conflict(
            "WORLD_STATE", "STALE_WORLD_VERSION", "BLOCKING", "STATE_INTEGRITY_CHECK",
            ["world_root"], [], [], [],
            "bundle_base_version_and_hash_must_match_S1",
            "Candidate bundle base version or state hash does not match authoritative S1.",
            [f"bundle_version={bundle.get('base_world_version')}, s1_version={world_s1.get('world_version')}",
             f"bundle_hash={bundle.get('base_state_hash')}, expected={expected_hash}"],
            repair_eligibility="NON_REPAIRABLE_REJECT",
        )
    checks_executed.append({
        "layer": "LAYER_A_DETERMINISTIC",
        "check_name": "world_version_and_hash_integrity",
        "passed": ver_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": "Verified base_world_version and canonical SHA-256 state_hash against S1.",
    })

    # 2. Structural & Provenance Check
    struct_ok = True
    ops = bundle.get("operations", [])
    rt_adjs = bundle.get("runtime_adjustments", [])
    seen_op_ids: Set[str] = set()
    for op in ops:
        oid = op.get("operation_id")
        if not oid or oid in seen_op_ids or op.get("op_type") not in ALLOWED_OP_TYPES or not op.get("entity_id"):
            struct_ok = False
            add_conflict(
                "STRUCTURAL", "INVALID_OPERATION_SCHEMA", "BLOCKING", "SCHEMA_VALIDATOR",
                [op.get("entity_id") or "unknown"], [oid or "missing_op_id"],
                [op.get("task_id", "unknown")], [op.get("agent_id", "unknown")],
                "valid_operation_schema_and_unique_id",
                f"Operation {oid} has invalid op_type, missing entity_id, or duplicate operation_id.",
                [f"op_type={op.get('op_type')}, entity_id={op.get('entity_id')}"],
            )
        if oid:
            seen_op_ids.add(oid)
    checks_executed.append({
        "layer": "LAYER_A_DETERMINISTIC",
        "check_name": "operation_structural_schema",
        "passed": struct_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": f"Checked {len(ops)} operations for valid op_type, entity_id, and uniqueness.",
    })

    # 3. Immutable History & Player State Protection (S1 boundary)
    hist_ok = True
    immutable_ids = set(world_s1.get("immutable_history_ids", []))
    entities_s1 = world_s1.get("entities", {})
    for op in ops:
        eid = op.get("entity_id", "")
        op_type = op.get("op_type")
        payload = op.get("payload") or {}
        if eid in immutable_ids and op_type in {"update", "deactivate", "remove"}:
            hist_ok = False
            add_conflict(
                "WORLD_STATE", "IMMUTABLE_HISTORY_VIOLATION", "BLOCKING", "STATE_INTEGRITY_CHECK",
                [eid], [op["operation_id"]], [op.get("task_id", "")], [op.get("agent_id", "")],
                "immutable_history_cannot_be_modified",
                f"Operation {op['operation_id']} attempts to {op_type} immutable historical entity {eid}.",
                [f"entity {eid} is listed in S1 immutable_history_ids"],
                repair_eligibility="REPAIRABLE",
            )
        # Player state protection: cannot revive dead NPC killed by player or alter committed player state
        if eid in entities_s1 and entities_s1[eid].get("type") == "npc":
            if entities_s1[eid].get("alive") is False and payload.get("alive") is True:
                hist_ok = False
                add_conflict(
                    "WORLD_STATE", "PLAYER_OUTCOME_REVERSAL", "BLOCKING", "STATE_INTEGRITY_CHECK",
                    [eid], [op["operation_id"]], [op.get("task_id", "")], [op.get("agent_id", "")],
                    "committed_player_action_cannot_be_reverted",
                    f"Operation {op['operation_id']} attempts to revive NPC {eid} killed in committed S1.",
                    [f"S1 {eid}.alive == False; candidate sets alive=True"],
                    [f"{eid}.alive"],
                )
        if eid == "player_state":
            touched_protected = PROTECTED_PLAYER_FIELDS.intersection(payload.keys())
            if touched_protected:
                hist_ok = False
                add_conflict(
                    "WORLD_STATE", "PLAYER_STATE_MUTATION", "BLOCKING", "STATE_INTEGRITY_CHECK",
                    ["player_state"], [op["operation_id"]], [op.get("task_id", "")], [op.get("agent_id", "")],
                    "player_committed_state_protected",
                    f"Operation {op['operation_id']} attempts to overwrite protected player fields {sorted(touched_protected)}.",
                    [f"protected_fields={sorted(touched_protected)}"],
                )
    for rt in rt_adjs:
        if rt.get("entity_id") == "player_state" and rt.get("field") in PROTECTED_PLAYER_FIELDS:
            hist_ok = False
            add_conflict(
                "WORLD_STATE", "PLAYER_STATE_MUTATION", "BLOCKING", "STATE_INTEGRITY_CHECK",
                ["player_state"], [rt.get("adjustment_id", "rt_unknown")],
                [rt.get("task_id", "")], [rt.get("agent_id", "")],
                "player_committed_state_protected",
                f"Runtime adjustment {rt.get('adjustment_id')} mutates protected player field {rt.get('field')}.",
                [f"field={rt.get('field')}"],
            )
    checks_executed.append({
        "layer": "LAYER_A_DETERMINISTIC",
        "check_name": "immutable_history_and_player_protection",
        "passed": hist_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": "Verified S1 immutable history, killed NPCs, and committed player state.",
    })

    # 4. Write-Write Conflict Detection (covering BOTH operations AND runtime_adjustments - P0 #4)
    write_ok = True
    # Track field-level writes: (entity_id, field_name) -> list of (op_id, agent_id, task_id, value)
    field_writes: Dict[Tuple[str, str], List[Tuple[str, str, str, Any]]] = {}
    entity_lifecycle_writes: Dict[str, List[Tuple[str, str, str, str]]] = {}

    for op in ops:
        if op.get("op_type") == "no_op":
            continue
        eid = op["entity_id"]
        oid = op["operation_id"]
        aid = op.get("agent_id", "unknown")
        tid = op.get("task_id", "unknown")
        otype = op["op_type"]
        entity_lifecycle_writes.setdefault(eid, []).append((oid, aid, tid, otype))
        if otype == "deactivate":
            field_writes.setdefault((eid, "status"), []).append((oid, aid, tid, "inactive"))
        for k, v in (op.get("payload") or {}).items():
            field_writes.setdefault((eid, k), []).append((oid, aid, tid, v))

    for rt in rt_adjs:
        eid = rt["entity_id"]
        field = rt["field"]
        aid = rt.get("agent_id", "unknown")
        tid = rt.get("task_id", "unknown")
        rid = rt.get("adjustment_id", "rt_unknown")
        field_writes.setdefault((eid, field), []).append((rid, aid, tid, rt.get("value")))

    # Check delete vs update/deactivate
    for eid, lwrites in entity_lifecycle_writes.items():
        types = {w[3] for w in lwrites}
        if "remove" in types and len(lwrites) > 1:
            write_ok = False
            add_conflict(
                "WRITE_CONFLICT", "DELETE_UPDATE_CONFLICT", "BLOCKING", "WRITE_CONFLICT_CHECK",
                [eid], [w[0] for w in lwrites], [w[2] for w in lwrites], [w[1] for w in lwrites],
                "no_concurrent_remove_and_modify",
                f"Entity {eid} is both removed and modified across candidate operations.",
                [f"{w[0]} ({w[1]}): {w[3]}" for w in lwrites],
            )

    # Check contradictory field-level writes (independent fields on same entity are ALLOWED!)
    for (eid, field), writes in field_writes.items():
        if len(writes) > 1:
            distinct_vals = {json.dumps(w[3], sort_keys=True) for w in writes}
            if len(distinct_vals) > 1:
                write_ok = False
                add_conflict(
                    "WRITE_CONFLICT", "CONTRADICTORY_FIELD_WRITE", "BLOCKING", "WRITE_CONFLICT_CHECK",
                    [eid], [w[0] for w in writes], [w[2] for w in writes], [w[1] for w in writes],
                    "single_consistent_field_assignment",
                    f"Contradictory writes to {eid}.{field}: " + ", ".join(f"{w[0]}={w[3]!r}" for w in writes),
                    [f"{w[0]} ({w[1]}, {w[2]}) sets {eid}.{field} = {w[3]!r}" for w in writes],
                    [f"{eid}.{field}"],
                )

    # Collect Read-Write overlaps as evidence (not automatically conflicts!)
    for op in ops:
        reads = op.get("read_entities", [])
        for r_eid in reads:
            for (w_eid, w_field), writes in field_writes.items():
                if w_eid == r_eid:
                    for w in writes:
                        if w[0] != op["operation_id"]:
                            rw_overlaps.append({
                                "entity_id": r_eid,
                                "reader_operation": op["operation_id"],
                                "writer_operation": w[0],
                                "field_path": f"{w_eid}.{w_field}",
                                "is_conflict": False,
                                "note": "Read-write overlap recorded as candidate dependency evidence; requires constraint or semantic check.",
                            })

    checks_executed.append({
        "layer": "LAYER_A_DETERMINISTIC",
        "check_name": "write_and_runtime_adjustment_conflicts",
        "passed": write_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": f"Checked field-level writes across {len(ops)} ops and {len(rt_adjs)} runtime adjustments.",
    })

    # Apply bundle onto candidate copy of S1 for Referential, World-State, and Functional checks
    cand_world = apply_candidate_bundle(world_s1, bundle)
    cand_entities = cand_world.get("entities", {})
    cand_ids = set(cand_entities.keys())

    # 5. Referential Integrity (two-phase: all creates registered first, legal cycles permitted!)
    ref_ok = True
    for op in ops:
        if op.get("op_type") in {"remove", "no_op"}:
            continue
        eid = op["entity_id"]
        refs = _extract_references_from_payload(op.get("payload") or {})
        for fpath, target_id in refs:
            if target_id not in cand_ids:
                ref_ok = False
                add_conflict(
                    "STRUCTURAL", "DANGLING_ENTITY_REFERENCE", "BLOCKING", "REFERENTIAL_CHECK",
                    [eid, target_id], [op["operation_id"]], [op.get("task_id", "")], [op.get("agent_id", "")],
                    "all_entity_references_must_resolve",
                    f"Operation {op['operation_id']} on {eid} references non-existent entity {target_id} at {fpath}.",
                    [f"{eid}.{fpath} -> {target_id} not found in candidate entity registry"],
                    [f"{eid}.{fpath}"],
                )
    # Also check if any existing entity now has a dangling reference due to a remove op
    removed_ids = {op["entity_id"] for op in ops if op.get("op_type") == "remove"}
    if removed_ids:
        for eid, edata in cand_entities.items():
            for fpath, target_id in _extract_references_from_payload(edata):
                if target_id in removed_ids:
                    ref_ok = False
                    rem_ops = [op["operation_id"] for op in ops if op["entity_id"] == target_id and op["op_type"] == "remove"]
                    add_conflict(
                        "STRUCTURAL", "POST_DELETE_DANGLING_REFERENCE", "BLOCKING", "REFERENTIAL_CHECK",
                        [eid, target_id], rem_ops, [], [],
                        "removal_must_not_leave_dangling_references",
                        f"Removing {target_id} leaves dangling reference in {eid}.{fpath}.",
                        [f"{eid}.{fpath} references removed entity {target_id}"],
                        [f"{eid}.{fpath}"],
                    )
    checks_executed.append({
        "layer": "LAYER_A_DETERMINISTIC",
        "check_name": "referential_integrity_with_cycle_tolerance",
        "passed": ref_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": "Two-phase entity reference check; legal entity reference cycles are permitted.",
    })

    # 6. World-State Consistency (e.g., dead NPC speaking in active dialogue, unique item double ownership)
    ws_ok = True
    for op in ops:
        if op.get("op_type") in {"remove", "no_op"}:
            continue
        eid = op["entity_id"]
        edata = cand_entities.get(eid, {})
        if edata.get("type") == "dialogue" and edata.get("status", "active") == "active":
            speaker_id = edata.get("speaker_id")
            if speaker_id in cand_entities and cand_entities[speaker_id].get("alive") is False:
                if not edata.get("allow_posthumous", False):
                    ws_ok = False
                    add_conflict(
                        "WORLD_STATE", "DEAD_NPC_ACTIVE_DIALOGUE", "BLOCKING", "STATE_INTEGRITY_CHECK",
                        [eid, speaker_id], [op["operation_id"]], [op.get("task_id", "")], [op.get("agent_id", "")],
                        "active_dialogue_speaker_must_be_alive",
                        f"Active dialogue {eid} assigns deceased NPC {speaker_id} as live speaker.",
                        [f"{speaker_id}.alive == False in S1/candidate; {eid}.allow_posthumous is False"],
                        [f"{eid}.speaker_id", f"{speaker_id}.alive"],
                    )
    # Check unique item double ownership
    item_owners: Dict[str, Set[str]] = {}
    for eid, edata in cand_entities.items():
        if edata.get("type") == "item" and edata.get("unique") is True:
            owner = edata.get("owner_id")
            if owner:
                item_owners.setdefault(eid, set()).add(owner)
        if edata.get("type") == "npc" and isinstance(edata.get("inventory"), list):
            for iid in edata["inventory"]:
                if iid in cand_entities and cand_entities[iid].get("unique") is True:
                    item_owners.setdefault(iid, set()).add(eid)
    player_inv = cand_world.get("player_state", {}).get("inventory", [])
    for iid in player_inv:
        if iid in cand_entities and cand_entities[iid].get("unique") is True:
            item_owners.setdefault(iid, set()).add("player")
    for iid, owners in item_owners.items():
        if len(owners) > 1:
            ws_ok = False
            rel_ops = [op["operation_id"] for op in ops if op.get("entity_id") == iid or iid in json.dumps(op.get("payload", {}))]
            add_conflict(
                "WRITE_CONFLICT", "UNIQUE_ITEM_DUPLICATE_OWNERSHIP", "BLOCKING", "STATE_INTEGRITY_CHECK",
                [iid] + sorted(owners), rel_ops, [], [],
                "unique_item_single_owner",
                f"Unique item {iid} has multiple owners: {sorted(owners)}.",
                [f"owners({iid}) = {sorted(owners)}"],
            )
    checks_executed.append({
        "layer": "LAYER_A_DETERMINISTIC",
        "check_name": "world_state_entity_invariants",
        "passed": ws_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": "Verified alive-speaker invariant and unique-item single-ownership invariant.",
    })

    # 7. Bounded Functional Reachability (Spatial + Required Quest Objective Feasibility)
    func_ok = True
    reachable_regions = _check_spatial_reachability(cand_world)
    supported_actions = set(world_s1.get("engine_capabilities", {}).get("supported_actions", []))

    for eid, edata in cand_entities.items():
        if edata.get("type") == "quest" and edata.get("status") == "active":
            is_optional = edata.get("optional", False)
            objectives = edata.get("objectives", [])
            unreachable_region_paths: Dict[str, List[str]] = {}
            for idx, obj in enumerate(objectives):
                req_action = obj.get("action")
                if supported_actions and req_action and req_action not in supported_actions:
                    func_ok = False
                    rel_ops = [op["operation_id"] for op in ops if op.get("entity_id") == eid]
                    add_conflict(
                        "FUNCTIONAL", "UNSUPPORTED_ENGINE_ACTION", "BLOCKING", "BOUNDED_REACHABILITY_CHECK",
                        [eid], rel_ops, [], [],
                        "quest_action_must_be_engine_supported",
                        f"Quest {eid} objective[{idx}] requires unsupported engine action {req_action!r}.",
                        [f"supported_actions={sorted(supported_actions)}"],
                        [f"{eid}.objectives[{idx}].action"],
                    )
                t_reg = obj.get("target_region_id")
                if t_reg and t_reg not in reachable_regions:
                    unreachable_region_paths.setdefault(t_reg, []).append(f"{eid}.objectives[{idx}].target_region_id")
                # Key-behind-locked-door check (simple cycle in required_item location)
                t_item = obj.get("target_item_id")
                if t_item and t_item in cand_entities:
                    item_loc = cand_entities[t_item].get("location_id")
                    item_owner = cand_entities[t_item].get("owner_id")
                    if item_owner != "player" and item_loc and item_loc not in reachable_regions:
                        func_ok = False
                        rel_ops = [op["operation_id"] for op in ops if op.get("entity_id") in {eid, t_item, item_loc}]
                        add_conflict(
                            "FUNCTIONAL", "UNREACHABLE_REQUIRED_ITEM", "BLOCKING", "BOUNDED_REACHABILITY_CHECK",
                            [eid, t_item, item_loc], rel_ops, [], [],
                            "required_quest_item_must_be_accessible",
                            f"Quest {eid} requires item {t_item}, located in unreachable region {item_loc}.",
                            [f"{t_item}.location_id={item_loc} not in reachable_regions"],
                        )
            for t_reg, fpaths in unreachable_region_paths.items():
                func_ok = False
                rel_ops = [op["operation_id"] for op in ops if op.get("entity_id") in {eid, t_reg}]
                rel_tasks = [op.get("task_id", "") for op in ops if op.get("entity_id") in {eid, t_reg}]
                rel_agents = [op.get("agent_id", "") for op in ops if op.get("entity_id") in {eid, t_reg}]
                add_conflict(
                    "FUNCTIONAL", "UNREACHABLE_QUEST_TARGET_REGION",
                    "MAJOR" if is_optional else "BLOCKING",
                    "BOUNDED_REACHABILITY_CHECK",
                    [eid, t_reg], rel_ops, rel_tasks, rel_agents,
                    "active_quest_target_region_must_be_reachable",
                    f"Active quest {eid} targets region {t_reg}, which is inactive or unreachable from player hub.",
                    [f"reachable_regions={sorted(reachable_regions)}",
                     f"{t_reg}.status={cand_entities.get(t_reg, {}).get('status')}"],
                    fpaths + [f"{t_reg}.status"],
                )

    checks_executed.append({
        "layer": "LAYER_A_FUNCTIONAL",
        "check_name": "bounded_spatial_and_objective_reachability",
        "passed": func_ok,
        "mode": "REAL_DETERMINISTIC",
        "details": f"BFS from player region found {len(reachable_regions)} reachable active regions.",
    })

    # Layer B: Optional semantic conflicts (explicitly marked MOCK_SEMANTIC when injected)
    sem_status = "SKIPPED"
    if semantic_conflicts is not None:
        sem_status = "MOCK_SIMULATED" if len(semantic_conflicts) > 0 else "PASSED"
        for sc in semantic_conflicts:
            sc_copy = copy.deepcopy(sc)
            sc_copy["conflict_id"] = f"CONF-{cid_counter:03d}"
            cid_counter += 1
            conflicts.append(sc_copy)
        checks_executed.append({
            "layer": "LAYER_B_SEMANTIC",
            "check_name": "semantic_consistency_critic",
            "passed": len(semantic_conflicts) == 0,
            "mode": "MOCK_SEMANTIC",
            "details": f"Injected {len(semantic_conflicts)} mock semantic conflict(s) for PoC testing.",
        })

    det_valid = all(c["evidence_status"] != "DETERMINISTICALLY_PROVEN" for c in conflicts)
    overall_valid = len(conflicts) == 0

    report = {
        "report_id": f"val_{bundle.get('bundle_id', 'unknown')}_v{world_s1['world_version']}",
        "bundle_id": bundle.get("bundle_id", "unknown"),
        "world_version": world_s1["world_version"],
        "world_state_hash": expected_hash,
        "overall_valid": overall_valid,
        "deterministic_valid": det_valid,
        "semantic_status": sem_status,
        "checks_executed": checks_executed,
        "conflicts": [c["conflict_id"] for c in conflicts],
        "warnings": warnings,
        "read_write_overlaps": rw_overlaps,
    }
    return report, conflicts


def build_explicit_dependency_graph(world_s1: Dict[str, Any], bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Build explicit entity dependency graph from S1 + candidate bundle."""
    cand = apply_candidate_bundle(world_s1, bundle)
    entities = cand.get("entities", {})
    nodes = [{"id": eid, "type": edata.get("type", "unknown")} for eid, edata in sorted(entities.items())]
    edges: List[Dict[str, Any]] = []
    for eid, edata in sorted(entities.items()):
        for fpath, target_id in _extract_references_from_payload(edata):
            if target_id in entities:
                edges.append({
                    "from_id": eid,
                    "to_id": target_id,
                    "relation": fpath,
                    "dependency_type": "CONTENT_EXPLICIT",
                })
    return {"nodes": nodes, "edges": edges}


def compute_candidate_inspection_scope(
    dep_graph: Dict[str, Any],
    conflicts: List[Dict[str, Any]],
    bundle: Dict[str, Any],
    max_hops: int = 1,
) -> Dict[str, Any]:
    """
    Traverse explicit dependency graph (undirected neighborhood up to `max_hops`) from
    direct conflict entities to produce Candidate Inspection Scope (NOT automatic regeneration!).
    """
    adj: Dict[str, List[Tuple[str, str]]] = {}
    for edge in dep_graph.get("edges", []):
        u, v = edge["from_id"], edge["to_id"]
        dep_type = edge.get("dependency_type", "CONTENT_EXPLICIT")
        adj.setdefault(u, []).append((v, dep_type))
        adj.setdefault(v, []).append((u, dep_type))

    direct_entities: Set[str] = set()
    direct_ops: Set[str] = set()
    for c in conflicts:
        direct_entities.update(c.get("involved_entities", []))
        direct_ops.update(c.get("involved_operations", []))

    visited: Dict[str, int] = {e: 0 for e in direct_entities}
    queue = deque([(e, 0) for e in sorted(direct_entities)])
    dep_evidence: List[Dict[str, Any]] = []

    while queue:
        cur, dist = queue.popleft()
        if dist >= max_hops:
            continue
        for nxt, dep_type in adj.get(cur, []):
            if nxt not in visited:
                visited[nxt] = dist + 1
                queue.append((nxt, dist + 1))
                dep_evidence.append({
                    "from_id": cur,
                    "to_id": nxt,
                    "dependency_type": dep_type,
                    "hop_distance": dist + 1,
                    "action_decision": "INSPECT_AND_PRESERVE",
                })

    cand_entities = sorted(visited.keys())
    cand_ops = set(direct_ops)
    for op in bundle.get("operations", []):
        if op.get("entity_id") in visited:
            cand_ops.add(op["operation_id"])
    for rt in bundle.get("runtime_adjustments", []):
        if rt.get("entity_id") in visited:
            cand_ops.add(rt["adjustment_id"])

    return {
        "direct_entities": sorted(direct_entities),
        "direct_operations": sorted(direct_ops),
        "candidate_entities": cand_entities,
        "candidate_operations": sorted(cand_ops),
        "max_hops": max_hops,
        "dependency_evidence": dep_evidence,
    }


def enforce_repair_scope(
    repair_patch: Dict[str, Any],
    allowed_write_set: Dict[str, List[str]],
    protected_content: Dict[str, List[str]],
) -> Tuple[bool, List[str]]:
    """
    Strictly enforce allowed_write_set and protected_content.
    Never silently accept out-of-scope or protected writes.
    """
    violations: List[str] = []
    allowed_ops = set(allowed_write_set.get("operation_ids", []))
    allowed_entities = set(allowed_write_set.get("entity_ids", []))
    prot_ops = set(protected_content.get("protected_operations", []))
    prot_entities = set(protected_content.get("protected_entities", []))
    immut_hist = set(protected_content.get("immutable_history_ids", []))

    actions = repair_patch.get("repair_actions", [])
    if not actions:
        violations.append("RepairPatch contains zero repair_actions (empty repair rejected).")
        return False, violations

    for act in actions:
        tid = act.get("target_operation_id")
        eid = act.get("target_entity_id")
        atype = act.get("action_type")
        if eid in immut_hist:
            violations.append(f"Action {act.get('repair_action_id')} targets immutable history entity {eid}.")
        if eid in prot_entities:
            violations.append(f"Action {act.get('repair_action_id')} targets protected entity {eid}.")
        if tid in prot_ops:
            violations.append(f"Action {act.get('repair_action_id')} targets protected operation {tid}.")
        if atype != "ADD_OPERATION" and tid not in allowed_ops:
            violations.append(f"Action {act.get('repair_action_id')} writes operation {tid} outside allowed_write_set.")
        if eid not in allowed_entities:
            violations.append(f"Action {act.get('repair_action_id')} writes entity {eid} outside allowed_write_set.")

    return len(violations) == 0, violations


def apply_repair_patch(bundle: Dict[str, Any], repair_patch: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply a validated RepairPatch onto a deep copy of the candidate ContentUpdateBundle,
    attaching full provenance (original_agent, original_task_id, original_operation_id, repair_action_id).
    """
    new_bundle = copy.deepcopy(bundle)
    ops_by_id = {op["operation_id"]: idx for idx, op in enumerate(new_bundle.get("operations", []))}
    rts_by_id = {rt["adjustment_id"]: idx for idx, rt in enumerate(new_bundle.get("runtime_adjustments", []))}

    for act in repair_patch.get("repair_actions", []):
        atype = act["action_type"]
        tid = act["target_operation_id"]
        prov = act["provenance"]

        if atype == "MODIFY_OPERATION_PAYLOAD":
            idx = ops_by_id[tid]
            op = new_bundle["operations"][idx]
            for k, v in (act.get("new_payload") or {}).items():
                op.setdefault("payload", {})[k] = copy.deepcopy(v)
            op.setdefault("repair_history", []).append({
                "repair_action_id": act["repair_action_id"],
                "repair_task_id": prov["repair_task_id"],
                "executing_agent": prov["executing_agent"],
                "resolves_conflicts": act["resolves_conflicts"],
            })
        elif atype == "REPLACE_OPERATION":
            idx = ops_by_id[tid]
            old_op = new_bundle["operations"][idx]
            replacement = copy.deepcopy(act["new_payload"])
            replacement["operation_id"] = tid
            replacement["agent_id"] = old_op.get("agent_id")
            replacement["task_id"] = old_op.get("task_id")
            replacement["repair_history"] = old_op.get("repair_history", []) + [{
                "repair_action_id": act["repair_action_id"],
                "repair_task_id": prov["repair_task_id"],
                "executing_agent": prov["executing_agent"],
                "resolves_conflicts": act["resolves_conflicts"],
            }]
            new_bundle["operations"][idx] = replacement
        elif atype == "REMOVE_OPERATION":
            idx = ops_by_id[tid]
            new_bundle["operations"][idx] = None
        elif atype == "ADD_OPERATION":
            new_op = copy.deepcopy(act["new_payload"])
            new_op["operation_id"] = tid
            new_op["repair_history"] = [{
                "repair_action_id": act["repair_action_id"],
                "repair_task_id": prov["repair_task_id"],
                "executing_agent": prov["executing_agent"],
                "resolves_conflicts": act["resolves_conflicts"],
            }]
            new_bundle.setdefault("operations", []).append(new_op)
        elif atype == "MODIFY_RUNTIME_ADJUSTMENT":
            idx = rts_by_id[tid]
            rt = new_bundle["runtime_adjustments"][idx]
            rt.update(copy.deepcopy(act["new_runtime_adjustment"]))
            rt.setdefault("repair_history", []).append({
                "repair_action_id": act["repair_action_id"],
                "executing_agent": prov["executing_agent"],
            })
        elif atype == "REMOVE_RUNTIME_ADJUSTMENT":
            idx = rts_by_id[tid]
            new_bundle["runtime_adjustments"][idx] = None

    new_bundle["operations"] = [op for op in new_bundle.get("operations", []) if op is not None]
    new_bundle["runtime_adjustments"] = [rt for rt in new_bundle.get("runtime_adjustments", []) if rt is not None]
    return new_bundle


def run_bounded_repair_loop(
    world_s1: Dict[str, Any],
    original_bundle: Dict[str, Any],
    repair_proposer: Callable[[Dict[str, Any], List[Dict[str, Any]], int], Optional[Tuple[Dict[str, Any], Dict[str, List[str]], Dict[str, List[str]]]]],
    max_iterations: int = 3,
    execution_mode: str = "MOCK_AGENT_EXECUTION_TRACE",
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Dict[str, Any]]:
    """
    Bounded Iterative Repair Loop with:
    - Initial deterministic validation
    - Scope enforcement before patch application
    - Oscillation detection via canonical bundle fingerprint
    - Final global revalidation before marking candidate ready
    - Atomic isolation: world_s1 is NEVER mutated; on failure, returns None for repaired bundle.
    """
    s1_hash_before = compute_world_hash(world_s1)
    current_bundle = copy.deepcopy(original_bundle)
    init_report, init_conflicts = validate_candidate_bundle(world_s1, current_bundle)

    trace: Dict[str, Any] = {
        "trace_id": f"trace_{original_bundle.get('bundle_id', 'unknown')}",
        "execution_mode": execution_mode,
        "bundle_id": original_bundle.get("bundle_id", "unknown"),
        "world_version": world_s1["world_version"],
        "initial_conflict_ids": [c["conflict_id"] for c in init_conflicts],
        "iterations": [],
        "termination_reason": "ALL_CONFLICTS_RESOLVED",
        "final_status": "NO_REPAIR_NEEDED",
        "resource_usage": {
            "llm_calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_ms": 0.0,
            "scope_expansions": 0,
        },
    }

    if init_report["overall_valid"]:
        assert compute_world_hash(world_s1) == s1_hash_before
        return trace, current_bundle, init_report

    # Check if any conflict is immediately non-repairable
    if any(c["repair_eligibility"] == "NON_REPAIRABLE_REJECT" for c in init_conflicts):
        trace["termination_reason"] = "NON_REPAIRABLE_CONFLICT"
        trace["final_status"] = "REJECTED_PRESERVE_S1"
        assert compute_world_hash(world_s1) == s1_hash_before
        return trace, None, init_report

    seen_fingerprints: Set[str] = {compute_bundle_fingerprint(current_bundle)}
    current_conflicts = init_conflicts
    last_report = init_report

    for it in range(1, max_iterations + 1):
        proposal = repair_proposer(current_bundle, current_conflicts, it)
        if proposal is None:
            trace["termination_reason"] = "NON_REPAIRABLE_CONFLICT"
            trace["final_status"] = "REJECTED_PRESERVE_S1"
            assert compute_world_hash(world_s1) == s1_hash_before
            return trace, None, last_report

        repair_patch, allowed_write_set, protected_content = proposal
        scope_ok, scope_violations = enforce_repair_scope(repair_patch, allowed_write_set, protected_content)
        if not scope_ok:
            trace["iterations"].append({
                "iteration": it,
                "scope_id": f"scope_iter_{it}",
                "repair_plan_id": repair_patch.get("repair_plan_id", f"plan_iter_{it}"),
                "repair_patch_id": repair_patch.get("repair_patch_id", f"patch_iter_{it}"),
                "scope_check_passed": False,
                "revalidation_passed": False,
                "remaining_conflicts": [c["conflict_id"] for c in current_conflicts],
                "newly_introduced_conflicts": [],
                "scope_expanded": False,
                "state_fingerprint": compute_bundle_fingerprint(current_bundle),
            })
            trace["termination_reason"] = "OUT_OF_SCOPE_REJECTION"
            trace["final_status"] = "REJECTED_PRESERVE_S1"
            assert compute_world_hash(world_s1) == s1_hash_before
            return trace, None, last_report

        candidate_next = apply_repair_patch(current_bundle, repair_patch)
        fp = compute_bundle_fingerprint(candidate_next)
        if fp in seen_fingerprints:
            trace["iterations"].append({
                "iteration": it,
                "scope_id": f"scope_iter_{it}",
                "repair_plan_id": repair_patch.get("repair_plan_id", f"plan_iter_{it}"),
                "repair_patch_id": repair_patch.get("repair_patch_id", f"patch_iter_{it}"),
                "scope_check_passed": True,
                "revalidation_passed": False,
                "remaining_conflicts": [c["conflict_id"] for c in current_conflicts],
                "newly_introduced_conflicts": [],
                "scope_expanded": False,
                "state_fingerprint": fp,
            })
            trace["termination_reason"] = "OSCILLATION_DETECTED"
            trace["final_status"] = "REJECTED_PRESERVE_S1"
            assert compute_world_hash(world_s1) == s1_hash_before
            return trace, None, last_report

        seen_fingerprints.add(fp)
        prev_sigs = {(c["category"], c["sub_category"], tuple(c["involved_entities"])) for c in current_conflicts}
        next_report, next_conflicts = validate_candidate_bundle(world_s1, candidate_next)
        next_sigs = {(c["category"], c["sub_category"], tuple(c["involved_entities"])) for c in next_conflicts}
        newly_introduced = [
            c["conflict_id"] for c in next_conflicts
            if (c["category"], c["sub_category"], tuple(c["involved_entities"])) not in prev_sigs
        ]

        trace["iterations"].append({
            "iteration": it,
            "scope_id": f"scope_iter_{it}",
            "repair_plan_id": repair_patch.get("repair_plan_id", f"plan_iter_{it}"),
            "repair_patch_id": repair_patch.get("repair_patch_id", f"patch_iter_{it}"),
            "scope_check_passed": True,
            "revalidation_passed": next_report["overall_valid"],
            "remaining_conflicts": [c["conflict_id"] for c in next_conflicts],
            "newly_introduced_conflicts": newly_introduced,
            "scope_expanded": len(newly_introduced) > 0,
            "state_fingerprint": fp,
        })
        if len(newly_introduced) > 0:
            trace["resource_usage"]["scope_expansions"] += 1

        current_bundle = candidate_next
        current_conflicts = next_conflicts
        last_report = next_report

        if next_report["overall_valid"]:
            trace["termination_reason"] = "ALL_CONFLICTS_RESOLVED"
            trace["final_status"] = "REPAIRED_CANDIDATE_READY"
            assert compute_world_hash(world_s1) == s1_hash_before
            return trace, current_bundle, next_report

    trace["termination_reason"] = "MAX_ITERATIONS_REACHED"
    trace["final_status"] = "REJECTED_PRESERVE_S1"
    assert compute_world_hash(world_s1) == s1_hash_before
    return trace, None, last_report


def compute_preservation_metrics(
    evaluation_id: str,
    scenario_id: str,
    method_name: str,
    v_existing_original: List[str],
    v_existing_preserved: List[str],
    modified_existing: List[str],
    removed_existing: List[str],
    v_candidate_original: List[str],
    v_candidate_preserved: List[str],
    modified_candidate: List[str],
    removed_candidate: List[str],
    newly_added_candidate: List[str],
    repair_success: bool,
    final_valid: bool,
    candidate_rejected: bool,
    reward_hacking_flags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Compute Valid Content Preservation Metrics:
    - EVCPR: Existing Valid Content Preservation Rate
    - CVOPR: Candidate Valid Operation Preservation Rate
    - UMR: Unnecessary Modification Rate (over union of valid existing + valid candidate items)
    - Joint Success-Preservation Score: I(repair_success and final_valid and not candidate_rejected and no reward_hacking) * 0.5*(EVCPR + CVOPR)
    """
    flags = list(reward_hacking_flags or [])

    if len(v_existing_original) == 0:
        evcpr: Optional[float] = None
        ex_zero = "NOT_APPLICABLE_EMPTY_SET"
    else:
        evcpr = round(len(set(v_existing_preserved) & set(v_existing_original)) / len(set(v_existing_original)), 4)
        ex_zero = "OK"

    if len(v_candidate_original) == 0:
        cvopr: Optional[float] = None
        cand_zero = "NOT_APPLICABLE_EMPTY_SET"
    else:
        if candidate_rejected:
            # Rejecting the entire candidate bundle preserves 0 candidate valid operations!
            cvopr = 0.0
        else:
            cvopr = round(len(set(v_candidate_preserved) & set(v_candidate_original)) / len(set(v_candidate_original)), 4)
        cand_zero = "OK"

    total_valid_items = len(set(v_existing_original)) + len(set(v_candidate_original))
    if total_valid_items == 0:
        umr: Optional[float] = None
    else:
        unnec_existing = len((set(modified_existing) | set(removed_existing)) & set(v_existing_original))
        unnec_cand = len(set(v_candidate_original)) if candidate_rejected else len((set(modified_candidate) | set(removed_candidate)) & set(v_candidate_original))
        umr = round((unnec_existing + unnec_cand) / total_valid_items, 4)

    # Joint score strictly gates on true repair success (prevents empty-patch or reject-all reward hacking)
    if (not repair_success) or (not final_valid) or candidate_rejected or len(flags) > 0:
        joint_score = 0.0
    else:
        comps = [x for x in [evcpr, cvopr] if x is not None]
        joint_score = round(sum(comps) / len(comps), 4) if comps else 1.0

    return {
        "evaluation_id": evaluation_id,
        "scenario_id": scenario_id,
        "method_name": method_name,
        "repair_success": repair_success,
        "final_valid": final_valid,
        "candidate_rejected": candidate_rejected,
        "existing_content_metrics": {
            "v_existing_original": sorted(set(v_existing_original)),
            "v_existing_preserved": sorted(set(v_existing_preserved) & set(v_existing_original)),
            "modified_existing": sorted(set(modified_existing)),
            "removed_existing": sorted(set(removed_existing)),
            "evcpr": evcpr,
            "zero_denominator_status": ex_zero,
        },
        "candidate_content_metrics": {
            "v_candidate_original": sorted(set(v_candidate_original)),
            "v_candidate_preserved": [] if candidate_rejected else sorted(set(v_candidate_preserved) & set(v_candidate_original)),
            "modified_candidate": sorted(set(modified_candidate)),
            "removed_candidate": sorted(set(v_candidate_original)) if candidate_rejected else sorted(set(removed_candidate)),
            "newly_added_candidate": sorted(set(newly_added_candidate)),
            "cvopr": cvopr,
            "zero_denominator_status": cand_zero,
        },
        "unnecessary_modification_rate": umr,
        "joint_success_preservation_score": joint_score,
        "reward_hacking_flags": flags,
    }
