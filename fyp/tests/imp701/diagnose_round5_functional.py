"""Offline Round-5 functional-validator diagnosis. No upstream LLM calls."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

SOURCE = ROOT / (
    "fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/"
    "64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json"
)
LABEL = "HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE"


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def item_refs(snap: dict) -> dict:
    blob = json.dumps(snap, ensure_ascii=False)
    defs = snap.get("content_definitions", {})
    gives = []
    for did, dlg in (defs.get("dialogues") or {}).items():
        for nid, node in (dlg.get("nodes") or {}).items():
            for ch in node.get("choices") or []:
                for e in ch.get("effects") or []:
                    if e.get("op") == "give_item":
                        gives.append({"dialogue": did, "node": nid, "choice": ch.get("id"), "item_id": e.get("item_id")})
    loot = {eid: enc.get("loot_table") for eid, enc in (defs.get("encounters") or {}).items() if enc.get("loot_table")}
    stock = {nid: npc.get("inventory_stock") for nid, npc in (defs.get("npcs") or {}).items() if npc.get("inventory_stock")}
    return {
        "item_key_definition": (defs.get("items") or {}).get("item_key"),
        "item_key_literal_count": blob.count("item_key"),
        "player_inventory": (snap.get("runtime_state") or {}).get("player_state", {}).get("inventory"),
        "dialogue_give_item": gives,
        "encounter_loot": loot,
        "npc_inventory_stock": stock,
    }


def human_corrected(bundle: dict) -> tuple[dict, dict]:
    fixed = copy.deepcopy(bundle)
    dialogue_op = next(op for op in fixed["operations"] if op["op_id"] == "upd_dialogue_gen_warden_talk_v2")
    choice = dialogue_op["patch"]["nodes"]["new_quest"]["choices"][0]
    assert choice["id"] == "accept_fire_key_quest"
    before_effects = copy.deepcopy(choice["effects"])
    choice["effects"] = before_effects + [{"op": "give_item", "item_id": "item_key", "quantity": 1}]
    quest_op = next(op for op in fixed["operations"] if op["op_id"] == "create_quest_gen_fire_key_quest")
    before_rewards = copy.deepcopy(quest_op["patch"]["rewards"])
    # item_gen_charm is non-stackable and already granted by the herb quest; keep gold-only reward for Godot turn-in.
    quest_op["patch"]["rewards"] = {"gold": 5, "items": []}
    diff = {
        "label": LABEL,
        "edits": [
            {
                "op": "add",
                "path": "/operations/upd_dialogue_gen_warden_talk_v2/patch/nodes/new_quest/choices/0/effects/-",
                "value": {"op": "give_item", "item_id": "item_key", "quantity": 1},
                "previous_effects": before_effects,
                "rationale": "Add an engine-supported give_item acquisition path for item_key so functional search can prove FOUND.",
            },
            {
                "op": "replace",
                "path": "/operations/create_quest_gen_fire_key_quest/patch/rewards",
                "previous_value": before_rewards,
                "value": {"gold": 5, "items": []},
                "rationale": "Remove duplicate non-stackable item_gen_charm reward so Godot turn-in can succeed while retaining herb charm.",
            },
        ],
        "counts_as_llm_success": False,
        "counts_as_rq2": False,
    }
    return fixed, diff


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    os.environ.pop("FYP_LLM_API_KEY", None)
    os.environ["FYP_LLM_REAL_CALLS"] = "0"

    from app.api.validate import build_envelope
    from app.services.functional_validation import _initial, _Model, relevant_unmodelled, _items_that_matter
    from app.services.validator import REAL_RUNTIME_CAPABILITIES, validate_update

    original = json.loads(SOURCE.read_text(encoding="utf-8"))
    context = original["world_context"]
    s1 = context["world_snapshot"]
    b0 = copy.deepcopy(original["b0"])

    model = _Model(s1, True, False)
    init = _initial(s1, model)
    fire = ((original.get("validation") or {}).get("candidate_world") or {}).get("content_definitions", {}).get("quests", {}).get(
        "quest_gen_fire_key_quest"
    )
    if fire is None:
        # candidate may be absent on some exports; reconstruct via validate below
        fire = {"note": "filled_after_original_validate"}

    original_env = build_envelope(context, b0, {"label": "ORIGINAL_R5_B0", "llm_called": False})
    cand = original_env.get("candidate_world") or {}
    fire = (cand.get("content_definitions") or {}).get("quests", {}).get("quest_gen_fire_key_quest")
    needed = sorted(_items_that_matter(cand)) if cand else []
    rel = relevant_unmodelled(cand, {"npc_inventory_stock:npc_gen_herbalist"}) if cand else []

    corrected, diff = human_corrected(b0)
    corrected_env = build_envelope(context, corrected, {"label": LABEL, "llm_called": False, "counts_as_rq2": False})

    report = {
        "label": "ROUND5_FUNCTIONAL_OFFLINE_DIAGNOSIS",
        "source": str(SOURCE.relative_to(ROOT)),
        "provider_calls": 0,
        "s1_quest_runtime": s1["runtime_state"]["quest_runtime"],
        "bfs_initial": {
            "completed": sorted(init.completed),
            "accepted": sorted(init.accepted),
            "herb_completed_in_initial": "quest_gen_herb_quest" in init.completed,
            "inventory": list(init.inv),
        },
        "fire_key_quest": fire,
        "item_key_world_refs_on_s1": item_refs(s1),
        "item_key_world_refs_on_candidate": item_refs(cand) if cand else None,
        "items_that_matter_on_candidate": needed,
        "herbalist_stock_relevance_probe": {
            "stock": s1["content_definitions"]["npcs"]["npc_gen_herbalist"].get("inventory_stock"),
            "relevant_unmodelled": rel,
            "item_key_in_stock": "item_key" in (s1["content_definitions"]["npcs"]["npc_gen_herbalist"].get("inventory_stock") or []),
        },
        "original_validation": {
            "overall_valid": original_env.get("overall_valid"),
            "functional_status": (original_env.get("validation_report") or {}).get("functional_status"),
            "conflicts": (original_env.get("validation_report") or {}).get("conflicts"),
            "goal": ((original_env.get("functional") if False else None)),
        },
        "human_corrected_diff": diff,
        "corrected_validation": {
            "overall_valid": corrected_env.get("overall_valid"),
            "functional_status": (corrected_env.get("validation_report") or {}).get("functional_status"),
            "conflicts": (corrected_env.get("validation_report") or {}).get("conflicts"),
            "deterministic_valid": (corrected_env.get("validation_report") or {}).get("deterministic_valid"),
        },
    }

    # SharedValidationResult.functional is a serialized dict (not FunctionalResult).
    original_result = validate_update(context, b0, capability_profile=REAL_RUNTIME_CAPABILITIES)
    corrected_result = validate_update(context, corrected, capability_profile=REAL_RUNTIME_CAPABILITIES)

    def functional_view(result) -> dict:
        func = result.functional or {}
        report_obj = result.validation_report
        return {
            "status": report_obj.functional_status if report_obj else func.get("status"),
            "goals": func.get("goals"),
            "stats": func.get("stats"),
            "detail": func.get("detail"),
            "overall_valid": result.overall_valid,
            "conflicts": [c.model_dump() for c in report_obj.conflicts] if report_obj else [],
        }

    orig_func = functional_view(original_result)
    corr_func = functional_view(corrected_result)
    report["original_validation"]["functional"] = orig_func
    report["corrected_validation"]["functional"] = corr_func
    report["corrected_validation"]["overall_valid"] = corr_func["overall_valid"]
    report["corrected_validation"]["functional_status"] = corr_func["status"]
    report["corrected_validation"]["conflicts"] = corr_func["conflicts"]
    cand_refs = report["item_key_world_refs_on_candidate"] or {"dialogue_give_item": [], "encounter_loot": {}}
    diag_summary = (((orig_func.get("goals") or {}).get("quest_gen_fire_key_quest") or {}).get("diagnosis") or {}).get("summary", "")
    report["hypotheses"] = {
        "H1_s1_completed_missing_from_bfs_init": not report["bfs_initial"]["herb_completed_in_initial"],
        "H2_diagnose_uses_completed_found_not_initial": (
            report["bfs_initial"]["herb_completed_in_initial"]
            and "prerequisite 'quest_gen_herb_quest' never completed" in diag_summary
        ),
        "H3_herbalist_stock_relevant_via_herb_not_key": (
            "item_gen_herb" in needed
            and "item_key" not in (s1["content_definitions"]["npcs"]["npc_gen_herbalist"].get("inventory_stock") or [])
            and "npc_inventory_stock:npc_gen_herbalist" in rel
        ),
        "H4_item_key_has_no_acquisition_source_on_original": not any(
            g.get("item_id") == "item_key" for g in cand_refs["dialogue_give_item"]
        )
        and "item_key" not in json.dumps(cand_refs["encounter_loot"]),
        "H5_corrected_reaches_found": (
            (corr_func.get("goals") or {}).get("quest_gen_fire_key_quest", {}).get("outcome") == "FOUND"
        ),
    }

    write_json(out / "diagnosis.json", report)
    write_json(out / "corrected_bundle.json", corrected)
    write_json(out / "corrected_envelope.json", corrected_env)
    write_json(out / "human_edit_diff.json", diff)
    print(json.dumps({
        "original_functional": report["original_validation"]["functional"]["status"],
        "corrected_functional": report["corrected_validation"]["functional"]["status"],
        "corrected_overall_valid": report["corrected_validation"]["functional"]["overall_valid"],
        "hypotheses": report["hypotheses"],
        "herb_in_init": report["bfs_initial"]["herb_completed_in_initial"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
