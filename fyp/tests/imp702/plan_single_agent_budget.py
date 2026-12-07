"""Offline budget plan for the real Single-Agent four-orb adventure (IMP-702, goal_world_v1).

No model call: reads the archived IMP-701 real-call audits (provider usage and cost), the IMP-702
budget measurement (estimated input per checkpoint along the B1 trajectory), the profile pricing
and the unchanged per-call limits, and writes
fyp/results/phase7/imp702/single-agent-adventure/budget_plan.json.

The configurations listed are options for the researcher; none is selected here (DEC-U10 open).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.llm.accounting import ceiling_cost  # noqa: E402
from app.llm.config import load_profiles  # noqa: E402
from app.services.single_agent import REAL_PROFILE_LIMITS  # noqa: E402

PROFILE = "deepseek_flash_dev"
REAL_AUDITS = ROOT / "fyp/results/phase7/imp701"
MEASUREMENT = ROOT / "fyp/results/phase7/imp702/continuous-generation/budget_measurement.json"
OUTPUT = ROOT / "fyp/results/phase7/imp702/single-agent-adventure/budget_plan.json"
CALL_OPTIONS = (8, 12, 16, 20)


def real_samples() -> list:
    rows = []
    for path in sorted(REAL_AUDITS.glob("*/**/requests/real/*.json")):
        audit = json.loads(path.read_text(encoding="utf-8"))
        call = audit["model_call"]
        if call["status"] != "SUCCESS":
            continue
        attempt = call["attempts"][0]
        est = call["input_size"]["estimated_tokens"]
        rows.append({
            "audit": str(path.relative_to(ROOT)),
            "profile_id": call["requested_config"]["profile_id"],
            "estimated_input_tokens": est,
            "provider_input_tokens": attempt["usage"]["input_tokens"],
            "provider_output_tokens": attempt["usage"]["output_tokens"],
            "provider_to_estimate_ratio": round(attempt["usage"]["input_tokens"] / est, 4),
            "cost_usd": attempt["cost"]["amount"],
            "request_ms": attempt["timings"]["request_ms"],
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--output", type=Path, default=OUTPUT)
    args = ap.parse_args()

    pricing = load_profiles(ROOT / "backend/config/llm_profiles.json")[PROFILE].pricing
    limits = REAL_PROFILE_LIMITS[PROFILE]
    guard, max_out = limits.max_input_tokens, limits.max_output_tokens
    per_call_ceiling = ceiling_cost(guard, max_out, pricing)

    samples = real_samples()
    flash = [s for s in samples if s["profile_id"] == PROFILE]
    ratio = max(s["provider_to_estimate_ratio"] for s in flash)
    out_max = max(s["provider_output_tokens"] for s in samples)
    latency_max = max(s["request_ms"] for s in samples)

    b1 = json.loads(MEASUREMENT.read_text(encoding="utf-8"))["runs"]["b1_full_adventure"]
    trajectory = []
    for row in b1["rows"]:
        est = row["estimated_input_tokens"]
        trajectory.append({
            "world_version": row["world_version"],
            "replay_termination": row["termination_status"],
            "estimated_input_tokens": est,
            "within_guard": est <= guard,
            "reservation_ceiling_usd": round(ceiling_cost(est, max_out, pricing), 8),
            "expected_cost_usd_upper": round(ceiling_cost(math.ceil(est * ratio), out_max, pricing), 8),
        })
    expected_trajectory = sum(r["expected_cost_usd_upper"] for r in trajectory)
    expected_per_call = max(r["expected_cost_usd_upper"] for r in trajectory)
    growth = b1["growth_tokens_per_validated_update"]

    # AdventureSessions reserves the profile's per-call max_cost (not the unrounded ceiling) per admission.
    reservation = limits.max_cost
    options = []
    for calls in CALL_OPTIONS:
        cap = math.ceil(calls * reservation * 1e5) / 1e5
        options.append({
            "FYP_G1_SESSION_MAX_CALLS": calls,
            "FYP_G1_SESSION_MAX_COST_USD": cap,
            "worst_case_usd": cap,
            "expected_upper_usd": round(calls * expected_per_call, 5),
        })

    guard_options = [
        {"id": "G-keep", "change": "none", "max_input_tokens": guard,
         "per_call_ceiling_usd": round(per_call_ceiling, 8),
         "effect": f"B1-like growth ({growth} estimated tokens per validated update from "
                   f"{b1['first_estimated_tokens']}) leaves {b1['headroom_to_real_guard_after_last']} tokens after four "
                   "updates; a longer or more verbose real run is refused locally (BUDGET_EXHAUSTED, calls_sent 0, cost 0), "
                   "which still uses one admitted session call"},
        {"id": "G-raise-60k", "change": "REAL_LIMITS.max_input_tokens 40000 -> 60000 (code change, needs approval)",
         "max_input_tokens": 60000, "per_call_ceiling_usd": round(ceiling_cost(60000, max_out, pricing), 8),
         "effect": "about five more validated updates of headroom; per-call ceiling and session worst case rise"},
        {"id": "G-calibrate", "change": "reserve on a calibrated estimate (estimate x observed ratio x safety margin) "
                                        "instead of characters (code change, needs approval)",
         "max_input_tokens": guard, "per_call_ceiling_usd": round(per_call_ceiling, 8),
         "effect": f"observed provider/estimate ratio <= {ratio}; the 40,000 guard would then admit far larger contexts"},
    ]

    plan = {
        "schema": "imp702.single_agent_budget_plan.v1",
        "method": "offline; no model call. Worst case = per-call reservation ceiling (guard input + output ceiling at "
                  "profile pricing). Expected upper = estimated input x max observed provider/estimate ratio, max observed "
                  "output tokens, profile pricing (peak rates, no cache discount)",
        "profile_id": PROFILE,
        "profile_status": "development profile; formal model selection DEC-U10 remains Open",
        "prompt_version": "1.2",
        "world_profile": "goal_world_v1",
        "pricing": pricing.model_dump(),
        "per_call_limits": limits.model_dump(),
        "per_call_ceiling_usd": round(per_call_ceiling, 8),
        "session_reservation_per_call_usd": reservation,
        "real_call_samples": samples,
        "observed": {"flash_provider_to_estimate_ratio_max": ratio, "output_tokens_max": out_max,
                     "request_ms_max": latency_max, "per_call_wall_clock_limit_s": limits.max_wall_clock_s},
        "b1_trajectory_projection": {
            "source": str(MEASUREMENT.relative_to(ROOT)),
            "checkpoints": trajectory,
            "expected_upper_usd_total": round(expected_trajectory, 6),
            "note": "B1 is the human-authored control; a real model's world grows differently, so this is a scale "
                    "reference, not a forecast",
        },
        "session_options": options,
        "guard_options": guard_options,
        "status": "PREPARED — awaiting researcher authorisation; no option selected, no real call made",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"per_call_ceiling_usd": plan["per_call_ceiling_usd"], "observed": plan["observed"],
                      "b1_expected_total": plan["b1_trajectory_projection"]["expected_upper_usd_total"],
                      "options": options}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
