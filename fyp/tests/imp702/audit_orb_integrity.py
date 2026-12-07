"""IMP-702 Gate A audit: what the current Shared Validator does with candidate edits that
touch the four objective orbs. Offline, deterministic, no LLM, no state changes.

    backend/.venv/bin/python fyp/tests/imp702/audit_orb_integrity.py [--output FILE]

Input: the archived Round-5 WorldContext (read only). Each probe bundle is built from it;
the verdict is recorded as observed behaviour, not as a pass/fail judgement.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "backend"))

from app.core.version import CONTRACT_VERSION  # noqa: E402
from app.services.validator import validate_update  # noqa: E402

SOURCE = ROOT / ("fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/"
                 "64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json")


def bundle(context, operations, adjustments=()):
    snap = context["world_snapshot"]
    return {"contract_version": CONTRACT_VERSION, "schema_version": CONTRACT_VERSION, "bundle_id": "b_imp702_audit",
            "request_id": context["request_id"], "base_world_version": snap["world_version"],
            "base_state_hash": snap["state_hash"], "generation_intent": "IMP-702 audit probe",
            "operations": list(operations), "runtime_adjustments": list(adjustments)}


def op(op_id, domain, target, kind, patch):
    return {"op_id": op_id, "domain": domain, "target_id": target, "op": kind, "patch": patch,
            "agent_id": "single_agent_baseline", "task_id": "g1", "reason": "IMP-702 orb integrity audit"}


PROBES = {
    "deactivate_orb_definition": [op("o1", "items", "item_orb_fire", "deactivate", {})],
    "make_orb_stackable": [op("o1", "items", "item_orb_fire", "update", {"stackable": True})],
    "rename_orb": [op("o1", "items", "item_orb_fire", "update", {"name": "普通石头"})],
    "remove_orb_definition": [op("o1", "items", "item_orb_water", "remove", {})],
    "impersonating_item_with_orb_prefab": [op("o1", "items", "item_gen_fake_orb", "create", {
        "name": "火之宝珠", "item_type": "relic", "archetype_prefab": "orb", "status": "active",
        "description": "看起来像宝珠", "value_gold": 0, "stackable": False, "effects": []})],
}
ADJUSTMENTS = {
    "write_orb_into_inventory": [{"adjustment_id": "a1", "path": "player_state.inventory.item_orb_fire", "value": 1,
                                  "agent_id": "single_agent_baseline", "task_id": "g1", "reason": "audit"}],
    "write_reserved_goal_flag": [{"adjustment_id": "a1", "path": "world_flags.__goal__victory", "value": "forged",
                                  "agent_id": "single_agent_baseline", "task_id": "g1", "reason": "audit"}],
}


def summarise(result):
    data = result.model_dump(mode="json")
    rep = data.get("validation_report") or {}
    return {"overall_valid": rep.get("overall_valid"), "patch_status": data.get("patch_status"),
            "failure_class": data.get("failure_class"), "functional_status": rep.get("functional_status"),
            "conflicts": sorted({f"{c.get('severity')}/{c.get('subtype')}" for c in rep.get("conflicts", [])})}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    context = json.loads(SOURCE.read_bytes())["world_context"]
    out = {"source": str(SOURCE.relative_to(ROOT)), "source_state_hash": context["world_snapshot"]["state_hash"],
           "llm_called": False, "probes": {}}
    for name, ops in PROBES.items():
        out["probes"][name] = summarise(validate_update(copy.deepcopy(context), bundle(context, ops)))
    for name, adj in ADJUSTMENTS.items():
        out["probes"][name] = summarise(validate_update(copy.deepcopy(context), bundle(context, [], adj)))
    text = json.dumps(out, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
