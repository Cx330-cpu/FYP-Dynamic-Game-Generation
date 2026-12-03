"""Contract tests (AT-CON-001): migrated Task 3.10 cases plus positive/negative coverage of the production models."""
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.contracts import CONTRACT_REGISTRY, CONTRACT_VERSION, compute_world_state_hash
from app.contracts.common import ConditionPrimitive, RepairActionType, RepairGranularity, ValidationMode
from app.contracts.coordination import ContentOperation, ContentUpdateBundle
from app.contracts.validation_repair import RepairAction, RepairActionProvenance, ValidationCheckSummary
from app.core.version import SUPPORTED_CONTRACT_VERSIONS
from app.contracts.world import (
    DialogueEntity,
    EncounterEntity,
    ItemEntity,
    NpcEntity,
    PlayerObservation,
    QuestEntity,
    RegionEntity,
    WorldContext,
    WorldEventEntity,
    WorldSnapshot,
)

from .conftest import TASK310_DIR, load_fixture, op

EXPECTED_CONTRACTS = {
    "WorldSnapshot", "EngineCapabilities", "PlayerObservation", "WorldContext", "ContentDependencyGraph",
    "ImpactAnalysis", "TaskPlan", "AgentOutput", "ContentOperation", "RuntimeAdjustment", "ContentUpdateBundle",
    "ValidationReport", "ConflictRecord", "RepairScope", "RepairPlan", "RepairPatch", "ExecutionTrace",
    "ExperimentConfig", "ExperimentRunRecord", "EvaluationAnnotation", "EvaluationResult", "MetricResult",
}


def test_registry_has_all_22_contracts_at_v121():
    assert CONTRACT_VERSION == "1.2.1"
    assert SUPPORTED_CONTRACT_VERSIONS == ("1.2.0", "1.2.1")
    assert set(CONTRACT_REGISTRY) == EXPECTED_CONTRACTS


# --- migrated from Task 3.10 tests/test_contracts.py ---

def test_p1_010_real_llm_semantic_and_field_level_enums():
    assert "REAL_LLM_SEMANTIC" in [m.value for m in ValidationMode]
    assert "FIELD_LEVEL" in [g.value for g in RepairGranularity]
    chk = ValidationCheckSummary(layer="LAYER_B_SEMANTIC", check_name="llm_critic", passed=True, mode=ValidationMode.REAL_LLM_SEMANTIC)
    assert chk.mode == ValidationMode.REAL_LLM_SEMANTIC


def test_p1_010_probe02_add_operation_rejects_null_new_operation():
    with pytest.raises(ValidationError):
        RepairAction(
            repair_action_id="ra_bad",
            action_type=RepairActionType.ADD_OPERATION,
            target_entity_id="quest_x",
            resolves_conflicts=["CONF-001"],
            new_operation=None,
            provenance=RepairActionProvenance(repair_task_id="rt_1", executing_agent="agent_quest_event", rationale="Missing new_operation must fail."),
        )


def test_cross_language_numeric_hash_vector():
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
    assert compute_world_state_hash(w_py) == compute_world_state_hash(w_gd)


def test_unknown_field_rejected_by_strict_world_context():
    ctx_raw = load_fixture("world_context.json")
    ctx_raw["unexpected_extra_field"] = True
    with pytest.raises(ValidationError):
        WorldContext.model_validate(ctx_raw)


# --- valid fixtures ---

@pytest.mark.parametrize(
    "fixture,model",
    [
        ("s0_world_snapshot.json", WorldSnapshot),
        ("s1_world_snapshot.json", WorldSnapshot),
        ("expected_candidate_world.json", WorldSnapshot),
        ("failure_s1_world_snapshot.json", WorldSnapshot),
        ("world_context.json", WorldContext),
        ("player_observation.json", PlayerObservation),
        ("repaired_content_update_bundle.json", ContentUpdateBundle),
        ("aggregated_candidate_bundle.json", ContentUpdateBundle),
        ("failure_illegal_bundle.json", ContentUpdateBundle),
    ],
)
def test_valid_fixtures_validate(fixture, model):
    obj = model.model_validate(load_fixture(fixture))
    assert obj.model_dump(mode="json", by_alias=True, exclude_unset=True) == load_fixture(fixture)


@pytest.mark.parametrize(
    "domain,model",
    [
        ("regions", RegionEntity),
        ("npcs", NpcEntity),
        ("items", ItemEntity),
        ("dialogues", DialogueEntity),
        ("quests", QuestEntity),
        ("encounters", EncounterEntity),
        ("world_events", WorldEventEntity),
    ],
)
def test_seven_domain_entities_validate_and_reject_unknown_fields(s1_raw, domain, model):
    entities = s1_raw["content_definitions"][domain]
    assert entities, f"fixture has no {domain}"
    for raw in entities.values():
        model.model_validate(raw)
        with pytest.raises(ValidationError):
            model.model_validate({**raw, "unknown_property": True})


# --- negative cases ---

def test_world_snapshot_missing_required_field_rejected(s1_raw):
    del s1_raw["runtime_state"]["player_state"]
    with pytest.raises(ValidationError) as exc:
        WorldSnapshot.model_validate(s1_raw)
    assert any(e["loc"][:2] == ("runtime_state", "player_state") and e["type"] == "missing" for e in exc.value.errors())


def test_invalid_enum_rejected(s1_raw):
    s1_raw["state_stage"] = "S3_IMAGINARY"
    with pytest.raises(ValidationError):
        WorldSnapshot.model_validate(s1_raw)
    with pytest.raises(ValidationError):
        ContentOperation.model_validate(op("op_1", "explode", "regions", "reg_hub_oakwatch", {"name": "x"}))
    with pytest.raises(ValidationError):
        ContentOperation.model_validate(op("op_1", "update", "spaceships", "x", {"name": "x"}))


def test_invalid_type_rejected(s1_raw):
    s1_raw["content_definitions"]["regions"]["reg_hub_oakwatch"]["grid_size"]["width"] = "very wide"
    with pytest.raises(ValidationError):
        WorldSnapshot.model_validate(s1_raw)


def test_bad_hash_format_rejected(s1_raw):
    s1_raw["state_hash"] = "md5:abc"
    with pytest.raises(ValidationError):
        WorldSnapshot.model_validate(s1_raw)


def test_create_and_update_require_patch_and_provenance():
    with pytest.raises(ValidationError):
        ContentOperation.model_validate(op("op_1", "update", "regions", "reg_x", {}))
    raw = op("op_1", "update", "regions", "reg_x", {"name": "y"})
    del raw["agent_id"]
    with pytest.raises(ValidationError):
        ContentOperation.model_validate(raw)


def test_condition_primitive_requires_predicate_arguments():
    with pytest.raises(ValidationError):
        ConditionPrimitive.model_validate({"predicate": "has_item"})
    ConditionPrimitive.model_validate({"predicate": "has_item", "item_id": "item_x"})


def test_contract_version_field_is_a_plain_string():
    """v1.2.0 models default contract_version to "1.2.0" but do not restrict it; the PatchProcessor enforces it."""
    raw = load_fixture("s1_world_snapshot.json")
    raw["contract_version"] = "1.1.0"
    assert WorldSnapshot.model_validate(raw).contract_version == "1.1.0"


def test_strict_model_is_extra_forbid_but_lax_typed(s1_raw):
    """Documents the unchanged v1.2.0 behaviour: unknown keys fail, coercible scalars are coerced (lax mode)."""
    s1_raw["runtime_state"]["player_state"]["gold"] = "45"
    snap = WorldSnapshot.model_validate(s1_raw)
    assert snap.runtime_state.player_state.gold == 45
    s1_raw["runtime_state"]["player_state"]["unknown"] = 1
    with pytest.raises(ValidationError):
        WorldSnapshot.model_validate(s1_raw)


# --- historical sample compatibility (reads the frozen docs tree when present) ---

HISTORICAL_EXAMPLES = {
    "end_to_end_success/01_s0_world_snapshot.json": "WorldSnapshot",
    "end_to_end_success/02_player_observation.json": "PlayerObservation",
    "end_to_end_success/03_s1_world_snapshot.json": "WorldSnapshot",
    "end_to_end_success/04_world_context.json": "WorldContext",
    "end_to_end_success/05_content_dependency_graph.json": "ContentDependencyGraph",
    "end_to_end_success/06_impact_analysis.json": "ImpactAnalysis",
    "end_to_end_success/07_task_plan.json": "TaskPlan",
    "end_to_end_success/08_agent_outputs.json": ("agent_outputs", "AgentOutput"),
    "end_to_end_success/09_aggregated_candidate_bundle.json": "ContentUpdateBundle",
    "end_to_end_success/10_validation_report_initial.json": "ValidationReport",
    "end_to_end_success/11_conflict_records.json": ("conflicts", "ConflictRecord"),
    "end_to_end_success/12_repair_scope.json": "RepairScope",
    "end_to_end_success/13_repair_plan.json": "RepairPlan",
    "end_to_end_success/14_repair_patch.json": "RepairPatch",
    "end_to_end_success/15_repaired_content_update_bundle.json": "ContentUpdateBundle",
    "end_to_end_success/16_repaired_candidate_world.json": "WorldSnapshot",
    "end_to_end_success/17_expected_s2_world_snapshot.json": "WorldSnapshot",
    "end_to_end_success/18_execution_trace.json": "ExecutionTrace",
    "end_to_end_success/19_experiment_run_record.json": "ExperimentRunRecord",
    "end_to_end_success/20_evaluation_result.json": "EvaluationResult",
    "repair_failure_rejection/01_s1_authoritative_world.json": "WorldSnapshot",
    "repair_failure_rejection/02_illegal_candidate_bundle.json": "ContentUpdateBundle",
    "repair_failure_rejection/03_validation_report.json": "ValidationReport",
    "repair_failure_rejection/04_evasion_repair_patch.json": "RepairPatch",
    "repair_failure_rejection/06_execution_trace.json": "ExecutionTrace",
    "repair_failure_rejection/07_evaluation_result.json": "EvaluationResult",
    "repair_failure_rejection/08_s1_preserved_after_rejection.json": "WorldSnapshot",
}


@pytest.mark.skipif(not TASK310_DIR.is_dir(), reason="docs/Task_3.10_Unified_Architecture not present")
@pytest.mark.parametrize("rel_path,target", sorted(HISTORICAL_EXAMPLES.items()))
def test_historical_examples_validate_against_production_models(rel_path, target):
    data = json.loads((TASK310_DIR / "examples" / rel_path).read_text(encoding="utf-8"))
    if isinstance(target, tuple):
        key, name = target
        assert data[key], f"{rel_path} has an empty '{key}' list"
        for item in data[key]:
            CONTRACT_REGISTRY[name].model_validate(item)
    else:
        CONTRACT_REGISTRY[target].model_validate(data)


@pytest.mark.skipif(not TASK310_DIR.is_dir(), reason="docs/Task_3.10_Unified_Architecture not present")
def test_migrated_worlds_validate_and_hash():
    worlds = sorted((TASK310_DIR / "migration" / "migrated_datasets" / "worlds").glob("*.json"))
    assert len(worlds) == 3
    for path in worlds:
        data = json.loads(path.read_text(encoding="utf-8"))
        WorldSnapshot.model_validate(data)
        assert compute_world_state_hash(data) == data["state_hash"]
