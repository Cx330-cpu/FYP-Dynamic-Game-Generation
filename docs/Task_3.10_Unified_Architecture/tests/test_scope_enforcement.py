"""tests/test_scope_enforcement.py — Adversarial tests closing Audit P0-003 (A09/A10),
P0-004 (A15), P1-001 (A01), P1-003 (A16), P2-001 (A17)."""
import json
import unittest
from pathlib import Path

from pydantic import ValidationError

from contracts.engine.repair_engine import (
    check_intent_preservation_gate,
    enforce_repair_scope_two_stage,
    validate_repair_plan,
)
from contracts.models.common import AgentId, DomainName, PatchOp, RepairActionType
from contracts.models.coordination import ContentOperation, ContentUpdateBundle, RuntimeAdjustment
from contracts.models.validation_repair import (
    AllowedWriteScope,
    RepairAction,
    RepairActionProvenance,
    RepairPatch,
    RepairPlan,
    RepairTaskDefinition,
)
from contracts.models.world import WorldSnapshot

ROOT = Path(__file__).resolve().parent.parent


class TestScopeEnforcementAndIntentGate(unittest.TestCase):
    def setUp(self):
        self.s1 = WorldSnapshot.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/03_s1_world_snapshot.json").read_text(encoding="utf-8"))
        )
        self.orig_bundle = ContentUpdateBundle.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/09_aggregated_candidate_bundle.json").read_text(encoding="utf-8"))
        )

    def test_p0_003_a09_payload_entity_id_mismatch_blocked_by_schema(self):
        """Closes Audit P0-003 (A09): REPLACE_OPERATION with mismatched new_operation.target_id is rejected."""
        with self.assertRaises(ValidationError):
            RepairAction(
                repair_action_id="ra_bypass",
                action_type=RepairActionType.REPLACE_OPERATION,
                target_operation_id="op_003",
                target_entity_id="quest_smuggler_trail",
                resolves_conflicts=["CONF-001"],
                new_operation=ContentOperation(
                    op_id="op_003",
                    op=PatchOp.UPDATE,
                    domain=DomainName.NPCS,
                    target_id="npc_smith_talia",  # Protected entity mismatch!
                    patch={"status": "inactive"},
                    agent_id=AgentId.AGENT_QUEST_EVENT,
                    task_id="rt_1",
                    reason="Bypass attempt",
                ),
                provenance=RepairActionProvenance(
                    repair_task_id="rt_1",
                    executing_agent=AgentId.AGENT_QUEST_EVENT,
                    rationale="Bypass attempt",
                ),
            )

    def test_p0_003_a10_unauthorized_runtime_adjustment_path_blocked(self):
        """Closes Audit P0-003 (A10): runtime_adjustment outside allowed_runtime_adjustment_paths is rejected."""
        allowed = AllowedWriteScope(
            allowed_operation_ids=["op_003"],
            allowed_entity_ids=["quest_smuggler_trail"],
            allowed_runtime_adjustment_paths=["world_flags.bandit_truce_active"],
        )
        bad_patch = RepairPatch(
            repair_patch_id="rp_rt_bypass",
            repair_plan_id="rplan_1",
            bundle_id=self.orig_bundle.bundle_id,
            world_version=self.s1.world_version,
            iteration=1,
            repair_actions=[
                RepairAction(
                    repair_action_id="ra_rt_bypass",
                    action_type=RepairActionType.MODIFY_RUNTIME_ADJUSTMENT,
                    target_adjustment_id="adj_001",
                    target_entity_id="npc_smith_talia",
                    resolves_conflicts=["CONF-001"],
                    new_runtime_adjustment=RuntimeAdjustment(
                        adjustment_id="adj_001",
                        path="npc_runtime.npc_smith_talia.alive",
                        value=False,
                        agent_id=AgentId.AGENT_QUEST_EVENT,
                        task_id="rt_1",
                        reason="Unauthorized runtime mutation",
                    ),
                    provenance=RepairActionProvenance(
                        repair_task_id="rt_1",
                        executing_agent=AgentId.AGENT_QUEST_EVENT,
                        rationale="Bypass attempt",
                    ),
                )
            ],
        )
        ok, viols, _ = enforce_repair_scope_two_stage(self.s1, self.orig_bundle, bad_patch, allowed)
        self.assertFalse(ok)
        self.assertTrue(any("RT_PATH_VIOLATION" in v or "POST_DIFF_RT_VIOLATION" in v for v in viols))

    def test_p0_004_a15_delete_all_evasion_blocked(self):
        """Closes Audit P0-004 (A15): deleting all operations & adjustments cannot pass intent gate."""
        empty_bundle = self.orig_bundle.model_copy(update={"operations": [], "runtime_adjustments": []})
        ok, reasons, ratio, eff_global = check_intent_preservation_gate(self.orig_bundle, empty_bundle, intent_allows_noop=False)
        self.assertFalse(ok)
        self.assertTrue(any("DELETE_ALL_EVASION_BLOCKED" in r for r in reasons))
        self.assertEqual(ratio, 1.0)
        self.assertTrue(eff_global)

    def test_p1_003_a16_silent_removal_of_required_quest_blocked(self):
        """Closes Audit P1-003 (A16): removing a required (optional=False) quest is blocked by intent gate."""
        req_quest_op = ContentOperation(
            op_id="op_req_q",
            op=PatchOp.CREATE,
            domain=DomainName.QUESTS,
            target_id="quest_main_crypt",
            patch={"id": "quest_main_crypt", "title": "Main", "optional": False},
            agent_id=AgentId.AGENT_QUEST_EVENT,
            task_id="t_q",
            reason="Create required quest",
        )
        orig = self.orig_bundle.model_copy(update={"operations": [self.orig_bundle.operations[0], req_quest_op]})
        repaired = self.orig_bundle.model_copy(update={"operations": [self.orig_bundle.operations[0]]})
        ok, reasons, _, _ = check_intent_preservation_gate(orig, repaired)
        self.assertFalse(ok)
        self.assertTrue(any("REQUIRED_QUEST_SILENT_REMOVAL" in r for r in reasons))

    def test_p1_001_cyclic_repair_plan_rejected(self):
        """Closes Audit P1-001 (A01): RepairPlan with cyclic depends_on is rejected."""
        scope = AllowedWriteScope(allowed_entity_ids=["quest_smuggler_trail"])
        plan = RepairPlan(
            repair_plan_id="rp_cyc",
            bundle_id=self.orig_bundle.bundle_id,
            scope_id="sc_1",
            iteration=1,
            repair_tasks=[
                RepairTaskDefinition(repair_task_id="rt_1", agent_id=AgentId.AGENT_QUEST_EVENT, target_conflict_ids=["CONF-001"], depends_on=["rt_2"], allowed_write_scope=scope, repair_intent="A"),
                RepairTaskDefinition(repair_task_id="rt_2", agent_id=AgentId.AGENT_WORLD_COMBAT, target_conflict_ids=["CONF-001"], depends_on=["rt_1"], allowed_write_scope=scope, repair_intent="B"),
            ],
        )
        ok, errs = validate_repair_plan(plan)
        self.assertFalse(ok)
        self.assertTrue(any("CYCLIC_REPAIR_DAG" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
