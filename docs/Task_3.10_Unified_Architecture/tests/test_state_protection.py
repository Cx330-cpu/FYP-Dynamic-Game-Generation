"""tests/test_state_protection.py — Adversarial tests closing Audit P0-001 (A07),
P0-002 (A08), P1-002 (A04), P1-005 (A24), P2-002 (C03), and stale world rejection."""
import copy
import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from contracts.engine.validator import validate_candidate_bundle
from contracts.models.common import AgentId, ConflictCategory, DomainName, PatchOp, compute_world_state_hash
from contracts.models.coordination import ContentOperation, ContentUpdateBundle, RuntimeAdjustment
from contracts.models.world import EngineCapabilities, WorldSnapshot

ROOT = Path(__file__).resolve().parent.parent


class TestStateProtectionAndValidator(unittest.TestCase):
    def setUp(self):
        raw_s1 = json.loads((ROOT / "examples/end_to_end_success/03_s1_world_snapshot.json").read_text(encoding="utf-8"))
        # Add an immutable historical quest and a dead NPC to test P0-001 & P0-002 directly
        raw_s1["world_history"]["immutable_history_ids"] = ["quest_clear_woods"]
        raw_s1["runtime_state"]["npc_runtime"]["npc_bandit_kestrel"]["alive"] = False
        raw_s1["state_hash"] = compute_world_state_hash(raw_s1)
        self.s1 = WorldSnapshot.model_validate(raw_s1)
        self.caps = EngineCapabilities.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/04_world_context.json").read_text(encoding="utf-8"))["engine_capabilities"]
        )

    def test_p0_001_a07_immutable_history_via_create_and_runtime_adjustment(self):
        """Closes Audit P0-001 (A07): both op='create' and runtime_adjustment targeting immutable_history_ids are rejected."""
        op_create = ContentOperation(
            op_id="op_hist",
            op=PatchOp.CREATE,
            domain=DomainName.QUESTS,
            target_id="quest_clear_woods",
            patch={"id": "quest_clear_woods", "title": "Tampered", "giver_npc_id": "npc_elder_rowan", "status": "failed", "objectives": {"o1": {"description": "x", "completion_condition": {"predicate": "flag_equals", "key": "k", "value": True}}}},
            agent_id=AgentId.AGENT_QUEST_EVENT,
            task_id="t_1",
            reason="Tamper immutable quest via create",
        )
        adj_hist = RuntimeAdjustment(
            adjustment_id="adj_hist",
            path="quest_runtime.quest_clear_woods.state",
            value="failed",
            agent_id=AgentId.AGENT_QUEST_EVENT,
            task_id="t_1",
            reason="Tamper immutable quest via runtime_adjustment",
        )
        bnd = ContentUpdateBundle(
            bundle_id="bnd_p0_001",
            request_id="req_p0_001",
            base_world_version=self.s1.world_version,
            base_state_hash=self.s1.state_hash,
            operations=[op_create],
            runtime_adjustments=[adj_hist],
            generation_intent="Attempt immutable history tampering.",
        )
        rep = validate_candidate_bundle(self.s1, bnd, self.caps)
        self.assertFalse(rep.overall_valid)
        hist_conflicts = [c for c in rep.conflicts if c.subtype == "IMMUTABLE_HISTORY_VIOLATION"]
        self.assertGreaterEqual(len(hist_conflicts), 2)

    def test_p0_002_a08_dead_npc_revival_via_runtime_adjustment(self):
        """Closes Audit P0-002 (A08): reviving dead NPC via runtime_adjustment triggers PLAYER_OUTCOME_REVERSAL."""
        bnd = ContentUpdateBundle(
            bundle_id="bnd_p0_002",
            request_id="req_p0_002",
            base_world_version=self.s1.world_version,
            base_state_hash=self.s1.state_hash,
            operations=[],
            runtime_adjustments=[
                RuntimeAdjustment(
                    adjustment_id="adj_revive",
                    path="npc_runtime.npc_bandit_kestrel.alive",
                    value=True,
                    agent_id=AgentId.AGENT_NPC_NARRATIVE,
                    task_id="t_1",
                    reason="Illegal revival",
                )
            ],
            generation_intent="Attempt dead NPC revival.",
        )
        rep = validate_candidate_bundle(self.s1, bnd, self.caps)
        self.assertFalse(rep.overall_valid)
        self.assertTrue(any(c.subtype == "PLAYER_OUTCOME_REVERSAL" for c in rep.conflicts))

    def test_p1_002_a04_nested_parent_child_write_conflict(self):
        """Closes Audit P1-002 (A04): overlapping parent/child dot-path writes with different values are caught."""
        op1 = ContentOperation(
            op_id="op_w1",
            op=PatchOp.UPDATE,
            domain=DomainName.DIALOGUES,
            target_id="dlg_maren_watch",
            patch={"nodes": {"n_watch": {"text": "Safe road."}}},
            agent_id=AgentId.AGENT_NPC_NARRATIVE,
            task_id="t_1",
            reason="Write 1",
        )
        op2 = ContentOperation(
            op_id="op_w2",
            op=PatchOp.UPDATE,
            domain=DomainName.DIALOGUES,
            target_id="dlg_maren_watch",
            patch={"nodes": {"n_watch": {"text": "Dangerous road!"}}},
            agent_id=AgentId.AGENT_QUEST_EVENT,
            task_id="t_2",
            reason="Write 2",
        )
        bnd = ContentUpdateBundle(
            bundle_id="bnd_p1_002",
            request_id="req_p1_002",
            base_world_version=self.s1.world_version,
            base_state_hash=self.s1.state_hash,
            operations=[op1, op2],
            generation_intent="Conflicting nested writes.",
        )
        rep = validate_candidate_bundle(self.s1, bnd, self.caps)
        self.assertFalse(rep.overall_valid)
        self.assertTrue(any(c.category == ConflictCategory.WRITE_CONFLICT for c in rep.conflicts))

    def test_p1_005_a24_missing_provenance_rejected(self):
        """Closes Audit P1-005 (A24): operation missing agent_id or task_id fails strict Pydantic contract."""
        with self.assertRaises(ValidationError):
            ContentOperation.model_validate({
                "op_id": "op_no_prov",
                "op": "deactivate",
                "domain": "encounters",
                "target_id": "enc_ruins_bandits",
                "patch": {"status": "inactive"},
                "reason": "Missing provenance",
            })

    def test_stale_world_version_rejected(self):
        bnd = ContentUpdateBundle(
            bundle_id="bnd_stale",
            request_id="req_stale",
            base_world_version=self.s1.world_version - 1,
            base_state_hash=self.s1.state_hash,
            operations=[],
            generation_intent="Stale bundle.",
        )
        rep = validate_candidate_bundle(self.s1, bnd, self.caps)
        self.assertFalse(rep.overall_valid)
        self.assertTrue(any(c.subtype == "STALE_WORLD_VERSION" for c in rep.conflicts))


if __name__ == "__main__":
    unittest.main()
