"""tests/test_patch_semantics.py — Tests create/update/deactivate/remove/noop, recursive merge,
array replace, $tmp_* two-phase resolution with legal cycles, runtime-only update, and state_stage hash."""
import json
import unittest
from pathlib import Path

from contracts.engine.patch_processor import (
    DELETE_SENTINEL,
    apply_bundle_to_candidate,
    recursive_merge,
    resolve_temp_ids_two_phase,
)
from contracts.models.common import AgentId, DomainName, PatchOp, StateStage
from contracts.models.coordination import ContentOperation, ContentUpdateBundle, RuntimeAdjustment
from contracts.models.world import WorldSnapshot

ROOT = Path(__file__).resolve().parent.parent


class TestPatchSemantics(unittest.TestCase):
    def setUp(self):
        self.s1 = WorldSnapshot.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/03_s1_world_snapshot.json").read_text(encoding="utf-8"))
        )

    def test_recursive_merge_array_replace_and_delete_sentinel(self):
        base = {"a": {"x": 1, "y": 2}, "tags": ["old1", "old2"], "opt": "keep"}
        patch = {"a": {"y": 20, "z": 30}, "tags": ["new1"], "opt": DELETE_SENTINEL}
        merged = recursive_merge(base, patch)
        self.assertEqual(merged["a"], {"x": 1, "y": 20, "z": 30})
        self.assertEqual(merged["tags"], ["new1"])
        self.assertNotIn("opt", merged)

    def test_two_phase_temp_id_supports_legal_object_cycle(self):
        """Two new regions referencing each other via $tmp_* exits must resolve cleanly without cycle error."""
        op_a = ContentOperation(
            op_id="op_a",
            op=PatchOp.CREATE,
            domain=DomainName.REGIONS,
            target_id="$tmp_reg_a",
            patch={"id": "$tmp_reg_a", "name": "A", "exits": {"to_b": {"target_region_id": "$tmp_reg_b"}}},
            agent_id=AgentId.AGENT_WORLD_COMBAT,
            task_id="t_1",
            reason="Create region A",
        )
        op_b = ContentOperation(
            op_id="op_b",
            op=PatchOp.CREATE,
            domain=DomainName.REGIONS,
            target_id="$tmp_reg_b",
            patch={"id": "$tmp_reg_b", "name": "B", "exits": {"to_a": {"target_region_id": "$tmp_reg_a"}}},
            agent_id=AgentId.AGENT_WORLD_COMBAT,
            task_id="t_1",
            reason="Create region B",
        )
        bnd = ContentUpdateBundle(
            bundle_id="bnd_cycle",
            request_id="req_cycle",
            base_world_version=self.s1.world_version,
            base_state_hash=self.s1.state_hash,
            operations=[op_a, op_b],
            generation_intent="Create two interconnected regions.",
        )
        resolved, tmap, errs = resolve_temp_ids_two_phase(bnd)
        self.assertEqual(errs, [])
        self.assertEqual(resolved.operations[0].patch["exits"]["to_b"]["target_region_id"], tmap["$tmp_reg_b"])
        self.assertEqual(resolved.operations[1].patch["exits"]["to_a"]["target_region_id"], tmap["$tmp_reg_a"])

    def test_runtime_only_update_not_misclassified_as_noop(self):
        """Closes Task 3.7 Issue #5: runtime_adjustments-only bundle is NOT a no-op."""
        bnd = ContentUpdateBundle(
            bundle_id="bnd_rt_only",
            request_id="req_rt",
            base_world_version=self.s1.world_version,
            base_state_hash=self.s1.state_hash,
            operations=[],
            runtime_adjustments=[
                RuntimeAdjustment(
                    adjustment_id="adj_1",
                    path="world_flags.storm_started",
                    value=True,
                    agent_id=AgentId.AGENT_QUEST_EVENT,
                    task_id="t_1",
                    reason="Trigger storm flag",
                )
            ],
            generation_intent="Set storm flag.",
        )
        self.assertFalse(bnd.is_effective_noop())

    def test_candidate_projection_updates_state_stage_and_hash_without_mutating_s1(self):
        """Closes Audit P2-003 and verifies S1 immutability."""
        s1_hash_before = self.s1.state_hash
        bnd = ContentUpdateBundle.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/15_repaired_content_update_bundle.json").read_text(encoding="utf-8"))
        )
        cand, errs = apply_bundle_to_candidate(self.s1, bnd)
        self.assertEqual(errs, [])
        self.assertEqual(cand["state_stage"], StateStage.CANDIDATE_UNCOMMITTED.value)
        self.assertNotEqual(cand["state_hash"], s1_hash_before)
        self.assertEqual(self.s1.state_hash, s1_hash_before)


if __name__ == "__main__":
    unittest.main()
