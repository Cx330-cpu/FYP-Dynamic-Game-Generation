"""tests/test_scheduler_contracts.py — Tests mandatory DAG entry validation, cycle rejection,
parallel write-set conflict rejection, downstream blocking on failure, and bounded replanning."""
import json
import unittest
from pathlib import Path

from contracts.engine.scheduler import execute_task_plan_waves, validate_task_plan
from contracts.models.common import AgentId, DomainName
from contracts.models.coordination import AgentOutput, TaskDefinition, TaskPlan

ROOT = Path(__file__).resolve().parent.parent


class TestSchedulerContracts(unittest.TestCase):
    def setUp(self):
        self.valid_plan = TaskPlan.model_validate(
            json.loads((ROOT / "examples/end_to_end_success/07_task_plan.json").read_text(encoding="utf-8"))
        )

    def test_valid_dag_executes_in_expected_waves(self):
        def fake_exec(task: TaskDefinition, upstream: dict) -> AgentOutput:
            return AgentOutput(task_id=task.task_id, agent_id=task.agent_id, summary="ok")

        ok, errs, outputs, waves = execute_task_plan_waves(self.valid_plan, fake_exec)
        self.assertTrue(ok)
        self.assertEqual(errs, [])
        self.assertEqual(waves, [["t_01", "t_02"], ["t_03"]])
        self.assertEqual(set(outputs.keys()), {"t_01", "t_02", "t_03"})

    def test_cyclic_dag_rejected_at_scheduler_entry(self):
        """Closes Task 3.7 Issue #1: Scheduler MUST reject cyclic DAG at entry."""
        bad_plan = TaskPlan(
            plan_id="plan_cyc",
            request_id="req_cyc",
            base_world_version=self.valid_plan.base_world_version,
            base_state_hash=self.valid_plan.base_state_hash,
            tasks=[
                TaskDefinition(task_id="t_1", agent_id=AgentId.AGENT_WORLD_COMBAT, objective="A", depends_on=["t_2"], allowed_domains=[DomainName.REGIONS]),
                TaskDefinition(task_id="t_2", agent_id=AgentId.AGENT_QUEST_EVENT, objective="B", depends_on=["t_1"], allowed_domains=[DomainName.QUESTS]),
            ],
        )
        ok, errs, _, _ = execute_task_plan_waves(bad_plan, lambda t, u: AgentOutput(task_id=t.task_id, agent_id=t.agent_id, summary="ok"))
        self.assertFalse(ok)
        self.assertTrue(any("CYCLIC_TASK_DAG" in e for e in errs))

    def test_parallel_write_conflict_rejected(self):
        bad_plan = TaskPlan(
            plan_id="plan_pwc",
            request_id="req_pwc",
            base_world_version=self.valid_plan.base_world_version,
            base_state_hash=self.valid_plan.base_state_hash,
            tasks=[
                TaskDefinition(task_id="t_1", agent_id=AgentId.AGENT_WORLD_COMBAT, objective="A", write_set=["regions.reg_hub_oakwatch"], allowed_domains=[DomainName.REGIONS]),
                TaskDefinition(task_id="t_2", agent_id=AgentId.AGENT_NPC_NARRATIVE, objective="B", write_set=["regions.reg_hub_oakwatch"], allowed_domains=[DomainName.NPCS]),
            ],
        )
        ok, errs = validate_task_plan(bad_plan)
        self.assertFalse(ok)
        self.assertTrue(any("PARALLEL_WRITE_CONFLICT" in e for e in errs))

    def test_failed_upstream_blocks_downstream(self):
        def failing_exec(task: TaskDefinition, upstream: dict) -> AgentOutput:
            if task.task_id == "t_01":
                return AgentOutput(task_id=task.task_id, agent_id=task.agent_id, status="failed", summary="fail")
            return AgentOutput(task_id=task.task_id, agent_id=task.agent_id, summary="ok")

        ok, errs, outputs, _ = execute_task_plan_waves(self.valid_plan, failing_exec)
        self.assertFalse(ok)
        self.assertNotIn("t_03", outputs)
        self.assertTrue(any("DOWNSTREAM_BLOCKED" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
