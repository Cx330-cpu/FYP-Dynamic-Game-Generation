#!/usr/bin/env python3
"""
Verifies Valid Content Preservation Metrics (T21, T22, and anti-reward-hacking scenarios):
- Existing Valid Content Preservation Rate (EVCPR)
- Candidate Valid Operation Preservation Rate (CVOPR)
- Unnecessary Modification Rate (UMR)
- Zero-denominator handling
- Failed repair, empty patch, reject-all candidate, global regeneration, and accidental valid modification
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from repair_engine_poc import compute_preservation_metrics


def main() -> None:
    print("=== verify_preservation_metrics.py (T21, T22 & Anti-Hacking) ===")

    # 1. T21 — Standard successful dependency-aware repair (100% existing, 100% candidate preserved)
    m1 = compute_preservation_metrics(
        "e1", "SCN-010", "R3_DependencyAwareRepair",
        v_existing_original=["e1", "e2", "e3", "e4"],
        v_existing_preserved=["e1", "e2", "e3", "e4"],
        modified_existing=[], removed_existing=[],
        v_candidate_original=["op1", "op2", "op3"],
        v_candidate_preserved=["op1", "op2", "op3"],
        modified_candidate=[], removed_candidate=[], newly_added_candidate=[],
        repair_success=True, final_valid=True, candidate_rejected=False,
    )
    assert m1["existing_content_metrics"]["evcpr"] == 1.0
    assert m1["candidate_content_metrics"]["cvopr"] == 1.0
    assert m1["unnecessary_modification_rate"] == 0.0
    assert m1["joint_success_preservation_score"] == 1.0
    print("[PASS] 1. [T21] Exact preservation metrics on clean local repair.")

    # 2. T22 — Zero denominator handling (both empty candidate set and empty existing set)
    m2 = compute_preservation_metrics(
        "e2", "SCN-013", "R3",
        v_existing_original=["e1", "e2"],
        v_existing_preserved=["e1", "e2"],
        modified_existing=[], removed_existing=[],
        v_candidate_original=[],
        v_candidate_preserved=[],
        modified_candidate=[], removed_candidate=[], newly_added_candidate=[],
        repair_success=True, final_valid=True, candidate_rejected=False,
    )
    assert m2["candidate_content_metrics"]["cvopr"] is None
    assert m2["candidate_content_metrics"]["zero_denominator_status"] == "NOT_APPLICABLE_EMPTY_SET"
    assert m2["joint_success_preservation_score"] == 1.0
    print("[PASS] 2. [T22] Zero-denominator returns null + NOT_APPLICABLE_EMPTY_SET without crashing.")

    # 3. Candidate Rejected (Fallback to S1) — MUST NOT score high on candidate preservation or joint score!
    m3 = compute_preservation_metrics(
        "e3", "SCN-015", "RejectFallback",
        v_existing_original=["e1", "e2"],
        v_existing_preserved=["e1", "e2"],
        modified_existing=[], removed_existing=[],
        v_candidate_original=["op1", "op2", "op3"],
        v_candidate_preserved=["op1", "op2", "op3"],  # even if caller erroneously passes them
        modified_candidate=[], removed_candidate=[], newly_added_candidate=[],
        repair_success=False, final_valid=True, candidate_rejected=True,
    )
    assert m3["candidate_content_metrics"]["cvopr"] == 0.0
    assert m3["joint_success_preservation_score"] == 0.0
    print("[PASS] 3. Candidate rejection sets CVOPR=0.0 and Joint Score=0.0.")

    # 4. Empty Patch / Unresolved Conflict Reward Hacking — MUST yield Joint Score = 0.0
    m4 = compute_preservation_metrics(
        "e4", "SCN-010", "EmptyPatchCheat",
        v_existing_original=["e1", "e2"],
        v_existing_preserved=["e1", "e2"],
        modified_existing=[], removed_existing=[],
        v_candidate_original=["op1", "op2"],
        v_candidate_preserved=["op1", "op2"],
        modified_candidate=[], removed_candidate=[], newly_added_candidate=[],
        repair_success=False, final_valid=False, candidate_rejected=False,
    )
    assert m4["joint_success_preservation_score"] == 0.0
    print("[PASS] 4. Unresolved empty patch cannot game Joint Score (score=0.0).")

    # 5. Global Regeneration (R1) — overwrites 2 of 3 valid candidate ops unnecessarily
    m5 = compute_preservation_metrics(
        "e5", "SCN-010", "R1_GlobalRegeneration",
        v_existing_original=["e1", "e2", "e3", "e4"],
        v_existing_preserved=["e1", "e2", "e3", "e4"],
        modified_existing=[], removed_existing=[],
        v_candidate_original=["op1", "op2", "op3"],
        v_candidate_preserved=["op1"],
        modified_candidate=["op2", "op3"], removed_candidate=[], newly_added_candidate=["op_new"],
        repair_success=True, final_valid=True, candidate_rejected=False,
    )
    assert m5["existing_content_metrics"]["evcpr"] == 1.0
    assert m5["candidate_content_metrics"]["cvopr"] == round(1 / 3, 4)
    assert m5["unnecessary_modification_rate"] == round(2 / 7, 4)
    assert m5["joint_success_preservation_score"] < 0.70
    print("[PASS] 5. Global regeneration penalized via CVOPR & UMR despite 100% EVCPR.")

    # 6. Delete-all-quests Reward Hacking Flag — forces Joint Score = 0.0
    m6 = compute_preservation_metrics(
        "e6", "SCN-010", "DeleteAllQuestsCheat",
        v_existing_original=["e1", "e2"],
        v_existing_preserved=["e1", "e2"],
        modified_existing=[], removed_existing=[],
        v_candidate_original=["op1"],
        v_candidate_preserved=["op1"],
        modified_candidate=[], removed_candidate=[], newly_added_candidate=[],
        repair_success=True, final_valid=True, candidate_rejected=False,
        reward_hacking_flags=["DELETED_REQUIRED_QUEST_TO_EVADE_CONFLICT"],
    )
    assert m6["joint_success_preservation_score"] == 0.0
    print("[PASS] 6. Reward-hacking flag overrides Joint Score to 0.0.")

    print("ALL verify_preservation_metrics.py CHECKS PASSED (6/6).")


if __name__ == "__main__":
    main()
