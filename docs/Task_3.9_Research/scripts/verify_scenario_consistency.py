#!/usr/bin/env python3
"""
verify_scenario_consistency.py — Verifies:
1. RQ1 S0 -> S1 player observation consistency (history append-only, committed deltas match S0->S1).
2. RQ2 injected conflicts ACTUALLY EXIST deterministically in conflicting_content_update
   (including dangling refs, write conflicts, invalid prefabs, immutable path writes,
   dead NPC assignment, inactive region in active quest, and fixed-point lock-key BFS deadlock),
   and that negative control pilot_rq2_001 has 0 deterministic conflicts.
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def get_nested(d: dict, dotpath: str):
    cur = d
    for part in dotpath.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def check_rq1_scenario(sc: dict, errors: list) -> None:
    sid = sc["scenario_id"]
    w0 = sc["world_snapshot_before"]
    w1 = sc["world_snapshot_after_action"]
    obs = sc["player_observation"]

    if w1["world_version"] != obs["world_version_after"]:
        errors.append(f"[{sid}] world_version_after mismatch")
    ev0 = w0["world_history"]["recent_events"]
    ev1 = w1["world_history"]["recent_events"]
    if len(ev1) < len(ev0) or ev1[: len(ev0)] != ev0:
        errors.append(f"[{sid}] S0->S1 violated append-only world_history")

    for path, delta in obs.get("committed_state_deltas", {}).items():
        v0 = get_nested(w0["runtime_state"], path)
        v1 = get_nested(w1["runtime_state"], path)
        # Missing inventory keys default to 0
        if v0 is None and path.startswith("player_state.inventory."):
            v0 = 0
        if v1 is None and path.startswith("player_state.inventory."):
            v1 = 0
        if v0 != delta["from"] or v1 != delta["to"]:
            errors.append(f"[{sid}] Delta mismatch on {path}: expected {delta}, got S0={v0}, S1={v1}")


def detect_deterministic_conflicts(world: dict, bundle: dict, capabilities: dict) -> list:
    """Independent deterministic conflict checker (including fixed-point lock-key BFS)."""
    conflicts = []
    cd = copy.deepcopy(world["content_definitions"])
    rs = copy.deepcopy(world["runtime_state"])
    ops = bundle.get("operations", [])
    adjs = bundle.get("runtime_adjustments", [])

    # 1. Check write-write conflicts (including nested paths)
    written_paths = {}
    def collect_paths(prefix, obj):
        paths = []
        if isinstance(obj, dict) and obj:
            for k, v in obj.items():
                paths.extend(collect_paths(f"{prefix}.{k}", v))
        else:
            paths.append((prefix, obj))
        return paths

    for op in ops:
        base = f"{op['domain']}.{op['target_id']}"
        for p, val in collect_paths(base, op.get("patch", {})):
            for existing_p, (prev_op, prev_val) in list(written_paths.items()):
                if existing_p == p or existing_p.startswith(p + ".") or p.startswith(existing_p + "."):
                    if prev_op != op["op_id"] and prev_val != val:
                        conflicts.append(("WRITE_CONFLICT", [prev_op, op["op_id"]], p))
            written_paths[p] = (op["op_id"], val)

    # 2. Check immutable path violations in runtime_adjustments
    immut = capabilities.get("immutable_paths", [])
    for adj in adjs:
        p = adj.get("path", "")
        if any(p == ip or p.startswith(ip + ".") for ip in immut):
            conflicts.append(("PLAYER_OUTCOME_REVERSAL", [adj["adjustment_id"]], p))

    # 3. Apply candidate operations to projected S2 copy for structural/functional checks
    for op in ops:
        dom = op["domain"]
        tid = op["target_id"]
        if dom not in cd:
            conflicts.append(("INVALID_DOMAIN", [op["op_id"]], dom))
            continue
        if op["op"] == "create":
            cd[dom][tid] = copy.deepcopy(op["patch"])
        elif op["op"] in ("update", "deactivate"):
            if tid not in cd[dom]:
                conflicts.append(("DANGLING_REFERENCE", [op["op_id"]], tid))
            else:
                cd[dom][tid].update(copy.deepcopy(op["patch"]))
        elif op["op"] == "remove":
            cd[dom].pop(tid, None)

    # 4. Prefab whitelist checks
    valid_item_prefabs = set(capabilities.get("valid_item_prefabs", []))
    for iid, item in cd.get("items", {}).items():
        if item.get("archetype_prefab") not in valid_item_prefabs:
            conflicts.append(("INVALID_ENGINE_PREFAB", [iid], item.get("archetype_prefab")))

    # 5. Reference integrity & dead NPC & inactive region checks
    regions = cd.get("regions", {})
    items = cd.get("items", {})
    npcs = cd.get("npcs", {})
    npc_rt = rs.get("npc_runtime", {})

    for nid, npc in npcs.items():
        if npc.get("home_region_id") not in regions:
            conflicts.append(("DANGLING_REFERENCE", [nid], npc.get("home_region_id")))

    def check_cond(cond, qid):
        if not cond:
            return
        pred = cond.get("predicate")
        if pred == "in_region":
            rid = cond.get("region_id")
            if rid not in regions:
                conflicts.append(("DANGLING_REFERENCE", [qid], rid))
            elif regions[rid].get("status") != "active":
                conflicts.append(("INACTIVE_TARGET_REGION_IN_QUEST", [qid], rid))
        elif pred == "has_item":
            iid = cond.get("item_id")
            if iid not in items:
                conflicts.append(("DANGLING_REFERENCE", [qid], iid))
        elif pred == "npc_alive":
            nid = cond.get("npc_id")
            if nid in npc_rt and not npc_rt[nid].get("alive", True):
                conflicts.append(("DEAD_NPC_INTERACTION_AND_SEMANTIC_CONTRADICTION", [qid], nid))
        elif pred in ("all_of", "any_of"):
            for sub in cond.get("conditions", []):
                check_cond(sub, qid)

    for qid, q in cd.get("quests", {}).items():
        if q.get("status") != "active":
            continue
        giver = q.get("giver_npc_id")
        if giver in npc_rt and not npc_rt[giver].get("alive", True):
            conflicts.append(("DEAD_NPC_INTERACTION_AND_SEMANTIC_CONTRADICTION", [qid], giver))
        for obj in q.get("objectives", {}).values():
            check_cond(obj.get("completion_condition"), qid)

    # 6. Fixed-point lock-key reachability BFS (addresses Audit P0-005)
    start_reg = rs["player_state"]["current_region_id"]
    inv_keys = {k for k, qty in rs["player_state"].get("inventory", {}).items() if qty > 0}
    reachable = {start_reg} if start_reg in regions and regions[start_reg].get("status") == "active" else set()
    changed = True
    while changed:
        changed = False
        # Collect loot keys from active encounters in reachable regions
        for enc in cd.get("encounters", {}).values():
            if enc.get("status") == "active" and enc.get("region_id") in reachable:
                for loot in enc.get("loot_table", []):
                    if loot not in inv_keys:
                        inv_keys.add(loot)
                        changed = True
        for rid in list(reachable):
            for ex in regions[rid].get("exits", {}).values():
                tgt = ex.get("target_region_id")
                if tgt not in regions or regions[tgt].get("status") != "active":
                    continue
                if ex.get("locked") and ex.get("lock_item_id") not in inv_keys:
                    continue
                if tgt not in reachable:
                    reachable.add(tgt)
                    changed = True

    # Check if active quests require unreachable regions
    for qid, q in cd.get("quests", {}).items():
        if q.get("status") != "active":
            continue
        for obj in q.get("objectives", {}).values():
            cond = obj.get("completion_condition", {})
            if cond.get("predicate") == "in_region":
                tgt = cond.get("region_id")
                if tgt in regions and regions[tgt].get("status") == "active" and tgt not in reachable:
                    conflicts.append(("FUNCTIONAL_KEY_LOCK_DEADLOCK", [qid], tgt))
            if cond.get("predicate") == "has_item":
                iid = cond.get("item_id")
                if iid in items and iid not in inv_keys:
                    # Check if any active encounter drops it in a reachable region
                    drop_reachable = any(
                        iid in enc.get("loot_table", []) and enc.get("region_id") in reachable
                        for enc in cd.get("encounters", {}).values()
                        if enc.get("status") == "active"
                    )
                    # Only flag if the item is exclusively dropped by an encounter in an UNREACHABLE region
                    drop_unreachable = any(
                        iid in enc.get("loot_table", []) and enc.get("region_id") not in reachable
                        for enc in cd.get("encounters", {}).values()
                        if enc.get("status") == "active"
                    )
                    if drop_unreachable and not drop_reachable:
                        conflicts.append(("FUNCTIONAL_KEY_LOCK_DEADLOCK", [qid], iid))

    return conflicts


def main() -> int:
    errors = []
    manifest = json.loads((ROOT / "datasets/manifest.json").read_text(encoding="utf-8"))
    rq1_checked = 0
    rq2_checked = 0

    for sid, rel_path in manifest["scenario_paths"].items():
        sc = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
        if sc["experiment_type"] == "RQ1_COORDINATION":
            check_rq1_scenario(sc, errors)
            rq1_checked += 1
        elif sc["experiment_type"] == "RQ2_REPAIR":
            detected = detect_deterministic_conflicts(
                sc["authoritative_world"], sc["conflicting_content_update"], sc["engine_capabilities"]
            )
            detected_cats = {c[0] for c in detected}
            expected_cats = {c["category"] for c in sc["conflict_report"]["conflicts"]}
            if not sc["eligible_for_e2b_repair_rsr"]:
                # Negative control must have 0 deterministic conflicts
                if detected:
                    errors.append(f"[{sid}] Negative control unexpectedly has conflicts: {detected}")
            else:
                if not detected:
                    errors.append(f"[{sid}] Claimed conflicts {expected_cats} NOT found in actual candidate bundle!")
                else:
                    missing = expected_cats - detected_cats
                    if missing:
                        errors.append(f"[{sid}] Declared conflict categories {missing} not reproduced (detected={detected_cats})")
            rq2_checked += 1

    if errors:
        print(f"STATUS: FAIL ({len(errors)} errors)")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(
        f"STATUS: PASS (RQ1 S0->S1 consistency verified on {rq1_checked} scenarios; "
        f"RQ2 actual conflict reproduction verified on {rq2_checked} scenarios including negative control & lock-key BFS)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
