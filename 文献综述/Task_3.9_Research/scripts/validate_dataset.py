#!/usr/bin/env python3
"""
validate_dataset.py — Validates Task 3.9 dataset manifest, JSON syntax,
file paths, SHA-256 hashes, world state hashes, internal entity references,
and contract versions.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def compute_world_hash(world: dict) -> str:
    payload = {
        "world_version": world["world_version"],
        "meta": world["meta"],
        "content_definitions": world["content_definitions"],
        "runtime_state": world["runtime_state"],
        "world_history": world["world_history"],
    }
    return "sha256:" + hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def check_schema_basic(data: dict, schema: dict, label: str, errors: list) -> None:
    for req in schema.get("required", []):
        if req not in data:
            errors.append(f"[{label}] Missing required field: {req}")
    props = schema.get("properties", {})
    type_map = {
        "string": str,
        "integer": int,
        "number": (int, float),
        "object": dict,
        "array": list,
        "boolean": bool,
        "null": type(None),
    }
    for k, spec in props.items():
        if k not in data:
            continue
        val = data[k]
        expected = spec.get("type")
        if expected:
            types = expected if isinstance(expected, list) else [expected]
            ok = False
            for t in types:
                if t == "integer" and isinstance(val, bool):
                    continue
                if isinstance(val, type_map[t]):
                    ok = True
                    break
            if not ok:
                errors.append(f"[{label}] Field '{k}' expected type {expected}, got {type(val).__name__}")
        if "enum" in spec and val not in spec["enum"]:
            errors.append(f"[{label}] Field '{k}' value '{val}' not in enum {spec['enum']}")


def validate_world_internal_refs(world: dict, label: str, errors: list) -> None:
    cd = world.get("content_definitions", {})
    regions = set(cd.get("regions", {}).keys())
    npcs = set(cd.get("npcs", {}).keys())
    items = set(cd.get("items", {}).keys())
    dialogues = set(cd.get("dialogues", {}).keys())
    encounters = set(cd.get("encounters", {}).keys())

    for rid, reg in cd.get("regions", {}).items():
        for eid, ex in reg.get("exits", {}).items():
            if ex.get("target_region_id") not in regions:
                errors.append(f"[{label}] Region {rid} exit {eid} targets missing region {ex.get('target_region_id')}")
            if ex.get("lock_item_id") and ex["lock_item_id"] not in items:
                errors.append(f"[{label}] Region {rid} exit {eid} lock_item_id missing: {ex['lock_item_id']}")

    for nid, npc in cd.get("npcs", {}).items():
        if npc.get("home_region_id") not in regions:
            errors.append(f"[{label}] NPC {nid} home_region_id missing: {npc.get('home_region_id')}")
        if npc.get("active_dialogue_id") not in dialogues:
            errors.append(f"[{label}] NPC {nid} active_dialogue_id missing: {npc.get('active_dialogue_id')}")

    for qid, q in cd.get("quests", {}).items():
        if q.get("giver_npc_id") not in npcs:
            errors.append(f"[{label}] Quest {qid} giver_npc_id missing: {q.get('giver_npc_id')}")

    for eid, enc in cd.get("encounters", {}).items():
        if enc.get("region_id") not in regions:
            errors.append(f"[{label}] Encounter {eid} region_id missing: {enc.get('region_id')}")
        if enc.get("leader_npc_id") and enc["leader_npc_id"] not in npcs:
            errors.append(f"[{label}] Encounter {eid} leader_npc_id missing: {enc['leader_npc_id']}")

    rs = world.get("runtime_state", {})
    if rs.get("player_state", {}).get("current_region_id") not in regions:
        errors.append(f"[{label}] Player current_region_id missing from regions")
    for nid in rs.get("npc_runtime", {}):
        if nid not in npcs:
            errors.append(f"[{label}] npc_runtime references unknown NPC {nid}")
    for eid in rs.get("encounter_runtime", {}):
        if eid not in encounters:
            errors.append(f"[{label}] encounter_runtime references unknown encounter {eid}")


def main() -> int:
    errors = []
    checks_passed = 0

    manifest_path = ROOT / "datasets/manifest.json"
    schema_manifest = json.loads((ROOT / "contracts/scenario_manifest.schema.json").read_text(encoding="utf-8"))
    schema_annot = json.loads((ROOT / "contracts/evaluation_annotation.schema.json").read_text(encoding="utf-8"))

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    check_schema_basic(manifest, schema_manifest, "datasets/manifest.json", errors)
    checks_passed += 1

    # Verify all worlds
    for wid, rel_path in manifest["world_paths"].items():
        wpath = ROOT / rel_path
        if not wpath.exists():
            errors.append(f"Missing world file: {rel_path}")
            continue
        actual_file_hash = sha256_file(wpath)
        if manifest["world_hashes"].get(wid) != actual_file_hash:
            errors.append(f"World file hash mismatch for {wid}")
        wdata = json.loads(wpath.read_text(encoding="utf-8"))
        if wdata.get("state_hash") != compute_world_hash(wdata):
            errors.append(f"World internal state_hash mismatch for {wid}")
        validate_world_internal_refs(wdata, wid, errors)
        checks_passed += 1

    # Verify all scenarios & corresponding ground truth files
    gt_manifest = json.loads((ROOT / "ground_truth/annotation_manifest.json").read_text(encoding="utf-8"))
    seen_ids = set()
    for sid, rel_path in manifest["scenario_paths"].items():
        if sid in seen_ids:
            errors.append(f"Duplicate scenario_id: {sid}")
        seen_ids.add(sid)
        spath = ROOT / rel_path
        if not spath.exists():
            errors.append(f"Missing scenario file: {rel_path}")
            continue
        if manifest["scenario_hashes"].get(sid) != sha256_file(spath):
            errors.append(f"Scenario file hash mismatch for {sid}")
        sdata = json.loads(spath.read_text(encoding="utf-8"))
        if sdata.get("scenario_id") != sid:
            errors.append(f"Scenario ID mismatch in {rel_path}")
        if sdata.get("contract_version") != manifest["contract_version"]:
            errors.append(f"Contract version mismatch in {sid}")
        wref = ROOT / sdata.get("world_ref", "")
        if not wref.exists():
            errors.append(f"Unresolvable world_ref in {sid}: {sdata.get('world_ref')}")

        # Validate internal world snapshot hashes
        if sdata["experiment_type"] == "RQ1_COORDINATION":
            w_after = sdata["world_snapshot_after_action"]
            if w_after["state_hash"] != compute_world_hash(w_after) or sdata["state_hash"] != w_after["state_hash"]:
                errors.append(f"S1 state_hash mismatch in {sid}")
        elif sdata["experiment_type"] == "RQ2_REPAIR":
            w_auth = sdata["authoritative_world"]
            if w_auth["state_hash"] != compute_world_hash(w_auth) or sdata["state_hash"] != w_auth["state_hash"]:
                errors.append(f"Authoritative world state_hash mismatch in {sid}")
            bnd = sdata["conflicting_content_update"]
            if bnd.get("base_state_hash") != w_auth["state_hash"]:
                errors.append(f"Candidate bundle base_state_hash mismatch in {sid}")
            op_ids = [o["op_id"] for o in bnd.get("operations", [])]
            if len(op_ids) != len(set(op_ids)):
                errors.append(f"Duplicate op_id in {sid}")

        # Verify corresponding Ground Truth exists and conforms to schema
        gt_entry = gt_manifest["annotations"].get(sid)
        if not gt_entry:
            errors.append(f"Missing Ground Truth entry in annotation_manifest for {sid}")
        else:
            gt_path = ROOT / gt_entry["path"]
            if not gt_path.exists():
                errors.append(f"Missing Ground Truth file: {gt_entry['path']}")
            else:
                gt_data = json.loads(gt_path.read_text(encoding="utf-8"))
                check_schema_basic(gt_data, schema_annot, gt_entry["path"], errors)
                if gt_data.get("scenario_id") != sid:
                    errors.append(f"GT scenario_id mismatch for {sid}")
        checks_passed += 1

    # Verify continuous gameplay policies
    for pfile in sorted((ROOT / "datasets/continuous_gameplay").glob("*.json")):
        pdata = json.loads(pfile.read_text(encoding="utf-8"))
        if not (ROOT / pdata["initial_world_ref"]).exists():
            errors.append(f"Policy {pfile.name} has unresolvable initial_world_ref")
        checks_passed += 1

    if errors:
        print(f"STATUS: FAIL ({len(errors)} errors)")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(f"STATUS: PASS ({checks_passed} dataset/world/GT/policy checks passed, 0 errors)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
