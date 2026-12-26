#!/usr/bin/env python3
"""
estimate_experiment_budget.py — Parameterized budget estimator for Task 3.9.
Uses ONLY explicitly labeled assumed parameters or user-supplied CLI arguments.
NEVER fabricates actual API run costs or empirical token usage.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def estimate(cfg: dict, input_price_per_1m: float = None, output_price_per_1m: float = None) -> dict:
    a = cfg["pilot_assumptions"]
    rq1_runs = a["rq1_scenarios"] * a["rq1_architectures"] * a["rq1_reps"]
    rq2_e2b_runs = a["rq2_e2b_scenarios"] * a["rq2_architectures"] * a["rq2_reps"]
    rq2_e2a_runs = a["rq2_e2a_scenarios"] * a["rq2_reps"]

    breakdown = {}
    total_calls = 0.0
    total_in = 0.0
    total_out = 0.0

    for arch, runs in [
        ("G1", a["rq1_scenarios"] * a["rq1_reps"]),
        ("G4", a["rq1_scenarios"] * a["rq1_reps"]),
        ("R1", a["rq2_e2b_scenarios"] * a["rq2_reps"]),
        ("R2", a["rq2_e2b_scenarios"] * a["rq2_reps"]),
        ("R3", a["rq2_e2b_scenarios"] * a["rq2_reps"]),
    ]:
        calls = runs * a["avg_llm_calls_per_run"][arch]
        in_tok = calls * a["avg_input_tokens_per_call"][arch]
        out_tok = calls * a["avg_output_tokens_per_call"][arch]
        breakdown[arch] = {
            "arch_runs": runs,
            "assumed_llm_calls": round(calls, 1),
            "assumed_input_tokens": int(in_tok),
            "assumed_output_tokens": int(out_tok),
        }
        total_calls += calls
        total_in += in_tok
        total_out += out_tok

    cost_usd = None
    if input_price_per_1m is not None and output_price_per_1m is not None:
        cost_usd = round((total_in / 1e6) * input_price_per_1m + (total_out / 1e6) * output_price_per_1m, 4)

    return {
        "notice": "ASSUMED PARAMETER ESTIMATE ONLY — NOT ACTUAL EXPERIMENTAL COST",
        "rq1_pilot_arch_runs": rq1_runs,
        "rq2_e2b_pilot_arch_runs": rq2_e2b_runs,
        "rq2_e2a_detection_runs_separate": rq2_e2a_runs,
        "total_pilot_e1_plus_e2b_runs": rq1_runs + rq2_e2b_runs,
        "total_assumed_llm_calls": round(total_calls, 1),
        "total_assumed_input_tokens": int(total_in),
        "total_assumed_output_tokens": int(total_out),
        "estimated_cost_usd": cost_usd,
        "per_architecture": breakdown,
    }


def main():
    parser = argparse.ArgumentParser(description="Estimate Task 3.9 Pilot LLM call & token budget.")
    parser.add_argument("--input-price-per-1m", type=float, default=None, help="Optional assumed USD per 1M input tokens")
    parser.add_argument("--output-price-per-1m", type=float, default=None, help="Optional assumed USD per 1M output tokens")
    args = parser.parse_args()

    cfg = json.loads((ROOT / "configs/resource_budget.json").read_text(encoding="utf-8"))
    out = estimate(cfg, args.input_price_per_1m, args.output_price_per_1m)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
