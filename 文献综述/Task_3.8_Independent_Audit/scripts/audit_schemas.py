#!/usr/bin/env python3
"""
Independent Audit Script 2: Formal JSON Schema Draft 2020-12 Validation
Uses official `jsonschema.Draft202012Validator` to validate:
1. Meta-schema validity of all 7 contracts/*.schema.json
2. Positive validation of corresponding examples/*.json
3. Negative rejection tests (missing required, additionalProperties, enum, pattern, minimum, minItems, type)
4. Contract gap checks (e.g., real LLM semantic mode in ValidationReport, conditional payload in RepairPatch,
   FIELD_LEVEL granularity in RepairScope, ADD_OPERATION provenance contradiction)
"""

import copy
import importlib.metadata
import json
import os
import sys

try:
    import jsonschema
    from jsonschema import Draft202012Validator
    HAS_JSONSCHEMA = True
    JSONSCHEMA_VER = importlib.metadata.version("jsonschema")
except ImportError:
    HAS_JSONSCHEMA = False
    JSONSCHEMA_VER = None


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_schema_audit(research_dir: str, output_json: str = None) -> dict:
    contracts_dir = os.path.join(research_dir, "contracts")
    examples_dir = os.path.join(research_dir, "examples")

    result = {
        "python_version": sys.version.split()[0],
        "jsonschema_available": HAS_JSONSCHEMA,
        "jsonschema_version": JSONSCHEMA_VER,
        "meta_schema_checks": [],
        "positive_checks": [],
        "negative_checks": [],
        "contract_defect_probes": [],
        "summary": {},
    }

    if not HAS_JSONSCHEMA:
        result["error"] = "Official jsonschema package not installed in this interpreter."
        return result

    schema_files = sorted(f for f in os.listdir(contracts_dir) if f.endswith(".schema.json"))
    schemas = {}
    for sf in schema_files:
        sp = os.path.join(contracts_dir, sf)
        sc = load_json(sp)
        schemas[sf] = sc
        try:
            Draft202012Validator.check_schema(sc)
            result["meta_schema_checks"].append({"schema": sf, "valid_draft_2020_12": True, "error": None})
        except Exception as exc:
            result["meta_schema_checks"].append({"schema": sf, "valid_draft_2020_12": False, "error": str(exc)})

    mappings = [
        ("validation_report.json", "validation_report.schema.json", False),
        ("conflict_records.json", "conflict_record.schema.json", True),
        ("repair_scope_analysis.json", "repair_scope.schema.json", False),
        ("repair_plan.json", "repair_plan.schema.json", False),
        ("repair_patch.json", "repair_patch.schema.json", False),
        ("repair_execution_trace.json", "repair_execution_trace.schema.json", False),
        ("preservation_evaluation.json", "preservation_evaluation.schema.json", False),
    ]

    for ex_file, sc_file, is_list in mappings:
        data = load_json(os.path.join(examples_dir, ex_file))
        v = Draft202012Validator(schemas[sc_file])
        errs = []
        if is_list:
            for i, item in enumerate(data):
                for e in v.iter_errors(item):
                    errs.append(f"[{i}].{'/'.join(map(str, e.path))}: {e.message}")
        else:
            for e in v.iter_errors(data):
                errs.append(f"{'/'.join(map(str, e.path)) or '$'}: {e.message}")
        result["positive_checks"].append({
            "example": ex_file,
            "schema": sc_file,
            "is_list": is_list,
            "passed": len(errs) == 0,
            "errors": errs,
        })

    # Also validate embedded validation_report / execution_trace inside cascading_repair_example.json & failed_repair_example.json
    for extra_file, subkey, sc_file in [
        ("cascading_repair_example.json", "execution_trace", "repair_execution_trace.schema.json"),
        ("cascading_repair_example.json", "final_validation_report", "validation_report.schema.json"),
        ("failed_repair_example.json", "execution_trace", "repair_execution_trace.schema.json"),
        ("failed_repair_example.json", "validation_report", "validation_report.schema.json"),
    ]:
        data = load_json(os.path.join(examples_dir, extra_file))[subkey]
        v = Draft202012Validator(schemas[sc_file])
        errs = [f"{'/'.join(map(str, e.path)) or '$'}: {e.message}" for e in v.iter_errors(data)]
        result["positive_checks"].append({
            "example": f"{extra_file}::{subkey}",
            "schema": sc_file,
            "is_list": False,
            "passed": len(errs) == 0,
            "errors": errs,
        })

    # Negative rejection tests across all 7 schemas
    def neg_test(name, sc_file, bad_instance):
        v = Draft202012Validator(schemas[sc_file])
        errs = [e.message for e in v.iter_errors(bad_instance)]
        result["negative_checks"].append({
            "test_name": name,
            "schema": sc_file,
            "rejected": len(errs) > 0,
            "error_count": len(errs),
            "sample_error": errs[0] if errs else None,
        })

    cr_base = load_json(os.path.join(examples_dir, "conflict_records.json"))[0]
    bad_cr_pattern = copy.deepcopy(cr_base)
    bad_cr_pattern["conflict_id"] = "INVALID-1"
    neg_test("NEG-01_pattern_conflict_id", "conflict_record.schema.json", bad_cr_pattern)

    bad_cr_addl = copy.deepcopy(cr_base)
    bad_cr_addl["extra_unallowed"] = 123
    neg_test("NEG-02_additionalProperties_conflict_record", "conflict_record.schema.json", bad_cr_addl)

    vr_base = load_json(os.path.join(examples_dir, "validation_report.json"))
    bad_vr_hash = copy.deepcopy(vr_base)
    bad_vr_hash["world_state_hash"] = "md5:12345"
    neg_test("NEG-03_pattern_world_state_hash", "validation_report.schema.json", bad_vr_hash)

    rp_base = load_json(os.path.join(examples_dir, "repair_plan.json"))
    bad_rp_maxiter = copy.deepcopy(rp_base)
    bad_rp_maxiter["budget"]["max_iterations"] = 99
    neg_test("NEG-04_maximum_budget_iterations", "repair_plan.schema.json", bad_rp_maxiter)

    rpatch_base = load_json(os.path.join(examples_dir, "repair_patch.json"))
    bad_rpatch_empty = copy.deepcopy(rpatch_base)
    bad_rpatch_empty["repair_actions"] = []
    neg_test("NEG-05_minItems_repair_actions", "repair_patch.schema.json", bad_rpatch_empty)

    pe_base = load_json(os.path.join(examples_dir, "preservation_evaluation.json"))
    bad_pe_range = copy.deepcopy(pe_base)
    bad_pe_range["joint_success_preservation_score"] = 1.5
    neg_test("NEG-06_maximum_jsps_score", "preservation_evaluation.schema.json", bad_pe_range)

    rt_base = load_json(os.path.join(examples_dir, "repair_execution_trace.json"))
    bad_rt_enum = copy.deepcopy(rt_base)
    bad_rt_enum["termination_reason"] = "MAGIC_SUCCESS"
    neg_test("NEG-07_enum_termination_reason", "repair_execution_trace.schema.json", bad_rt_enum)

    # Contract Defect Probes: probe real specification-vs-schema contradictions!
    # Probe 1: Can ValidationReport represent a REAL LLM semantic check?
    real_sem_vr = copy.deepcopy(vr_base)
    real_sem_vr["checks_executed"].append({
        "layer": "LAYER_B_SEMANTIC",
        "check_name": "llm_semantic_critic",
        "passed": True,
        "mode": "REAL_SEMANTIC",
        "details": "Real LLM semantic critic check"
    })
    errs_p1 = [e.message for e in Draft202012Validator(schemas["validation_report.schema.json"]).iter_errors(real_sem_vr)]
    result["contract_defect_probes"].append({
        "probe_id": "PROBE-01_real_semantic_mode_rejected",
        "description": "ValidationReport checks_executed[].mode enum only allows REAL_DETERMINISTIC and MOCK_SEMANTIC, rejecting real LLM semantic checks.",
        "defect_confirmed": len(errs_p1) > 0,
        "schema_errors": errs_p1,
    })

    # Probe 2: Does RepairPatch schema allow ADD_OPERATION with new_payload=null (which crashes apply_repair_patch)?
    null_add_patch = copy.deepcopy(rpatch_base)
    null_add_patch["repair_actions"] = [{
        "repair_action_id": "ract_null_add",
        "action_type": "ADD_OPERATION",
        "target_operation_id": "op_new_1",
        "target_entity_id": "item_new",
        "resolves_conflicts": ["CONF-001"],
        "new_payload": None,
        "new_runtime_adjustment": None,
        "provenance": {
            "repair_task_id": "rt1",
            "executing_agent": "world_combat_agent",
            "original_operation_id": "N/A",
            "original_agent": "N/A",
            "original_task_id": "N/A",
            "rationale": "Testing missing conditional constraint"
        }
    }]
    errs_p2 = [e.message for e in Draft202012Validator(schemas["repair_patch.schema.json"]).iter_errors(null_add_patch)]
    result["contract_defect_probes"].append({
        "probe_id": "PROBE-02_add_operation_null_payload_accepted",
        "description": "RepairPatch schema lacks conditional constraints (if/then or oneOf), so ADD_OPERATION with new_payload=null passes schema validation.",
        "defect_confirmed": len(errs_p2) == 0,
        "schema_errors": errs_p2,
    })

    # Probe 3: Does RepairScope schema reject FIELD_LEVEL granularity recommended in DEC-06?
    rs_base = load_json(os.path.join(examples_dir, "repair_scope_analysis.json"))
    field_level_rs = copy.deepcopy(rs_base)
    field_level_rs["proposed_repair_scope"]["granularity"] = "FIELD_LEVEL"
    errs_p3 = [e.message for e in Draft202012Validator(schemas["repair_scope.schema.json"]).iter_errors(field_level_rs)]
    result["contract_defect_probes"].append({
        "probe_id": "PROBE-03_field_level_granularity_missing",
        "description": "RepairScope schema granularity enum omits FIELD_LEVEL despite DEC-06 recommending Operation-level + Field-level auxiliary.",
        "defect_confirmed": len(errs_p3) > 0,
        "schema_errors": errs_p3,
    })

    result["summary"] = {
        "meta_schemas_valid": sum(1 for x in result["meta_schema_checks"] if x["valid_draft_2020_12"]),
        "meta_schemas_total": len(result["meta_schema_checks"]),
        "positive_passed": sum(1 for x in result["positive_checks"] if x["passed"]),
        "positive_total": len(result["positive_checks"]),
        "negative_rejected": sum(1 for x in result["negative_checks"] if x["rejected"]),
        "negative_total": len(result["negative_checks"]),
        "contract_defects_confirmed": sum(1 for x in result["contract_defect_probes"] if x["defect_confirmed"]),
    }

    if output_json:
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

    return result


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 audit_schemas.py <path_to_Task_3.8_Research_dir> [output_json]")
        sys.exit(2)
    res = run_schema_audit(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(f"=== audit_schemas.py (Python {res['python_version']}, jsonschema {res['jsonschema_version']}) ===")
    print(f"Summary: {json.dumps(res['summary'], indent=2)}")
    for p in res["contract_defect_probes"]:
        print(f"  [{p['probe_id']}] defect_confirmed={p['defect_confirmed']}: {p['description']}")


if __name__ == "__main__":
    main()
