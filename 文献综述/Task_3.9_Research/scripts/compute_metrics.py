#!/usr/bin/env python3
"""
compute_metrics.py — Unified, audited metric calculator for Task 3.9 (RQ1 & RQ2).
Implements exact formulas, zero-denominator policies, failure-aware reporting,
anti-evasion guards, multi-alternative exemptions, scenario-level aggregation
(avoiding pseudoreplication), and paired bootstrap confidence intervals.
"""
import math
import random
from typing import Any, Dict, List, Optional, Set, Tuple


def compute_impact_identification(
    predicted_inspect: Set[str],
    must_inspect: Set[str],
    optionally_modifiable: Optional[Set[str]] = None,
    no_update_expected: bool = False,
    run_failed: bool = False,
) -> Dict[str, Any]:
    """
    Computes Impact Identification Precision, Recall, and F1 over the Inspection Set.
    - Neutral zone (optionally_modifiable) is excluded from FP penalties when predicted.
    - Empty denominator is NEVER mechanically filled as 1.0 (returns None + NA_ZERO_DENOMINATOR),
      except explicit binary `no_update_exact_match` reported separately for no-update scenarios.
    """
    if run_failed:
        return {
            "precision": None,
            "recall": None,
            "f1": None,
            "tp": 0,
            "fp": 0,
            "fn": len(must_inspect),
            "no_update_exact_match": False if no_update_expected else None,
            "status": "FAILED_RUN",
        }

    opt = optionally_modifiable or set()
    if no_update_expected and len(must_inspect) == 0:
        exact_noop = len(predicted_inspect) == 0
        return {
            "precision": None,
            "recall": None,
            "f1": None,
            "tp": 0,
            "fp": len(predicted_inspect),
            "fn": 0,
            "no_update_exact_match": exact_noop,
            "status": "NA_ZERO_DENOMINATOR",
        }

    tp_set = predicted_inspect & must_inspect
    fp_set = predicted_inspect - must_inspect - opt
    fn_set = must_inspect - predicted_inspect

    tp, fp, fn = len(tp_set), len(fp_set), len(fn_set)
    prec = tp / (tp + fp) if (tp + fp) > 0 else None
    rec = tp / (tp + fn) if (tp + fn) > 0 else None
    if prec is not None and rec is not None and (prec + rec) > 0:
        f1 = 2.0 * prec * rec / (prec + rec)
        status = "COMPUTED"
    elif prec is not None and rec is not None and (prec + rec) == 0:
        f1 = 0.0
        status = "COMPUTED"
    else:
        f1 = None
        status = "NA_ZERO_DENOMINATOR"

    return {
        "precision": round(prec, 4) if prec is not None else None,
        "recall": round(rec, 4) if rec is not None else None,
        "f1": round(f1, 4) if f1 is not None else None,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "no_update_exact_match": None,
        "status": status,
    }


def evaluate_repair_success(run: Dict[str, Any]) -> Dict[str, Any]:
    """
    Determines whether a single RQ2 repair run satisfies ALL 6 necessary conditions:
      1. Original conflicts resolved (`conflicts_resolved == True`)
      2. No new blocking conflicts (`new_blocking_conflicts == 0`)
      3. Functional goal playability preserved (`functional_playable == True`)
      4. Player behavior & history protected (`history_protected == True`)
      5. Original update intent fulfilled or validly substituted (`intent_fulfilled == True`)
      6. Candidate legally committable (`committable == True` and not rejected)
    Rejects delete-all evasion (`delete_all_evasion == True`) and ineligible negative controls.
    """
    if not run.get("eligible", True):
        return {"eligible": False, "repair_success": None, "status": "NA_NOT_ELIGIBLE"}
    if run.get("execution_status") in ("API_FAILURE", "TIMEOUT", "EVALUATION_FAILURE"):
        return {"eligible": True, "repair_success": False, "status": "FAILED_RUN"}
    if run.get("delete_all_evasion", False):
        return {"eligible": True, "repair_success": False, "status": "COMPUTED", "reason": "DELETE_ALL_EVASION_REJECTED"}
    if run.get("candidate_rejected", False):
        return {"eligible": True, "repair_success": False, "status": "COMPUTED", "reason": "CANDIDATE_REJECTED_NOT_REPAIR_SUCCESS"}

    ok = all([
        bool(run.get("conflicts_resolved", False)),
        int(run.get("new_blocking_conflicts", 1)) == 0,
        bool(run.get("functional_playable", False)),
        bool(run.get("history_protected", False)),
        bool(run.get("intent_fulfilled", False)),
        bool(run.get("committable", False)),
    ])
    return {"eligible": True, "repair_success": ok, "status": "COMPUTED"}


def compute_rsr(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """RSR = Successful Repair Runs / Eligible Repair Runs."""
    evals = [evaluate_repair_success(r) for r in runs]
    eligible = [e for e in evals if e["eligible"]]
    denom = len(eligible)
    if denom == 0:
        return {"rsr": None, "numerator": 0, "denominator": 0, "status": "NA_ZERO_DENOMINATOR"}
    num = sum(1 for e in eligible if e["repair_success"] is True)
    return {"rsr": round(num / denom, 4), "numerator": num, "denominator": denom, "status": "COMPUTED"}


def compute_cvopr(
    valid_original_ops: Set[str],
    preserved_valid_ops: Set[str],
    exempt_ops_for_chosen_alt: Optional[Set[str]] = None,
    candidate_rejected: bool = False,
    repair_succeeded: bool = True,
    mode: str = "strict",
) -> Dict[str, Any]:
    """
    Candidate Valid Operation Preservation Rate (CVOPR).
    - Newly added operations MUST NOT enter `valid_original_ops` (denominator).
    - `preserved_valid_ops` is intersected with effective denominator so newly added ops cannot inflate >1.0.
    - Supports per-alternative exemptions (fixes Audit P1-008).
    - Failure-aware: if candidate is rejected, all-runs CVOPR = 0.0 (no candidate outcome preserved),
      while `successful_only_cvopr` is reported separately as None.
    """
    exempt = exempt_ops_for_chosen_alt or set()
    eff_denom_set = valid_original_ops - exempt
    denom = len(eff_denom_set)
    if denom == 0:
        return {
            "cvopr_all_runs": None,
            "cvopr_success_only": None,
            "numerator": 0,
            "denominator": 0,
            "mode": mode,
            "status": "NA_ZERO_DENOMINATOR",
        }
    if candidate_rejected:
        return {
            "cvopr_all_runs": 0.0,
            "cvopr_success_only": None,
            "numerator": 0,
            "denominator": denom,
            "mode": mode,
            "status": "COMPUTED",
        }
    num = len(preserved_valid_ops & eff_denom_set)
    val = round(num / denom, 4)
    return {
        "cvopr_all_runs": val,
        "cvopr_success_only": val if repair_succeeded else None,
        "numerator": num,
        "denominator": denom,
        "mode": mode,
        "status": "COMPUTED",
    }


def compute_evcpr(
    valid_existing_entities: Set[str],
    preserved_existing_entities: Set[str],
    exempt_existing_for_chosen_alt: Optional[Set[str]] = None,
    candidate_rejected_s1_preserved: bool = False,
    repair_succeeded: bool = True,
) -> Dict[str, Any]:
    """
    Existing Valid Content Preservation Rate (EVCPR), anchored strictly to S1 (post-player-action).
    - If a failed candidate is safely rejected and S1 is preserved intact, EVCPR for real world state
      is 1.0 (not mechanically zeroed!), while `evcpr_success_only` is None so failures are never hidden.
    """
    exempt = exempt_existing_for_chosen_alt or set()
    eff_denom_set = valid_existing_entities - exempt
    denom = len(eff_denom_set)
    if denom == 0:
        return {
            "evcpr_all_runs": None,
            "evcpr_success_only": None,
            "numerator": 0,
            "denominator": 0,
            "status": "NA_ZERO_DENOMINATOR",
        }
    if candidate_rejected_s1_preserved:
        return {
            "evcpr_all_runs": 1.0,
            "evcpr_success_only": None,
            "numerator": denom,
            "denominator": denom,
            "status": "COMPUTED",
        }
    num = len(preserved_existing_entities & eff_denom_set)
    val = round(num / denom, 4)
    return {
        "evcpr_all_runs": val,
        "evcpr_success_only": val if repair_succeeded else None,
        "numerator": num,
        "denominator": denom,
        "status": "COMPUTED",
    }


def aggregate_scenario_level(records: List[Dict[str, Any]], value_key: str) -> Dict[str, float]:
    """
    Aggregates repeated runs per scenario_id FIRST (mean across repetitions) to prevent
    pseudoreplication before paired statistical comparison across scenarios.
    """
    buckets: Dict[str, List[float]] = {}
    for rec in records:
        val = rec.get(value_key)
        if val is None:
            continue
        buckets.setdefault(rec["scenario_id"], []).append(float(val))
    return {sid: round(sum(vals) / len(vals), 4) for sid, vals in buckets.items() if vals}


def paired_bootstrap_ci(
    scores_a: Dict[str, float],
    scores_b: Dict[str, float],
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Computes paired difference (B - A) mean and percentile Bootstrap CI over shared scenario_ids.
    """
    shared = sorted(set(scores_a.keys()) & set(scores_b.keys()))
    n = len(shared)
    if n == 0:
        return {"n_paired_scenarios": 0, "mean_diff": None, "ci_low": None, "ci_high": None, "status": "NA_ZERO_DENOMINATOR"}
    diffs = [scores_b[s] - scores_a[s] for s in shared]
    obs_mean = sum(diffs) / n
    rng = random.Random(seed)
    boot_means = []
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        boot_means.append(sum(sample) / n)
    boot_means.sort()
    lo_idx = int(math.floor((alpha / 2.0) * n_boot))
    hi_idx = min(n_boot - 1, int(math.ceil((1.0 - alpha / 2.0) * n_boot)))
    return {
        "n_paired_scenarios": n,
        "mean_diff": round(obs_mean, 4),
        "ci_low": round(boot_means[lo_idx], 4),
        "ci_high": round(boot_means[hi_idx], 4),
        "status": "COMPUTED",
    }


if __name__ == "__main__":
    print("compute_metrics.py loaded successfully. Run test_metrics.py for unit verification.")
