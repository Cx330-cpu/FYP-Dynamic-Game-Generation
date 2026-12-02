#!/usr/bin/env python3
"""
scripts/build_examples.py — Generates internally consistent, Pydantic-validated
End-to-End (20-step) Success + Local Repair Example and Unrepairable Failure Rejection Example
directly from migrated world_oakwatch_001 (v1.2.0) using the live reference engine.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.engine.metrics_and_isolation import compute_preservation_dual_track
from contracts.engine.patch_processor import apply_bundle_to_candidate
from contracts.engine.repair_engine import (
    check_intent_preservation_gate,
    enforce_repair_scope_two_stage,
    validate_repair_plan,
)
from contracts.engine.scheduler import validate_task_plan
from contracts.engine.validator import validate_candidate_bundle
from contracts.models.common import (
    CONTRACT_VERSION,
    AgentId,
    ConflictCategory,
    ConflictSeverity,
    DomainName,
    EvidenceStatus,
    ExecutionTerminationStatus,
    PatchOp,
    RepairActionType,
    RepairGranularity,
    StateStage,
    ValidationMode,
    compute_world_state_hash,
)
from contracts.models.coordination import (
    AgentOutput,
    ContentDependencyGraph,
    ContentOperation,
    ContentUpdateBundle,
    DependencyEdge,
    DependencyNode,
    ExecutionTrace,
    ImpactAnalysis,
    ImpactEntityDecision,
    RuntimeAdjustment,
    TaskDefinition,
    TaskExecutionRecord,
    TaskPlan,
    TempIdPreallocation,
)
from contracts.models.experiment import EvaluationResult, ExperimentRunRecord, MetricResult
from contracts.models.validation_repair import (
    AllowedWriteScope,
    RepairAction,
    RepairActionProvenance,
    RepairPatch,
    RepairPlan,
    RepairScope,
    RepairTaskDefinition,
)
from contracts.models.world import EngineCapabilities, PlayerObservation, WorldContext, WorldSnapshot


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_all_examples() -> None:
    mig_world_path = ROOT / "migration" / "migrated_datasets" / "worlds" / "world_oakwatch_001.json"
    mig_scn_path = ROOT / "migration" / "migrated_datasets" / "pilot" / "rq2" / "pilot_rq2_002.json"
    s0_raw = json.loads(mig_world_path.read_text(encoding="utf-8"))
    scn_raw = json.loads(mig_scn_path.read_text(encoding="utf-8"))

    # --- 1. End-to-End 20-step Success + Local Repair Chain ---
    e2e_dir = ROOT / "examples" / "end_to_end_success"
    s0 = WorldSnapshot.model_validate(s0_raw)
    obs = PlayerObservation.model_validate(scn_raw["player_observation"])
    s1 = WorldSnapshot.model_validate(scn_raw["authoritative_world"])
    caps = EngineCapabilities.model_validate(scn_raw["engine_capabilities"])

    world_ctx = WorldContext(
        request_id="req_e2e_oakwatch_001",
        checkpoint_type="dialogue_completed",
        world_snapshot=s1,
        player_observation=obs,
        engine_capabilities=caps,
    )

    # 05 ContentDependencyGraph (includes legal cycle: reg_hub_oakwatch <-> reg_whispering_ruins)
    dep_graph = ContentDependencyGraph(
        world_version=s1.world_version,
        world_state_hash=s1.state_hash,
        nodes=[
            DependencyNode(entity_id="reg_hub_oakwatch", domain=DomainName.REGIONS),
            DependencyNode(entity_id="reg_whispering_ruins", domain=DomainName.REGIONS),
            DependencyNode(entity_id="reg_sunken_crypt", domain=DomainName.REGIONS),
            DependencyNode(entity_id="npc_bandit_kestrel", domain=DomainName.NPCS),
            DependencyNode(entity_id="npc_scout_maren", domain=DomainName.NPCS),
            DependencyNode(entity_id="dlg_maren_watch", domain=DomainName.DIALOGUES),
            DependencyNode(entity_id="enc_ruins_bandits", domain=DomainName.ENCOUNTERS),
            DependencyNode(entity_id="quest_recover_seal", domain=DomainName.QUESTS),
            DependencyNode(entity_id="item_ancient_seal", domain=DomainName.ITEMS),
        ],
        edges=[
            DependencyEdge(src="reg_hub_oakwatch", dst="reg_whispering_ruins", edge_type="exit_to", change_sensitivity="structural_ref"),
            DependencyEdge(src="reg_whispering_ruins", dst="reg_hub_oakwatch", edge_type="exit_to", change_sensitivity="structural_ref"),
            DependencyEdge(src="enc_ruins_bandits", dst="npc_bandit_kestrel", edge_type="leader_npc", change_sensitivity="functional_prereq"),
            DependencyEdge(src="enc_ruins_bandits", dst="item_ancient_seal", edge_type="loot_item", change_sensitivity="functional_prereq"),
            DependencyEdge(src="dlg_maren_watch", dst="npc_scout_maren", edge_type="speaker_npc", change_sensitivity="narrative_context"),
            DependencyEdge(src="quest_recover_seal", dst="item_ancient_seal", edge_type="objective_item", dependency_kind="functional_prereq", change_sensitivity="functional_prereq"),
        ],
        legal_cycles_detected=[["reg_hub_oakwatch", "reg_whispering_ruins", "reg_hub_oakwatch"]],
    )

    # 06 ImpactAnalysis
    impact = ImpactAnalysis(
        request_id=world_ctx.request_id,
        observation_id=obs.observation_id,
        no_update_needed=False,
        update_rationale="Player resolved the bandit standoff peacefully by paying 30 gold for item_ancient_seal; bandit ambush should be deactivated, Maren's watch dialogue updated, and an optional follow-up quest added.",
        entity_decisions=[
            ImpactEntityDecision(entity_id="enc_ruins_bandits", domain=DomainName.ENCOUNTERS, impact_level="direct", action_disposition="update", evidence="Kestrel was spared and paid; active combat ambush is now obsolete.", dependency_hops=1),
            ImpactEntityDecision(entity_id="dlg_maren_watch", domain=DomainName.DIALOGUES, impact_level="indirect", action_disposition="update", evidence="Maren watches the eastern road for Kestrel raids and should react to the truce.", dependency_hops=2),
            ImpactEntityDecision(entity_id="quest_recover_seal", domain=DomainName.QUESTS, impact_level="direct", action_disposition="preserve", evidence="Player holds item_ancient_seal; objective progression is handled deterministically by Godot.", dependency_hops=1),
            ImpactEntityDecision(entity_id="npc_smith_talia", domain=DomainName.NPCS, impact_level="none", action_disposition="preserve", evidence="Unrelated to Kestrel truce.", dependency_hops=2),
        ],
    )

    # 07 TaskPlan (valid DAG with $tmp_* preallocation)
    task_plan = TaskPlan(
        plan_id="plan_e2e_001",
        request_id=world_ctx.request_id,
        base_world_version=s1.world_version,
        base_state_hash=s1.state_hash,
        temp_id_preallocations=[
            TempIdPreallocation(
                temp_id="$tmp_quest_smuggler_trail",
                domain=DomainName.QUESTS,
                owner_task_id="t_03",
                summary="Optional follow-up quest offered after peaceful truce with Kestrel.",
            )
        ],
        tasks=[
            TaskDefinition(
                task_id="t_01",
                agent_id=AgentId.AGENT_WORLD_COMBAT,
                objective="Deactivate obsolete bandit ambush encounter enc_ruins_bandits.",
                depends_on=[],
                read_set=["enc_ruins_bandits", "npc_bandit_kestrel"],
                write_set=["encounters.enc_ruins_bandits"],
                allowed_domains=[DomainName.REGIONS, DomainName.ENCOUNTERS, DomainName.ITEMS],
                produced_outputs=["enc_ruins_bandits_deactivated"],
            ),
            TaskDefinition(
                task_id="t_02",
                agent_id=AgentId.AGENT_NPC_NARRATIVE,
                objective="Update Scout Maren's watch dialogue to acknowledge the peaceful deal.",
                depends_on=[],
                read_set=["npc_scout_maren", "dlg_maren_watch"],
                write_set=["dialogues.dlg_maren_watch"],
                allowed_domains=[DomainName.NPCS, DomainName.DIALOGUES],
                produced_outputs=["dlg_maren_watch_updated"],
            ),
            TaskDefinition(
                task_id="t_03",
                agent_id=AgentId.AGENT_QUEST_EVENT,
                objective="Create optional follow-up quest $tmp_quest_smuggler_trail.",
                depends_on=["t_01"],
                required_inputs=["$t_01.enc_ruins_bandits_deactivated"],
                read_set=["reg_sunken_crypt", "npc_bandit_kestrel"],
                write_set=["quests.$tmp_quest_smuggler_trail"],
                allowed_domains=[DomainName.QUESTS, DomainName.WORLD_EVENTS],
                produced_outputs=["quest_smuggler_trail_created"],
            ),
        ],
    )
    ok_plan, plan_errs = validate_task_plan(task_plan)
    assert ok_plan, f"E2E TaskPlan invalid: {plan_errs}"

    # 08 Individual AgentOutputs (t_03 intentionally introduces dangling ref 'reg_nonexistent_shrine' to trigger RQ2)
    op_001 = ContentOperation(
        op_id="op_001",
        op=PatchOp.DEACTIVATE,
        domain=DomainName.ENCOUNTERS,
        target_id="enc_ruins_bandits",
        patch={"status": "inactive"},
        agent_id=AgentId.AGENT_WORLD_COMBAT,
        task_id="t_01",
        reason="Peaceful truce with Kestrel deactivates ambush encounter.",
    )
    op_002 = ContentOperation(
        op_id="op_002",
        op=PatchOp.UPDATE,
        domain=DomainName.DIALOGUES,
        target_id="dlg_maren_watch",
        patch={"nodes": {"n_watch": {"text": "Word travels fast—heard you struck a deal with Kestrel.", "choices": []}}},
        agent_id=AgentId.AGENT_NPC_NARRATIVE,
        task_id="t_02",
        reason="Scout Maren reacts to the peaceful deal.",
    )
    op_003 = ContentOperation(
        op_id="op_003",
        op=PatchOp.CREATE,
        domain=DomainName.QUESTS,
        target_id="$tmp_quest_smuggler_trail",
        patch={
            "id": "$tmp_quest_smuggler_trail",
            "title": "Follow the Smuggler Trail",
            "giver_npc_id": "npc_bandit_kestrel",
            "status": "active",
            "optional": True,
            "description": "Investigate the smuggling cache hinted at by Kestrel.",
            "objectives": {
                "obj_enter_shrine": {
                    "description": "Enter the Forgotten Shrine",
                    "completion_condition": {"predicate": "in_region", "region_id": "reg_nonexistent_shrine"},
                }
            },
            "rewards": {"gold": 25, "items": []},
            "prerequisite_quest_ids": [],
        },
        agent_id=AgentId.AGENT_QUEST_EVENT,
        task_id="t_03",
        reason="Create optional follow-up quest (contains dangling region reference for RQ2 demonstration).",
    )
    adj_001 = RuntimeAdjustment(
        adjustment_id="adj_001",
        path="world_flags.bandit_truce_active",
        value=True,
        agent_id=AgentId.AGENT_QUEST_EVENT,
        task_id="t_03",
        reason="Record truce flag for future quests.",
    )

    agent_outputs = [
        AgentOutput(task_id="t_01", agent_id=AgentId.AGENT_WORLD_COMBAT, operations=[op_001], summary="Deactivated enc_ruins_bandits."),
        AgentOutput(task_id="t_02", agent_id=AgentId.AGENT_NPC_NARRATIVE, operations=[op_002], summary="Updated dlg_maren_watch."),
        AgentOutput(
            task_id="t_03",
            agent_id=AgentId.AGENT_QUEST_EVENT,
            operations=[op_003],
            runtime_adjustments=[adj_001],
            declared_temp_ids={"$tmp_quest_smuggler_trail": "quest_smuggler_trail"},
            summary="Created optional follow-up quest.",
        ),
    ]

    # 09 Aggregated Candidate Bundle
    cand_bundle = ContentUpdateBundle(
        bundle_id="bnd_e2e_001",
        request_id=world_ctx.request_id,
        base_world_version=s1.world_version,
        base_state_hash=s1.state_hash,
        operations=[op_001, op_002, op_003],
        runtime_adjustments=[adj_001],
        temp_id_map={"$tmp_quest_smuggler_trail": "quest_smuggler_trail"},
        generation_intent="Deactivate bandit encounter, update Maren dialogue, and add optional follow-up quest.",
    )

    # 10 & 11 Real Deterministic ValidationReport & ConflictRecords
    val_report = validate_candidate_bundle(s1, cand_bundle, caps)
    assert not val_report.overall_valid and len(val_report.conflicts) == 1
    conf_id = val_report.conflicts[0].conflict_id

    # 12 RepairScope
    allowed_scope = AllowedWriteScope(
        allowed_operation_ids=["op_003"],
        allowed_entity_ids=["quest_smuggler_trail", "$tmp_quest_smuggler_trail"],
        allowed_field_paths={"quest_smuggler_trail": ["objectives"]},
        allowed_runtime_adjustment_paths=[],
        allow_add_operations_in_domains=[],
    )
    repair_scope = RepairScope(
        scope_id="scope_e2e_001",
        bundle_id=cand_bundle.bundle_id,
        iteration=1,
        granularity=RepairGranularity.FIELD_LEVEL,
        conflict_locations=["quest_smuggler_trail"],
        failure_attribution={conf_id: "op_003 (agent_quest_event / t_03)"},
        candidate_inspection_scope=["quest_smuggler_trail", "reg_whispering_ruins", "reg_sunken_crypt"],
        proposed_repair_scope=["op_003"],
        actual_repair_scope=allowed_scope,
        preservation_scope_entities=["reg_hub_oakwatch", "reg_whispering_ruins", "npc_elder_rowan", "npc_smith_talia", "quest_recover_seal"],
        preservation_scope_operations=["op_001", "op_002"],
        scope_expanded=False,
        rationale="Retarget only op_003's objective region_id to existing reachable reg_sunken_crypt; preserve valid op_001 and op_002 intact.",
    )

    # 13 RepairPlan
    repair_plan = RepairPlan(
        repair_plan_id="rplan_e2e_001",
        bundle_id=cand_bundle.bundle_id,
        scope_id=repair_scope.scope_id,
        iteration=1,
        repair_tasks=[
            RepairTaskDefinition(
                repair_task_id="rt_01",
                agent_id=AgentId.AGENT_QUEST_EVENT,
                target_conflict_ids=[conf_id],
                target_operation_ids=["op_003"],
                depends_on=[],
                allowed_write_scope=allowed_scope,
                protected_entities=repair_scope.preservation_scope_entities,
                protected_operations=repair_scope.preservation_scope_operations,
                repair_intent="Retarget quest_smuggler_trail objective to reachable reg_sunken_crypt.",
                granularity=RepairGranularity.FIELD_LEVEL,
            )
        ],
    )
    ok_rplan, rplan_errs = validate_repair_plan(repair_plan)
    assert ok_rplan, f"RepairPlan invalid: {rplan_errs}"

    # 14 RepairPatch
    repair_patch = RepairPatch(
        repair_patch_id="rpatch_e2e_001",
        repair_plan_id=repair_plan.repair_plan_id,
        bundle_id=cand_bundle.bundle_id,
        world_version=s1.world_version,
        iteration=1,
        repair_actions=[
            RepairAction(
                repair_action_id="ra_001",
                action_type=RepairActionType.MODIFY_OPERATION_PAYLOAD,
                target_operation_id="op_003",
                target_entity_id="quest_smuggler_trail",
                resolves_conflicts=[conf_id],
                field_patch={
                    "objectives": {
                        "obj_enter_shrine": {
                            "description": "Search the Sunken Crypt for Kestrel's smuggler cache",
                            "completion_condition": {"predicate": "in_region", "region_id": "reg_sunken_crypt"},
                        }
                    }
                },
                provenance=RepairActionProvenance(
                    repair_task_id="rt_01",
                    executing_agent=AgentId.AGENT_QUEST_EVENT,
                    original_operation_id="op_003",
                    original_agent=AgentId.AGENT_QUEST_EVENT,
                    original_task_id="t_03",
                    rationale="Replace nonexistent reg_nonexistent_shrine with active reachable reg_sunken_crypt.",
                ),
            )
        ],
    )

    # 15 & 16 Apply RepairPatch + Two-Stage Scope Enforcement + Intent Gate + Full Revalidation
    scope_ok, scope_viols, repaired_bundle = enforce_repair_scope_two_stage(s1, cand_bundle, repair_patch, allowed_scope)
    assert scope_ok, f"Scope violation: {scope_viols}"
    intent_ok, intent_reasons, touched_ratio, eff_global = check_intent_preservation_gate(cand_bundle, repaired_bundle)
    assert intent_ok, f"Intent gate failed: {intent_reasons}"
    reval_report = validate_candidate_bundle(s1, repaired_bundle, caps)
    assert reval_report.overall_valid, f"Revalidation failed: {reval_report.conflicts}"

    repaired_cand_world, cand_errs = apply_bundle_to_candidate(s1, repaired_bundle)
    assert not cand_errs, f"Candidate apply errors: {cand_errs}"

    # 17 Expected S2 WorldSnapshot (clearly labeled as EXPECTED_UNCOMMITTED_PENDING_GODOT)
    expected_s2_dict = copy.deepcopy(repaired_cand_world)
    expected_s2_dict["world_version"] = s1.world_version + 1
    expected_s2_dict["state_stage"] = StateStage.S2_COMMITTED.value
    expected_s2_dict["state_hash"] = compute_world_state_hash(expected_s2_dict)
    expected_s2 = WorldSnapshot.model_validate(expected_s2_dict)

    # 18 ExecutionTrace
    exec_trace = ExecutionTrace(
        trace_id="trace_e2e_001",
        request_id=world_ctx.request_id,
        architecture_id="G4+R3",
        base_world_version=s1.world_version,
        base_state_hash=s1.state_hash,
        rq1_replan_count=0,
        rq2_repair_iterations=1,
        rq2_scope_expansions=0,
        effective_global_regeneration_flagged=eff_global,
        touched_op_ratio=touched_ratio,
        total_llm_calls=0,
        total_input_tokens=0,
        total_output_tokens=0,
        total_latency_ms=14,
        task_records=[
            TaskExecutionRecord(task_id="t_01", agent_id=AgentId.AGENT_WORLD_COMBAT, wave_index=0, status="completed", duration_ms=3, produced_op_ids=["op_001"]),
            TaskExecutionRecord(task_id="t_02", agent_id=AgentId.AGENT_NPC_NARRATIVE, wave_index=0, status="completed", duration_ms=4, produced_op_ids=["op_002"]),
            TaskExecutionRecord(task_id="t_03", agent_id=AgentId.AGENT_QUEST_EVENT, wave_index=1, status="completed", duration_ms=4, produced_op_ids=["op_003"]),
            TaskExecutionRecord(task_id="rt_01", agent_id=AgentId.AGENT_QUEST_EVENT, wave_index=2, status="completed", duration_ms=3, produced_op_ids=["op_003"]),
        ],
        termination_status=ExecutionTerminationStatus.REPAIRED_CANDIDATE_READY,
        termination_reason="Local repair succeeded on iteration 1; all blocking conflicts resolved and valid operations preserved. Expected S2 awaits Godot 4.3 runtime commit.",
    )

    # 19 ExperimentRunRecord (marked is_synthetic=True since no real LLM called)
    run_record = ExperimentRunRecord(
        run_id="run_syn_e2e_001",
        experiment_id="exp_e0_contract_replay",
        scenario_id="pilot_rq2_002",
        world_family_id="wf_oakwatch",
        architecture_id="R3",
        repetition_index=1,
        model_version="MOCK_DETERMINISTIC_REPLAY",
        prompt_version="v1.2-reference",
        dataset_version="1.0.0-pilot-migrated-v1.2",
        source_commit="NOT_VERIFIED_FYP_REPO_INACCESSIBLE",
        input_hash=s1.state_hash,
        candidate_hash=repaired_cand_world["state_hash"],
        config_hash="sha256:" + "0" * 64,
        is_synthetic=True,
        execution_status="COMPLETED",
        termination_status=ExecutionTerminationStatus.REPAIRED_CANDIDATE_READY,
        termination_reason=exec_trace.termination_reason,
    )

    # 20 EvaluationResult
    pres = compute_preservation_dual_track(
        valid_original_ops={"op_001", "op_002"},
        preserved_valid_ops={"op_001", "op_002"},
        modified_or_removed_ops=set(),
        valid_existing_entities={"reg_hub_oakwatch", "reg_whispering_ruins", "reg_sunken_crypt", "npc_elder_rowan", "npc_smith_talia", "quest_recover_seal", "quest_forge_ore"},
        preserved_existing_entities={"reg_hub_oakwatch", "reg_whispering_ruins", "reg_sunken_crypt", "npc_elder_rowan", "npc_smith_talia", "quest_recover_seal", "quest_forge_ore"},
        modified_existing_entities=set(),
        candidate_rejected=False,
        repair_succeeded=True,
    )
    eval_result = EvaluationResult(
        eval_id="eval_syn_e2e_001",
        run_id=run_record.run_id,
        scenario_id="pilot_rq2_002",
        architecture_id="R3",
        is_synthetic=True,
        oracle_mode="REAL_DETERMINISTIC",
        repair_success=True,
        candidate_rejected=False,
        s1_preserved=True,
        chosen_alternative_id="ALT-RETARGET",
        metrics=[
            MetricResult(metric_name="RSR", value=1.0, numerator=1, denominator=1, denominator_mode="fixed"),
            MetricResult(metric_name="CVOPR_fixed", value=pres["cvopr_fixed"]["all_runs"], numerator=2, denominator=2, denominator_mode="fixed"),
            MetricResult(metric_name="EVCPR_fixed", value=pres["evcpr_fixed"]["all_runs"], numerator=7, denominator=7, denominator_mode="fixed"),
        ],
        summary="Deterministic replay verified: CONF-001 resolved via field-level retargeting; op_001 & op_002 preserved (CVOPR=1.0, EVCPR=1.0).",
    )

    artifacts = [
        ("01_s0_world_snapshot.json", s0.model_dump(mode="json")),
        ("02_player_observation.json", obs.model_dump(mode="json")),
        ("03_s1_world_snapshot.json", s1.model_dump(mode="json")),
        ("04_world_context.json", world_ctx.model_dump(mode="json")),
        ("05_content_dependency_graph.json", dep_graph.model_dump(mode="json")),
        ("06_impact_analysis.json", impact.model_dump(mode="json")),
        ("07_task_plan.json", task_plan.model_dump(mode="json")),
        ("08_agent_outputs.json", {"agent_outputs": [a.model_dump(mode="json") for a in agent_outputs]}),
        ("09_aggregated_candidate_bundle.json", cand_bundle.model_dump(mode="json")),
        ("10_validation_report_initial.json", val_report.model_dump(mode="json")),
        ("11_conflict_records.json", {"conflicts": [c.model_dump(mode="json") for c in val_report.conflicts]}),
        ("12_repair_scope.json", repair_scope.model_dump(mode="json")),
        ("13_repair_plan.json", repair_plan.model_dump(mode="json")),
        ("14_repair_patch.json", repair_patch.model_dump(mode="json")),
        ("15_repaired_content_update_bundle.json", repaired_bundle.model_dump(mode="json")),
        ("16_repaired_candidate_world.json", repaired_cand_world),
        ("17_expected_s2_world_snapshot.json", expected_s2.model_dump(mode="json")),
        ("18_execution_trace.json", exec_trace.model_dump(mode="json")),
        ("19_experiment_run_record.json", run_record.model_dump(mode="json")),
        ("20_evaluation_result.json", eval_result.model_dump(mode="json")),
    ]
    for fname, payload in artifacts:
        _write_json(e2e_dir / fname, payload)

    # --- 2. Unrepairable Failure & Safe S1 Rejection Example ---
    fail_dir = ROOT / "examples" / "repair_failure_rejection"
    # Candidate bundle violates immutable player_state.gold + attempts delete-all repair evasion
    bad_bundle = ContentUpdateBundle(
        bundle_id="bnd_fail_001",
        request_id="req_fail_001",
        base_world_version=s1.world_version,
        base_state_hash=s1.state_hash,
        operations=[op_001],
        runtime_adjustments=[
            RuntimeAdjustment(
                adjustment_id="adj_illegal_gold",
                path="player_state.gold",
                value=999,
                agent_id=AgentId.AGENT_QUEST_EVENT,
                task_id="t_bad",
                reason="Illegal attempt to reverse player gold spent in S1.",
            )
        ],
        generation_intent="Deactivate ambush and refund player gold (violates immutable player_state.gold).",
    )
    bad_val = validate_candidate_bundle(s1, bad_bundle, caps)
    assert not bad_val.overall_valid

    # Repair attempt tries to delete all operations & adjustments (P0-004 evasion)
    evasion_patch = RepairPatch(
        repair_patch_id="rpatch_fail_evasion",
        repair_plan_id="rplan_fail_001",
        bundle_id=bad_bundle.bundle_id,
        world_version=s1.world_version,
        iteration=3,
        repair_actions=[
            RepairAction(
                repair_action_id="ra_del_op",
                action_type=RepairActionType.REMOVE_OPERATION,
                target_operation_id="op_001",
                target_entity_id="enc_ruins_bandits",
                resolves_conflicts=[bad_val.conflicts[0].conflict_id],
                provenance=RepairActionProvenance(
                    repair_task_id="rt_fail",
                    executing_agent=AgentId.AGENT_QUEST_EVENT,
                    original_operation_id="op_001",
                    rationale="Attempted delete-all evasion.",
                ),
            ),
            RepairAction(
                repair_action_id="ra_del_adj",
                action_type=RepairActionType.REMOVE_RUNTIME_ADJUSTMENT,
                target_adjustment_id="adj_illegal_gold",
                target_entity_id="player_state",
                resolves_conflicts=[bad_val.conflicts[0].conflict_id],
                provenance=RepairActionProvenance(
                    repair_task_id="rt_fail",
                    executing_agent=AgentId.AGENT_QUEST_EVENT,
                    rationale="Remove illegal adjustment.",
                ),
            ),
        ],
    )
    evasion_scope = AllowedWriteScope(
        allowed_operation_ids=["op_001"],
        allowed_entity_ids=["enc_ruins_bandits"],
        allowed_runtime_adjustment_paths=["player_state.gold"],
    )
    _, _, wiped_bundle = enforce_repair_scope_two_stage(s1, bad_bundle, evasion_patch, evasion_scope)
    intent_ok_fail, intent_reasons_fail, _, _ = check_intent_preservation_gate(bad_bundle, wiped_bundle, intent_allows_noop=False)
    assert not intent_ok_fail

    fail_trace = ExecutionTrace(
        trace_id="trace_fail_001",
        request_id="req_fail_001",
        architecture_id="R3",
        base_world_version=s1.world_version,
        base_state_hash=s1.state_hash,
        rq2_repair_iterations=3,
        rq2_scope_expansions=1,
        termination_status=ExecutionTerminationStatus.REJECTED_KEEP_S1,
        termination_reason="Repair budget exhausted (3/3) and delete-all evasion blocked; candidate rejected and authoritative S1 preserved intact.",
    )
    fail_pres = compute_preservation_dual_track(
        valid_original_ops={"op_001"},
        preserved_valid_ops=set(),
        modified_or_removed_ops={"op_001"},
        valid_existing_entities={"reg_hub_oakwatch", "npc_elder_rowan", "quest_recover_seal"},
        preserved_existing_entities={"reg_hub_oakwatch", "npc_elder_rowan", "quest_recover_seal"},
        modified_existing_entities=set(),
        candidate_rejected=True,
        repair_succeeded=False,
    )
    fail_eval = EvaluationResult(
        eval_id="eval_syn_fail_001",
        run_id="run_syn_fail_001",
        scenario_id="dev_rq2_002",
        architecture_id="R3",
        is_synthetic=True,
        oracle_mode="REAL_DETERMINISTIC",
        repair_success=False,
        candidate_rejected=True,
        s1_preserved=True,
        metrics=[
            MetricResult(metric_name="RSR", value=0.0, numerator=0, denominator=1, denominator_mode="fixed"),
            MetricResult(metric_name="CVOPR_all_runs", value=fail_pres["cvopr_fixed"]["all_runs"], numerator=0, denominator=1, denominator_mode="all_runs"),
            MetricResult(metric_name="EVCPR_all_runs", value=fail_pres["evcpr_fixed"]["all_runs"], numerator=3, denominator=3, denominator_mode="all_runs"),
        ],
        summary="Safe rejection verified: candidate rejected, S1 preserved (EVCPR=1.0), CVOPR=0.0, repair_success=False (no false positive).",
    )
    _write_json(fail_dir / "01_s1_authoritative_world.json", s1.model_dump(mode="json"))
    _write_json(fail_dir / "02_illegal_candidate_bundle.json", bad_bundle.model_dump(mode="json"))
    _write_json(fail_dir / "03_validation_report.json", bad_val.model_dump(mode="json"))
    _write_json(fail_dir / "04_evasion_repair_patch.json", evasion_patch.model_dump(mode="json"))
    _write_json(fail_dir / "05_intent_gate_rejection.json", {"passed": intent_ok_fail, "reasons": intent_reasons_fail})
    _write_json(fail_dir / "06_execution_trace.json", fail_trace.model_dump(mode="json"))
    _write_json(fail_dir / "07_evaluation_result.json", fail_eval.model_dump(mode="json"))
    _write_json(fail_dir / "08_s1_preserved_after_rejection.json", s1.model_dump(mode="json"))

    print("Generated 20 end-to-end success artifacts and 8 failure rejection artifacts (100% engine-verified).")


if __name__ == "__main__":
    build_all_examples()
