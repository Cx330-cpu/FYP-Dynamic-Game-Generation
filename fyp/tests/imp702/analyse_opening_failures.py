"""Read-only diagnosis of the opening generation across every real Single-Agent adventure run (IMP-702).

    backend/.venv/bin/python fyp/tests/imp702/analyse_opening_failures.py [--out DIR]

For each real run under fyp/results/phase7/imp702/single-agent-adventure/ (real-* directories) it reads the
opening audit (player observation opening_completed) and the run's telemetry, and records: call identity and usage,
the operations the model proposed, whether the candidate creates regions and connects them to the starting region,
where the four orb items can be obtained in the candidate, the blocking and warning findings with the raw output
fragment they point at, and what the session did after the opening result. It also checks that the inputs that
could explain a change of behaviour (S1 content, engine capabilities, prompt version, Validator configuration,
model and parameters) are identical across runs.

No model call is made and nothing under the run directories is modified. Output (default
fyp/results/phase7/imp702/opening-failure-diagnosis/): opening_diagnosis.json.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNS = ROOT / "fyp/results/phase7/imp702/single-agent-adventure"
DEFAULT_OUT = ROOT / "fyp/results/phase7/imp702/opening-failure-diagnosis"
ORB_PREFIX = "item_orb_"
FIELD_PATH = re.compile(r"\[field_path=([^\]]+)\]")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def orb_sources(content):
    """JSON paths in the candidate content where an orb item ID occurs, grouped by orb."""
    found = {}

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, path + (str(k),))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, path + (str(i),))
        elif isinstance(node, str) and node.startswith(ORB_PREFIX):
            if path[:1] != ("items",):
                found.setdefault(node, []).append(".".join(path))

    walk(content or {}, ())
    return {orb: sorted(paths) for orb, paths in sorted(found.items())}


def raw_fragment(raw, field_path):
    """The raw output around the last key of a failing field path, so the failure can be read in the model's text."""
    key = field_path.split(".")[-1]
    i = raw.find(f'"{key}"')
    if i < 0:
        return None
    return raw[max(0, i - 160): i + 240]


def classify(audit, blocking):
    status = audit.get("termination_status")
    mc = audit.get("model_call") or {}
    attempt = (mc.get("attempts") or [{}])[0]
    if status == "VALIDATED_UPDATE":
        return "COMMITTED_CANDIDATE" if audit.get("engine_commit") else "VALIDATED_UPDATE"
    if attempt.get("finish_reason") == "length" or "TRUNCAT" in str(mc.get("error_class") or mc.get("termination_reason")):
        return "MODEL_OUTPUT_TRUNCATED"
    if status in ("INVALID_MODEL_OUTPUT", "OUTPUT_TRUNCATED"):
        return "MODEL_OUTPUT_NOT_PARSEABLE"
    subtypes = {f.get("subtype") for f in blocking}
    if subtypes & {"CANDIDATE_SCHEMA_INVALID", "WRITE_CONFLICT", "PATCH_ID_MISMATCH", "UNRESOLVED_TEMP_ID"}:
        return "MODEL_CONTRACT_VIOLATION"
    if any(f.get("evidence_status") == "DETERMINISTICALLY_PROVEN" for f in blocking):
        return "MODEL_CONTENT_PROVEN_INVALID"
    if status == "REJECTED_KEEP_S1":
        return "VALIDATOR_UNKNOWN_REJECTED"
    return status or "UNKNOWN"


def telemetry(run):
    events = [json.loads(line) for p in sorted((run / "telemetry").glob("*.jsonl")) for line in p.open(encoding="utf-8")]
    return events


def after_opening(events):
    finished = [e for e in events if e["event"] == "generation_finished"]
    if not finished:
        return {"opening_finished_in_telemetry": False}
    t0 = finished[0].get("t_ms", 0)
    later = [e for e in events if e.get("t_ms", 0) > t0]
    end = next((e for e in events if e["event"] == "session_end"), None)
    return {
        "opening_finished_in_telemetry": True,
        "opening_result_at_ms": t0,
        "later_checkpoint_eligible": sum(e["event"] == "checkpoint_eligible" for e in later),
        "later_generations": sum(e["event"] == "generation_started" for e in later),
        "later_events": sorted({e["event"] for e in later}),
        "session_end_at_ms": end.get("t_ms") if end else None,
        "session_end_reason": (end or {}).get("data", {}).get("reason"),
        "time_after_opening_result_s": round(((end or {}).get("t_ms", t0) - t0) / 1000, 1) if end else None,
    }


def opening_record(run):
    audits = []
    for p in sorted((run / "backend-audit").rglob("*.json")):
        if p.parent.name == "sessions":
            continue
        a = json.loads(p.read_bytes())
        if (a.get("world_context") or {}).get("player_observation", {}).get("action_type") == "opening_completed":
            audits.append((p, a))
    if not audits:
        return None
    path, a = audits[0]
    ctx = a["world_context"]
    mc = a.get("model_call") or {}
    at = (mc.get("attempts") or [{}])[0]
    usage = at.get("usage") or {}
    val = a.get("validation") or {}
    rep = val.get("validation_report") or {}
    conflicts = rep.get("conflicts") or []
    blocking = [f for f in conflicts if f.get("severity") == "BLOCKING"]
    warnings = [f for f in conflicts if f.get("severity") != "BLOCKING"]
    parsed = mc.get("parsed_json") or {}
    ops = parsed.get("operations") or []
    raw = mc.get("raw_text") or ""
    s1 = ctx["world_snapshot"]["content_definitions"]
    start_regions = sorted(s1.get("regions", {}))
    cand = (val.get("candidate_world") or {}).get("content_definitions") or {}
    created_regions = [o.get("target_id") for o in ops if o.get("domain") == "regions" and o.get("op") == "create"]
    start_exits = {}
    for rid in start_regions:
        exits = ((cand.get("regions") or {}).get(rid) or {}).get("exits") or {}
        start_exits[rid] = sorted(e.get("target_region_id") for e in exits.values() if isinstance(e, dict))
    exit_ops = [o.get("op_id") for o in ops if o.get("domain") == "regions" and o.get("target_id") in start_regions
                and "exits" in json.dumps(o.get("patch") or o.get("value") or {})]

    def finding(f):
        fp = FIELD_PATH.search(f.get("evidence") or "")
        return {"subtype": f.get("subtype"), "category": f.get("category"), "severity": f.get("severity"),
                "evidence_status": f.get("evidence_status"), "involved_operations": f.get("involved_operations"),
                "involved_adjustments": f.get("involved_adjustments"), "evidence": f.get("evidence"),
                "raw_output_fragment": raw_fragment(raw, fp.group(1)) if fp else None}

    return {
        "run": run.name, "audit": str(path.relative_to(ROOT)),
        "run_kind": "automated_probe" if run.name.startswith("real-smoke-") else "researcher_window",
        "error_class": mc.get("error_class"),
        "provider_response_id": (mc.get("provider_metadata") or {}).get("response_id"),
        "returned_model": at.get("returned_model"), "effective_params": at.get("effective_params"),
        "prompt": {"version": (mc.get("prompt") or {}).get("version")},
        "validator_config_fingerprint": val.get("config_fingerprint"),
        "inputs": {"s1_content_digest": digest(s1), "capabilities_digest": digest(ctx.get("engine_capabilities")),
                   "starting_regions": start_regions,
                   "starting_region_exits_in_s1": {r: sorted((s1["regions"][r].get("exits") or {})) for r in start_regions}},
        "usage": {"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
                  "cost_usd_estimate": (at.get("cost") or {}).get("amount"), "finish_reason": at.get("finish_reason")},
        "termination_status": a.get("termination_status"), "failure_class": val.get("failure_class"),
        "diagnosis_class": classify(a, blocking),
        "proposal": {"operation_count": len(ops), "runtime_adjustment_count": len(parsed.get("runtime_adjustments") or []),
                     "operations": [(o.get("op"), o.get("domain"), o.get("target_id")) for o in ops],
                     "created_regions": created_regions,
                     "starting_region_exit_targets_in_candidate": start_exits,
                     "operations_touching_starting_region_exits": exit_ops,
                     "quests": {qid: {"optional": bool(q.get("optional")),
                                      "objectives": {oid: {"condition": o.get("completion_condition"),
                                                           "optional": bool(o.get("optional"))}
                                                     for oid, o in (q.get("objectives") or {}).items()}}
                                for qid, q in (cand.get("quests") or {}).items()},
                     "functional": {k: (val.get("functional") or {}).get(k) for k in ("status", "detail", "goals")},
                     "orb_sources_in_candidate": orb_sources(cand)},
        "blocking_findings": [finding(f) for f in blocking],
        "warning_findings": [finding(f) for f in warnings],
        "session_after_opening": after_opening(telemetry(run)),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    rows = [r for r in (opening_record(d) for d in sorted(RUNS.glob("real-*")) if d.is_dir()) if r]
    def distinct(values):
        return sorted({json.dumps(v, sort_keys=True) for v in values})

    same = {
        "s1_content_digest": distinct(r["inputs"]["s1_content_digest"] for r in rows),
        "capabilities_digest": distinct(r["inputs"]["capabilities_digest"] for r in rows),
        "prompt_version": distinct(r["prompt"]["version"] for r in rows),
        "returned_model": distinct(r["returned_model"] for r in rows),
        "validator_config_fingerprint_where_validated": distinct(
            r["validator_config_fingerprint"] for r in rows if r["validator_config_fingerprint"]),
        "effective_params_by_run": {r["run"]: r["effective_params"] for r in rows},
    }
    tally = {}
    for r in rows:
        tally[r["diagnosis_class"]] = tally.get(r["diagnosis_class"], 0) + 1
    out = {"schema": "imp702.opening_failure_diagnosis.v1", "llm_called": False,
           "runs": len(rows), "opening_outcomes": tally,
           "openings_validated": [r["run"] for r in rows if r["termination_status"] == "VALIDATED_UPDATE"],
           "inputs_across_runs": same,
           "note": "per-run prompt SHA-256 differs because the rendered context carries session and request IDs",
           "openings": rows}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "opening_diagnosis.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("runs", "opening_outcomes", "openings_validated", "inputs_across_runs")},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
