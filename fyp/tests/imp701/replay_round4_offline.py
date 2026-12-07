"""Offline deterministic replay of the IMP-701 round 4 archived proposal. No model access.

Replays the archived B0 against the archived S1 through the Shared Validator and records
how the patch semantics treat `__DELETE__` as a key versus as a value.
"""
import copy
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.pop("FYP_LLM_API_KEY", None)
os.environ["FYP_LLM_REAL_CALLS"] = "0"

from app.api.validate import build_envelope  # noqa: E402
from app.services.patch_semantics import recursive_merge  # noqa: E402

SOURCE = ROOT / "fyp/results/phase7/imp701/pro-integration-20261204/live/requests/real/f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json"
OUT = ROOT / "fyp/results/phase7/imp701/pro-integration-20261204/round4-review/offline_replay.json"


def summary(env):
    report = env["validation_report"]
    return {"status": env["status"], "overall_valid": env["overall_valid"],
            "conflicts": [{"subtype": c["subtype"], "field_path_evidence": c["evidence"],
                           "involved_operations": c["involved_operations"]} for c in report["conflicts"]],
            "stages": {s["name"]: s["status"] for s in env["stages"]},
            "candidate_state_hash": env["candidate_state_hash"]}


def main():
    original = json.loads(SOURCE.read_bytes())
    context, b0 = original["world_context"], original["b0"]
    provenance = {"label": "OFFLINE_REPLAY_OF_REAL_MODEL_OUTPUT", "original_request_id": original["request_id"], "llm_called": False}
    result = {"source": str(SOURCE.relative_to(ROOT)), "provider_calls": 0}

    replay = build_envelope(context, copy.deepcopy(b0), provenance)
    archived = original["validation"]
    result["H1_replay"] = summary(replay)
    result["H1_identical_to_archived"] = (replay["status"] == archived["status"]
        and replay["validation_report"]["conflicts"] == archived["validation_report"]["conflicts"]
        and replay["bundle_sha256"] == archived["bundle_sha256"])

    base_nodes = context["world_snapshot"]["content_definitions"]["dialogues"]["dialogue_gen_warden_talk"]["nodes"]
    key_form = recursive_merge(base_nodes, {"__DELETE__": None})
    value_form = recursive_merge(base_nodes, {"where": "__DELETE__"})
    result["H2_patch_semantics"] = {
        "s1_node_keys": sorted(base_nodes),
        "key_form_result_keys": sorted(key_form), "key_form_member": key_form.get("__DELETE__", "<absent>"),
        "value_form_result_keys": sorted(value_form),
    }

    corrected = copy.deepcopy(b0)
    del corrected["operations"][1]["patch"]["nodes"]["__DELETE__"]
    env = build_envelope(context, corrected, dict(provenance, label="HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE"))
    result["H3_minimal_correction"] = summary(env)
    result["H3_operations_kept"] = [op["op_id"] for op in env["bundle"]["operations"]]
    result["H3_adjustments_kept"] = [a["adjustment_id"] for a in env["bundle"]["runtime_adjustments"]]

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("H1_identical_to_archived",)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
