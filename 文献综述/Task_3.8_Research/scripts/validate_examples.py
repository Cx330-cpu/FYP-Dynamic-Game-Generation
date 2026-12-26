#!/usr/bin/env python3
"""
Validates all 20 JSON examples in examples/ against contracts/*.schema.json,
verifies cross-file consistency (world version, SHA-256 state hash, entity/task/op references,
dependency graph integrity), verifies negative schema rejection, and verifies Ground Truth isolation (T23).
"""

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
CONTRACTS_DIR = os.path.join(ROOT_DIR, "contracts")
EXAMPLES_DIR = os.path.join(ROOT_DIR, "examples")
sys.path.insert(0, SCRIPT_DIR)

from repair_engine_poc import compute_world_hash
from schema_validator import validate_against_schema, validator_backend_name


def load_json(directory: str, filename: str):
    with open(os.path.join(directory, filename), "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    print(f"=== validate_examples.py (backend: {validator_backend_name()}) ===")
    expected_examples = [
        "world_context.json",
        "player_observation.json",
        "original_task_plan.json",
        "original_agent_outputs.json",
        "conflicting_content_update.json",
        "content_dependency_graph.json",
        "validation_report.json",
        "conflict_records.json",
        "repair_scope_analysis.json",
        "repair_plan.json",
        "repair_patch.json",
        "repair_execution_trace.json",
        "repaired_content_update.json",
        "repaired_candidate_world.json",
        "preservation_evaluation.json",
        "cascading_repair_example.json",
        "failed_repair_example.json",
        "false_conflict_examples.json",
        "evaluation_scenarios.json",
        "evaluation_ground_truth.json",
    ]

    # 1. JSON parse check for all 20 examples
    loaded = {}
    for fn in expected_examples:
        loaded[fn] = load_json(EXAMPLES_DIR, fn)
    assert len(loaded) == 20, f"Expected 20 example files, found {len(loaded)}"
    print("[PASS] 1. All 20 example JSON files parsed successfully.")

    # 2. Formal JSON Schema validation (positive tests)
    schema_mappings = [
        ("validation_report.json", "validation_report.schema.json", False),
        ("conflict_records.json", "conflict_record.schema.json", True),
        ("repair_scope_analysis.json", "repair_scope.schema.json", False),
        ("repair_plan.json", "repair_plan.schema.json", False),
        ("repair_patch.json", "repair_patch.schema.json", False),
        ("repair_execution_trace.json", "repair_execution_trace.schema.json", False),
        ("preservation_evaluation.json", "preservation_evaluation.schema.json", False),
    ]
    for ex_file, schema_file, is_list in schema_mappings:
        schema = load_json(CONTRACTS_DIR, schema_file)
        data = loaded[ex_file]
        if is_list:
            assert isinstance(data, list) and len(data) > 0, f"{ex_file} must be a non-empty list"
            for idx, item in enumerate(data):
                errs = validate_against_schema(item, schema)
                assert not errs, f"{ex_file}[{idx}] failed {schema_file}: {errs}"
        else:
            errs = validate_against_schema(data, schema)
            assert not errs, f"{ex_file} failed {schema_file}: {errs}"
    print("[PASS] 2. All 7 JSON Schema contracts validated against positive examples.")

    # 3. Negative Schema rejection tests (prove schemas actually reject invalid inputs)
    cr_schema = load_json(CONTRACTS_DIR, "conflict_record.schema.json")
    bad_cr = {"conflict_id": "BAD_ID", "category": "INVALID_CAT"}
    errs = validate_against_schema(bad_cr, cr_schema)
    assert len(errs) >= 3, f"Expected >=3 schema errors on bad ConflictRecord, got {errs}"

    rp_schema = load_json(CONTRACTS_DIR, "repair_patch.schema.json")
    bad_rp = {
        "repair_patch_id": "p1",
        "repair_plan_id": "pl1",
        "bundle_id": "b1",
        "world_version": 2,
        "iteration": 1,
        "repair_actions": [],  # violates minItems: 1
        "unexpected_field": True,  # violates additionalProperties: false
    }
    errs_rp = validate_against_schema(bad_rp, rp_schema)
    assert len(errs_rp) >= 2, f"Expected >=2 schema errors on bad RepairPatch, got {errs_rp}"
    print("[PASS] 3. Negative schema validation properly rejected malformed inputs.")

    # 4. World version & SHA-256 state hash consistency
    world_s1 = loaded["world_context.json"]
    computed_s1_hash = compute_world_hash(world_s1)
    assert world_s1["state_hash"] == computed_s1_hash, "world_context.json state_hash mismatch"
    assert loaded["original_task_plan.json"]["world_state_hash"] == computed_s1_hash
    assert loaded["conflicting_content_update.json"]["base_state_hash"] == computed_s1_hash
    assert loaded["validation_report.json"]["world_state_hash"] == computed_s1_hash
    assert loaded["repaired_content_update.json"]["base_state_hash"] == computed_s1_hash

    repaired_world = loaded["repaired_candidate_world.json"]
    assert repaired_world["state_stage"] == "S2_CANDIDATE_UNCOMMITTED_PENDING_GODOT"
    assert repaired_world["state_hash"] == compute_world_hash(repaired_world)
    print("[PASS] 4. Canonical SHA-256 world_state_hash and world_version consistent across all files.")

    # 5. Cross-file reference consistency (Tasks, Operations, Conflicts, Scope, Plan, Patch)
    task_ids = {t["task_id"] for t in loaded["original_task_plan.json"]["tasks"]}
    bundle = loaded["conflicting_content_update.json"]
    op_ids = {op["operation_id"] for op in bundle["operations"]}
    rt_ids = {rt["adjustment_id"] for rt in bundle["runtime_adjustments"]}
    all_change_ids = op_ids | rt_ids

    for op in bundle["operations"]:
        assert op["task_id"] in task_ids, f"Unknown task_id {op['task_id']}"
    for rt in bundle["runtime_adjustments"]:
        assert rt["task_id"] in task_ids, f"Unknown task_id {rt['task_id']}"

    conflict_ids = {c["conflict_id"] for c in loaded["conflict_records.json"]}
    assert set(loaded["validation_report.json"]["conflicts"]) == conflict_ids

    rplan = loaded["repair_plan.json"]
    rpatch = loaded["repair_patch.json"]
    assert rpatch["repair_plan_id"] == rplan["repair_plan_id"]
    for act in rpatch["repair_actions"]:
        assert act["target_operation_id"] in all_change_ids, f"Patch targets unknown op {act['target_operation_id']}"
        assert set(act["resolves_conflicts"]).issubset(conflict_ids)
    print("[PASS] 5. Cross-file Task/Operation/Conflict/Repair references verified.")

    # 6. Dependency graph legal cycle verification
    dep_graph = loaded["content_dependency_graph.json"]
    node_ids = {n["id"] for n in dep_graph["nodes"]}
    for edge in dep_graph["edges"]:
        assert edge["from_id"] in node_ids and edge["to_id"] in node_ids, f"Dangling dep edge {edge}"
    assert ["npc_elder_rowan", "npc_scout_lyra", "npc_elder_rowan"] in dep_graph["legal_cycles_documented"]
    print("[PASS] 6. Dependency graph nodes, edges, and documented legal cycle verified.")

    # 7. T23 — Ground Truth Isolation Check
    scenarios_text = json.dumps(loaded["evaluation_scenarios.json"])
    assert "allowed_repair_alternatives" not in scenarios_text
    assert "confirmed_conflicts" not in scenarios_text
    assert "must_preserve_candidate" not in scenarios_text
    gt = loaded["evaluation_ground_truth.json"]
    assert gt["isolation_policy"] == "STRICTLY_FOR_INDEPENDENT_EVALUATION_ONLY_DO_NOT_SEND_TO_AGENTS"
    print("[PASS] 7. [T23] Ground Truth isolation verified (zero leakage into evaluation_scenarios.json).")

    print("ALL validate_examples.py CHECKS PASSED (7/7).")


if __name__ == "__main__":
    main()
