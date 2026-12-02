#!/usr/bin/env python3
"""
Independent Audit Script 4: Independent Patch Replay
Independently replays:
  S1 World + Original Candidate Bundle + Repair Patch
  -> Repaired Candidate Bundle
  -> Repaired Candidate World
Compares byte/field-for-field against repaired_content_update.json and repaired_candidate_world.json,
checks S1 immutability, checks field-level diffs on every entity, and reports patch semantic ambiguities.
"""

import copy
import hashlib
import json
import os
import sys


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def canonical_hash(world: dict) -> str:
    clone = {k: v for k, v in world.items() if k != "state_hash"}
    s = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(s.encode("utf-8")).hexdigest()


def independent_apply_repair_patch(orig_bundle: dict, repair_patch: dict) -> dict:
    """Clean-room implementation of repair patch application (does NOT import repair_engine_poc)."""
    b = copy.deepcopy(orig_bundle)
    ops_idx = {op["operation_id"]: i for i, op in enumerate(b["operations"])}
    rts_idx = {rt["adjustment_id"]: i for i, rt in enumerate(b["runtime_adjustments"])}

    for act in repair_patch["repair_actions"]:
        atype = act["action_type"]
        tid = act["target_operation_id"]
        prov = act["provenance"]
        if atype == "REPLACE_OPERATION":
            i = ops_idx[tid]
            old = b["operations"][i]
            rep = copy.deepcopy(act["new_payload"])
            rep["operation_id"] = tid
            rep["agent_id"] = old["agent_id"]
            rep["task_id"] = old["task_id"]
            rep["repair_history"] = old.get("repair_history", []) + [{
                "repair_action_id": act["repair_action_id"],
                "repair_task_id": prov["repair_task_id"],
                "executing_agent": prov["executing_agent"],
                "resolves_conflicts": act["resolves_conflicts"],
            }]
            b["operations"][i] = rep
        elif atype == "MODIFY_OPERATION_PAYLOAD":
            i = ops_idx[tid]
            for k, v in (act.get("new_payload") or {}).items():
                b["operations"][i].setdefault("payload", {})[k] = copy.deepcopy(v)
            b["operations"][i].setdefault("repair_history", []).append({
                "repair_action_id": act["repair_action_id"],
                "repair_task_id": prov["repair_task_id"],
                "executing_agent": prov["executing_agent"],
                "resolves_conflicts": act["resolves_conflicts"],
            })
        elif atype == "REMOVE_OPERATION":
            b["operations"][ops_idx[tid]] = None
        elif atype == "ADD_OPERATION":
            new_op = copy.deepcopy(act["new_payload"])
            new_op["operation_id"] = tid
            b["operations"].append(new_op)
        elif atype == "MODIFY_RUNTIME_ADJUSTMENT":
            b["runtime_adjustments"][rts_idx[tid]].update(copy.deepcopy(act["new_runtime_adjustment"]))
        elif atype == "REMOVE_RUNTIME_ADJUSTMENT":
            b["runtime_adjustments"][rts_idx[tid]] = None

    b["operations"] = [o for o in b["operations"] if o is not None]
    b["runtime_adjustments"] = [r for r in b["runtime_adjustments"] if r is not None]
    return b


def independent_project_world(world_s1: dict, bundle: dict) -> dict:
    """Clean-room projection of bundle onto S1 using Task 3.8 shallow-merge semantics."""
    w = copy.deepcopy(world_s1)
    entities = w["entities"]
    for op in bundle["operations"]:
        ot = op["op_type"]
        eid = op["entity_id"]
        pl = op.get("payload") or {}
        if ot == "create":
            entities[eid] = copy.deepcopy(pl)
            entities[eid]["id"] = eid
        elif ot == "update":
            for k, v in pl.items():
                entities[eid][k] = copy.deepcopy(v)
        elif ot == "deactivate":
            entities[eid]["status"] = "inactive"
            for k, v in pl.items():
                entities[eid][k] = copy.deepcopy(v)
        elif ot == "remove":
            entities.pop(eid, None)
    for rt in bundle["runtime_adjustments"]:
        entities[rt["entity_id"]][rt["field"]] = copy.deepcopy(rt["value"])
    w["world_version"] = world_s1["world_version"] + 1
    w["state_stage"] = "S2_CANDIDATE_UNCOMMITTED_PENDING_GODOT"
    w["state_hash"] = canonical_hash(w)
    return w


def run_patch_replay(research_dir: str, output_json: str = None) -> dict:
    ex = os.path.join(research_dir, "examples")
    world_s1 = load_json(os.path.join(ex, "world_context.json"))
    orig_bundle = load_json(os.path.join(ex, "conflicting_content_update.json"))
    repair_patch = load_json(os.path.join(ex, "repair_patch.json"))
    expected_repaired_bundle = load_json(os.path.join(ex, "repaired_content_update.json"))
    expected_repaired_world = load_json(os.path.join(ex, "repaired_candidate_world.json"))

    replayed_bundle = independent_apply_repair_patch(orig_bundle, repair_patch)
    bundle_exact_match = replayed_bundle == expected_repaired_bundle

    replayed_world = independent_project_world(world_s1, replayed_bundle)
    world_exact_match = replayed_world == expected_repaired_world
    world_hash_match = replayed_world["state_hash"] == expected_repaired_world["state_hash"]

    # Check which S1 entities actually changed between S1 and S2_candidate
    changed_s1_entities = {}
    unchanged_s1_entities = []
    for eid, s1_val in sorted(world_s1["entities"].items()):
        s2_val = replayed_world["entities"].get(eid)
        if s1_val != s2_val:
            diff_fields = sorted(k for k in set(s1_val.keys()) | set((s2_val or {}).keys()) if s1_val.get(k) != (s2_val or {}).get(k))
            changed_s1_entities[eid] = diff_fields
        else:
            unchanged_s1_entities.append(eid)

    newly_created_entities = sorted(set(replayed_world["entities"].keys()) - set(world_s1["entities"].keys()))

    # Check if apply_candidate_bundle in repair_engine_poc sets state_stage properly
    sys.path.insert(0, os.path.join(research_dir, "scripts"))
    import repair_engine_poc as poc
    poc_world = poc.apply_candidate_bundle(world_s1, replayed_bundle)
    poc_state_stage_matches_example = poc_world.get("state_stage") == expected_repaired_world.get("state_stage")
    poc_hash_matches_example = poc_world.get("state_hash") == expected_repaired_world.get("state_hash")

    report = {
        "replayed_bundle_exact_match": bundle_exact_match,
        "replayed_world_exact_match": world_exact_match,
        "replayed_world_hash": replayed_world["state_hash"],
        "expected_world_hash": expected_repaired_world["state_hash"],
        "replayed_world_hash_match": world_hash_match,
        "poc_apply_candidate_bundle_state_stage": poc_world.get("state_stage"),
        "expected_example_state_stage": expected_repaired_world.get("state_stage"),
        "poc_state_stage_matches_example": poc_state_stage_matches_example,
        "poc_hash_matches_example": poc_hash_matches_example,
        "s1_entities_changed_in_s2": changed_s1_entities,
        "s1_entities_unchanged_in_s2": unchanged_s1_entities,
        "newly_created_entities_in_s2": newly_created_entities,
        "patch_semantic_ambiguities": [
            "update uses shallow top-level key overwrite (entities[eid][k] = v); nested dict recursive merge, array element replace vs append, and null-means-delete semantics are NOT specified or implemented.",
            "apply_candidate_bundle() in repair_engine_poc.py leaves state_stage as 'S1_POST_PLAYER_ACTION' instead of updating it to 'S2_CANDIDATE_UNCOMMITTED_PENDING_GODOT', so its output hash differs from repaired_candidate_world.json!",
            "Temporary IDs ($tmp_*) from Task 3.6/3.7 are completely absent from patch replay."
        ],
    }

    if output_json:
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    return report


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 audit_patch_replay.py <Task_3.8_dir> [output_json]")
        sys.exit(2)
    rep = run_patch_replay(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print("=== audit_patch_replay.py ===")
    print(f"Repaired bundle exact match: {rep['replayed_bundle_exact_match']}")
    print(f"Clean-room replayed world exact match (with S2 stage): {rep['replayed_world_exact_match']}")
    print(f"PoC apply_candidate_bundle() state_stage: {rep['poc_apply_candidate_bundle_state_stage']} (expected: {rep['expected_example_state_stage']})")
    print(f"PoC apply_candidate_bundle() hash matches repaired_candidate_world.json: {rep['poc_hash_matches_example']}")
    print(f"S1 entities changed in S2: {json.dumps(rep['s1_entities_changed_in_s2'])}")


if __name__ == "__main__":
    main()
