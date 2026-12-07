"""Offline input-budget measurement for the goal world (IMP-702 Gate D, U-27).

Reads the backend audits written by run_imp702.py (no model is called, nothing is
re-run) and reports, per checkpoint, the G1 input size measured by the backend's own
pre-request estimator (model_call.input_size) against the real-profile guard
(REAL_LIMITS.max_input_tokens) and the development limit (LIMITS.max_input_tokens).
Growth is fitted per committed S2 and per checkpoint. Descriptive only: no budget value
is changed and no real-call budget is proposed (U-29 remains a researcher decision).

    python3 fyp/tests/imp702/measure_budget.py
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "fyp/results/phase7/imp702"
RUNS = {"b1_full_adventure": OUT / "human-control-full-adventure", "orb_objective": OUT / "orb-objective",
        "checkpoint_policy": OUT / "continuous-generation", "initial_world": OUT / "initial-world"}
R5_AUDIT = ROOT / "fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json"


def rows_of(run_dir):
    rows = []
    for path in sorted((run_dir / "backend-audit").rglob("*.json")):
        audit = json.loads(path.read_bytes())
        snap = audit["world_context"]["world_snapshot"]
        defs = snap["content_definitions"]
        size = audit["model_call"]["input_size"]
        chars = lambda v: len(json.dumps(v, ensure_ascii=False, separators=(",", ":")))  # noqa: E731
        context_chars = chars(audit["world_context"])
        history = snap.get("world_history", {})
        rows.append({"world_version": snap["world_version"], "request_id": audit["request_id"],
                     "termination_status": audit["termination_status"],
                     "generation_source": (audit.get("generation_source") or {}).get("label"),
                     "replay_decision": (audit.get("generation_source") or {}).get("decision"),
                     "estimated_input_tokens": size["estimated_tokens"], "input_characters": size["characters"],
                     "context_characters": context_chars,
                     "prompt_overhead_characters": size["characters"] - context_chars,
                     "content_definitions_characters": chars(defs), "world_history_characters": chars(history),
                     "output_tokens": audit["budget"]["output_tokens_used"],
                     "regions": len(defs.get("regions", {})), "npcs": len(defs.get("npcs", {})),
                     "history_events": len(history.get("recent_events", [])) if isinstance(history, dict) else len(history)})
    return sorted(rows, key=lambda r: r["world_version"])


def fit(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return None if den == 0 else round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den, 1)


def main():
    from app.services.single_agent import LIMITS, REAL_LIMITS
    guard, dev = REAL_LIMITS.max_input_tokens, LIMITS.max_input_tokens
    report = {"method": "backend model_call.input_size.estimated_tokens (the pre-request reservation estimator); "
                        "offline from recorded audits, no model call",
              "real_profile_guard_max_input_tokens": guard, "development_max_input_tokens": dev, "runs": {}}
    r5 = json.loads(R5_AUDIT.read_bytes())["model_call"]["input_size"]
    report["legacy_reference_r5"] = {**r5, "share_of_real_guard": round(r5["estimated_tokens"] / guard, 3)}
    for name, run_dir in RUNS.items():
        if not (run_dir / "backend-audit").exists():
            continue
        rows = rows_of(run_dir)
        if not rows:
            continue
        for r in rows:
            r["share_of_real_guard"] = round(r["estimated_input_tokens"] / guard, 3)
        tokens = [r["estimated_input_tokens"] for r in rows]
        s2 = [i for i, r in enumerate(rows) if r["termination_status"] == "VALIDATED_UPDATE"]
        commits_before = [sum(1 for j in s2 if j < i) for i in range(len(rows))]
        per_s2 = fit(commits_before, tokens)
        per_checkpoint = fit(list(range(len(rows))), tokens)
        headroom = guard - tokens[-1]
        report["runs"][name] = {
            "checkpoints": len(rows), "validated_updates": len(s2), "first_estimated_tokens": tokens[0],
            "last_estimated_tokens": tokens[-1], "max_estimated_tokens": max(tokens),
            "max_share_of_real_guard": round(max(tokens) / guard, 3), "growth_tokens_per_checkpoint": per_checkpoint,
            "growth_tokens_per_validated_update": per_s2,
            "headroom_to_real_guard_after_last": headroom,
            "projected_further_updates_before_real_guard": (int(headroom // per_s2) if per_s2 and per_s2 > 0 else None),
            "exceeds_real_guard": max(tokens) > guard, "rows": rows}
    path = OUT / "continuous-generation/budget_measurement.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    b1 = report["runs"].get("b1_full_adventure", {})
    print(f"wrote {path.relative_to(ROOT)}; B1 {b1.get('first_estimated_tokens')} -> {b1.get('last_estimated_tokens')} "
          f"tokens over {b1.get('checkpoints')} checkpoints (max {b1.get('max_share_of_real_guard')} of {guard})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
