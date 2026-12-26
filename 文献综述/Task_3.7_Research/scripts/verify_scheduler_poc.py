#!/usr/bin/env python3
"""No-LLM Mock-Agent Technical Verification Suite (T1-T14 from File 06 Section 7)."""
import asyncio
import copy
import hashlib
import json
import sys
import time
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def canonical_hash(obj) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


class RuleBasedScheduler:
    """Minimal deterministic DAG validator & wave-based asyncio executor."""

    def validate_plan(self, plan: dict):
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
                    up_exp = set(by_id[up].get("expected_outputs", []))
                    for req in dep.get("required_outputs", []):
                        if req not in up_exp:
                            errors.append("MISSING_REQUIRED_UPSTREAM_OUTPUT")
            graph[tid] = preds
        if not errors:
            try:
                ts = TopologicalSorter(graph)
                ts.prepare()
                while ts.is_active():
                    ready = ts.get_ready()
                    # Check concurrent write-set overlap in same wave
                    seen_writes = {}
                    for tid in ready:
                        for target in by_id[tid].get("write_set", []):
                            if target in seen_writes:
                                errors.append("CONCURRENT_WRITE_SET_CONFLICT")
                            seen_writes[target] = tid
                    ts.done(*ready)
            except CycleError:
                errors.append("CYCLIC_TASK_DEPENDENCY")
        return {"valid": len(errors) == 0, "error_codes": sorted(set(errors))}

    async def execute(self, plan: dict, world_ctx: dict, mock_runner):
        if plan.get("no_update_needed") or not plan.get("tasks"):
            return [], {"waves": [], "statuses": {}, "calls": 0}
        tasks = plan["tasks"]
        by_id = {t["task_id"]: t for t in tasks}
        graph = {t["task_id"]: {d["upstream_task_id"] for d in t.get("depends_on", [])} for t in tasks}
        ts = TopologicalSorter(graph)
        ts.prepare()

        statuses = {tid: "pending" for tid in by_id}
        workspace_outputs = {}
        collected_outputs = []
        waves = []
        calls = 0

        # Snapshot isolation: deep copy read-only snapshot
        frozen_ctx = copy.deepcopy(world_ctx)

        wave_idx = 0
        while ts.is_active():
            ready = list(ts.get_ready())
            wave_idx += 1
            runnable = []
            for tid in ready:
                deps = graph[tid]
                if any(statuses[p] in {"failed", "blocked_by_upstream"} for p in deps):
                    statuses[tid] = "blocked_by_upstream"
                else:
                    statuses[tid] = "ready"
                    runnable.append(tid)

            waves.append({"wave": wave_idx, "runnable": list(runnable), "blocked": [t for t in ready if statuses[t] == "blocked_by_upstream"]})

            async def run_one(tid):
                nonlocal calls
                statuses[tid] = "running"
                calls += 1
                upstream_payload = {p: workspace_outputs[p] for p in graph[tid]}
                try:
                    out = await mock_runner(by_id[tid], frozen_ctx, upstream_payload)
                    statuses[tid] = "completed"
                    workspace_outputs[tid] = out
                    collected_outputs.append(out)
                except Exception:
                    statuses[tid] = "failed"

            if runnable:
                await asyncio.gather(*(run_one(tid) for tid in runnable))
            ts.done(*ready)

        return collected_outputs, {"waves": waves, "statuses": statuses, "calls": calls}


class OutputAggregator:
    @staticmethod
    def merge(world_ctx: dict, outputs: list):
        ops = []
        provenance = {}
        conflicts = []
        field_writers = {}
        runtime_adj = {"npc_runtime": {}}

        for out in outputs:
            for op in out.get("operations", []):
                ops.append(op)
                provenance[op["op_id"]] = {"task_id": out["task_id"], "agent_id": out["agent_id"]}
                if op["op"] == "update":
                    for k, v in op.get("patch", {}).items():
                        key = (op["domain"], op["target_id"], k)
                        if key in field_writers and field_writers[key][1] != v:
                            conflicts.append({
                                "conflict_type": "WRITE_WRITE_CONFLICT",
                                "key": key,
                                "first_op": field_writers[key][0],
                                "second_op": op["op_id"],
                            })
                        else:
                            field_writers[key] = (op["op_id"], v)
            for nid, adj in out.get("runtime_adjustments", {}).get("npc_runtime", {}).items():
                runtime_adj["npc_runtime"][nid] = adj

        bundle = {
            "schema_version": "1.1.0",
            "bundle_id": "upd_poc_test",
            "base_world_version": world_ctx["base_world_version"],
            "base_state_hash": world_ctx["base_state_hash"],
            "no_update_needed": len(ops) == 0,
            "operations": ops,
            "runtime_adjustments": runtime_adj,
            "provenance": provenance,
        }
        return bundle, conflicts


def mock_common_validator(world_ctx: dict, bundle: dict):
    errors = []
    if bundle["base_world_version"] != world_ctx["base_world_version"]:
        errors.append("VERSION_MISMATCH")
    if bundle["base_state_hash"] != world_ctx["base_state_hash"]:
        errors.append("HASH_MISMATCH")
    created_tmps = {op["temp_id"] for op in bundle["operations"] if op["op"] == "create"}
    blob = json.dumps(bundle["operations"])
    import re
    for ref in set(re.findall(r"\$tmp_[a-zA-Z0-9_]+", blob)):
        if ref not in created_tmps:
            errors.append(f"UNRESOLVED_TEMP_ID:{ref}")
    return {"valid": len(errors) == 0, "errors": errors}


async def run_all_tests():
    wc = json.loads((EXAMPLES / "world_context.json").read_text(encoding="utf-8"))
    tp = json.loads((EXAMPLES / "task_plan.json").read_text(encoding="utf-8"))
    ao = json.loads((EXAMPLES / "agent_outputs.json").read_text(encoding="utf-8"))
    inv = json.loads((EXAMPLES / "invalid_task_graph.json").read_text(encoding="utf-8"))
    cdg = json.loads((EXAMPLES / "content_dependency_graph.json").read_text(encoding="utf-8"))

    ao_map = {o["task_id"]: o for o in ao["outputs"]}
    sched = RuleBasedScheduler()
    passed = 0
    total = 14

    def report(tid, desc, ok, detail=""):
        nonlocal passed
        if ok:
            passed += 1
        print(f"[{'PASS' if ok else 'FAIL'}] {tid}: {desc}" + (f" — {detail}" if detail else ""))

    wc_hash_before = canonical_hash(wc)

    # T1: No update needed
    outs, meta = await sched.execute({"no_update_needed": True, "tasks": []}, wc, None)
    b1, _ = OutputAggregator.merge(wc, outs)
    report("T01", "No Update Needed short-circuit", meta["calls"] == 0 and b1["no_update_needed"] is True)

    # T2: Single task
    single_plan = {"no_update_needed": False, "tasks": [tp["tasks"][1]]}
    async def mock_single(task, ctx, up):
        return ao_map[task["task_id"]]
    outs, meta = await sched.execute(single_plan, wc, mock_single)
    report("T02", "Single generation task execution", meta["calls"] == 1 and len(meta["waves"]) == 1)

    # T3: Multiple independent tasks
    indep_plan = {"no_update_needed": False, "tasks": [tp["tasks"][0], tp["tasks"][1]]}
    outs, meta = await sched.execute(indep_plan, wc, mock_single)
    report("T03", "Multiple independent tasks in Wave 1", len(meta["waves"]) == 1 and set(meta["waves"][0]["runnable"]) == {"task_01", "task_02"})

    # T4: Sequential dependency order (task_01 -> task_03)
    seq_plan = {"no_update_needed": False, "tasks": [tp["tasks"][0], tp["tasks"][2]]}
    outs, meta = await sched.execute(seq_plan, wc, mock_single)
    report("T04", "Sequential task dependency order", len(meta["waves"]) == 2 and meta["waves"][0]["runnable"] == ["task_01"] and meta["waves"][1]["runnable"] == ["task_03"])

    # T5: Parallel execution speedup check
    async def mock_delayed(task, ctx, up):
        await asyncio.sleep(0.05)
        return ao_map[task["task_id"]]
    t0 = time.perf_counter()
    outs, meta = await sched.execute(indep_plan, wc, mock_delayed)
    elapsed = time.perf_counter() - t0
    report("T05", "Parallel task concurrency", elapsed < 0.095, f"elapsed={elapsed:.3f}s (< 0.10s serial)")

    # T6: Upstream output injection accuracy
    received_upstream = {}
    async def mock_capture(task, ctx, up):
        received_upstream[task["task_id"]] = up
        return ao_map[task["task_id"]]
    outs, meta = await sched.execute(tp, wc, mock_capture)
    t6_ok = "task_01" in received_upstream["task_03"] and "$tmp_reg_smuggler_shrine" in received_upstream["task_03"]["task_01"]["created_temp_ids"]
    report("T06", "Upstream output injection to downstream", t6_ok)

    # T7: Reject all 4 invalid task graphs
    t7_ok = all(
        sched.validate_plan(c["plan"])["valid"] is False
        and sched.validate_plan(c["plan"])["error_codes"] == c["expected_validation"]["error_codes"]
        for c in inv["cases"]
    )
    report("T07", "Reject all 4 invalid task graphs", t7_ok)

    # T8: Detect write-write conflict (both scheduler & aggregator)
    conflict_outputs = [
        {"task_id": "t_a", "agent_id": "agent_npc_narrative", "operations": [{"op_id": "op_a", "op": "update", "domain": "npcs", "target_id": "npc_bandit_kestrel", "patch": {"role": "informant"}}]},
        {"task_id": "t_b", "agent_id": "agent_quest_event", "operations": [{"op_id": "op_b", "op": "update", "domain": "npcs", "target_id": "npc_bandit_kestrel", "patch": {"role": "exiled"}}]},
    ]
    _, conflicts = OutputAggregator.merge(wc, conflict_outputs)
    report("T08", "Detect conflicting concurrent writes", len(conflicts) == 1 and conflicts[0]["conflict_type"] == "WRITE_WRITE_CONFLICT")

    # T9: Legal content object cycles do not trigger task cycle errors
    t9_ok = len(cdg["legal_cycles_documented"]) >= 3 and sched.validate_plan(tp)["valid"] is True
    report("T09", "Legal object cycles accepted while Task DAG valid", t9_ok)

    # T10: Upstream failure blocks downstream tasks cleanly
    async def mock_fail_t1(task, ctx, up):
        if task["task_id"] == "task_01":
            raise RuntimeError("Simulated LLM timeout")
        return ao_map[task["task_id"]]
    outs_f, meta_f = await sched.execute(tp, wc, mock_fail_t1)
    t10_ok = (
        meta_f["statuses"]["task_01"] == "failed"
        and meta_f["statuses"]["task_02"] == "completed"
        and meta_f["statuses"]["task_03"] == "blocked_by_upstream"
        and meta_f["statuses"]["task_04"] == "blocked_by_upstream"
        and meta_f["calls"] == 2
    )
    report("T10", "Upstream failure blocks dependents without executing them", t10_ok, f"statuses={meta_f['statuses']}")

    # T11: Full provenance tracking
    full_bundle, full_conflicts = OutputAggregator.merge(wc, outs)
    t11_ok = len(full_conflicts) == 0 and all("task_id" in v and "agent_id" in v for v in full_bundle["provenance"].values())
    report("T11", "Every patch op traced to Agent & Task", t11_ok, f"{len(full_bundle['provenance'])} ops traced")

    # T12: Unified ContentUpdateBundle contract
    req_keys = {"schema_version", "bundle_id", "base_world_version", "base_state_hash", "no_update_needed", "operations", "runtime_adjustments", "provenance"}
    report("T12", "Unified ContentUpdateBundle structure", req_keys.issubset(full_bundle.keys()))

    # T13: Common Validator accepts valid aggregated bundle
    val = mock_common_validator(wc, full_bundle)
    report("T13", "Common Validator accepts candidate bundle", val["valid"] is True)

    # T14: Uncommitted candidate does not mutate base world_context
    wc_hash_after = canonical_hash(wc)
    report("T14", "Base world_context immutable before Godot commit", wc_hash_before == wc_hash_after)

    print(f"\nPOC VERIFICATION SUMMARY: {passed}/{total} tests PASSED.")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    asyncio.run(run_all_tests())
