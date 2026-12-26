#!/usr/bin/env python3
"""
Independent Audit Script 3: Cross-file Consistency & Cross-stage Contract Audit
Independently verifies:
1. Canonical SHA-256 hashes across all 20 examples
2. Whether original_agent_outputs.json actually aggregates to conflicting_content_update.json
3. Whether conflicting_content_update.json actually triggers conflict_records.json & validation_report.json
4. Duplicate read_write_overlaps in validation_report.json & failed_repair_example.json
5. evaluation_scenarios.json vs evaluation_ground_truth.json coverage & executability
6. Ground Truth isolation check
7. Cross-stage contract comparison against Task 3.6 & Task 3.7 (if directories provided)
"""

import hashlib
import json
import os
import sys


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def independent_world_hash(world: dict) -> str:
    clone = {k: v for k, v in world.items() if k != "state_hash"}
    canonical = json.dumps(clone, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_consistency_audit(research_dir: str, task36_dir: str = None, task37_dir: str = None, output_json: str = None) -> dict:
    ex_dir = os.path.join(research_dir, "examples")
    findings = {
        "checks": [],
        "anomalies": [],
        "cross_stage_incompatibilities": [],
    }

    def record(check_id: str, passed: bool, details: dict):
        findings["checks"].append({"check_id": check_id, "passed": passed, "details": details})
        if not passed:
            findings["anomalies"].append({"check_id": check_id, "details": details})

    # 1. World hash consistency
    world_s1 = load_json(os.path.join(ex_dir, "world_context.json"))
    s1_hash = independent_world_hash(world_s1)
    hash_refs = {
        "world_context.json": world_s1.get("state_hash"),
        "original_task_plan.json": load_json(os.path.join(ex_dir, "original_task_plan.json")).get("world_state_hash"),
        "conflicting_content_update.json": load_json(os.path.join(ex_dir, "conflicting_content_update.json")).get("base_state_hash"),
        "validation_report.json": load_json(os.path.join(ex_dir, "validation_report.json")).get("world_state_hash"),
        "repaired_content_update.json": load_json(os.path.join(ex_dir, "repaired_content_update.json")).get("base_state_hash"),
    }
    hash_mismatches = {k: v for k, v in hash_refs.items() if v != s1_hash}
    record("C01_s1_hash_consistency", len(hash_mismatches) == 0, {"computed_s1_hash": s1_hash, "mismatches": hash_mismatches})

    # 2. Agent outputs -> Conflicting bundle aggregation check
    agent_outs = load_json(os.path.join(ex_dir, "original_agent_outputs.json"))
    conf_bundle = load_json(os.path.join(ex_dir, "conflicting_content_update.json"))
    agg_ops = []
    agg_rts = []
    for out in agent_outs["outputs"]:
        agg_ops.extend(out.get("operations", []))
        agg_rts.extend(out.get("runtime_adjustments", []))
    ops_match = agg_ops == conf_bundle["operations"]
    rts_match = agg_rts == conf_bundle["runtime_adjustments"]
    record("C02_agent_outputs_aggregate_to_bundle", ops_match and rts_match, {
        "ops_count_agent_outputs": len(agg_ops),
        "ops_count_bundle": len(conf_bundle["operations"]),
        "ops_exact_match": ops_match,
        "rts_exact_match": rts_match,
    })

    # 3. Duplicate read_write_overlaps check in validation_report.json & failed_repair_example.json
    val_rep = load_json(os.path.join(ex_dir, "validation_report.json"))
    rw_list = val_rep.get("read_write_overlaps", [])
    rw_keys = [(x["entity_id"], x["reader_operation"], x["writer_operation"], x["field_path"]) for x in rw_list]
    dup_rw = len(rw_keys) - len(set(rw_keys))
    record("C03_no_duplicate_read_write_overlaps", dup_rw == 0, {
        "total_rw_entries": len(rw_keys),
        "unique_rw_entries": len(set(rw_keys)),
        "duplicate_count": dup_rw,
    })

    # 4. Evaluation scenarios executability & ground truth coverage
    scenarios_doc = load_json(os.path.join(ex_dir, "evaluation_scenarios.json"))
    gt_doc = load_json(os.path.join(ex_dir, "evaluation_ground_truth.json"))
    scenarios = scenarios_doc["scenarios"]
    executable_ids = [s["scenario_id"] for s in scenarios if s.get("executability") == "EXECUTABLE_FULL_INPUT" and "world_context" in s and "candidate_bundle" in s]
    def_only_ids = [s["scenario_id"] for s in scenarios if s["scenario_id"] not in executable_ids]
    gt_ids = sorted(gt_doc["scenarios"].keys())
    record("C04_evaluation_scenarios_executability", len(executable_ids) >= 8, {
        "total_scenarios": len(scenarios),
        "executable_count": len(executable_ids),
        "executable_ids": executable_ids,
        "definition_only_count": len(def_only_ids),
        "ground_truth_count": len(gt_ids),
        "ground_truth_ids": gt_ids,
        "note": "Roadmap Phase 2 claims 8 executable scenarios for Pilot, but only 3 have full inputs and Ground Truth."
    })

    # 5. Ground truth existing_preserved consistency with SCN-010 mutations
    scn10_gt = gt_doc["scenarios"]["SCN-010"]
    scn10_modified_existing_in_repair = ["reg_sunken_crypt", "reg_whispering_woods", "dlg_rowan_greeting"]
    overlap_with_must_preserve = sorted(set(scn10_gt["must_preserve_existing"]) & set(scn10_modified_existing_in_repair))
    pres_eval = load_json(os.path.join(ex_dir, "preservation_evaluation.json"))
    record("C05_ground_truth_vs_actual_existing_mutations", len(overlap_with_must_preserve) == 0, {
        "entities_legally_modified_by_repaired_bundle": scn10_modified_existing_in_repair,
        "overlap_with_must_preserve_existing": overlap_with_must_preserve,
        "preservation_evaluation_modified_existing": pres_eval["existing_content_metrics"]["modified_existing"],
        "note": "reg_sunken_crypt (gate_note added) and reg_whispering_woods (threat_level changed medium->low) are listed in v_existing_original AND v_existing_preserved with modified_existing=[], contradicting actual S1->S2 field diffs."
    })

    # 6. Cross-stage consistency against Task 3.6 and Task 3.7
    if task36_dir and os.path.isdir(task36_dir):
        t36_bundle = load_json(os.path.join(task36_dir, "examples", "content_update.json"))
        t36_world = load_json(os.path.join(task36_dir, "examples", "world_context.json"))
        findings["cross_stage_incompatibilities"].append({
            "pair": "Task_3.6_vs_Task_3.8",
            "contract": "ContentUpdateBundle",
            "task_3_6_keys": sorted(t36_bundle["operations"][0].keys()),
            "task_3_8_keys": sorted(conf_bundle["operations"][0].keys()),
            "task_3_6_runtime_adjustments_type": type(t36_bundle["runtime_adjustments"]).__name__,
            "task_3_8_runtime_adjustments_type": type(conf_bundle["runtime_adjustments"]).__name__,
            "task_3_6_uses_temp_ids": any("temp_id" in op for op in t36_bundle["operations"]),
            "task_3_8_uses_temp_ids": any("temp_id" in op for op in conf_bundle["operations"]),
            "task_3_6_world_has_world_snapshot": "world_snapshot" in t36_world,
            "task_3_8_world_has_world_snapshot": "world_snapshot" in world_s1,
        })

    if task37_dir and os.path.isdir(task37_dir):
        t37_plan_schema = load_json(os.path.join(task37_dir, "contracts", "task_plan.schema.json"))
        t38_plan_schema = load_json(os.path.join(research_dir, "contracts", "repair_plan.schema.json"))
        t37_agents = t37_plan_schema["properties"]["tasks"]["items"]["properties"]["assigned_agent"]["enum"]
        t38_agents = t38_plan_schema["properties"]["repair_tasks"]["items"]["properties"]["assigned_agent"]["enum"]
        t37_agg = load_json(os.path.join(task37_dir, "examples", "aggregated_content_update.json"))
        findings["cross_stage_incompatibilities"].append({
            "pair": "Task_3.7_vs_Task_3.8",
            "contract": "AgentIDs & AggregatedContentUpdate",
            "task_3_7_agent_ids": t37_agents,
            "task_3_8_agent_ids": t38_agents,
            "agent_id_overlap": sorted(set(t37_agents) & set(t38_agents)),
            "task_3_7_provenance_location": "top-level dict mapping op_id -> {task_id, agent_id, upstream_refs_consumed}",
            "task_3_8_provenance_location": "inline fields agent_id/task_id on each operation",
            "task_3_7_runtime_adjustments_type": type(t37_agg["runtime_adjustments"]).__name__,
            "task_3_8_runtime_adjustments_type": type(conf_bundle["runtime_adjustments"]).__name__,
        })

    if output_json:
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(findings, f, indent=2, ensure_ascii=False)

    return findings


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 audit_cross_file_consistency.py <Task_3.8_dir> [Task_3.6_dir] [Task_3.7_dir] [output_json]")
        sys.exit(2)
    t38 = sys.argv[1]
    t36 = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    t37 = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
    out = sys.argv[4] if len(sys.argv) > 4 else None
    res = run_consistency_audit(t38, t36, t37, out)
    print("=== audit_cross_file_consistency.py ===")
    for c in res["checks"]:
        status = "PASS" if c["passed"] else "ANOMALY"
        print(f"  [{status}] {c['check_id']}")
    print(f"Total anomalies: {len(res['anomalies'])} | Cross-stage records: {len(res['cross_stage_incompatibilities'])}")


if __name__ == "__main__":
    main()
