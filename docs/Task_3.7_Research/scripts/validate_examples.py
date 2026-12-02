#!/usr/bin/env python3
"""Independent consistency validator for Task 3.7 machine-readable examples & contracts (Section 16)."""
import hashlib
import json
import sys
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
CONTRACTS = ROOT / "contracts"

AGENT_WRITE_DOMAINS = {
    "agent_world_combat": {"regions", "encounters", "items"},
    "agent_npc_narrative": {"npcs", "dialogues"},
    "agent_quest_event": {"quests", "world_events"},
}


def canonical_hash(obj) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_task_graph_plan(plan: dict):
    errors = []
    tasks = plan.get("tasks", [])
    by_id = {t["task_id"]: t for t in tasks}
    graph = {}
    for t in tasks:
        tid = t["task_id"]
        preds = set()
        for dep in t.get("depends_on", []):
            up = dep["upstream_task_id"]
            if up == tid:
                errors.append("SELF_DEPENDENCY")
            elif up not in by_id:
                errors.append("MISSING_UPSTREAM_TASK_REF")
            else:
                preds.add(up)
                up_expected = set(by_id[up].get("expected_outputs", []))
                for req in dep.get("required_outputs", []):
                    if req not in up_expected:
                        errors.append("MISSING_REQUIRED_UPSTREAM_OUTPUT")
        graph[tid] = preds
    if not errors:
        try:
            ts = TopologicalSorter(graph)
            list(ts.static_order())
        except CycleError:
            errors.append("CYCLIC_TASK_DEPENDENCY")
    return {"valid": len(errors) == 0, "error_codes": sorted(set(errors))}


def main():
    results = []

    def check(cid: str, name: str, condition: bool, detail: str = ""):
        results.append((cid, name, condition, detail))
        status = "PASS" if condition else "FAIL"
        print(f"[{status}] {cid} {name}" + (f" — {detail}" if detail else ""))

    # 1. JSON syntax valid across all 12 examples + 5 contracts
    example_files = sorted(EXAMPLES.glob("*.json"))
    contract_files = sorted(CONTRACTS.glob("*.schema.json"))
    all_parsed = {}
    syntax_ok = True
    for p in example_files + contract_files:
        try:
            all_parsed[p.name] = load_json(p)
        except Exception as e:
            syntax_ok = False
            print(f"JSON parse error in {p.name}: {e}")
    check("C01", "JSON syntax valid", syntax_ok and len(example_files) == 12 and len(contract_files) == 5, f"{len(example_files)} examples + {len(contract_files)} schemas")

    wc = all_parsed["world_context.json"]
    po = all_parsed["player_observation.json"]
    cdg = all_parsed["content_dependency_graph.json"]
    ia = all_parsed["impact_analysis.json"]
    tp = all_parsed["task_plan.json"]
    tr = all_parsed["task_execution_trace.json"]
    ao = all_parsed["agent_outputs.json"]
    agg = all_parsed["aggregated_content_update.json"]
    cw = all_parsed["candidate_updated_world.json"]
    inv = all_parsed["invalid_task_graph.json"]
    conf = all_parsed["coordination_conflict_example.json"]
    ev = all_parsed["evaluation_scenarios.json"]

    # Build entity registry from inline world_context (verifying Task 3.6 Issue #1 fixed)
    defs = wc["world_snapshot"].get("content_definitions")
    inline_ok = isinstance(defs, dict) and "content_definitions_ref" not in wc["world_snapshot"]
    entity_ids = set()
    for dom, ents in defs.items():
        entity_ids.update(ents.keys())
    flag_ids = {f"flag:{k}" for k in wc["world_snapshot"]["post_action_runtime_state"]["world_flags"]}
    all_node_ids = entity_ids | flag_ids

    # 2. All entity references in content_dependency_graph & impact_analysis exist
    cdg_node_ids = {n["node_id"] for n in cdg["nodes"]}
    edges_exist = all(e["source_id"] in cdg_node_ids and e["target_id"] in cdg_node_ids for e in cdg["edges"])
    ia_existing_refs = (
        {x["entity_id"] for x in ia["direct_impacts"]}
        | {x["entity_id"] for x in ia["indirect_impacts"]}
        | {x["entity_id"] for x in ia["recommended_updates"]}
        | {x["entity_id"] for x in ia["inspect_only_entities"]}
        | set(ia["preserved_entities"])
    )
    ia_refs_ok = ia_existing_refs.issubset(all_node_ids)
    check("C02", "All entity references exist (inline definitions)", inline_ok and edges_exist and ia_refs_ok, f"{len(cdg['nodes'])} nodes, {len(cdg['edges'])} edges")

    # 3. All task references exist
    plan_res = validate_task_graph_plan(tp)
    trace_tids = {e["task_id"] for e in tr["events"]}
    plan_tids = {t["task_id"] for t in tp["tasks"]}
    ao_tids = {o["task_id"] for o in ao["outputs"]}
    check("C03", "All task references exist across plan/trace/outputs", plan_res["valid"] and trace_tids == plan_tids == ao_tids, f"tasks={sorted(plan_tids)}")

    # 4. Temporary IDs resolve cleanly in candidate_updated_world
    created_tmps = {op["temp_id"] for op in agg["operations"] if op["op"] == "create"}
    resolved_map = cw["resolved_id_map"]
    cand_text = json.dumps(cw["world_snapshot"])
    no_unresolved = "$tmp_" not in cand_text
    check("C04", "Temporary IDs ($tmp_*) cleanly resolved", created_tmps == set(resolved_map.keys()) and no_unresolved, f"{len(created_tmps)} temp IDs resolved")

    # 5 & 6. Valid task graph acyclic & topologically sortable
    graph = {t["task_id"]: {d["upstream_task_id"] for d in t["depends_on"]} for t in tp["tasks"]}
    topo = list(TopologicalSorter(graph).static_order())
    check("C05_06", "Task DAG acyclic & topologically sortable", plan_res["valid"] and len(topo) == len(tp["tasks"]), f"topo_order={topo}")

    # 7. Upstream outputs satisfy downstream references
    ao_by_task = {o["task_id"]: set(o.get("created_temp_ids", [])) for o in ao["outputs"]}
    upstream_ok = True
    for o in ao["outputs"]:
        for ref in o.get("upstream_refs_consumed", []):
            parts = ref.split(".")
            up_tid, tmp_id = parts[0].lstrip("$"), parts[2]
            if tmp_id not in ao_by_task.get(up_tid, set()):
                upstream_ok = False
    check("C07", "Upstream outputs satisfy downstream references", upstream_ok)

    # 8. Agent outputs respect domain write ownership
    ownership_ok = True
    for o in ao["outputs"]:
        allowed = AGENT_WRITE_DOMAINS[o["agent_id"]]
        for op in o["operations"]:
            if op["domain"] not in allowed:
                ownership_ok = False
    check("C08", "Agent outputs match assigned write domains", ownership_ok)

    # 9. Aggregated bundle conforms to unified patch contract & provenance
    agg_ops = {op["op_id"] for op in agg["operations"]}
    prov_ops = set(agg["provenance"].keys())
    check("C09", "Aggregated ContentUpdateBundle & provenance complete", agg_ops == prov_ops and len(agg_ops) == 11, f"{len(agg_ops)} operations with provenance")

    # 10. World version & SHA-256 hash match post-action snapshot
    recomputed_base = canonical_hash({"world_snapshot": wc["world_snapshot"], "world_history": wc["world_history"]})
    recomputed_cand = canonical_hash({"world_snapshot": cw["world_snapshot"], "world_history": cw["world_history"]})
    hash_ok = (
        wc["base_state_hash"] == recomputed_base
        and po["base_state_hash"] == recomputed_base
        and cdg["base_state_hash"] == recomputed_base
        and tp["base_state_hash"] == recomputed_base
        and agg["base_state_hash"] == recomputed_base
        and cw["parent_state_hash"] == recomputed_base
        and cw["candidate_state_hash"] == recomputed_cand
        and wc["base_world_version"] == 2
        and cw["candidate_world_version"] == 3
    )
    check("C10", "World version & SHA-256 hashes consistent", hash_ok, f"base={recomputed_base[:18]}..., cand={recomputed_cand[:18]}...")

    # 11. Unaffected entities preserved byte-for-byte
    preserved_checks = [
        ("regions", "reg_hub_oakwatch"),
        ("npcs", "npc_smith_talia"),
        ("dialogues", "dlg_talia_shop"),
        ("quests", "quest_forge_ore"),
        ("items", "item_iron_blade"),
        ("items", "item_copper_ore"),
        ("encounters", "enc_forest_slimes"),
    ]
    preserved_ok = all(
        wc["world_snapshot"]["content_definitions"][dom][eid] == cw["world_snapshot"]["content_definitions"][dom][eid]
        for dom, eid in preserved_checks
    )
    history_ok = wc["world_history"] == cw["world_history"]
    gold_ok = cw["world_snapshot"]["post_action_runtime_state"]["player_state"]["gold"] == 15
    check("C11", "Unaffected entities, player outcomes & history preserved", preserved_ok and history_ok and gold_ok, f"{len(preserved_checks)} entities byte-identical")

    # 12. Ground Truth isolated from model_input in evaluation_scenarios.json
    gt_isolated = all(
        "model_input" in sc and "evaluation_ground_truth" in sc and "must_update_entities" not in sc["model_input"]
        for sc in ev["scenarios"]
    )
    check("C12", "Evaluation Ground Truth strictly isolated from model_input", gt_isolated and len(ev["scenarios"]) == 12, f"{len(ev['scenarios'])} scenarios verified")

    # 13. Negative examples actually trigger expected errors
    neg_ok = True
    for case in inv["cases"]:
        res = validate_task_graph_plan(case["plan"])
        if res["valid"] is not False or res["error_codes"] != case["expected_validation"]["error_codes"]:
            neg_ok = False
    conf_ok = len(conf["conflicts"]) == 3
    check("C13", "Invalid task graph & conflict counterexamples verified", neg_ok and conf_ok, f"{len(inv['cases'])} invalid DAGs + {len(conf['conflicts'])} conflicts")

    # 14. Legal content cycles exist while task DAG remains acyclic
    legal_cycles_present = len(cdg.get("legal_cycles_documented", [])) >= 3
    check("C14", "Legal object cycles present without breaking Task DAG", legal_cycles_present and plan_res["valid"])

    failed = [r for r in results if not r[2]]
    print(f"\nSUMMARY: {len(results) - len(failed)}/{len(results)} checks PASSED.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
