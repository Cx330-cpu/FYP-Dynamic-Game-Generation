"""tests/test_metrics.py — Verifies Task 3.9/3.10 metric corrections:
- Impact F1 = 0.0 when must_inspect is non-empty and predicted_inspect is empty (NOT null!)
- Empty denominator returns NA_ZERO_DENOMINATOR
- Dual-track fixed vs exempt CVOPR/EVCPR
- Failure-aware safe rejection (EVCPR=1.0, CVOPR=0.0, success_only=None)
- Disjointness guard (Audit P1-006 M09)"""
import unittest

from contracts.engine.metrics_and_isolation import (
    compute_impact_f1_fixed,
    compute_preservation_dual_track,
)


class TestCorrectedMetrics(unittest.TestCase):
    def test_impact_f1_complete_miss_returns_zero_not_null(self):
        """Fixes Task 3.9 Audit Issue #1: empty prediction with non-empty must_inspect MUST give F1=0.0."""
        res = compute_impact_f1_fixed(
            predicted_inspect=set(),
            must_inspect={"enc_ruins_bandits", "dlg_maren_watch"},
            optionally_modifiable=set(),
            no_update_expected=False,
        )
        self.assertEqual(res["f1"], 0.0)
        self.assertEqual(res["recall"], 0.0)
        self.assertIsNone(res["precision"])
        self.assertEqual(res["status"], "COMPUTED")

    def test_impact_f1_true_noop_scenario_returns_na_and_exact_match(self):
        res = compute_impact_f1_fixed(
            predicted_inspect=set(),
            must_inspect=set(),
            no_update_expected=True,
        )
        self.assertIsNone(res["f1"])
        self.assertTrue(res["no_update_exact_match"])
        self.assertEqual(res["status"], "NA_ZERO_DENOMINATOR")

    def test_dual_track_fixed_vs_exempt_preservation(self):
        res = compute_preservation_dual_track(
            valid_original_ops={"op_1", "op_2", "op_3"},
            preserved_valid_ops={"op_1", "op_2"},
            modified_or_removed_ops={"op_3"},
            valid_existing_entities={"e1", "e2", "e3", "e4"},
            preserved_existing_entities={"e1", "e2", "e3"},
            modified_existing_entities={"e4"},
            exempt_ops={"op_3"},
            exempt_existing={"e4"},
            candidate_rejected=False,
            repair_succeeded=True,
        )
        self.assertAlmostEqual(res["cvopr_fixed"]["all_runs"], 2 / 3, places=3)
        self.assertEqual(res["cvopr_exempt"]["all_runs"], 1.0)
        self.assertEqual(res["evcpr_fixed"]["all_runs"], 0.75)
        self.assertEqual(res["evcpr_exempt"]["all_runs"], 1.0)

    def test_safe_rejection_failure_aware_metrics(self):
        res = compute_preservation_dual_track(
            valid_original_ops={"op_1"},
            preserved_valid_ops=set(),
            modified_or_removed_ops={"op_1"},
            valid_existing_entities={"e1", "e2"},
            preserved_existing_entities={"e1", "e2"},
            modified_existing_entities=set(),
            candidate_rejected=True,
            repair_succeeded=False,
        )
        self.assertEqual(res["cvopr_fixed"]["all_runs"], 0.0)
        self.assertIsNone(res["cvopr_fixed"]["success_only"])
        self.assertEqual(res["evcpr_fixed"]["all_runs"], 1.0)
        self.assertIsNone(res["evcpr_fixed"]["success_only"])

    def test_p1_006_disjointness_guard_raises_value_error(self):
        with self.assertRaises(ValueError):
            compute_preservation_dual_track(
                valid_original_ops={"op_1"},
                preserved_valid_ops={"op_1"},
                modified_or_removed_ops={"op_1"},
                valid_existing_entities={"e1"},
                preserved_existing_entities={"e1"},
                modified_existing_entities=set(),
            )


if __name__ == "__main__":
    unittest.main()
