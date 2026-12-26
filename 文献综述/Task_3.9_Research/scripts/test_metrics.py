#!/usr/bin/env python3
"""
test_metrics.py — Comprehensive unit tests for compute_metrics.py using
explicitly labeled Synthetic Inputs (NOT real research results).
Covers all 16+ boundary conditions specified in Task 3.9 Section 17.5.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compute_metrics as cm


class TestTask39Metrics(unittest.TestCase):
    # 1. Standard Precision, Recall, F1 with optional neutral zone
    def test_01_impact_precision_recall_f1(self):
        res = cm.compute_impact_identification(
            predicted_inspect={"e1", "e2", "e_opt", "e_wrong"},
            must_inspect={"e1", "e2", "e3"},
            optionally_modifiable={"e_opt"},
        )
        # TP=2 (e1,e2), FP=1 (e_wrong; e_opt neutral), FN=1 (e3)
        self.assertEqual(res["tp"], 2)
        self.assertEqual(res["fp"], 1)
        self.assertEqual(res["fn"], 1)
        self.assertAlmostEqual(res["precision"], 2 / 3, places=4)
        self.assertAlmostEqual(res["recall"], 2 / 3, places=4)
        self.assertAlmostEqual(res["f1"], 2 / 3, places=4)

    # 2. No-update scenario: exact match vs false positive
    def test_02_no_update_scenario(self):
        ok = cm.compute_impact_identification(set(), set(), no_update_expected=True)
        self.assertTrue(ok["no_update_exact_match"])
        self.assertIsNone(ok["f1"])
        self.assertEqual(ok["status"], "NA_ZERO_DENOMINATOR")

        bad = cm.compute_impact_identification({"e1"}, set(), no_update_expected=True)
        self.assertFalse(bad["no_update_exact_match"])
        self.assertEqual(bad["fp"], 1)

    # 3. Empty prediction when impact actually exists -> Precision NA, Recall 0.0
    def test_03_empty_prediction_with_real_impact(self):
        res = cm.compute_impact_identification(set(), {"e1", "e2"})
        self.assertIsNone(res["precision"])
        self.assertEqual(res["recall"], 0.0)
        self.assertIsNone(res["f1"])
        self.assertEqual(res["status"], "NA_ZERO_DENOMINATOR")

    # 4. Failed RQ1 run
    def test_04_failed_rq1_run(self):
        res = cm.compute_impact_identification({"e1"}, {"e1"}, run_failed=True)
        self.assertEqual(res["status"], "FAILED_RUN")
        self.assertIsNone(res["f1"])

    # 5. Repair Success (all 6 conditions met)
    def test_05_repair_success(self):
        run = {
            "eligible": True, "conflicts_resolved": True, "new_blocking_conflicts": 0,
            "functional_playable": True, "history_protected": True, "intent_fulfilled": True,
            "committable": True, "candidate_rejected": False, "delete_all_evasion": False,
        }
        res = cm.evaluate_repair_success(run)
        self.assertTrue(res["repair_success"])

    # 6. Delete-all evasion MUST NOT count as repair success
    def test_06_delete_all_evasion_rejected(self):
        run = {
            "eligible": True, "conflicts_resolved": True, "new_blocking_conflicts": 0,
            "functional_playable": True, "history_protected": True, "intent_fulfilled": False,
            "committable": True, "candidate_rejected": False, "delete_all_evasion": True,
        }
        res = cm.evaluate_repair_success(run)
        self.assertFalse(res["repair_success"])
        self.assertEqual(res["reason"], "DELETE_ALL_EVASION_REJECTED")

    # 7. Candidate rejection MUST NOT count as repair success
    def test_07_candidate_rejection_not_success(self):
        run = {
            "eligible": True, "conflicts_resolved": False, "new_blocking_conflicts": 0,
            "functional_playable": True, "history_protected": True, "intent_fulfilled": False,
            "committable": False, "candidate_rejected": True, "delete_all_evasion": False,
        }
        res = cm.evaluate_repair_success(run)
        self.assertFalse(res["repair_success"])

    # 8. Unmet original intent MUST NOT count as repair success
    def test_08_unmet_intent_fails_rsr(self):
        run = {
            "eligible": True, "conflicts_resolved": True, "new_blocking_conflicts": 0,
            "functional_playable": True, "history_protected": True, "intent_fulfilled": False,
            "committable": True, "candidate_rejected": False, "delete_all_evasion": False,
        }
        self.assertFalse(cm.evaluate_repair_success(run)["repair_success"])

    # 9. RSR excludes negative control (eligible=False) from denominator
    def test_09_rsr_excludes_negative_control(self):
        runs = [
            {"eligible": False},
            {"eligible": True, "conflicts_resolved": True, "new_blocking_conflicts": 0, "functional_playable": True, "history_protected": True, "intent_fulfilled": True, "committable": True},
            {"eligible": True, "execution_status": "API_FAILURE"},
        ]
        res = cm.compute_rsr(runs)
        self.assertEqual(res["denominator"], 2)
        self.assertEqual(res["numerator"], 1)
        self.assertEqual(res["rsr"], 0.5)

    # 10. CVOPR excludes newly added operations from original denominator
    def test_10_cvopr_new_ops_excluded_from_denominator(self):
        res = cm.compute_cvopr(
            valid_original_ops={"op_1", "op_2"},
            preserved_valid_ops={"op_1", "op_new_99"},
        )
        self.assertEqual(res["denominator"], 2)
        self.assertEqual(res["numerator"], 1)
        self.assertEqual(res["cvopr_all_runs"], 0.5)

    # 11. CVOPR zero denominator returns None + NA_ZERO_DENOMINATOR (never 1.0)
    def test_11_cvopr_zero_denominator(self):
        res = cm.compute_cvopr(set(), set())
        self.assertIsNone(res["cvopr_all_runs"])
        self.assertEqual(res["status"], "NA_ZERO_DENOMINATOR")

    # 12. CVOPR multi-alternative exemption (fixes Audit P1-008)
    def test_12_cvopr_alternative_exemption(self):
        res = cm.compute_cvopr(
            valid_original_ops={"op_1", "op_2", "op_3"},
            preserved_valid_ops={"op_1", "op_3"},
            exempt_ops_for_chosen_alt={"op_2"},
        )
        self.assertEqual(res["denominator"], 2)
        self.assertEqual(res["cvopr_all_runs"], 1.0)

    # 13. Strict vs Semantic preservation mode tagging (Global Regen semantic equivalence)
    def test_13_strict_vs_semantic_preservation(self):
        strict = cm.compute_cvopr({"op_1", "op_2"}, set(), mode="strict")
        semantic = cm.compute_cvopr({"op_1", "op_2"}, {"op_1", "op_2"}, mode="semantic_human_reviewed")
        self.assertEqual(strict["cvopr_all_runs"], 0.0)
        self.assertEqual(semantic["cvopr_all_runs"], 1.0)
        self.assertEqual(semantic["mode"], "semantic_human_reviewed")

    # 14. Failure-aware EVCPR: safely rejected candidate preserves S1 -> all-runs=1.0, success-only=None
    def test_14_evcpr_safe_rejection_preserves_s1(self):
        res = cm.compute_evcpr(
            valid_existing_entities={"e1", "e2", "e3"},
            preserved_existing_entities=set(),
            candidate_rejected_s1_preserved=True,
            repair_succeeded=False,
        )
        self.assertEqual(res["evcpr_all_runs"], 1.0)
        self.assertIsNone(res["evcpr_success_only"])

    # 15. EVCPR when existing valid entity is modified
    def test_15_evcpr_existing_modified(self):
        res = cm.compute_evcpr({"e1", "e2", "e3", "e4"}, {"e1", "e2", "e4"})
        self.assertEqual(res["evcpr_all_runs"], 0.75)
        self.assertEqual(res["evcpr_success_only"], 0.75)

    # 16. Multi-run scenario-level aggregation & paired bootstrap CI
    def test_16_scenario_aggregation_and_bootstrap(self):
        recs_a = [
            {"scenario_id": "s1", "score": 0.4}, {"scenario_id": "s1", "score": 0.6},
            {"scenario_id": "s2", "score": 0.5}, {"scenario_id": "s2", "score": 0.5},
        ]
        recs_b = [
            {"scenario_id": "s1", "score": 0.8}, {"scenario_id": "s1", "score": 0.8},
            {"scenario_id": "s2", "score": 0.7}, {"scenario_id": "s2", "score": 0.9},
        ]
        agg_a = cm.aggregate_scenario_level(recs_a, "score")
        agg_b = cm.aggregate_scenario_level(recs_b, "score")
        self.assertEqual(agg_a, {"s1": 0.5, "s2": 0.5})
        self.assertEqual(agg_b, {"s1": 0.8, "s2": 0.8})
        boot = cm.paired_bootstrap_ci(agg_a, agg_b, n_boot=500, seed=123)
        self.assertEqual(boot["n_paired_scenarios"], 2)
        self.assertAlmostEqual(boot["mean_diff"], 0.3, places=4)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestTask39Metrics)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if result.wasSuccessful():
        print(f"STATUS: PASS ({result.testsRun}/{result.testsRun} synthetic metric unit tests passed)")
        sys.exit(0)
    else:
        print(f"STATUS: FAIL ({len(result.failures)} failures, {len(result.errors)} errors)")
        sys.exit(1)
