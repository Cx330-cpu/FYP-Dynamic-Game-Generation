"""
contracts/engine/metrics_and_isolation.py — Corrected Metrics Calculator (fixing Impact F1
null bug on complete miss, dual-track fixed vs exempt CVOPR/EVCPR, disjointness guards)
and Strict Ground Truth Isolator (Pydantic extra='forbid' + recursive nested key scan).
Closes Task 3.9 Issues #1, #2, #5 and Audit P1-006.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Set

from contracts.models.world import WorldContext

FORBIDDEN_GT_KEYS: Set[str] = {
    "expected_impact_set",
    "must_inspect_entities",
    "objectively_invalidated_entities",
    "must_modify_entities",
    "optionally_modifiable_entities",
    "protected_existing_entities",
    "confirmed_conflicts",
    "expected_conflict_labels",
    "correct_repair_scope",
    "reference_repair_patch",
    "allowed_repair_alternatives",
    "valid_original_candidate_ops",
    "valid_existing_entities",
    "expected_evaluation_score",
    "ground_truth",
    "evaluation_ground_truth",
    "preset_story_answer",
    "expected_validation_constraints",
}


def scan_forbidden_gt_keys(obj: Any, path: str = "") -> List[str]:
    hits: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            cur = f"{path}.{k}" if path else str(k)
            if k in FORBIDDEN_GT_KEYS:
                hits.append(cur)
            hits.extend(scan_forbidden_gt_keys(v, cur))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            hits.extend(scan_forbidden_gt_keys(item, f"{path}[{idx}]"))
    return hits


def validate_isolated_world_context(raw_payload: Dict[str, Any]) -> WorldContext:
    """
    Two-layer Ground Truth isolation:
    1. Recursive scan rejecting ANY forbidden GT key even inside arbitrary nested dicts (e.g. world_flags, committed_state_deltas).
    2. Strict Pydantic v2 validation (extra='forbid') rejecting any unknown top-level or nested schema keys.
    """
    leaks = scan_forbidden_gt_keys(raw_payload)
    if leaks:
        raise ValueError(f"GROUND_TRUTH_LEAKAGE_DETECTED: {leaks}")
    return WorldContext.model_validate(raw_payload)


def compute_impact_f1_fixed(
    predicted_inspect: Set[str],
    must_inspect: Set[str],
    optionally_modifiable: Optional[Set[str]] = None,
    no_update_expected: bool = False,
    run_failed: bool = False,
) -> Dict[str, Any]:
    """
    Corrected Impact F1 (Task 3.10.8 Section 16.6):
    - Uses F1 = 2*TP / (2*TP + FP + FN) directly.
    - When must_inspect is non-empty and predicted_inspect is empty: TP=0, FP=0, FN>0 => F1 = 0.0 (NOT null!).
    - Only returns F1=None (NA_ZERO_DENOMINATOR) when 2*TP + FP + FN == 0 (true empty denominator / no-update scenario).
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
        return {
            "precision": None,
            "recall": None,
            "f1": None,
            "tp": 0,
            "fp": len(predicted_inspect),
            "fn": 0,
            "no_update_exact_match": len(predicted_inspect) == 0,
            "status": "NA_ZERO_DENOMINATOR",
        }

    tp = len(predicted_inspect & must_inspect)
    fp = len(predicted_inspect - must_inspect - opt)
    fn = len(must_inspect - predicted_inspect)

    denom_f1 = 2 * tp + fp + fn
    if denom_f1 == 0:
        f1 = None
        status = "NA_ZERO_DENOMINATOR"
    else:
        f1 = round((2.0 * tp) / denom_f1, 4)
        status = "COMPUTED"

    prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
    rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    return {
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "no_update_exact_match": None,
        "status": status,
    }


def compute_preservation_dual_track(
    valid_original_ops: Set[str],
    preserved_valid_ops: Set[str],
    modified_or_removed_ops: Set[str],
    valid_existing_entities: Set[str],
    preserved_existing_entities: Set[str],
    modified_existing_entities: Set[str],
    exempt_ops: Optional[Set[str]] = None,
    exempt_existing: Optional[Set[str]] = None,
    candidate_rejected: bool = False,
    repair_succeeded: bool = True,
) -> Dict[str, Any]:
    """
    Computes co-primary CVOPR and EVCPR with:
    - Mandatory disjointness assertions (closes Audit P1-006 M09).
    - Separate reporting of fixed-denominator vs alternative-exempt-denominator results (Task 3.10.8).
    - Failure-aware reporting (all_runs vs success_only; safe rejection keeps S1 EVCPR=1.0, CVOPR=0.0, repair_success=False).
    - JSPS removed as primary metric.
    """
    if preserved_valid_ops & modified_or_removed_ops:
        raise ValueError(
            f"DISJOINTNESS_VIOLATION: ops cannot be both preserved and modified/removed: {preserved_valid_ops & modified_or_removed_ops}"
        )
    if preserved_existing_entities & modified_existing_entities:
        raise ValueError(
            f"DISJOINTNESS_VIOLATION: entities cannot be both preserved and modified: {preserved_existing_entities & modified_existing_entities}"
        )

    def _ratio(denom_set: Set[str], num_set: Set[str], rejected_val: Optional[float]) -> Dict[str, Any]:
        if len(denom_set) == 0:
            return {"all_runs": None, "success_only": None, "numerator": 0, "denominator": 0, "status": "NA_ZERO_DENOMINATOR"}
        if candidate_rejected:
            return {
                "all_runs": rejected_val,
                "success_only": None,
                "numerator": len(denom_set) if rejected_val == 1.0 else 0,
                "denominator": len(denom_set),
                "status": "COMPUTED",
            }
        num = len(num_set & denom_set)
        val = round(num / len(denom_set), 4)
        return {
            "all_runs": val,
            "success_only": val if repair_succeeded else None,
            "numerator": num,
            "denominator": len(denom_set),
            "status": "COMPUTED",
        }

    ex_ops = exempt_ops or set()
    ex_ent = exempt_existing or set()

    return {
        "cvopr_fixed": _ratio(valid_original_ops, preserved_valid_ops, rejected_val=0.0),
        "cvopr_exempt": _ratio(valid_original_ops - ex_ops, preserved_valid_ops, rejected_val=0.0),
        "evcpr_fixed": _ratio(valid_existing_entities, preserved_existing_entities, rejected_val=1.0),
        "evcpr_exempt": _ratio(valid_existing_entities - ex_ent, preserved_existing_entities, rejected_val=1.0),
    }
