"""tests/test_contracts.py — Contract positive/negative tests, cross-language hash vectors, and enum checks."""
import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from contracts.models import CONTRACT_REGISTRY, CONTRACT_VERSION, compute_world_state_hash
from contracts.models.common import RepairActionType, RepairGranularity, ValidationMode
from contracts.models.validation_repair import RepairAction, RepairActionProvenance, ValidationCheckSummary, ValidationReport
from contracts.models.world import WorldContext

ROOT = Path(__file__).resolve().parent.parent


class TestUnifiedContracts(unittest.TestCase):
    def test_exported_schemas_match_registry(self):
        schemas_dir = ROOT / "contracts" / "schemas"
        for name in CONTRACT_REGISTRY:
            schema_file = schemas_dir / f"{name}.schema.json"
            self.assertTrue(schema_file.exists(), f"Missing exported schema: {name}")
            data = json.loads(schema_file.read_text(encoding="utf-8"))
            self.assertEqual(data["x-contract-version"], CONTRACT_VERSION)
            self.assertEqual(data["$schema"], "https://json-schema.org/draft/2020-12/schema")

    def test_p1_010_real_llm_semantic_and_field_level_enums(self):
        self.assertIn("REAL_LLM_SEMANTIC", [m.value for m in ValidationMode])
        self.assertIn("FIELD_LEVEL", [g.value for g in RepairGranularity])
        chk = ValidationCheckSummary(
            layer="LAYER_B_SEMANTIC",
            check_name="llm_critic",
            passed=True,
            mode=ValidationMode.REAL_LLM_SEMANTIC,
        )
        self.assertEqual(chk.mode, ValidationMode.REAL_LLM_SEMANTIC)

    def test_p1_010_probe02_add_operation_rejects_null_new_operation(self):
        with self.assertRaises(ValidationError):
            RepairAction(
                repair_action_id="ra_bad",
                action_type=RepairActionType.ADD_OPERATION,
                target_entity_id="quest_x",
                resolves_conflicts=["CONF-001"],
                new_operation=None,
                provenance=RepairActionProvenance(
                    repair_task_id="rt_1",
                    executing_agent="agent_quest_event",
                    rationale="Missing new_operation must fail.",
                ),
            )

    def test_cross_language_numeric_hash_vector(self):
        """Python int 10 vs Godot JSON float 10.0 MUST produce identical canonical SHA-256."""
        w_py = {
            "world_version": 2,
            "state_stage": "S1_POST_PLAYER_ACTION",
            "content_definitions": {"regions": {"r1": {"x": 10, "ratio": 0.5}}},
            "runtime_state": {"player_state": {"gold": 45}},
            "world_history": {"recent_events": []},
        }
        w_gd = {
            "world_version": 2.0,
            "state_stage": "S1_POST_PLAYER_ACTION",
            "content_definitions": {"regions": {"r1": {"ratio": 0.500000, "x": 10.0}}},
            "runtime_state": {"player_state": {"gold": 45.0}},
            "world_history": {"recent_events": []},
        }
        self.assertEqual(compute_world_state_hash(w_py), compute_world_state_hash(w_gd))

    def test_unknown_field_rejected_by_strict_world_context(self):
        ctx_raw = json.loads((ROOT / "examples/end_to_end_success/04_world_context.json").read_text(encoding="utf-8"))
        ctx_raw["unexpected_extra_field"] = True
        with self.assertRaises(ValidationError):
            WorldContext.model_validate(ctx_raw)


if __name__ == "__main__":
    unittest.main()
