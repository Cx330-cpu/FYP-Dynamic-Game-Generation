"""tests/test_ground_truth_isolation.py — Verifies strict Pydantic extra='forbid' AND
recursive nested GT key scanner block both top-level and deeply nested Ground Truth leaks."""
import copy
import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from contracts.engine.metrics_and_isolation import validate_isolated_world_context

ROOT = Path(__file__).resolve().parent.parent


class TestGroundTruthIsolation(unittest.TestCase):
    def setUp(self):
        self.clean_ctx = json.loads(
            (ROOT / "examples/end_to_end_success/04_world_context.json").read_text(encoding="utf-8")
        )

    def test_clean_world_context_passes(self):
        ctx = validate_isolated_world_context(self.clean_ctx)
        self.assertEqual(ctx.request_id, "req_e2e_oakwatch_001")

    def test_top_level_gt_key_rejected(self):
        dirty = copy.deepcopy(self.clean_ctx)
        dirty["must_inspect_entities"] = ["enc_ruins_bandits"]
        with self.assertRaises(ValueError):
            validate_isolated_world_context(dirty)

    def test_nested_gt_key_inside_freeform_dict_rejected(self):
        """Closes Task 3.9 Issue #2: nested unknown GT key inside world_flags or committed_state_deltas MUST be caught."""
        dirty = copy.deepcopy(self.clean_ctx)
        dirty["world_snapshot"]["runtime_state"]["world_flags"]["expected_impact_set"] = ["enc_ruins_bandits"]
        with self.assertRaises(ValueError):
            validate_isolated_world_context(dirty)

    def test_nested_unknown_schema_field_rejected_by_pydantic(self):
        dirty = copy.deepcopy(self.clean_ctx)
        dirty["player_observation"]["hidden_answer"] = "secret"
        with self.assertRaises(ValidationError):
            validate_isolated_world_context(dirty)


if __name__ == "__main__":
    unittest.main()
