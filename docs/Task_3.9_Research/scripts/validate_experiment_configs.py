#!/usr/bin/env python3
"""
validate_experiment_configs.py — Validates all experiment configuration files
against experiment_config.schema.json and verifies experimental fairness
invariants (shared constraints, RQ1/RQ2 separation, budget ceilings, ablation isolation).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    errors = []
    schema = json.loads((ROOT / "contracts/experiment_config.schema.json").read_text(encoding="utf-8"))
    arch_files = [
        "rq1_g1_single_agent.json",
        "rq1_g2_fixed_mas_optional.json",
        "rq1_g3_dynamic_mas_optional.json",
        "rq1_g4_proposed.json",
        "rq2_r1_global_regeneration.json",
        "rq2_r2_conventional_local_repair.json",
        "rq2_r3_dependency_aware_repair.json",
        "rq2_r3_no_dep_optional.json",
    ]

    configs = {}
    for fname in arch_files:
        path = ROOT / "configs" / fname
        if not path.exists():
            errors.append(f"Missing config file: {fname}")
            continue
        cfg = json.loads(path.read_text(encoding="utf-8"))
        configs[cfg["architecture_id"]] = cfg
        for req in schema["required"]:
            if req not in cfg:
                errors.append(f"[{fname}] Missing required field: {req}")
        if cfg["max_llm_calls"] <= 0 or cfg["timeout_seconds"] <= 0:
            errors.append(f"[{fname}] Non-positive budget ceiling")

    # 1. Shared safety constraints parity across ALL groups
    ref_constraints = configs["G1"]["shared_safety_constraints"]
    for aid, cfg in configs.items():
        if cfg["shared_safety_constraints"] != ref_constraints:
            errors.append(f"Shared safety constraints mismatch in {aid}")
        for k, v in cfg["shared_safety_constraints"].items():
            if v is not True:
                errors.append(f"Safety constraint {k} not enforced in {aid}")

    # 2. Same model_id, model_version, temperature, retry_policy across all groups
    for field in ["model_id", "model_version", "temperature", "timeout_seconds", "retry_policy"]:
        vals = {aid: json.dumps(cfg[field], sort_keys=True) for aid, cfg in configs.items()}
        if len(set(vals.values())) > 1:
            errors.append(f"Inconsistent control variable '{field}' across architectures: {vals}")

    # 3. RQ1 groups MUST disable RQ2 repair
    for aid in ["G1", "G2", "G3", "G4"]:
        cfg = configs[aid]
        if cfg.get("rq2_repair_enabled") is not False:
            errors.append(f"RQ1 architecture {aid} must disable RQ2 repair during E1")
        if cfg["repair_policy"].get("enabled") is not False:
            errors.append(f"RQ1 architecture {aid} repair_policy.enabled must be False")

    # 4. RQ2 E2-B groups MUST uniformly disable global_regeneration_fallback (Audit P2-005)
    for aid in ["R1", "R2", "R3", "R3_NO_DEP"]:
        cfg = configs[aid]
        if cfg["repair_policy"].get("global_regeneration_fallback") is not False:
            errors.append(f"RQ2 architecture {aid} must disable global_regeneration_fallback in E2-B")
        if cfg["architecture_specific_variables"].get("receives_frozen_candidate") is not True:
            errors.append(f"RQ2 architecture {aid} must receive frozen candidate")
        if cfg["architecture_specific_variables"].get("receives_common_conflict_report") is not True:
            errors.append(f"RQ2 architecture {aid} must receive common conflict report")

    # 5. Ablation isolation checks: G3 vs G4 (only explicit_dependency_graph_assistance differs)
    g3v = configs["G3"]["architecture_specific_variables"]
    g4v = configs["G4"]["architecture_specific_variables"]
    if not (g3v["dynamic_task_dag"] and g3v["upstream_output_exchange_preserved"] and g3v["explicit_dependency_graph_assistance"] is False and g4v["explicit_dependency_graph_assistance"] is True):
        errors.append("G3 vs G4 ablation does not properly isolate explicit_dependency_graph_assistance")

    # 6. Ablation isolation checks: R3_NO_DEP vs R3 (only explicit_dependency_assistance differs)
    r3n = configs["R3_NO_DEP"]["architecture_specific_variables"]
    r3 = configs["R3"]["architecture_specific_variables"]
    if not (r3n["deterministic_scope_enforcement"] == r3["deterministic_scope_enforcement"] and r3n["explicit_dependency_assistance"] is False and r3["explicit_dependency_assistance"] is True):
        errors.append("R3_NO_DEP vs R3 ablation does not properly isolate explicit_dependency_assistance")

    # 7. Pilot configs consistency
    rq1_pilot = json.loads((ROOT / "configs/rq1_pilot.json").read_text(encoding="utf-8"))
    rq2_pilot = json.loads((ROOT / "configs/rq2_pilot.json").read_text(encoding="utf-8"))
    if rq1_pilot["rq2_repair_disabled"] is not True:
        errors.append("rq1_pilot.json must set rq2_repair_disabled = True")
    if "pilot_rq2_001" in rq2_pilot["e2b_repair_eligible_scenario_ids"]:
        errors.append("Negative control pilot_rq2_001 must NOT be in e2b_repair_eligible_scenario_ids")
    if rq2_pilot["global_regeneration_fallback_disabled_in_e2b"] is not True:
        errors.append("rq2_pilot.json must disable global_regeneration_fallback_disabled_in_e2b")

    if errors:
        print(f"STATUS: FAIL ({len(errors)} errors)")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(f"STATUS: PASS ({len(configs)} architecture configs + pilot configs validated with 0 fairness/isolation errors)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
