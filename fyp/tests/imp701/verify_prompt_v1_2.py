"""Offline checks for the U-20 shared delete-semantics clarification (PROMPT v1.2). No model access."""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.pop("FYP_LLM_API_KEY", None)
os.environ["FYP_LLM_REAL_CALLS"] = "0"

from app.contracts.baseline import BaselineProposal  # noqa: E402
from app.contracts.coordination import RuntimeAdjustment  # noqa: E402
from app.contracts.world import ContentDefinitions  # noqa: E402
from app.llm.accounting import ceiling_cost  # noqa: E402
from app.llm.client import estimate_tokens  # noqa: E402
from app.llm.config import load_profiles  # noqa: E402
from app.llm.prompts import SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1, SHARED_PATCH_DELETE_SEMANTICS  # noqa: E402
from app.services.patch_processor import _apply_adjustment  # noqa: E402
from app.services.patch_semantics import recursive_merge  # noqa: E402
from app.services.single_agent import PROMPT, PROMPT_V1, PROMPT_V1_1, PROMPT_V1_2, REAL_PROFILE_LIMITS, compact  # noqa: E402
from app.services.validation_rules import HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_CONTENT_FIELDS  # noqa: E402
from app.services.validator import REAL_RUNTIME_CAPABILITIES, validate_update  # noqa: E402

REAL = ROOT / "fyp/results/phase7/imp701"
AUDITS = {
    "R1": (REAL / "real-live-20261204/requests/real/a3dd04c2bc4cff4af5b34a103dc3ce8c625678825436e108c269044f792e06bb.json", PROMPT_V1),
    "R2": (REAL / "real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json", PROMPT_V1),
    "R3": (REAL / "real-quest-v1_1-manual-20261204/requests/real/2d8cb1452ff91802269043ed7f826dda9c095bc3955e7f997613fc662d0b60ae.json", PROMPT_V1_1),
    "R4": (REAL / "pro-integration-20261204/live/requests/real/f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json", PROMPT_V1_1),
}
FORBIDDEN = ("药草", "月光草", "护符", "艾琳", "米拉", "守林人", "herb", "warden", "reg_prologue", "dialogue_gen_",
             "npc_gen_", "quest_gen_", "item_gen_", "greet", "thanks", "nodes", "must generate at least one")
CASES = [
    {"id": "value_form", "kind": "merge", "base": {"keep": "a", "drop": "b"}, "patch": {"drop": "__DELETE__"}},
    {"id": "nested_value_form", "kind": "merge", "base": {"parent": {"keep": "a", "drop": "b"}}, "patch": {"parent": {"drop": "__DELETE__"}}},
    {"id": "key_form", "kind": "merge", "base": {"keep": "a"}, "patch": {"__DELETE__": None}},
    {"id": "explicit_null", "kind": "merge", "base": {"keep": "a", "field": "b"}, "patch": {"field": None}},
    {"id": "omitted_field", "kind": "merge", "base": {"keep": "a", "field": "b"}, "patch": {}},
    {"id": "absent_key", "kind": "merge", "base": {"keep": "a"}, "patch": {"absent": "__DELETE__"}},
    {"id": "inside_array", "kind": "merge", "base": {"list": ["a"]}, "patch": {"list": ["__DELETE__"]}},
    {"id": "inside_new_object", "kind": "merge", "base": {"keep": "a"}, "patch": {"new_object": {"field": "__DELETE__"}}},
    {"id": "runtime_value_form", "kind": "adjust", "base": {"world_flags": {"flag_a": True, "flag_b": "x"}}, "path": "world_flags.flag_b", "value": "__DELETE__"},
    {"id": "runtime_null", "kind": "adjust", "base": {"world_flags": {"flag_a": True, "flag_b": "x"}}, "path": "world_flags.flag_b", "value": None},
]


def render(prompt, context):
    return prompt.render(context=compact(context), schema=compact(BaselineProposal.model_json_schema()),
                         entities=compact(ContentDefinitions.model_json_schema()),
                         mutable=compact(HISTORY_MUTABLE_CONTENT_FIELDS), append_only=compact(HISTORY_APPEND_ONLY_FIELDS))


def python_cases():
    out = []
    for c in CASES:
        if c["kind"] == "merge":
            out.append({"id": c["id"], "result": recursive_merge(c["base"], c["patch"])})
        else:
            runtime = copy.deepcopy(c["base"])
            adj = RuntimeAdjustment(adjustment_id="a", path=c["path"], value=c["value"], agent_id="single_agent_baseline", task_id="t", reason="r")
            issue = _apply_adjustment(runtime, adj)
            out.append({"id": c["id"], "result": runtime, "error": issue.code if issue else ""})
    return out


def godot_cases(godot, work):
    project = work / "project"
    for rel in ("Scripts/World/patch_semantics.gd", "Scripts/World/canonical_hash.gd"):
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, project / rel)
    shutil.copyfile(HERE / "delete_semantics_parity.gd", project / "delete_semantics_parity.gd")
    (project / "project.godot").write_text("config_version=5\n\n[application]\n\nconfig/name=\"delete_parity\"\n")
    (work / "cases.json").write_text(json.dumps(CASES))
    env = dict(os.environ, CFFIXED_USER_HOME=str(work / "home"))
    log = []
    for cmd in (["--headless", "--path", str(project), "--import"],
                ["--headless", "--path", str(project), "--script", "res://delete_semantics_parity.gd", "--",
                 "--cases=" + str(work / "cases.json"), "--out=" + str(work / "godot.json")]):
        r = subprocess.run([godot] + cmd, capture_output=True, text=True, timeout=120, env=env)
        log.append({"cmd": cmd[3:5] if len(cmd) > 4 else cmd[3:], "exit": r.returncode, "stderr_tail": r.stderr[-400:]})
    return json.loads((work / "godot.json").read_text()), log


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--godot", default="/Applications/Godot.app/Contents/MacOS/Godot")
    args = parser.parse_args()
    report = {"provider_calls": 0, "default_prompt_version": PROMPT.version}

    audits = {k: (json.loads(p.read_bytes()), prompt) for k, (p, prompt) in AUDITS.items()}
    report["history_reproducible"] = {k: render(prompt, a["world_context"])[1] == a["model_call"]["prompt"]["sha256"]
                                      for k, (a, prompt) in audits.items()}

    v11, v12 = PROMPT_V1_1.system, PROMPT_V1_2.system
    insert_at = v11.index(SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1) + len(SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1)
    report["v1_2_delta"] = {
        "only_delete_rule_inserted": v12 == v11[:insert_at] + " " + SHARED_PATCH_DELETE_SEMANTICS + v11[insert_at:],
        "user_template_unchanged": PROMPT_V1_2.user == PROMPT_V1_1.user,
        "added_text": SHARED_PATCH_DELETE_SEMANTICS,
        "added_chars": len(v12) - len(v11),
        "scenario_tokens_found": [t for t in FORBIDDEN if t.lower() in SHARED_PATCH_DELETE_SEMANTICS.lower()],
    }

    py = python_cases()
    with tempfile.TemporaryDirectory(prefix="imp701-delete-parity-") as tmp:
        gd, log = godot_cases(args.godot, Path(tmp))
    report["parity"] = {"python": py, "godot": gd, "godot_log": log,
                        "identical": json.dumps(py, sort_keys=True) == json.dumps(gd, sort_keys=True)}

    r4, _ = audits["R4"]
    ctx = r4["world_context"]
    verdict = validate_update(ctx, copy.deepcopy(r4["b0"]), capability_profile=REAL_RUNTIME_CAPABILITIES)
    report["r4_original_b0"] = {"overall_valid": verdict.overall_valid,
                                "conflicts": [(c.conflict_id, c.subtype, c.evidence) for c in verdict.validation_report.conflicts]}

    snapshot = ctx["world_snapshot"]
    npc_id, npc = next((k, v) for k, v in sorted(snapshot["content_definitions"]["npcs"].items()) if v.get("relationships"))
    rel_key = sorted(npc["relationships"])[0]
    legal = {"contract_version": "1.2.1", "schema_version": "1.2.1", "bundle_id": "b_delete_value_form",
             "request_id": ctx["request_id"], "base_world_version": snapshot["world_version"], "base_state_hash": snapshot["state_hash"],
             "generation_intent": "offline delete-semantics check", "runtime_adjustments": [],
             "operations": [{"op_id": "op_delete", "op": "update", "domain": "npcs", "target_id": npc_id, "agent_id": "single_agent_baseline",
                             "task_id": "g1", "reason": "offline check", "patch": {"relationships": {rel_key: "__DELETE__"}}}]}
    lv = validate_update(ctx, legal, capability_profile=REAL_RUNTIME_CAPABILITIES)
    cand = lv.candidate_world.content_definitions.npcs[npc_id].relationships if lv.candidate_world else None
    report["value_form_legal_delete"] = {"target": f"npcs.{npc_id}.relationships.{rel_key}", "overall_valid": lv.overall_valid,
                                         "deleted": cand is not None and rel_key not in cand,
                                         "conflicts": [c.subtype for c in lv.validation_report.conflicts]}

    profiles = load_profiles(ROOT / "backend/config/llm_profiles.json")
    budget = {}
    for key in ("R3", "R4"):
        a, _ = audits[key]
        for name, prompt in (("v1.1", PROMPT_V1_1), ("v1.2", PROMPT_V1_2)):
            est = estimate_tokens(render(prompt, a["world_context"])[0])
            budget[f"{key}_{name}"] = {"estimated_input_tokens": est, **{
                pid: {"limit_tokens": lim.max_input_tokens, "within_tokens": est <= lim.max_input_tokens,
                      "ceiling_usd": ceiling_cost(est, lim.max_output_tokens, profiles[pid].pricing), "max_cost": lim.max_cost}
                for pid, lim in REAL_PROFILE_LIMITS.items()}}
    budget["provider_reported_input_tokens"] = {k: audits[k][0]["model_call"]["attempts"][0]["usage"]["input_tokens"] for k in ("R3", "R4")}
    report["budget"] = budget

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"history": report["history_reproducible"], "delta": report["v1_2_delta"]["only_delete_rule_inserted"],
                      "scenario_tokens": report["v1_2_delta"]["scenario_tokens_found"], "parity": report["parity"]["identical"],
                      "r4_rejected": not verdict.overall_valid, "legal_delete": report["value_form_legal_delete"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
