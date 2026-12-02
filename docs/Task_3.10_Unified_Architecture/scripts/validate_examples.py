#!/usr/bin/env python3
"""scripts/validate_examples.py — Validates all 20 E2E success artifacts and 8 failure artifacts via Pydantic v2."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.models import (
    AgentOutput,
    ConflictRecord,
    ContentDependencyGraph,
    ContentUpdateBundle,
    EvaluationResult,
    ExecutionTrace,
    ExperimentRunRecord,
    ImpactAnalysis,
    PlayerObservation,
    RepairPatch,
    RepairPlan,
    RepairScope,
    TaskPlan,
    ValidationReport,
    WorldContext,
    WorldSnapshot,
)


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    e2e = ROOT / "examples" / "end_to_end_success"
    fail = ROOT / "examples" / "repair_failure_rejection"
    checks = [
        (e2e / "01_s0_world_snapshot.json", WorldSnapshot),
        (e2e / "02_player_observation.json", PlayerObservation),
        (e2e / "03_s1_world_snapshot.json", WorldSnapshot),
        (e2e / "04_world_context.json", WorldContext),
        (e2e / "05_content_dependency_graph.json", ContentDependencyGraph),
        (e2e / "06_impact_analysis.json", ImpactAnalysis),
        (e2e / "07_task_plan.json", TaskPlan),
        (e2e / "09_aggregated_candidate_bundle.json", ContentUpdateBundle),
        (e2e / "10_validation_report_initial.json", ValidationReport),
        (e2e / "12_repair_scope.json", RepairScope),
        (e2e / "13_repair_plan.json", RepairPlan),
        (e2e / "14_repair_patch.json", RepairPatch),
        (e2e / "15_repaired_content_update_bundle.json", ContentUpdateBundle),
        (e2e / "16_repaired_candidate_world.json", WorldSnapshot),
        (e2e / "17_expected_s2_world_snapshot.json", WorldSnapshot),
        (e2e / "18_execution_trace.json", ExecutionTrace),
        (e2e / "19_experiment_run_record.json", ExperimentRunRecord),
        (e2e / "20_evaluation_result.json", EvaluationResult),
        (fail / "01_s1_authoritative_world.json", WorldSnapshot),
        (fail / "02_illegal_candidate_bundle.json", ContentUpdateBundle),
        (fail / "03_validation_report.json", ValidationReport),
        (fail / "04_evasion_repair_patch.json", RepairPatch),
        (fail / "06_execution_trace.json", ExecutionTrace),
        (fail / "07_evaluation_result.json", EvaluationResult),
        (fail / "08_s1_preserved_after_rejection.json", WorldSnapshot),
    ]
    errors = []
    passed = 0
    for path, model_cls in checks:
        try:
            model_cls.model_validate(_load(path))
            passed += 1
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")

    # List wrappers
    for item in _load(e2e / "08_agent_outputs.json")["agent_outputs"]:
        AgentOutput.model_validate(item)
    passed += 1
    for item in _load(e2e / "11_conflict_records.json")["conflicts"]:
        ConflictRecord.model_validate(item)
    passed += 1

    if errors:
        print(f"FAIL validate_examples: {len(errors)} errors")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"PASS validate_examples: {passed}/{passed} example artifacts validated against Pydantic v2 models")
    return 0


if __name__ == "__main__":
    sys.exit(main())
