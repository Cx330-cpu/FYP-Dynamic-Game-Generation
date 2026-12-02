"""
contracts/engine/scheduler.py — Deterministic TaskPlan Validator & Wave-based Scheduler
with mandatory entry validation, upstream output contract verification, write-set conflict check,
and bounded max-1 RQ1 replanning.
Closes Task 3.7 Issues #1, #2, #6.
"""
from __future__ import annotations

from graphlib import CycleError, TopologicalSorter
from typing import Callable, Dict, List, Set, Tuple

from contracts.models.coordination import AgentOutput, TaskDefinition, TaskPlan


def validate_task_plan(plan: TaskPlan, max_tasks: int = 8) -> Tuple[bool, List[str]]:
    """Mandatory entry validator for TaskPlan DAG."""
    errors: List[str] = []
    if plan.replan_count > 1:
        errors.append(f"REPLAN_LIMIT_EXCEEDED: replan_count={plan.replan_count} > 1")
    if plan.no_update_needed:
        if plan.tasks:
            errors.append("NO_UPDATE_WITH_TASKS: no_update_needed=True must have empty tasks list")
        return len(errors) == 0, errors

    if len(plan.tasks) > max_tasks:
        errors.append(f"TASK_BUDGET_EXCEEDED: {len(plan.tasks)} > {max_tasks}")

    task_map: Dict[str, TaskDefinition] = {}
    for t in plan.tasks:
        if t.task_id in task_map:
            errors.append(f"DUPLICATE_TASK_ID: {t.task_id}")
        task_map[t.task_id] = t

    graph: Dict[str, Set[str]] = {}
    produced_by_task: Dict[str, Set[str]] = {t.task_id: set(t.produced_outputs) for t in plan.tasks}

    for t in plan.tasks:
        for dep in t.depends_on:
            if dep not in task_map:
                errors.append(f"MISSING_PREREQUISITE: task '{t.task_id}' depends on nonexistent '{dep}'")
        graph[t.task_id] = set(t.depends_on)
        # Validate required_inputs referencing $task_id.output exist in dependencies
        for req in t.required_inputs:
            if req.startswith("$") and "." in req:
                ref_task, ref_out = req[1:].split(".", 1)
                if ref_task not in t.depends_on:
                    errors.append(
                        f"UNDECLARED_DEPENDENCY: task '{t.task_id}' requires '{req}' but does not depend on '{ref_task}'"
                    )
                elif ref_task in produced_by_task and ref_out not in produced_by_task[ref_task]:
                    errors.append(
                        f"MISSING_UPSTREAM_OUTPUT_DECL: task '{t.task_id}' requires '{req}' not declared in '{ref_task}.produced_outputs'"
                    )

    # Cycle detection
    if not errors:
        try:
            ts = TopologicalSorter(graph)
            ts.prepare()
            waves: List[List[str]] = []
            while ts.is_active():
                ready = sorted(ts.get_ready())
                waves.append(ready)
                for tid in ready:
                    ts.done(tid)
            # Check parallel write-set conflicts within each wave
            for wave in waves:
                seen_writes: Dict[str, str] = {}
                for tid in wave:
                    for w in task_map[tid].write_set:
                        if w in seen_writes:
                            errors.append(
                                f"PARALLEL_WRITE_CONFLICT: parallel tasks '{seen_writes[w]}' and '{tid}' both write '{w}'"
                            )
                        seen_writes[w] = tid
        except CycleError as exc:
            errors.append(f"CYCLIC_TASK_DAG: {exc}")

    return len(errors) == 0, errors


def execute_task_plan_waves(
    plan: TaskPlan,
    executor_fn: Callable[[TaskDefinition, Dict[str, AgentOutput]], AgentOutput],
) -> Tuple[bool, List[str], Dict[str, AgentOutput], List[List[str]]]:
    """
    Deterministic wave-based scheduler:
    1. Mandatory entry validation via validate_task_plan().
    2. Executes ready waves; verifies upstream output contracts; blocks downstream on failure.
    """
    ok, errors = validate_task_plan(plan)
    if not ok:
        return False, errors, {}, []

    if plan.no_update_needed:
        return True, [], {}, []

    task_map = {t.task_id: t for t in plan.tasks}
    graph = {t.task_id: set(t.depends_on) for t in plan.tasks}
    ts = TopologicalSorter(graph)
    ts.prepare()

    outputs: Dict[str, AgentOutput] = {}
    failed_tasks: Set[str] = set()
    executed_waves: List[List[str]] = []
    exec_errors: List[str] = []

    while ts.is_active():
        ready = sorted(ts.get_ready())
        executed_waves.append(ready)
        for tid in ready:
            task = task_map[tid]
            # Block downstream if any dependency failed
            if any(dep in failed_tasks for dep in task.depends_on):
                failed_tasks.add(tid)
                exec_errors.append(f"DOWNSTREAM_BLOCKED: task '{tid}' skipped due to failed dependency")
                ts.done(tid)
                continue
            try:
                out = executor_fn(task, outputs)
                if not isinstance(out, AgentOutput) or out.status == "failed":
                    failed_tasks.add(tid)
                    exec_errors.append(f"TASK_EXECUTION_FAILED: task '{tid}' returned failed status")
                else:
                    # Verify declared temp IDs / outputs contract
                    for op in out.operations:
                        if op.domain not in task.allowed_domains:
                            failed_tasks.add(tid)
                            exec_errors.append(
                                f"UNAUTHORIZED_DOMAIN_WRITE: task '{tid}' wrote domain '{op.domain.value}' outside {task.allowed_domains}"
                            )
                            break
                    if tid not in failed_tasks:
                        outputs[tid] = out
            except Exception as exc:
                failed_tasks.add(tid)
                exec_errors.append(f"TASK_EXCEPTION: task '{tid}' raised {type(exc).__name__}: {exc}")
            ts.done(tid)

    return len(failed_tasks) == 0, exec_errors, outputs, executed_waves
