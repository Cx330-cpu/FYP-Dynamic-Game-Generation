"""tests/test_dependency_graph.py — Tests content dependency cycles vs task DAG acyclicity and lock-key BFS."""
import json
import unittest
from pathlib import Path

from contracts.engine.validator import validate_candidate_bundle
from contracts.models.common import AgentId, ConflictCategory, DomainName, PatchOp
from contracts.models.coordination import ContentDependencyGraph, ContentOperation, ContentUpdateBundle
from contracts.models.world import EngineCapabilities, WorldSnapshot

ROOT = Path(__file__).resolve().parent.parent


class TestDependencyGraphAndFunctionalReachability(unittest.TestCase):
    def setUp(self):
        self.s1 = WorldSnapshot.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/03_s1_world_snapshot.json").read_text(encoding="utf-8"))
        )
        self.caps = EngineCapabilities.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/04_world_context.json").read_text(encoding="utf-8"))["engine_capabilities"]
        )

    def test_legal_content_cycle_accepted_in_dependency_graph(self):
        dg = ContentDependencyGraph.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/05_content_dependency_graph.json").read_text(encoding="utf-8"))
        )
        self.assertTrue(len(dg.legal_cycles_detected) >= 1)

    def test_p0_005_key_behind_locked_door_deadlock_detected(self):
        """Closes Audit P0-005 (A30): lock_item_id placed behind locked door is caught as BLOCKING FUNCTIONAL."""
        op_lock = ContentOperation(
            op_id="op_lock",
            op=PatchOp.UPDATE,
            domain=DomainName.REGIONS,
            target_id="reg_whispering_ruins",
            patch={"exits": {"exit_north_crypt": {"locked": True, "lock_item_id": "item_crypt_key"}}},
            agent_id=AgentId.AGENT_WORLD_COMBAT,
            task_id="t_1",
            reason="Lock crypt door",
        )
        op_key = ContentOperation(
            op_id="op_key",
            op=PatchOp.CREATE,
            domain=DomainName.ITEMS,
            target_id="item_crypt_key",
            patch={
                "id": "item_crypt_key",
                "name": "Crypt Key",
                "item_type": "key",
                "archetype_prefab": "item_key_gold",
                "status": "active",
                "description": "Opens Sunken Crypt",
                "value_gold": 0,
                "stackable": False,
                "effects": [],
            },
            agent_id=AgentId.AGENT_WORLD_COMBAT,
            task_id="t_1",
            reason="Create key",
        )
        op_quest = ContentOperation(
            op_id="op_q",
            op=PatchOp.CREATE,
            domain=DomainName.QUESTS,
            target_id="quest_enter_crypt",
            patch={
                "id": "quest_enter_crypt",
                "title": "Enter Crypt",
                "giver_npc_id": "npc_elder_rowan",
                "status": "active",
                "optional": False,
                "description": "Enter Sunken Crypt",
                "objectives": {
                    "obj_1": {
                        "description": "Reach Sunken Crypt",
                        "completion_condition": {"predicate": "in_region", "region_id": "reg_sunken_crypt"},
                    }
                },
                "rewards": {"gold": 10, "items": []},
            },
            agent_id=AgentId.AGENT_QUEST_EVENT,
            task_id="t_2",
            reason="Require entering locked crypt",
        )
        bnd = ContentUpdateBundle(
            bundle_id="bnd_deadlock",
            request_id="req_deadlock",
            base_world_version=self.s1.world_version,
            base_state_hash=self.s1.state_hash,
            operations=[op_lock, op_key, op_quest],
            generation_intent="Lock crypt and require entering it without obtainable key.",
        )
        rep = validate_candidate_bundle(self.s1, bnd, self.caps)
        self.assertFalse(rep.overall_valid)
        self.assertTrue(any(c.category == ConflictCategory.FUNCTIONAL for c in rep.conflicts))


if __name__ == "__main__":
    unittest.main()
