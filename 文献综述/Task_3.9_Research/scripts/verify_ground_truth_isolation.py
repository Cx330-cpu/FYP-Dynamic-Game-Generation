#!/usr/bin/env python3
"""
verify_ground_truth_isolation.py — Implements strict whitelist Agent Input Builder,
scans all dataset files for Ground Truth leakage, and executes adversarial leakage
negative tests to verify the isolation guard actively catches injected GT fields.
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

RQ1_ALLOWED_KEYS = {
    "scenario_id",
    "experiment_type",
    "contract_version",
    "world_version",
    "state_hash",
    "world_snapshot_before",
    "player_observation",
    "world_snapshot_after_action",
    "engine_capabilities",
    "legitimate_action_constraints",
    "update_request",
}

RQ2_ALLOWED_KEYS = {
    "scenario_id",
    "experiment_type",
    "contract_version",
    "world_version",
    "state_hash",
    "authoritative_world",
    "player_observation",
    "original_generation_intent",
    "original_task_plan",
    "original_agent_outputs",
    "conflicting_content_update",
    "relevant_dependency_information",
    "conflict_report",
    "engine_capabilities",
}

FORBIDDEN_GT_KEYS = {
    "expected_impact_set",
    "must_inspect_entities",
    "objectively_invalidated_entities",
    "must_modify_entities",
    "optionally_modifiable_entities",
    "protected_existing_entities",
    "confirmed_conflicts",
    "expected_conflict_labels",
    "correct_repair_scope",
    "reference_repair_patch",
    "allowed_repair_alternatives",
    "valid_original_candidate_ops",
    "valid_existing_entities",
    "expected_evaluation_score",
    "ground_truth",
    "evaluation_ground_truth",
    "preset_story_answer",
}


def scan_for_forbidden_keys(obj, path="") -> list:
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            cur = f"{path}.{k}" if path else k
            if k in FORBIDDEN_GT_KEYS:
                hits.append(cur)
            hits.extend(scan_for_forbidden_keys(v, cur))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            hits.extend(scan_for_forbidden_keys(item, f"{path}[{idx}]"))
    return hits


def build_agent_input(scenario_data: dict) -> dict:
    """Strict whitelist input builder; raises ValueError if any GT key is detected."""
    exp_type = scenario_data.get("experiment_type")
    if exp_type == "RQ1_COORDINATION":
        allowed = RQ1_ALLOWED_KEYS
    elif exp_type == "RQ2_REPAIR":
        allowed = RQ2_ALLOWED_KEYS
    else:
        raise ValueError(f"Unsupported experiment_type: {exp_type}")

    payload = {k: copy.deepcopy(scenario_data[k]) for k in allowed if k in scenario_data}
    leaks = scan_for_forbidden_keys(payload)
    if leaks:
        raise ValueError(f"Ground Truth leakage detected inside whitelisted payload: {leaks}")
    return payload


def main() -> int:
    errors = []
    manifest = json.loads((ROOT / "datasets/manifest.json").read_text(encoding="utf-8"))

    # 1. Static scan of all dataset files + whitelist builder check
    checked_scenarios = 0
    for sid, rel_path in manifest["scenario_paths"].items():
        sdata = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        static_leaks = scan_for_forbidden_keys(sdata)
        if static_leaks:
            errors.append(f"Static GT leakage in {rel_path}: {static_leaks}")
        try:
            agent_in = build_agent_input(sdata)
            if "expected_validation_constraints" in agent_in:
                errors.append(f"Whitelist failed to strip expected_validation_constraints in {sid}")
        except ValueError as exc:
            errors.append(f"build_agent_input failed on valid scenario {sid}: {exc}")
        checked_scenarios += 1

    # 2. Adversarial negative test cases (deliberately inject GT keys to verify guard catches them)
    sample_rq1 = json.loads((ROOT / "datasets/pilot/rq1/pilot_rq1_005.json").read_text(encoding="utf-8"))
    sample_rq2 = json.loads((ROOT / "datasets/pilot/rq2/pilot_rq2_002.json").read_text(encoding="utf-8"))

    # Adversarial Case A: nested GT key inside update_request
    adv_a = copy.deepcopy(sample_rq1)
    adv_a["update_request"]["expected_impact_set"] = ["enc_ruins_bandits"]
    try:
        build_agent_input(adv_a)
        errors.append("Adversarial Test A FAILED: guard missed nested expected_impact_set")
    except ValueError:
        pass

    # Adversarial Case B: top-level GT key (must be stripped by whitelist)
    adv_b = copy.deepcopy(sample_rq2)
    adv_b["reference_repair_patch"] = [{"op_id": "op_003"}]
    built_b = build_agent_input(adv_b)
    if "reference_repair_patch" in built_b:
        errors.append("Adversarial Test B FAILED: whitelist did not strip top-level reference_repair_patch")

    # Adversarial Case C: nested GT key inside conflict_report
    adv_c = copy.deepcopy(sample_rq2)
    adv_c["conflict_report"]["correct_repair_scope"] = ["op_003"]
    try:
        build_agent_input(adv_c)
        errors.append("Adversarial Test C FAILED: guard missed nested correct_repair_scope")
    except ValueError:
        pass

    if errors:
        print(f"STATUS: FAIL ({len(errors)} errors)")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(
        f"STATUS: PASS ({checked_scenarios} scenarios scanned + 3/3 adversarial leakage counterexamples caught; "
        "note: live LLM Runner prompt assembly remains NOT VERIFIED until Task 3.10+ implementation)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
