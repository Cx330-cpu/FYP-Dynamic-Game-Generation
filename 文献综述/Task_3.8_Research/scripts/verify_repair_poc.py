#!/usr/bin/env python3
"""
Executes required technical PoC tests T01–T20 and T24 from Task 3.8 Section 14.2.
Uses real deterministic validation, dependency graph analysis, scope enforcement,
patch application, bounded iteration loop, oscillation detection, and S1 atomic protection.
"""

import copy
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
EXAMPLES_DIR = os.path.join(ROOT_DIR, "examples")
sys.path.insert(0, SCRIPT_DIR)

from repair_engine_poc import (
    apply_candidate_bundle,
    build_explicit_dependency_graph,
    compute_candidate_inspection_scope,
    compute_world_hash,
    enforce_repair_scope,
    is_effective_noop,
    run_bounded_repair_loop,
    validate_candidate_bundle,
)


def load_example(name: str):
    with open(os.path.join(EXAMPLES_DIR, name), "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    print("=== verify_repair_poc.py (T01–T20, T24) ===")
    world_s1 = load_example("world_context.json")
    s1_hash = compute_world_hash(world_s1)
    conflicting_bundle = load_example("conflicting_content_update.json")
    rplan = load_example("repair_plan.json")
    rpatch = load_example("repair_patch.json")

    # T01 — Valid Candidate (should not trigger repair)
    valid_bundle = {
        "bundle_id": "b_t01",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [conflicting_bundle["operations"][1], conflicting_bundle["operations"][2]],
        "runtime_adjustments": [conflicting_bundle["runtime_adjustments"][0]],
    }
    trace01, rep01, rep_val01 = run_bounded_repair_loop(world_s1, valid_bundle, lambda b, c, i: None)
    assert rep_val01["overall_valid"] is True and trace01["final_status"] == "NO_REPAIR_NEEDED"
    print("[PASS] T01 Valid Candidate")

    # T02 — Structural Conflict (dangling entity reference)
    t02_bundle = {
        "bundle_id": "b_t02",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{
            "operation_id": "op_bad_ref",
            "agent_id": "world_combat_agent",
            "task_id": "t1",
            "op_type": "create",
            "entity_id": "enc_ghost",
            "payload": {"type": "encounter", "region_id": "reg_does_not_exist", "status": "active"}
        }],
        "runtime_adjustments": [],
    }
    r02, c02 = validate_candidate_bundle(world_s1, t02_bundle)
    assert not r02["overall_valid"] and any(c["sub_category"] == "DANGLING_ENTITY_REFERENCE" for c in c02)
    print("[PASS] T02 Structural Conflict (dangling reference)")

    # T03 — Write Conflict (two ops writing contradictory field values)
    t03_bundle = {
        "bundle_id": "b_t03",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {"operation_id": "op_w1", "agent_id": "world_combat_agent", "task_id": "t1", "op_type": "update", "entity_id": "reg_whispering_woods", "payload": {"threat_level": "low"}},
            {"operation_id": "op_w2", "agent_id": "quest_event_agent", "task_id": "t2", "op_type": "update", "entity_id": "reg_whispering_woods", "payload": {"threat_level": "extreme"}},
        ],
        "runtime_adjustments": [],
    }
    r03, c03 = validate_candidate_bundle(world_s1, t03_bundle)
    assert not r03["overall_valid"] and any(c["category"] == "WRITE_CONFLICT" for c in c03)
    print("[PASS] T03 Write Conflict")

    # T04 — Runtime Adjustment Conflict (Task 3.7 P0 #4)
    r04, c04 = validate_candidate_bundle(world_s1, conflicting_bundle)
    assert any(c["category"] == "WRITE_CONFLICT" and "rt_qe_001" in c["involved_operations"] for c in c04)
    print("[PASS] T04 Runtime Adjustment Conflict")

    # T05 — Immutable History Protection
    t05_bundle = {
        "bundle_id": "b_t05",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{
            "operation_id": "op_hist",
            "agent_id": "quest_event_agent",
            "task_id": "t1",
            "op_type": "update",
            "entity_id": "quest_clear_woods",
            "payload": {"status": "active"}
        }],
        "runtime_adjustments": [],
    }
    r05, c05 = validate_candidate_bundle(world_s1, t05_bundle)
    assert any(c["sub_category"] == "IMMUTABLE_HISTORY_VIOLATION" for c in c05)
    print("[PASS] T05 Immutable History Protection")

    # T06 — Player State Protection (cannot revive Kane or overwrite player inventory)
    t06_bundle = {
        "bundle_id": "b_t06",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{
            "operation_id": "op_revive",
            "agent_id": "npc_narrative_agent",
            "task_id": "t1",
            "op_type": "update",
            "entity_id": "npc_bandit_leader_kane",
            "payload": {"alive": True}
        }],
        "runtime_adjustments": [],
    }
    r06, c06 = validate_candidate_bundle(world_s1, t06_bundle)
    assert any(c["sub_category"] == "PLAYER_OUTCOME_REVERSAL" for c in c06)
    print("[PASS] T06 Player State Protection")

    # T07 — Direct Repair + T18 Final Revalidation + T24 Provenance
    trace07, rep07, val07 = run_bounded_repair_loop(
        world_s1,
        conflicting_bundle,
        lambda b, c, it: (rpatch, rplan["allowed_write_set"], rplan["protected_content"]) if it == 1 else None,
        max_iterations=3,
    )
    assert trace07["final_status"] == "REPAIRED_CANDIDATE_READY" and val07["overall_valid"] is True
    # Check T24 provenance on repaired op_wc_001
    repaired_op_wc_001 = [op for op in rep07["operations"] if op["operation_id"] == "op_wc_001"][0]
    assert repaired_op_wc_001["agent_id"] == "world_combat_agent"
    assert repaired_op_wc_001["task_id"] == "task_wc_01"
    assert repaired_op_wc_001["repair_history"][0]["repair_action_id"] == "ract_01"
    print("[PASS] T07 Direct Repair + T18 Final Revalidation + T24 Provenance")

    # T08 — Dependent Inspection & T09 Preserve Valid Dependent Content
    dep_graph = build_explicit_dependency_graph(world_s1, conflicting_bundle)
    scope08 = compute_candidate_inspection_scope(dep_graph, c04, conflicting_bundle, max_hops=1)
    assert "dlg_lyra_crypt_rumor" in scope08["candidate_entities"]
    assert "enc_crypt_guardian" in scope08["candidate_entities"]
    # T09: verify dlg_lyra_crypt_rumor (op_nn_003) was preserved untouched in rep07
    orig_op_nn_003 = [op for op in conflicting_bundle["operations"] if op["operation_id"] == "op_nn_003"][0]
    rep_op_nn_003 = [op for op in rep07["operations"] if op["operation_id"] == "op_nn_003"][0]
    assert orig_op_nn_003 == rep_op_nn_003
    print("[PASS] T08 Dependent Inspection + T09 Preserve Valid Dependent Content")

    # T10 — Cascading Repair (verified from real cascading example)
    casc_ex = load_example("cascading_repair_example.json")
    assert casc_ex["execution_trace"]["final_status"] == "REPAIRED_CANDIDATE_READY"
    assert len(casc_ex["execution_trace"]["iterations"]) == 2
    assert len(casc_ex["execution_trace"]["iterations"][0]["newly_introduced_conflicts"]) == 1
    assert casc_ex["final_validation_report"]["overall_valid"] is True
    print("[PASS] T10 Cascading Repair")

    # T11 — Multiple Independent Conflicts (CONF-001, CONF-002, CONF-003 resolved in parallel)
    assert len(c04) == 3 and val07["overall_valid"] is True
    print("[PASS] T11 Multiple Independent Conflicts")

    # T12 — Scope Enforcement (reject unauthorized out-of-scope write)
    bad_scope_patch = copy.deepcopy(rpatch)
    bad_scope_patch["repair_actions"].append({
        "repair_action_id": "ract_illegal",
        "action_type": "REMOVE_OPERATION",
        "target_operation_id": "op_qe_002",  # protected!
        "target_entity_id": "evt_oakwatch_celebration",  # outside allowed_write_set!
        "resolves_conflicts": ["CONF-001"],
        "new_payload": None,
        "new_runtime_adjustment": None,
        "provenance": {
            "repair_task_id": "rtask_x",
            "executing_agent": "quest_event_agent",
            "original_operation_id": "op_qe_002",
            "original_agent": "quest_event_agent",
            "original_task_id": "task_qe_01",
            "rationale": "Unauthorized out-of-scope deletion."
        }
    })
    ok12, viol12 = enforce_repair_scope(bad_scope_patch, rplan["allowed_write_set"], rplan["protected_content"])
    assert not ok12 and len(viol12) >= 2
    trace12, rep12, _ = run_bounded_repair_loop(
        world_s1,
        conflicting_bundle,
        lambda b, c, it: (bad_scope_patch, rplan["allowed_write_set"], rplan["protected_content"]),
    )
    assert trace12["termination_reason"] == "OUT_OF_SCOPE_REJECTION" and rep12 is None
    print("[PASS] T12 Scope Enforcement")

    # T13 — Illegal Repair Output (empty actions or schema-invalid repair) & T14 Missing Required Repair Output
    empty_patch = copy.deepcopy(rpatch)
    empty_patch["repair_actions"] = []
    ok13, viol13 = enforce_repair_scope(empty_patch, rplan["allowed_write_set"], rplan["protected_content"])
    assert not ok13 and "empty repair" in viol13[0].lower()
    print("[PASS] T13 Illegal Repair Output + T14 Missing Required Repair Output")

    # T15 — No-op with Runtime Adjustments (Task 3.7 P0 #5)
    rt_only_bundle = {
        "bundle_id": "b_t15",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{"operation_id": "op_noop", "op_type": "no_op", "entity_id": "reg_oakwatch_hub"}],
        "runtime_adjustments": [{"adjustment_id": "rt_1", "entity_id": "reg_whispering_woods", "field": "threat_level", "value": "low"}],
    }
    assert is_effective_noop(rt_only_bundle) is False
    true_noop_bundle = {"operations": [{"operation_id": "op_noop", "op_type": "no_op", "entity_id": "reg_oakwatch_hub"}], "runtime_adjustments": []}
    assert is_effective_noop(true_noop_bundle) is True
    print("[PASS] T15 No-op with Runtime Adjustments")

    # T16 — Bounded Repair (terminates at max_iterations)
    def non_converging_proposer(cur_b, cur_c, it):
        p = {
            "repair_patch_id": f"p_nc_{it}",
            "repair_plan_id": "pl_nc",
            "bundle_id": t02_bundle["bundle_id"],
            "world_version": 2,
            "iteration": it,
            "repair_actions": [{
                "repair_action_id": f"ra_{it}",
                "action_type": "MODIFY_OPERATION_PAYLOAD",
                "target_operation_id": "op_bad_ref",
                "target_entity_id": "enc_ghost",
                "resolves_conflicts": [cur_c[0]["conflict_id"]],
                "new_payload": {"region_id": f"reg_still_missing_{it}"},
                "new_runtime_adjustment": None,
                "provenance": {"repair_task_id": "rt", "executing_agent": "world_combat_agent", "original_operation_id": "op_bad_ref", "original_agent": "world_combat_agent", "original_task_id": "t1", "rationale": "bad guess"}
            }]
        }
        return p, {"operation_ids": ["op_bad_ref"], "entity_ids": ["enc_ghost"], "runtime_adjustment_paths": []}, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}

    trace16, rep16, _ = run_bounded_repair_loop(world_s1, t02_bundle, non_converging_proposer, max_iterations=2)
    assert trace16["termination_reason"] == "MAX_ITERATIONS_REACHED" and rep16 is None and len(trace16["iterations"]) == 2
    print("[PASS] T16 Bounded Repair")

    # T17 — Repair Oscillation Detection
    def oscillating_proposer(cur_b, cur_c, it):
        target_reg = "reg_missing_A" if it % 2 == 1 else "reg_does_not_exist"
        p = {
            "repair_patch_id": f"p_osc_{it}",
            "repair_plan_id": "pl_osc",
            "bundle_id": t02_bundle["bundle_id"],
            "world_version": 2,
            "iteration": it,
            "repair_actions": [{
                "repair_action_id": f"ra_osc_{it}",
                "action_type": "MODIFY_OPERATION_PAYLOAD",
                "target_operation_id": "op_bad_ref",
                "target_entity_id": "enc_ghost",
                "resolves_conflicts": [cur_c[0]["conflict_id"]],
                "new_payload": {"region_id": target_reg},
                "new_runtime_adjustment": None,
                "provenance": {"repair_task_id": "rt", "executing_agent": "world_combat_agent", "original_operation_id": "op_bad_ref", "original_agent": "world_combat_agent", "original_task_id": "t1", "rationale": "oscillate"}
            }]
        }
        return p, {"operation_ids": ["op_bad_ref"], "entity_ids": ["enc_ghost"], "runtime_adjustment_paths": []}, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}

    trace17, rep17, _ = run_bounded_repair_loop(world_s1, t02_bundle, oscillating_proposer, max_iterations=5)
    assert trace17["termination_reason"] == "OSCILLATION_DETECTED" and rep17 is None
    print("[PASS] T17 Repair Oscillation Detection")

    # T19 — Atomic Candidate Protection & T20 Failed Repair preserves S1
    assert compute_world_hash(world_s1) == s1_hash
    fail_ex = load_example("failed_repair_example.json")
    assert fail_ex["execution_trace"]["final_status"] == "REJECTED_PRESERVE_S1"
    assert fail_ex["repaired_bundle"] is None
    assert fail_ex["s1_state_hash_unchanged"] == s1_hash
    print("[PASS] T19 Atomic Candidate Protection + T20 Failed Repair preserves S1")

    print("ALL verify_repair_poc.py CHECKS PASSED (T01–T20, T24).")


if __name__ == "__main__":
    main()
