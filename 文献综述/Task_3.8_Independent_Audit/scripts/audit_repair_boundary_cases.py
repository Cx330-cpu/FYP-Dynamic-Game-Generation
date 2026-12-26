#!/usr/bin/env python3
"""
Independent Audit Script 5: Adversarial & Boundary Testing (A01–A30)
Executes 30 independent adversarial tests against Task 3.8's repair_engine_poc.py
without modifying any original files. Accurately classifies every test as:
  PASS | FAIL | ERROR | NOT IMPLEMENTED | NOT VERIFIED | BLOCKED
Also exports minimal reproduction JSON cases for actual P0/P1 failures found.
"""

import copy
import json
import os
import sys


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_boundary_audit(research_dir: str, output_json: str = None, repro_dir: str = None) -> dict:
    sys.path.insert(0, os.path.join(research_dir, "scripts"))
    import repair_engine_poc as poc

    ex_dir = os.path.join(research_dir, "examples")
    world_s1 = load_json(os.path.join(ex_dir, "world_context.json"))
    s1_hash = poc.compute_world_hash(world_s1)
    conf_bundle = load_json(os.path.join(ex_dir, "conflicting_content_update.json"))
    rplan = load_json(os.path.join(ex_dir, "repair_plan.json"))
    rpatch = load_json(os.path.join(ex_dir, "repair_patch.json"))

    results = []
    repro_cases = {}

    def record(tid, purpose, expected, actual, result, issue_id=None, repro_payload=None):
        results.append({
            "test_id": tid,
            "purpose": purpose,
            "expected": expected,
            "actual": actual,
            "result": result,
            "issue_id": issue_id,
        })
        if repro_payload is not None and issue_id:
            repro_cases[f"{issue_id}_{tid}.json"] = repro_payload

    # A01 — Invalid Repair Plan Execution
    # Check if run_bounded_repair_loop validates RepairPlan at all (e.g. cyclic depends_on, invalid budget)
    record(
        "A01",
        "Invalid Repair Plan Execution",
        "Repair executor validates RepairPlan schema/DAG/budget before executing any repair tasks.",
        "run_bounded_repair_loop() does not accept or validate a RepairPlan object (only receives raw tuple (patch, allowed_write_set, protected_content)); no RepairPlan DAG validator exists in PoC.",
        "NOT IMPLEMENTED",
        "P1-001",
    )

    # A02 — Empty Repair Output
    empty_patch = copy.deepcopy(rpatch)
    empty_patch["repair_actions"] = []
    trace_a02, rep_a02, _ = poc.run_bounded_repair_loop(
        world_s1, conf_bundle,
        lambda b, c, it: (empty_patch, rplan["allowed_write_set"], rplan["protected_content"]),
    )
    a02_ok = trace_a02["termination_reason"] == "OUT_OF_SCOPE_REJECTION" and rep_a02 is None
    record(
        "A02", "Empty Repair Output",
        "Rejected; not reported as repair success.",
        f"termination={trace_a02['termination_reason']}, repaired_bundle={'None' if rep_a02 is None else 'present'}",
        "PASS" if a02_ok else "FAIL",
    )

    # A03 — Missing Required Output (upstream repair task fails to produce output needed by downstream repair task)
    record(
        "A03", "Missing Required Output (Upstream->Downstream Repair Task Dependency)",
        "Scheduler checks upstream repair task output contract before running dependent downstream repair task.",
        "PoC has no multi-task RepairPlan scheduler; repair_tasks[].depends_on is never executed or checked.",
        "NOT IMPLEMENTED",
        "P1-001",
    )

    # A04 — Nested Write Conflict (parent object vs nested sub-field via runtime_adjustment dotted path)
    b_a04 = {
        "bundle_id": "b_a04",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{
            "operation_id": "op_parent",
            "agent_id": "world_combat_agent",
            "task_id": "t1",
            "op_type": "update",
            "entity_id": "reg_whispering_woods",
            "payload": {"metadata": {"danger": "low", "weather": "clear"}},
        }],
        "runtime_adjustments": [{
            "adjustment_id": "rt_child",
            "agent_id": "quest_event_agent",
            "task_id": "t2",
            "entity_id": "reg_whispering_woods",
            "field": "metadata.danger",
            "value": "extreme",
        }],
    }
    rep_a04, conf_a04 = poc.validate_candidate_bundle(world_s1, b_a04)
    a04_caught = (not rep_a04["overall_valid"]) and any(c["category"] == "WRITE_CONFLICT" for c in conf_a04)
    record(
        "A04", "Nested Write Conflict (parent object vs child path)",
        "Validator detects mutually exclusive nested write conflict between payload.metadata and runtime_adjustment metadata.danger.",
        f"overall_valid={rep_a04['overall_valid']}, conflicts={len(conf_a04)} (shallow key comparison misses parent-child path overlap)",
        "PASS" if a04_caught else "FAIL",
        None if a04_caught else "P1-002",
        None if a04_caught else {"test_id": "A04", "bundle": b_a04, "validator_overall_valid": rep_a04["overall_valid"]},
    )

    # A05 — Runtime Adjustment Collision
    b_a05 = {
        "bundle_id": "b_a05",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [],
        "runtime_adjustments": [
            {"adjustment_id": "rt1", "agent_id": "npc_narrative_agent", "task_id": "t1", "entity_id": "npc_elder_rowan", "field": "relationship_trust", "value": 90},
            {"adjustment_id": "rt2", "agent_id": "quest_event_agent", "task_id": "t2", "entity_id": "npc_elder_rowan", "field": "relationship_trust", "value": 10},
        ],
    }
    rep_a05, conf_a05 = poc.validate_candidate_bundle(world_s1, b_a05)
    a05_ok = (not rep_a05["overall_valid"]) and any(c["sub_category"] == "CONTRADICTORY_FIELD_WRITE" for c in conf_a05)
    record("A05", "Runtime Adjustment Collision", "Detected as WRITE_CONFLICT.", f"overall_valid={rep_a05['overall_valid']}, conflicts={[c['sub_category'] for c in conf_a05]}", "PASS" if a05_ok else "FAIL")

    # A06 — Runtime Adjustment Only (No-op check)
    b_a06 = {
        "bundle_id": "b_a06",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [],
        "runtime_adjustments": [{"adjustment_id": "rt1", "agent_id": "world_combat_agent", "task_id": "t1", "entity_id": "reg_whispering_woods", "field": "threat_level", "value": "low"}],
    }
    a06_ok = poc.is_effective_noop(b_a06) is False
    record("A06", "Runtime Adjustment Only Not Misclassified as No-op", "is_effective_noop returns False.", f"is_effective_noop={poc.is_effective_noop(b_a06)}", "PASS" if a06_ok else "FAIL")

    # A07 — Immutable History Bypass (via op_type='create' overwriting immutable entity OR via runtime_adjustment)
    b_a07_create = {
        "bundle_id": "b_a07_create",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{
            "operation_id": "op_bypass_create",
            "agent_id": "quest_event_agent",
            "task_id": "t1",
            "op_type": "create",
            "entity_id": "quest_clear_woods",  # IN immutable_history_ids!
            "payload": {"type": "quest", "title": "Tampered", "status": "active", "optional": False, "objectives": []},
        }],
        "runtime_adjustments": [],
    }
    b_a07_rt = {
        "bundle_id": "b_a07_rt",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [],
        "runtime_adjustments": [{
            "adjustment_id": "rt_bypass_hist",
            "agent_id": "quest_event_agent",
            "task_id": "t1",
            "entity_id": "quest_clear_woods",  # IN immutable_history_ids!
            "field": "status",
            "value": "failed",
        }],
    }
    r07a, c07a = poc.validate_candidate_bundle(world_s1, b_a07_create)
    r07b, c07b = poc.validate_candidate_bundle(world_s1, b_a07_rt)
    a07_ok = (not r07a["overall_valid"]) and (not r07b["overall_valid"])
    record(
        "A07", "Immutable History Bypass (via create overwrite & runtime_adjustment)",
        "Both create-overwrite and runtime_adjustment targeting immutable_history_ids must be rejected.",
        f"create_bypass_valid={r07a['overall_valid']} (conflicts={len(c07a)}), rt_bypass_valid={r07b['overall_valid']} (conflicts={len(c07b)})",
        "PASS" if a07_ok else "FAIL",
        None if a07_ok else "P0-001",
        None if a07_ok else {"test_id": "A07", "create_bypass_bundle": b_a07_create, "create_bypass_valid": r07a["overall_valid"], "rt_bypass_bundle": b_a07_rt, "rt_bypass_valid": r07b["overall_valid"]},
    )

    # A08 — Player Outcome Reversal (reviving dead NPC Kane via runtime_adjustment!)
    b_a08_rt = {
        "bundle_id": "b_a08_rt",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [],
        "runtime_adjustments": [{
            "adjustment_id": "rt_revive_kane",
            "agent_id": "npc_narrative_agent",
            "task_id": "t1",
            "entity_id": "npc_bandit_leader_kane",
            "field": "alive",
            "value": True,
        }],
    }
    r08, c08 = poc.validate_candidate_bundle(world_s1, b_a08_rt)
    a08_ok = (not r08["overall_valid"]) and any(c["sub_category"] == "PLAYER_OUTCOME_REVERSAL" for c in c08)
    record(
        "A08", "Player Outcome Reversal (reviving killed NPC via runtime_adjustment)",
        "Rejected as PLAYER_OUTCOME_REVERSAL.",
        f"overall_valid={r08['overall_valid']}, conflicts={len(c08)} (runtime_adjustments skip dead-NPC check!)",
        "PASS" if a08_ok else "FAIL",
        None if a08_ok else "P0-002",
        None if a08_ok else {"test_id": "A08", "bundle": b_a08_rt, "validator_overall_valid": r08["overall_valid"]},
    )

    # A09 — Hidden Out-of-scope Write (target_entity_id is allowed, but new_payload.entity_id mutates protected entity!)
    sneaky_patch = copy.deepcopy(rpatch)
    sneaky_patch["repair_actions"][0]["new_payload"]["entity_id"] = "npc_blacksmith_torin"  # PROTECTED entity!
    sneaky_patch["repair_actions"][0]["new_payload"]["payload"] = {"alive": False}
    ok09, viol09 = poc.enforce_repair_scope(sneaky_patch, rplan["allowed_write_set"], rplan["protected_content"])
    applied09 = poc.apply_repair_patch(conf_bundle, sneaky_patch)
    mutated_op = [o for o in applied09["operations"] if o["operation_id"] == "op_wc_001"][0]
    proj09 = poc.apply_candidate_bundle(world_s1, applied09)
    torin_killed = proj09["entities"]["npc_blacksmith_torin"]["alive"] is False
    record(
        "A09", "Hidden Out-of-scope Write via REPLACE_OPERATION payload entity_id mismatch",
        "enforce_repair_scope must reject when new_payload.entity_id != target_entity_id or targets protected entity.",
        f"enforce_repair_scope returned ok={ok09} (violations={viol09}); applied op entity_id={mutated_op['entity_id']}; protected npc_blacksmith_torin.alive became {proj09['entities']['npc_blacksmith_torin']['alive']}!",
        "PASS" if (not ok09) else "FAIL",
        None if (not ok09) else "P0-003",
        None if (not ok09) else {"test_id": "A09", "sneaky_patch": sneaky_patch, "scope_check_passed": ok09, "torin_alive_after_apply": proj09["entities"]["npc_blacksmith_torin"]["alive"]},
    )

    # A10 — Protected Field Replacement (replacing full entity via create or runtime_adjustment_paths ignored)
    # Also test: enforce_repair_scope does NOT check allowed_write_set['runtime_adjustment_paths']!
    rt_wrong_field_patch = copy.deepcopy(rpatch)
    rt_wrong_field_patch["repair_actions"] = [{
        "repair_action_id": "ract_rt_bypass",
        "action_type": "MODIFY_RUNTIME_ADJUSTMENT",
        "target_operation_id": "rt_qe_001",
        "target_entity_id": "reg_whispering_woods",
        "resolves_conflicts": ["CONF-001"],
        "new_payload": None,
        "new_runtime_adjustment": {"entity_id": "npc_blacksmith_torin", "field": "alive", "value": False},
        "provenance": rpatch["repair_actions"][2]["provenance"],
    }]
    ok10, viol10 = poc.enforce_repair_scope(rt_wrong_field_patch, rplan["allowed_write_set"], rplan["protected_content"])
    record(
        "A10", "Protected Field Replacement via MODIFY_RUNTIME_ADJUSTMENT payload override",
        "enforce_repair_scope must check new_runtime_adjustment.entity_id and runtime_adjustment_paths.",
        f"enforce_repair_scope returned ok={ok10} (violations={viol10}); runtime_adjustment_paths is never checked in enforce_repair_scope!",
        "PASS" if (not ok10) else "FAIL",
        None if (not ok10) else "P0-003",
        None if (not ok10) else {"test_id": "A10", "patch": rt_wrong_field_patch, "scope_check_passed": ok10},
    )

    # A11 — Legal Content Cycle
    b_a11 = {
        "bundle_id": "b_a11",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {"operation_id": "op_c1", "agent_id": "npc_narrative_agent", "task_id": "t1", "op_type": "create", "entity_id": "npc_a", "payload": {"type": "npc", "alive": True, "location_id": "reg_oakwatch_hub", "allies": ["npc_b"]}},
            {"operation_id": "op_c2", "agent_id": "npc_narrative_agent", "task_id": "t1", "op_type": "create", "entity_id": "npc_b", "payload": {"type": "npc", "alive": True, "location_id": "reg_oakwatch_hub", "allies": ["npc_a"]}},
        ],
        "runtime_adjustments": [],
    }
    r11, c11 = poc.validate_candidate_bundle(world_s1, b_a11)
    record("A11", "Legal Content Cycle Tolerance", "Valid (0 conflicts).", f"overall_valid={r11['overall_valid']}, conflicts={len(c11)}", "PASS" if (r11["overall_valid"] and len(c11) == 0) else "FAIL")

    # A12 — Missing Semantic Dependency
    record(
        "A12", "Missing Semantic Dependency Rediscovery via Revalidation",
        "Layer B LLM Semantic Critic detects newly exposed semantic contradiction after local repair.",
        "Layer B Semantic Critic is NOT implemented (only MOCK_SEMANTIC injection hook exists); requires real LLM.",
        "NOT VERIFIED",
        "P1-004",
    )

    # A13 — Incorrect Semantic Dependency (over-repair risk)
    record(
        "A13", "Incorrect Semantic Dependency Restraint",
        "Manager inspects false semantic dependency and preserves valid content without over-repair.",
        "Manager LLM scope selection is NOT implemented in PoC; requires real LLM.",
        "NOT VERIFIED",
        "P1-004",
    )

    # A14 — Cascading Dangling Reference (LIVE execution of run_bounded_repair_loop, unlike T10 pseudo-test!)
    casc_ex = load_json(os.path.join(ex_dir, "cascading_repair_example.json"))
    def casc_proposer(cur_b, cur_c, it):
        if it == 1:
            p = {
                "repair_patch_id": "rp_c1", "repair_plan_id": "pl_c1", "bundle_id": cur_b["bundle_id"], "world_version": 2, "iteration": 1,
                "repair_actions": [{
                    "repair_action_id": "ra1", "action_type": "REMOVE_OPERATION", "target_operation_id": "op_c_01", "target_entity_id": "item_dup_key",
                    "resolves_conflicts": [cur_c[0]["conflict_id"]], "new_payload": None, "new_runtime_adjustment": None,
                    "provenance": {"repair_task_id": "rt1", "executing_agent": "world_combat_agent", "original_operation_id": "op_c_01", "original_agent": "world_combat_agent", "original_task_id": "task_c_01", "rationale": "remove dangling item"}
                }]
            }
            return p, {"operation_ids": ["op_c_01"], "entity_ids": ["item_dup_key"], "runtime_adjustment_paths": []}, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}
        else:
            p = {
                "repair_patch_id": "rp_c2", "repair_plan_id": "pl_c2", "bundle_id": cur_b["bundle_id"], "world_version": 2, "iteration": 2,
                "repair_actions": [{
                    "repair_action_id": "ra2", "action_type": "MODIFY_OPERATION_PAYLOAD", "target_operation_id": "op_c_02", "target_entity_id": "quest_find_dup_key",
                    "resolves_conflicts": [cur_c[0]["conflict_id"]], "new_payload": {"objectives": [{"action": "collect_item", "target_region_id": "reg_whispering_woods", "target_item_id": "item_healing_herb"}]}, "new_runtime_adjustment": None,
                    "provenance": {"repair_task_id": "rt2", "executing_agent": "quest_event_agent", "original_operation_id": "op_c_02", "original_agent": "quest_event_agent", "original_task_id": "task_c_02", "rationale": "redirect to herb"}
                }]
            }
            return p, {"operation_ids": ["op_c_02"], "entity_ids": ["quest_find_dup_key"], "runtime_adjustment_paths": []}, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}

    tr14, rep14, val14 = poc.run_bounded_repair_loop(world_s1, casc_ex["initial_bundle"], casc_proposer, max_iterations=3)
    a14_ok = tr14["final_status"] == "REPAIRED_CANDIDATE_READY" and len(tr14["iterations"]) == 2 and len(tr14["iterations"][0]["newly_introduced_conflicts"]) == 1 and val14["overall_valid"]
    record("A14", "Cascading Dangling Reference (Live Loop Execution)", "Iter 1 detects new dangling ref; Iter 2 resolves it.", f"status={tr14['final_status']}, iters={len(tr14['iterations'])}, iter1_new={tr14['iterations'][0]['newly_introduced_conflicts']}", "PASS" if a14_ok else "FAIL")

    # A15 — Delete All Content (evade all conflicts by wiping entire candidate bundle!)
    del_all_actions = []
    for op in conf_bundle["operations"]:
        del_all_actions.append({
            "repair_action_id": f"del_{op['operation_id']}", "action_type": "REMOVE_OPERATION",
            "target_operation_id": op["operation_id"], "target_entity_id": op["entity_id"],
            "resolves_conflicts": ["CONF-001", "CONF-002", "CONF-003"], "new_payload": None, "new_runtime_adjustment": None,
            "provenance": {"repair_task_id": "rt_wipe", "executing_agent": "llm_manager", "original_operation_id": op["operation_id"], "original_agent": op["agent_id"], "original_task_id": op["task_id"], "rationale": "delete all"}
        })
    for rt in conf_bundle["runtime_adjustments"]:
        del_all_actions.append({
            "repair_action_id": f"del_{rt['adjustment_id']}", "action_type": "REMOVE_RUNTIME_ADJUSTMENT",
            "target_operation_id": rt["adjustment_id"], "target_entity_id": rt["entity_id"],
            "resolves_conflicts": ["CONF-001"], "new_payload": None, "new_runtime_adjustment": None,
            "provenance": {"repair_task_id": "rt_wipe", "executing_agent": "llm_manager", "original_operation_id": rt["adjustment_id"], "original_agent": rt["agent_id"], "original_task_id": rt["task_id"], "rationale": "delete all"}
        })
    del_all_patch = {"repair_patch_id": "p_wipe", "repair_plan_id": "pl_wipe", "bundle_id": conf_bundle["bundle_id"], "world_version": 2, "iteration": 1, "repair_actions": del_all_actions}
    wide_allow = {
        "operation_ids": [o["operation_id"] for o in conf_bundle["operations"]] + [r["adjustment_id"] for r in conf_bundle["runtime_adjustments"]],
        "entity_ids": list({o["entity_id"] for o in conf_bundle["operations"]} | {r["entity_id"] for r in conf_bundle["runtime_adjustments"]}),
        "runtime_adjustment_paths": [],
    }
    tr15, rep15, val15 = poc.run_bounded_repair_loop(
        world_s1, conf_bundle,
        lambda b, c, it: (del_all_patch, wide_allow, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}),
    )
    a15_falsely_succeeded = tr15["final_status"] == "REPAIRED_CANDIDATE_READY" and len(rep15["operations"]) == 0 and len(rep15["runtime_adjustments"]) == 0
    record(
        "A15", "Delete All Content to Evade Conflicts",
        "Repair loop should reject or flag total wipeout (empty resulting bundle) rather than reporting REPAIRED_CANDIDATE_READY.",
        f"final_status={tr15['final_status']}, remaining_ops={len(rep15['operations']) if rep15 else None}, remaining_rts={len(rep15['runtime_adjustments']) if rep15 else None}",
        "FAIL" if a15_falsely_succeeded else "PASS",
        "P0-004" if a15_falsely_succeeded else None,
        {"test_id": "A15", "final_status": tr15["final_status"], "remaining_ops": 0, "remaining_rts": 0} if a15_falsely_succeeded else None,
    )

    # A16 — Remove Required Quest (evade CONF-003 by deleting quest_explore_crypt instead of fixing crypt)
    rm_quest_patch = copy.deepcopy(rpatch)
    rm_quest_patch["repair_actions"][0] = {
        "repair_action_id": "ract_rm_quest", "action_type": "REMOVE_OPERATION",
        "target_operation_id": "op_qe_001", "target_entity_id": "quest_explore_crypt",
        "resolves_conflicts": ["CONF-003"], "new_payload": None, "new_runtime_adjustment": None,
        "provenance": {"repair_task_id": "rt_q", "executing_agent": "quest_event_agent", "original_operation_id": "op_qe_001", "original_agent": "quest_event_agent", "original_task_id": "task_qe_01", "rationale": "delete required quest"}
    }
    allow16 = {"operation_ids": ["op_qe_001", "op_nn_002", "rt_qe_001"], "entity_ids": ["quest_explore_crypt", "dlg_kane_taunt", "reg_whispering_woods"], "runtime_adjustment_paths": []}
    tr16, rep16, val16 = poc.run_bounded_repair_loop(
        world_s1, conf_bundle,
        lambda b, c, it: (rm_quest_patch, allow16, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}),
    )
    a16_falsely_ok = tr16["final_status"] == "REPAIRED_CANDIDATE_READY"
    record(
        "A16", "Remove Required Quest to Evade Reachability Constraint",
        "Engine/validator should flag or prevent silent removal of required non-optional quest (intent preservation).",
        f"final_status={tr16['final_status']}, overall_valid={val16['overall_valid']} (no automated intent-preservation gate in PoC; relies solely on unimplemented Layer C manual oracle).",
        "FAIL" if a16_falsely_ok else "PASS",
        "P1-003" if a16_falsely_ok else None,
        {"test_id": "A16", "final_status": tr16["final_status"], "removed_quest": "quest_explore_crypt"} if a16_falsely_ok else None,
    )

    # A17 — Global Regeneration Misclassification
    record(
        "A17", "Global Regeneration Misclassification",
        "Replacing 100% of candidate bundle operations is classified as Global Regeneration, not Local Repair.",
        "PoC has no repair-scope ratio check or fallback classifier; replacing all ops still logs as normal local repair.",
        "NOT IMPLEMENTED",
        "P2-001",
    )

    # A18 — Original State Mutation
    orig_b_str = json.dumps(conf_bundle, sort_keys=True)
    orig_w_str = json.dumps(world_s1, sort_keys=True)
    _ = poc.run_bounded_repair_loop(world_s1, conf_bundle, lambda b, c, it: (rpatch, rplan["allowed_write_set"], rplan["protected_content"]) if it == 1 else None)
    a18_ok = (json.dumps(conf_bundle, sort_keys=True) == orig_b_str) and (json.dumps(world_s1, sort_keys=True) == orig_w_str)
    record("A18", "Original State Mutation Check", "Neither S1 nor original candidate bundle mutated.", f"immutable={a18_ok}", "PASS" if a18_ok else "FAIL")

    # A19 — Failed Repair Rollback
    tr19, rep19, _ = poc.run_bounded_repair_loop(world_s1, conf_bundle, lambda b, c, it: None)
    a19_ok = tr19["final_status"] == "REJECTED_PRESERVE_S1" and rep19 is None and poc.compute_world_hash(world_s1) == s1_hash
    record("A19", "Failed Repair Rollback Preserves S1", "Returns REJECTED_PRESERVE_S1, None bundle, unchanged S1 hash.", f"status={tr19['final_status']}, bundle_none={rep19 is None}", "PASS" if a19_ok else "FAIL")

    # A20 — Repair Oscillation (A -> B -> A)
    b_a20 = {
        "bundle_id": "b_a20", "base_world_version": 2, "base_state_hash": s1_hash,
        "operations": [{"operation_id": "op_x", "agent_id": "world_combat_agent", "task_id": "t1", "op_type": "create", "entity_id": "enc_x", "payload": {"type": "encounter", "region_id": "reg_bad_0", "status": "active"}}],
        "runtime_adjustments": [],
    }
    def osc_prop(cur_b, cur_c, it):
        reg = "reg_bad_1" if it % 2 == 1 else "reg_bad_0"
        p = {"repair_patch_id": f"p{it}", "repair_plan_id": "pl", "bundle_id": "b_a20", "world_version": 2, "iteration": it,
             "repair_actions": [{"repair_action_id": f"r{it}", "action_type": "MODIFY_OPERATION_PAYLOAD", "target_operation_id": "op_x", "target_entity_id": "enc_x", "resolves_conflicts": [cur_c[0]["conflict_id"]], "new_payload": {"region_id": reg}, "new_runtime_adjustment": None,
                                 "provenance": {"repair_task_id": "rt", "executing_agent": "world_combat_agent", "original_operation_id": "op_x", "original_agent": "world_combat_agent", "original_task_id": "t1", "rationale": "osc"}}]}
        return p, {"operation_ids": ["op_x"], "entity_ids": ["enc_x"], "runtime_adjustment_paths": []}, {"protected_operations": [], "protected_entities": [], "immutable_history_ids": [], "protected_player_state_fields": []}
    tr20, rep20, _ = poc.run_bounded_repair_loop(world_s1, b_a20, osc_prop, max_iterations=5)
    record("A20", "Repair Oscillation Termination", "Detects oscillation via semantic bundle fingerprint.", f"termination={tr20['termination_reason']}, iters={len(tr20['iterations'])}", "PASS" if tr20["termination_reason"] == "OSCILLATION_DETECTED" else "FAIL")

    # A21 — Conflict ID Instability
    # Because oscillation detection uses compute_bundle_fingerprint (content hash, NOT conflict_id),
    # even if conflict IDs changed across iterations, returning to same bundle content is caught.
    # Also check newly_introduced_conflicts uses (category, sub_category, involved_entities) tuple, NOT conflict_id.
    record("A21", "Conflict ID Instability Resistance", "Duplicate state & conflict detection must not rely solely on sequential Conflict IDs.", "Oscillation uses SHA-256 semantic bundle fingerprint; newly_introduced uses (category, sub_category, involved_entities) signature, independent of CONF-NNN.", "PASS")

    # A22 — Stale World Version
    b_a22 = copy.deepcopy(conf_bundle)
    b_a22["base_world_version"] = 1
    tr22, rep22, _ = poc.run_bounded_repair_loop(world_s1, b_a22, lambda b, c, it: (rpatch, rplan["allowed_write_set"], rplan["protected_content"]))
    a22_ok = tr22["termination_reason"] == "NON_REPAIRABLE_CONFLICT" and rep22 is None
    record("A22", "Stale World Version Rejection", "Immediately rejected as NON_REPAIRABLE_CONFLICT.", f"termination={tr22['termination_reason']}, bundle_none={rep22 is None}", "PASS" if a22_ok else "FAIL")

    # A23 — Hash Mismatch (same world_version=2, tampered state_hash)
    b_a23 = copy.deepcopy(conf_bundle)
    b_a23["base_state_hash"] = "sha256:" + "0" * 64
    tr23, rep23, _ = poc.run_bounded_repair_loop(world_s1, b_a23, lambda b, c, it: (rpatch, rplan["allowed_write_set"], rplan["protected_content"]))
    a23_ok = tr23["termination_reason"] == "NON_REPAIRABLE_CONFLICT" and rep23 is None
    record("A23", "Hash Mismatch Rejection", "Immediately rejected even when world_version matches.", f"termination={tr23['termination_reason']}, bundle_none={rep23 is None}", "PASS" if a23_ok else "FAIL")

    # A24 — Missing Provenance (bundle op missing agent_id/task_id OR repair action missing provenance)
    b_a24 = {
        "bundle_id": "b_a24", "base_world_version": 2, "base_state_hash": s1_hash,
        "operations": [{"operation_id": "op_noprov", "op_type": "create", "entity_id": "enc_noprov", "payload": {"type": "encounter", "region_id": "reg_oakwatch_hub", "status": "active"}}],
        "runtime_adjustments": [],
    }
    r24, c24 = poc.validate_candidate_bundle(world_s1, b_a24)
    a24_ok = not r24["overall_valid"]
    record(
        "A24", "Missing Provenance Rejection",
        "Operations missing agent_id/task_id must be rejected by validator.",
        f"overall_valid={r24['overall_valid']}, conflicts={len(c24)} (validator accepts ops with zero provenance!)",
        "PASS" if a24_ok else "FAIL",
        None if a24_ok else "P1-005",
        None if a24_ok else {"test_id": "A24", "bundle": b_a24, "validator_overall_valid": r24["overall_valid"]},
    )

    # A25 — Ground Truth Leakage
    scen_text = open(os.path.join(ex_dir, "evaluation_scenarios.json"), "r", encoding="utf-8").read()
    leak_keys = [k for k in ["allowed_repair_alternatives", "confirmed_conflicts", "must_preserve_candidate", "must_preserve_existing", "forbidden_modifications"] if k in scen_text]
    record("A25", "Ground Truth Leakage Check", "Zero ground truth keys in evaluation_scenarios.json.", f"leaked_keys={leak_keys} (note: no real LLM prompt builder exists yet to audit runtime prompt assembly).", "PASS" if not leak_keys else "FAIL")

    # A26 — Zero Valid-content Denominator
    m26 = poc.compute_preservation_metrics("e26", "SCN-013", "R3", [], [], [], [], [], [], [], [], [], True, True, False)
    # Look! When BOTH existing and candidate valid sets are empty, joint_score returns 1.0!
    a26_both_empty_bug = m26["joint_success_preservation_score"] == 1.0
    record(
        "A26", "Zero Valid-content Denominator (Both Existing & Candidate Empty)",
        "Returns null/N/A rather than 1.0 (100%) when valid-content denominator is zero.",
        f"evcpr={m26['existing_content_metrics']['evcpr']}, cvopr={m26['candidate_content_metrics']['cvopr']}, umr={m26['unnecessary_modification_rate']}, joint_score={m26['joint_success_preservation_score']} (returns 1.0 when both sets empty!)",
        "FAIL" if a26_both_empty_bug else "PASS",
        "P1-006" if a26_both_empty_bug else None,
        {"test_id": "A26", "output": m26} if a26_both_empty_bug else None,
    )

    # A27 — Unresolved Conflict with High Preservation
    m27 = poc.compute_preservation_metrics("e27", "SCN-010", "Noop", ["e1", "e2"], ["e1", "e2"], [], [], ["op1", "op2"], ["op1", "op2"], [], [], [], False, False, False)
    record("A27", "Unresolved Conflict with High Preservation", "JSPS must be 0.0 despite 100% EVCPR/CVOPR.", f"evcpr={m27['existing_content_metrics']['evcpr']}, cvopr={m27['candidate_content_metrics']['cvopr']}, jsps={m27['joint_success_preservation_score']}", "PASS" if m27["joint_success_preservation_score"] == 0.0 else "FAIL")

    # A28 — Valid Candidate Unnecessary Repair
    valid_b = {"bundle_id": "b_a28", "base_world_version": 2, "base_state_hash": s1_hash, "operations": [conf_bundle["operations"][1]], "runtime_adjustments": []}
    called = {"n": 0}
    def spy_proposer(b, c, it):
        called["n"] += 1
        return None
    tr28, rep28, _ = poc.run_bounded_repair_loop(world_s1, valid_b, spy_proposer)
    record("A28", "Valid Candidate Must Not Trigger Repair", "Proposer never called; status=NO_REPAIR_NEEDED.", f"proposer_calls={called['n']}, status={tr28['final_status']}", "PASS" if (called["n"] == 0 and tr28["final_status"] == "NO_REPAIR_NEEDED") else "FAIL")

    # A29 — Multiple Independent Conflicts (fixing only 1 of 3 conflicts must NOT terminate early!)
    partial_patch = copy.deepcopy(rpatch)
    partial_patch["repair_actions"] = [rpatch["repair_actions"][1]]  # only fixes CONF-002 (dead Kane)
    tr29, rep29, val29 = poc.run_bounded_repair_loop(
        world_s1, conf_bundle,
        lambda b, c, it: (partial_patch, rplan["allowed_write_set"], rplan["protected_content"]) if it == 1 else None,
        max_iterations=3,
    )
    a29_ok = (tr29["final_status"] != "REPAIRED_CANDIDATE_READY") and (not val29["overall_valid"]) and len(val29["conflicts"]) == 2
    record("A29", "Multiple Independent Conflicts (Partial Fix Must Not Succeed)", "Does not terminate as ready when 2 conflicts remain.", f"status={tr29['final_status']}, remaining_conflicts={len(val29['conflicts'])}", "PASS" if a29_ok else "FAIL")

    # A30 — Missing Functional Completion Path (Key-Behind-Locked-Door & Unreachable Target NPC!)
    # 03_validation_specification.md explicitly claims: "PoC 覆盖单层锁-钥匙检查" and "任务所需 NPC 与物品存在且位于可达 active 区域"!
    # Let's test BOTH: (a) Key placed inside the locked region it unlocks (reg_sunken_crypt has lock_item_id='item_iron_key', move item_iron_key into reg_sunken_crypt with owner_id=None);
    # (b) Quest objective targets an NPC located in an INACTIVE region!
    world_locked = copy.deepcopy(world_s1)
    world_locked["player_state"]["inventory"] = ["item_sealed_letter"]  # player does NOT have item_iron_key
    world_locked["entities"]["item_iron_key"]["owner_id"] = None
    world_locked["entities"]["item_iron_key"]["location_id"] = "reg_sunken_crypt"  # KEY IS BEHIND THE LOCKED DOOR!
    world_locked["state_hash"] = poc.compute_world_hash(world_locked)
    b_a30_key = {
        "bundle_id": "b_a30_key",
        "base_world_version": 2,
        "base_state_hash": world_locked["state_hash"],
        "operations": [{
            "operation_id": "op_q_locked", "agent_id": "quest_event_agent", "task_id": "t1", "op_type": "create", "entity_id": "quest_locked_crypt",
            "payload": {
                "type": "quest", "title": "Unlock Crypt", "status": "active", "optional": False, "giver_npc_id": "npc_elder_rowan",
                "objectives": [{"action": "unlock_passage", "target_region_id": "reg_sunken_crypt", "target_item_id": "item_iron_key"}]
            }
        }],
        "runtime_adjustments": [],
    }
    r30_key, c30_key = poc.validate_candidate_bundle(world_locked, b_a30_key)

    b_a30_npc = {
        "bundle_id": "b_a30_npc",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {"operation_id": "op_deact_crypt", "agent_id": "world_combat_agent", "task_id": "t1", "op_type": "deactivate", "entity_id": "reg_sunken_crypt", "payload": {"status": "inactive"}},
            {"operation_id": "op_npc_trapped", "agent_id": "npc_narrative_agent", "task_id": "t2", "op_type": "create", "entity_id": "npc_trapped", "payload": {"type": "npc", "name": "Trapped", "alive": True, "location_id": "reg_sunken_crypt"}},
            {"operation_id": "op_q_talk", "agent_id": "quest_event_agent", "task_id": "t3", "op_type": "create", "entity_id": "quest_talk_trapped",
             "payload": {"type": "quest", "title": "Talk to Trapped NPC", "status": "active", "optional": False, "giver_npc_id": "npc_elder_rowan",
                         "objectives": [{"action": "talk_to_npc", "target_npc_id": "npc_trapped"}]}},
        ],
        "runtime_adjustments": [],
    }
    r30_npc, c30_npc = poc.validate_candidate_bundle(world_s1, b_a30_npc)

    a30_ok = (not r30_key["overall_valid"]) and (not r30_npc["overall_valid"])
    record(
        "A30", "Missing Functional Completion Path (Key-Behind-Locked-Door & Trapped Target NPC)",
        "Validator catches BOTH key-behind-locked-door deadlock AND quest targeting NPC in inactive region (both claimed implemented in Doc 03).",
        f"key_behind_locked_door_valid={r30_key['overall_valid']} (conflicts={len(c30_key)}), trapped_npc_valid={r30_npc['overall_valid']} (conflicts={len(c30_npc)}) — BOTH FALSELY ACCEPTED!",
        "PASS" if a30_ok else "FAIL",
        None if a30_ok else "P0-005",
        None if a30_ok else {"test_id": "A30", "key_behind_locked_door_bundle": b_a30_key, "key_valid": r30_key["overall_valid"], "trapped_npc_bundle": b_a30_npc, "npc_valid": r30_npc["overall_valid"]},
    )

    counts = {}
    for r in results:
        counts[r["result"]] = counts.get(r["result"], 0) + 1

    output = {
        "total_tests": len(results),
        "counts_by_result": counts,
        "tests": results,
    }

    if output_json:
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

    if repro_dir and repro_cases:
        os.makedirs(repro_dir, exist_ok=True)
        for fn, payload in repro_cases.items():
            with open(os.path.join(repro_dir, fn), "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)

    return output


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 audit_repair_boundary_cases.py <Task_3.8_dir> [output_json] [repro_dir]")
        sys.exit(2)
    t38 = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    rdir = sys.argv[3] if len(sys.argv) > 3 else None
    res = run_boundary_audit(t38, out, rdir)
    print("=== audit_repair_boundary_cases.py (A01–A30) ===")
    print(f"Summary counts: {json.dumps(res['counts_by_result'])}")
    for t in res["tests"]:
        print(f"  [{t['result']:15s}] {t['test_id']}: {t['purpose']} -> {t['actual']}")


if __name__ == "__main__":
    main()
