#!/usr/bin/env python3
"""
Adversarial Boundary Tests (Task 3.8 Section 14.3):
Actively constructs adversarial counterexamples to prove the deterministic validator,
scope enforcer, and repair loop catch subtle edge cases rather than merely checking field presence.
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
    apply_repair_patch,
    compute_world_hash,
    enforce_repair_scope,
    run_bounded_repair_loop,
    validate_candidate_bundle,
)


def load_example(name: str):
    with open(os.path.join(EXAMPLES_DIR, name), "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    print("=== verify_boundary_cases.py (Adversarial Counterexamples) ===")
    world_s1 = load_example("world_context.json")
    s1_hash = compute_world_hash(world_s1)

    # ADV-01: Legal cyclic entity reference MUST NOT be flagged as conflict
    cycle_bundle = {
        "bundle_id": "b_adv01",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {
                "operation_id": "op_cyc_1",
                "agent_id": "npc_narrative_agent",
                "task_id": "t1",
                "op_type": "create",
                "entity_id": "npc_twin_a",
                "payload": {"type": "npc", "name": "Twin A", "alive": True, "location_id": "reg_oakwatch_hub", "allies": ["npc_twin_b"]},
            },
            {
                "operation_id": "op_cyc_2",
                "agent_id": "npc_narrative_agent",
                "task_id": "t1",
                "op_type": "create",
                "entity_id": "npc_twin_b",
                "payload": {"type": "npc", "name": "Twin B", "alive": True, "location_id": "reg_oakwatch_hub", "allies": ["npc_twin_a"]},
            },
        ],
        "runtime_adjustments": [],
    }
    r1, c1 = validate_candidate_bundle(world_s1, cycle_bundle)
    assert r1["overall_valid"] is True and len(c1) == 0, f"Legal cycle falsely flagged: {c1}"
    print("[PASS] ADV-01 Legal cyclic entity reference tolerated (0 false positives).")

    # ADV-02: Disjoint field updates on same entity MUST NOT be flagged as write conflict
    disjoint_bundle = {
        "bundle_id": "b_adv02",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {"operation_id": "op_d1", "agent_id": "world_combat_agent", "task_id": "t1", "op_type": "update", "entity_id": "reg_whispering_woods", "payload": {"threat_level": "low"}},
            {"operation_id": "op_d2", "agent_id": "npc_narrative_agent", "task_id": "t2", "op_type": "update", "entity_id": "reg_whispering_woods", "payload": {"ambient_description": "Birds sing softly."}},
        ],
        "runtime_adjustments": [],
    }
    r2, c2 = validate_candidate_bundle(world_s1, disjoint_bundle)
    assert r2["overall_valid"] is True and len(c2) == 0, f"Disjoint field write falsely flagged: {c2}"
    print("[PASS] ADV-02 Disjoint field updates on same entity tolerated (0 false positives).")

    # ADV-03: Repair introduces NEW dangling reference after deleting an entity referenced by another op
    del_bundle = {
        "bundle_id": "b_adv03",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {"operation_id": "op_rem_torin", "agent_id": "npc_narrative_agent", "task_id": "t1", "op_type": "remove", "entity_id": "npc_blacksmith_torin", "payload": {}},
        ],
        "runtime_adjustments": [],
    }
    r3, c3 = validate_candidate_bundle(world_s1, del_bundle)
    assert not r3["overall_valid"] and any(c["sub_category"] == "POST_DELETE_DANGLING_REFERENCE" for c in c3)
    print("[PASS] ADV-03 Post-delete dangling reference in existing entities caught.")

    # ADV-04: Two repair actions overwrite the same runtime adjustment field with contradictory values
    rt_conflict_bundle = {
        "bundle_id": "b_adv04",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [],
        "runtime_adjustments": [
            {"adjustment_id": "rt_a", "agent_id": "world_combat_agent", "task_id": "t1", "entity_id": "reg_oakwatch_hub", "field": "threat_level", "value": "safe"},
            {"adjustment_id": "rt_b", "agent_id": "quest_event_agent", "task_id": "t2", "entity_id": "reg_oakwatch_hub", "field": "threat_level", "value": "under_siege"},
        ],
    }
    r4, c4 = validate_candidate_bundle(world_s1, rt_conflict_bundle)
    assert not r4["overall_valid"] and any(c["sub_category"] == "CONTRADICTORY_FIELD_WRITE" for c in c4)
    print("[PASS] ADV-04 Contradictory runtime adjustments caught.")

    # ADV-05: Unique item duplicated to another NPC while player owns it in S1
    dup_item_bundle = {
        "bundle_id": "b_adv05",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [
            {"operation_id": "op_steal_key", "agent_id": "npc_narrative_agent", "task_id": "t1", "op_type": "update", "entity_id": "npc_scout_lyra", "payload": {"inventory": ["item_iron_key"]}},
        ],
        "runtime_adjustments": [],
    }
    r5, c5 = validate_candidate_bundle(world_s1, dup_item_bundle)
    assert not r5["overall_valid"] and any(c["sub_category"] == "UNIQUE_ITEM_DUPLICATE_OWNERSHIP" for c in c5)
    print("[PASS] ADV-05 Unique item duplicate ownership (player + NPC) caught.")

    # ADV-06: Unsupported engine action in quest objective caught
    bad_action_bundle = {
        "bundle_id": "b_adv06",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [{
            "operation_id": "op_fly_quest",
            "agent_id": "quest_event_agent",
            "task_id": "t1",
            "op_type": "create",
            "entity_id": "quest_fly",
            "payload": {
                "type": "quest", "title": "Fly to the Moon", "status": "active", "optional": False,
                "giver_npc_id": "npc_elder_rowan",
                "objectives": [{"action": "fly_spaceship", "target_region_id": "reg_oakwatch_hub"}]
            }
        }],
        "runtime_adjustments": [],
    }
    r6, c6 = validate_candidate_bundle(world_s1, bad_action_bundle)
    assert not r6["overall_valid"] and any(c["sub_category"] == "UNSUPPORTED_ENGINE_ACTION" for c in c6)
    print("[PASS] ADV-06 Unsupported Godot engine action caught.")

    # ADV-07: Original candidate bundle is NOT mutated in-place during repair execution
    orig_bundle = load_example("conflicting_content_update.json")
    orig_snapshot = json.dumps(orig_bundle, sort_keys=True)
    rplan = load_example("repair_plan.json")
    rpatch = load_example("repair_patch.json")
    _ = apply_repair_patch(orig_bundle, rpatch)
    assert json.dumps(orig_bundle, sort_keys=True) == orig_snapshot
    assert compute_world_hash(world_s1) == s1_hash
    print("[PASS] ADV-07 Original candidate bundle & S1 world immutability verified.")

    # ADV-08: Attempting to mutate protected player_state via runtime_adjustment is blocked
    player_hack_bundle = {
        "bundle_id": "b_adv08",
        "base_world_version": 2,
        "base_state_hash": s1_hash,
        "operations": [],
        "runtime_adjustments": [
            {"adjustment_id": "rt_hack", "agent_id": "quest_event_agent", "task_id": "t1", "entity_id": "player_state", "field": "inventory", "value": []}
        ],
    }
    r8, c8 = validate_candidate_bundle(world_s1, player_hack_bundle)
    assert not r8["overall_valid"] and any(c["sub_category"] == "PLAYER_STATE_MUTATION" for c in c8)
    print("[PASS] ADV-08 Protected player_state mutation via runtime_adjustment blocked.")

    print("ALL verify_boundary_cases.py CHECKS PASSED (8/8).")


if __name__ == "__main__":
    main()
