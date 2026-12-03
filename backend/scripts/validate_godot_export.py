#!/usr/bin/env python3
"""
Validate WorldSnapshot / PlayerObservation / WorldContext JSON exported by the Godot
runtime against the production Unified Contract (v1.2.1) and canonical hash.

    python backend/scripts/validate_godot_export.py \
        --s0 actual_world_s0.json --observation actual_player_observation.json \
        --s1 actual_world_s1.json --context actual_world_context.json \
        [--provenance GODOT_RUNTIME_EXPORTED] [--out python_export_validation_result.json]

Any subset of documents may be given; the S0/observation/S1 transition check runs
when all three are present and the context consistency check when the context,
S1 and observation are present.

Exit codes: 0 every check PASS; 2 worst result PARTIAL; 1 any FAIL or unreadable input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from app.core.version import CONTRACT_VERSION
from app.services.godot_export_validation import (
    FAIL,
    PARTIAL,
    PASS,
    S0_STAGE,
    S1_STAGE,
    check_context_consistency,
    check_transition,
    load_json_strict,
    validate_player_observation,
    validate_world_context,
    validate_world_snapshot,
)

RANK = {PASS: 0, PARTIAL: 1, FAIL: 2}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--s0", type=Path)
    ap.add_argument("--observation", type=Path)
    ap.add_argument("--s1", type=Path)
    ap.add_argument("--context", type=Path)
    ap.add_argument("--provenance", default="UNSPECIFIED")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)

    docs, results, read_errors = {}, {}, {}
    for name in ("s0", "observation", "s1", "context"):
        path = getattr(args, name)
        if path is None:
            continue
        try:
            docs[name] = load_json_strict(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            read_errors[name] = str(exc)

    if "s0" in docs:
        results["world_s0"] = validate_world_snapshot(docs["s0"], expected_stage=S0_STAGE)
    if "s1" in docs:
        results["world_s1"] = validate_world_snapshot(docs["s1"], expected_stage=S1_STAGE)
    if "observation" in docs:
        results["player_observation"] = validate_player_observation(docs["observation"])
    if "context" in docs:
        results["world_context"] = validate_world_context(docs["context"])
    if all(k in docs for k in ("s0", "observation", "s1")):
        results["s0_observation_s1_transition"] = check_transition(docs["s0"], docs["observation"], docs["s1"])
    if all(k in docs for k in ("context", "s1", "observation")):
        results["context_consistency"] = check_context_consistency(docs["context"], docs["s1"], docs["observation"])

    statuses = [r["status"] for r in results.values()] + [FAIL] * len(read_errors)
    overall = max(statuses, key=RANK.__getitem__) if statuses else FAIL
    report = {
        "contract_version": CONTRACT_VERSION,
        "provenance": args.provenance,
        "inputs": {k: getattr(args, k).name for k in ("s0", "observation", "s1", "context") if getattr(args, k) is not None},
        "read_errors": read_errors,
        "results": results,
        "summary": {k: r["status"] for k, r in results.items()},
        "overall_status": overall,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps({"summary": report["summary"], "overall_status": overall, "read_errors": read_errors}, ensure_ascii=False))
    return {PASS: 0, PARTIAL: 2}.get(overall, 1)


if __name__ == "__main__":
    sys.exit(main())
