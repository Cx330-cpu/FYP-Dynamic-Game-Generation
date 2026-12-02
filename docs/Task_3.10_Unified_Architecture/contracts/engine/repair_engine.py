"""
contracts/engine/repair_engine.py — Two-Stage Scope Enforcement (Pre-application + Post-application
State Diff), Intent Preservation Gate (anti-delete-all & required quest protection),
RepairPatch application, and RepairPlan DAG validation.
Closes Audit P0-003, P0-004, P1-001, P1-003, P2-001.
"""
from __future__ import annotations

import copy
from graphlib import CycleError, TopologicalSorter
from typing import Any, Dict, List, Set, Tuple

from contracts.models.common import PatchOp, RepairActionType
from contracts.models.coordination import ContentUpdateBundle
from contracts.models.validation_repair import (
    AllowedWriteScope,
    RepairPatch,
    RepairPlan,
)
from contracts.models.world import WorldSnapshot

from .patch_processor import (
    apply_bundle_to_candidate,
    compute_state_diff,
    paths_overlap,
    recursive_merge,
)


def validate_repair_plan(plan: RepairPlan) -> Tuple[bool, List[str]]:
    """Validates RepairPlan DAG acyclicity, budget bounds, and write/protect disjointness (closes P1-001)."""
    errors: List[str] = []
    if plan.iteration > plan.max_iterations:
        errors.append(f"BUDGET_EXCEEDED: iteration {plan.iteration} > max_iterations {plan.max_iterations}")
    if plan.scope_expansions_used > 1:
        errors.append(f"SCOPE_EXPANSION_EXCEEDED: {plan.scope_expansions_used} > 1")

    task_ids = [t.repair_task_id for t in plan.repair_tasks]
    if len(task_ids) != len(set(task_ids)):
        errors.append("DUPLICATE_REPAIR_TASK_ID detected in RepairPlan")
    task_id_set = set(task_ids)

    graph: Dict[str, Set[str]] = {}
    for t in plan.repair_tasks:
        for dep in t.depends_on:
            if dep not in task_id_set:
                errors.append(f"MISSING_DEPENDENCY: task '{t.repair_task_id}' depends_on unknown '{dep}'")
        graph[t.repair_task_id] = set(t.depends_on)
        # Disjointness of allowed_write_scope vs protected sets
        ent_overlap = set(t.allowed_write_scope.allowed_entity_ids) & set(t.protected_entities)
        if ent_overlap:
            errors.append(f"SCOPE_PROTECTION_CONFLICT: task '{t.repair_task_id}' allows writing protected entities {sorted(ent_overlap)}")
        op_overlap = set(t.allowed_write_scope.allowed_operation_ids) & set(t.protected_operations)
        if op_overlap:
            errors.append(f"SCOPE_PROTECTION_CONFLICT: task '{t.repair_task_id}' allows writing protected ops {sorted(op_overlap)}")

    if not errors:
        try:
            list(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            errors.append(f"CYCLIC_REPAIR_DAG: {exc}")

    return len(errors) == 0, errors


def apply_repair_patch_to_bundle(
    original_bundle: ContentUpdateBundle,
    repair_patch: RepairPatch,
) -> Tuple[ContentUpdateBundle, List[str]]:
    """Applies a RepairPatch onto a deep copy of original_bundle, returning the repaired bundle."""
    errors: List[str] = []
    raw = copy.deepcopy(original_bundle.model_dump(mode="json"))
    ops_by_id = {op["op_id"]: op for op in raw["operations"]}
    adjs_by_id = {adj["adjustment_id"]: adj for adj in raw["runtime_adjustments"]}

    for action in repair_patch.repair_actions:
        t = action.action_type
        if t == RepairActionType.MODIFY_OPERATION_PAYLOAD:
            tid = action.target_operation_id
            if tid not in ops_by_id:
                errors.append(f"REPAIR_TARGET_OP_MISSING: {tid}")
                continue
            ops_by_id[tid]["patch"] = recursive_merge(ops_by_id[tid]["patch"], action.field_patch)
            ops_by_id[tid]["repaired_from_op_id"] = tid
        elif t == RepairActionType.REPLACE_OPERATION:
            tid = action.target_operation_id
            if tid not in ops_by_id:
                errors.append(f"REPAIR_TARGET_OP_MISSING: {tid}")
                continue
            new_op_dict = action.new_operation.model_dump(mode="json")  # type: ignore[union-attr]
            new_op_dict["repaired_from_op_id"] = tid
            ops_by_id[tid] = new_op_dict
        elif t == RepairActionType.REMOVE_OPERATION:
            tid = action.target_operation_id
            if tid not in ops_by_id:
                errors.append(f"REPAIR_TARGET_OP_MISSING: {tid}")
                continue
            del ops_by_id[tid]
        elif t == RepairActionType.ADD_OPERATION:
            new_op_dict = action.new_operation.model_dump(mode="json")  # type: ignore[union-attr]
            ops_by_id[new_op_dict["op_id"]] = new_op_dict
        elif t == RepairActionType.MODIFY_RUNTIME_ADJUSTMENT:
            aid = action.target_adjustment_id
            if aid not in adjs_by_id:
                errors.append(f"REPAIR_TARGET_ADJ_MISSING: {aid}")
                continue
            adjs_by_id[aid] = action.new_runtime_adjustment.model_dump(mode="json")  # type: ignore[union-attr]
        elif t == RepairActionType.REMOVE_RUNTIME_ADJUSTMENT:
            aid = action.target_adjustment_id
            if aid not in adjs_by_id:
                errors.append(f"REPAIR_TARGET_ADJ_MISSING: {aid}")
                continue
            del adjs_by_id[aid]

    raw["operations"] = list(ops_by_id.values())
    raw["runtime_adjustments"] = list(adjs_by_id.values())
    raw["is_repaired"] = True
    raw["repair_iterations_used"] = repair_patch.iteration
    return ContentUpdateBundle.model_validate(raw), errors


def enforce_repair_scope_two_stage(
    world_s1: WorldSnapshot,
    original_bundle: ContentUpdateBundle,
    repair_patch: RepairPatch,
    allowed_scope: AllowedWriteScope,
) -> Tuple[bool, List[str], ContentUpdateBundle]:
    """
    Two-stage deterministic Scope Enforcement (closes Audit P0-003):
    Stage 1 (Pre-application): Checks declared target_operation_id, target_entity_id,
      payload entity_id consistency, and allowed_runtime_adjustment_paths.
    Stage 2 (Post-application State Diff): Projects both (S1 + B0) and (S1 + B_repaired)
      in isolated candidate space and verifies ZERO mutated entities/fields outside AllowedWriteScope.
    """
    violations: List[str] = []
    allowed_ops = set(allowed_scope.allowed_operation_ids)
    allowed_entities = set(allowed_scope.allowed_entity_ids)
    allowed_rt_paths = set(allowed_scope.allowed_runtime_adjustment_paths)
    allowed_add_domains = {d.value for d in allowed_scope.allow_add_operations_in_domains}

    # Stage 1: Pre-application checks
    for action in repair_patch.repair_actions:
        if action.action_type in (
            RepairActionType.MODIFY_OPERATION_PAYLOAD,
            RepairActionType.REPLACE_OPERATION,
            RepairActionType.REMOVE_OPERATION,
        ):
            if action.target_operation_id not in allowed_ops:
                violations.append(
                    f"PRE_SCOPE_OP_VIOLATION: action '{action.repair_action_id}' targets unauthorized op '{action.target_operation_id}'"
                )
            if action.target_entity_id not in allowed_entities:
                violations.append(
                    f"PRE_SCOPE_ENTITY_VIOLATION: action '{action.repair_action_id}' targets unauthorized entity '{action.target_entity_id}'"
                )
        elif action.action_type == RepairActionType.ADD_OPERATION:
            new_op = action.new_operation
            if new_op and new_op.domain.value not in allowed_add_domains and action.target_entity_id not in allowed_entities:
                violations.append(
                    f"PRE_SCOPE_ADD_VIOLATION: action '{action.repair_action_id}' adds unauthorized domain/entity '{new_op.domain.value}.{action.target_entity_id}'"
                )
        elif action.action_type in (
            RepairActionType.MODIFY_RUNTIME_ADJUSTMENT,
            RepairActionType.REMOVE_RUNTIME_ADJUSTMENT,
        ):
            if action.new_runtime_adjustment:
                adj_path = action.new_runtime_adjustment.path
                if not any(paths_overlap(adj_path, allowed_p) and (adj_path == allowed_p or adj_path.startswith(allowed_p + ".")) for allowed_p in allowed_rt_paths):
                    violations.append(
                        f"PRE_SCOPE_RT_PATH_VIOLATION: action '{action.repair_action_id}' writes unauthorized runtime path '{adj_path}'"
                    )

    repaired_bundle, apply_errs = apply_repair_patch_to_bundle(original_bundle, repair_patch)
    violations.extend(apply_errs)

    # Stage 2: Post-application isolated candidate state diff check
    cand_before, _ = apply_bundle_to_candidate(world_s1, original_bundle)
    cand_after, _ = apply_bundle_to_candidate(world_s1, repaired_bundle)
    diff = compute_state_diff(cand_before, cand_after)

    for diff_path in diff.keys():
        if diff_path.startswith("world_history."):
            violations.append(f"POST_DIFF_HISTORY_VIOLATION: repair mutated world_history path '{diff_path}'")
        elif diff_path.startswith("content_definitions."):
            parts = diff_path.split(".")
            if len(parts) >= 3:
                dom, ent_id = parts[1], parts[2]
                field_subpath = ".".join(parts[3:]) if len(parts) > 3 else ""
                if ent_id not in allowed_entities and dom not in allowed_add_domains:
                    violations.append(
                        f"POST_DIFF_ENTITY_VIOLATION: repair mutated unauthorized entity '{dom}.{ent_id}' at '{diff_path}'"
                    )
                elif ent_id in allowed_scope.allowed_field_paths and field_subpath:
                    allowed_fields = allowed_scope.allowed_field_paths[ent_id]
                    if not any(field_subpath == af or field_subpath.startswith(af + ".") for af in allowed_fields):
                        violations.append(
                            f"POST_DIFF_FIELD_VIOLATION: repair mutated unauthorized field '{field_subpath}' on '{ent_id}'"
                        )
        elif diff_path.startswith("runtime_state."):
            rt_sub = diff_path[len("runtime_state."):]
            if not any(rt_sub == ap or rt_sub.startswith(ap + ".") for ap in allowed_rt_paths):
                violations.append(
                    f"POST_DIFF_RT_VIOLATION: repair mutated unauthorized runtime_state path '{rt_sub}'"
                )

    return len(violations) == 0, violations, repaired_bundle


def check_intent_preservation_gate(
    original_bundle: ContentUpdateBundle,
    repaired_bundle: ContentUpdateBundle,
    intent_allows_noop: bool = False,
) -> Tuple[bool, List[str], float, bool]:
    """
    Deterministic Intent Preservation & Anti-Evasion Gate (closes Audit P0-004, P1-003, P2-001):
    - Rejects delete-all wipeout of a non-empty original bundle unless intent_allows_noop=True.
    - Blocks silent deletion of required (optional=False) quests created in original_bundle.
    - Computes touched_op_ratio and flags effective global regeneration (ratio == 1.0 when >=2 ops).
    Returns (passed, reasons, touched_op_ratio, effective_global_regen).
    """
    reasons: List[str] = []
    orig_non_noop = [op for op in original_bundle.operations if op.op != PatchOp.NOOP]
    rep_non_noop = [op for op in repaired_bundle.operations if op.op != PatchOp.NOOP]

    # P0-004: Anti-delete-all evasion
    if (len(orig_non_noop) > 0 or len(original_bundle.runtime_adjustments) > 0) and repaired_bundle.is_effective_noop():
        if not intent_allows_noop:
            reasons.append("DELETE_ALL_EVASION_BLOCKED: Repair deleted all candidate operations/adjustments without authorized noop intent.")

    # P1-003: Silent removal of required (optional=False) quests
    rep_by_target = {(op.domain.value, op.target_id): op for op in rep_non_noop}
    for op in orig_non_noop:
        if op.domain.value == "quests" and op.op == PatchOp.CREATE and op.patch.get("optional") is False:
            if (op.domain.value, op.target_id) not in rep_by_target:
                reasons.append(
                    f"REQUIRED_QUEST_SILENT_REMOVAL: Required non-optional quest '{op.target_id}' (op={op.op_id}) was removed during repair."
                )

    # P2-001: Touched op ratio / effective global regeneration guard
    orig_map = {op.op_id: op.model_dump(mode="json") for op in orig_non_noop}
    rep_map = {op.op_id: op.model_dump(mode="json") for op in rep_non_noop}
    touched = 0
    for oid, o_dict in orig_map.items():
        if oid not in rep_map or rep_map[oid] != o_dict:
            touched += 1
    ratio = round(touched / len(orig_map), 4) if orig_map else 0.0
    effective_global_regen = (len(orig_map) >= 2 and ratio >= 1.0)

    return len(reasons) == 0, reasons, ratio, effective_global_regen
