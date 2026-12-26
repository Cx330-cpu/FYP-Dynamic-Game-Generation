"""Plan validation, wave scheduling and candidate aggregation for RQ1."""
import asyncio
import re
from graphlib import CycleError, TopologicalSorter
from itertools import combinations
from time import monotonic

from app.contracts.common import CONTRACT_VERSION, PatchOp
from app.contracts.coordination import ContentUpdateBundle, TaskExecutionRecord
from app.core.json_compare import json_type_aware_diff
from app.services.patch_processor import collect_bundle_writes
from app.services.patch_semantics import get_by_dot_path, paths_overlap
from app.services.temp_ids import STABLE_ID_PATTERN

AGENT_DOMAINS = {
    "agent_world_combat": {"regions", "encounters", "items"},
    "agent_npc_narrative": {"npcs", "dialogues"},
    "agent_quest_event": {"quests", "world_events"},
}
RUNTIME_SCOPES = {
    "agent_world_combat": set(),
    "agent_npc_narrative": {"npc_runtime", "faction_affinity"},
    "agent_quest_event": {"world_flags"},
}
MAX_TASKS = 8
MAX_PARALLEL_TASKS = 3
TASK_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,100}$")
DOMAINS = set().union(*AGENT_DOMAINS.values())


class CoordinationError(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def require(condition, code, detail):
    if not condition:
        raise CoordinationError(code, detail)


def content_path(path):
    if path.split(".")[0] in DOMAINS:
        return "content_definitions." + path
    return path


def covers(scope, path):
    return path == scope or path.startswith(scope + ".")


def binding(context):
    snapshot = context["world_snapshot"]
    return dict(request_id=context["request_id"], base_world_version=snapshot["world_version"],
                base_state_hash=snapshot["state_hash"])


def validate_task_plan(plan, context, replan_count):
    expected = binding(context)
    require(plan.contract_version == CONTRACT_VERSION and plan.replan_count == replan_count
            and all(getattr(plan, key) == value for key, value in expected.items()),
            "PLAN_BINDING_MISMATCH", plan.plan_id)
    require(len(plan.tasks) <= MAX_TASKS, "TASK_BUDGET_EXCEEDED", len(plan.tasks))
    require(bool(plan.tasks) != plan.no_update_needed and (plan.tasks or not plan.temp_id_preallocations),
            "INVALID_PLAN_SCOPE", plan.plan_id)
    tasks = {task.task_id: task for task in plan.tasks}
    require(len(tasks) == len(plan.tasks), "DUPLICATE_TASK_ID", plan.plan_id)
    definitions = context["world_snapshot"]["content_definitions"]
    entity_paths = {entity_id: f"content_definitions.{domain}.{entity_id}"
                    for domain, entities in definitions.items() for entity_id in entities}

    for task in plan.tasks:
        require(TASK_NAME.fullmatch(task.task_id) and task.status == "pending"
                and task.expected_output_contract == "AgentOutput", "INVALID_TASK", task.task_id)
        allowed = set(task.allowed_domains)
        require(task.agent_id in AGENT_DOMAINS and allowed <= AGENT_DOMAINS[task.agent_id],
                "UNAUTHORIZED_DOMAIN_WRITE", task.task_id)
        require(all(dep in tasks for dep in task.depends_on), "MISSING_PREREQUISITE", task.task_id)
        require(len(set(task.produced_outputs)) == len(task.produced_outputs)
                and all(TASK_NAME.fullmatch(name) for name in task.produced_outputs),
                "INVALID_OUTPUT_DECLARATION", task.task_id)
        for ref in task.required_inputs:
            if not ref.startswith("$") or (ref.startswith("$tmp_") and "." not in ref):
                continue
            dependency, _, output = ref[1:].partition(".")
            require(dependency in task.depends_on, "UNDECLARED_DEPENDENCY", ref)
            require(output in tasks[dependency].produced_outputs, "MISSING_UPSTREAM_OUTPUT_DECL", ref)
        allowed_roots = {f"content_definitions.{domain.value}" for domain in allowed}
        allowed_roots.update(f"runtime_state.{scope}" for scope in RUNTIME_SCOPES[task.agent_id])
        for path in map(content_path, task.write_set):
            require(all(path.split(".")) and any(path.startswith(root + ".") for root in allowed_roots),
                    "INVALID_WRITE_SCOPE", {"task_id": task.task_id, "path": path})

    allocations = {}
    for entry in plan.temp_id_preallocations:
        owner = tasks.get(entry.owner_task_id)
        require(entry.temp_id not in allocations and owner and entry.domain in owner.allowed_domains
                and any(covers(content_path(scope), f"content_definitions.{entry.domain.value}.{entry.temp_id}")
                        for scope in owner.write_set), "INVALID_TEMP_ID_OWNER", entry.temp_id)
        allocations[entry.temp_id] = entry
    for task in plan.tasks:
        for ref in task.required_inputs:
            if ref.startswith("$tmp_") and "." not in ref:
                require(ref in allocations, "UNDECLARED_TEMP_ID", ref)

    sorter = TopologicalSorter({task.task_id: task.depends_on for task in plan.tasks})
    try:
        sorter.prepare()
    except CycleError as exc:
        raise CoordinationError("CYCLIC_TASK_DAG", exc.args[1]) from exc
    waves, overlaps = [], []
    while sorter.is_active():
        wave = sorted(sorter.get_ready())
        for left, right in combinations(wave, 2):
            lhs, rhs = tasks[left], tasks[right]
            for path in map(content_path, lhs.write_set):
                for other in map(content_path, rhs.write_set):
                    require(not paths_overlap(path, other), "PARALLEL_WRITE_CONFLICT",
                            {"tasks": [left, right], "paths": [path, other]})
            for reader, writer in ((lhs, rhs), (rhs, lhs)):
                for entity in reader.read_set:
                    read = entity_paths.get(entity, content_path(entity))
                    for write in map(content_path, writer.write_set):
                        if paths_overlap(read, write):
                            overlaps.append({"reader": reader.task_id, "writer": writer.task_id,
                                             "read": read, "write": write})
        waves.append(wave)
        sorter.done(*wave)
    return tasks, waves, overlaps, allocations


def as_bundle(context, intent, operations=(), adjustments=(), temp_ids=None):
    return ContentUpdateBundle(**binding(context), bundle_id="b0_" + context["request_id"],
                               generation_intent=intent, operations=list(operations),
                               runtime_adjustments=list(adjustments), temp_id_map=temp_ids or {})


def validate_output(output, task, context, allocations):
    require(output.contract_version == CONTRACT_VERSION and output.task_id == task.task_id
            and output.agent_id == task.agent_id, "TASK_OUTPUT_BINDING_MISMATCH", task.task_id)
    require(output.status != "failed", "TASK_EXECUTION_FAILED", output.summary)
    operations, adjustments = output.operations, output.runtime_adjustments
    ids = [op.op_id for op in operations] + [adj.adjustment_id for adj in adjustments]
    require(len(ids) == len(set(ids)), "DUPLICATE_OPERATION_ID", ids)
    for op in operations:
        require(op.agent_id == task.agent_id and op.task_id == task.task_id,
                "TASK_OUTPUT_BINDING_MISMATCH", op.op_id)
        require(op.domain in task.allowed_domains, "UNAUTHORIZED_DOMAIN_WRITE", op.op_id)
        if op.op == PatchOp.CREATE:
            path = f"content_definitions.{op.domain.value}.{op.target_id}"
            require(any(covers(content_path(scope), path) for scope in task.write_set), "UNDECLARED_WRITE", path)
    for adj in adjustments:
        require(adj.agent_id == task.agent_id and adj.task_id == task.task_id,
                "TASK_OUTPUT_BINDING_MISMATCH", adj.adjustment_id)
        root = adj.path.removeprefix("runtime_state.").split(".")[0]
        require(root in RUNTIME_SCOPES[task.agent_id], "UNAUTHORIZED_RUNTIME_WRITE", adj.path)
    temporary_creates = [op for op in operations if op.op == PatchOp.CREATE and op.target_id.startswith("$tmp_")]
    owned = {key for key, entry in allocations.items() if entry.owner_task_id == task.task_id}
    created = {op.target_id for op in temporary_creates}
    require(len(temporary_creates) == len(created) and created == owned
            and set(output.declared_temp_ids) <= created, "TEMP_ID_OWNERSHIP_MISMATCH", task.task_id)
    require(all(STABLE_ID_PATTERN.fullmatch(target) for target in output.declared_temp_ids.values()),
            "INVALID_TEMP_ID_TARGET", task.task_id)
    for op in temporary_creates:
        require(allocations[op.target_id].domain == op.domain, "TEMP_ID_OWNERSHIP_MISMATCH", op.target_id)
    bundle = as_bundle(context, output.summary, operations, adjustments)
    require(output.status != "no_op" or bundle.is_effective_noop(), "NO_OP_WITH_WRITES", task.task_id)
    for write in collect_bundle_writes(bundle):
        require(any(covers(content_path(scope), write.path) for scope in task.write_set),
                "UNDECLARED_WRITE", write.path)


async def execute_waves(plan, context, replan_count, invoke, evidence):
    tasks, waves, overlaps, allocations = validate_task_plan(plan, context, replan_count)
    evidence.update(waves=waves, read_write_overlaps=overlaps, errors=[], task_records=[])
    outputs = {}

    async def execute(task_id, wave_index):
        task = tasks[task_id]
        started = monotonic()
        error, call, output = None, None, None
        status = "completed"
        upstream = {dep: outputs[dep] for dep in task.depends_on if dep in outputs}
        if len(upstream) != len(task.depends_on):
            status, error = "blocked", CoordinationError("DOWNSTREAM_BLOCKED", task.depends_on)
        else:
            call = await invoke(task, upstream)
            if call.ok:
                try:
                    validate_output(call.parsed, task, context, allocations)
                    output = call.parsed
                except CoordinationError as exc:
                    status, error = "failed", exc
            else:
                status = "timeout" if call.error_class in ("TIMEOUT", "DEADLINE_EXCEEDED") else "failed"
                code = call.status if call.status in ("CANCELLED", "BUDGET_EXHAUSTED", "BLOCKED") else (
                    call.error_class or call.status)
                error = CoordinationError(code, call.termination_reason)
        usage = [attempt.usage for attempt in call.attempts if attempt.sent] if call else []
        record = TaskExecutionRecord(
            task_id=task_id, agent_id=task.agent_id, wave_index=wave_index, status=status,
            duration_ms=int((monotonic() - started) * 1000), llm_calls=len(usage),
            input_tokens=sum(item.input_tokens or 0 for item in usage),
            output_tokens=sum(item.output_tokens or 0 for item in usage),
            produced_op_ids=[op.op_id for op in output.operations] if output else [],
            error_code=error.code if error else None,
        )
        return output, error, record

    for index, wave in enumerate(waves):
        for offset in range(0, len(wave), MAX_PARALLEL_TASKS):
            batch = wave[offset:offset + MAX_PARALLEL_TASKS]
            async with asyncio.TaskGroup() as group:
                running = {task_id: group.create_task(execute(task_id, index)) for task_id in batch}
            for task_id, completed in running.items():
                output, error, record = completed.result()
                evidence["task_records"].append(record.model_dump(mode="json"))
                if error:
                    evidence["errors"].append({"task_id": task_id, "code": error.code, "detail": error.detail})
                else:
                    outputs[task_id] = output
    return outputs


def aggregate_outputs(context, intent, outputs, evidence):
    operations, adjustments, temp_ids = [], [], {}
    created, writer_ids = set(), set()
    for output in outputs.values():
        for op in output.operations:
            if op.op == PatchOp.CREATE:
                require(op.target_id not in created, "WRITE_CONFLICT", {"duplicate_create": op.target_id})
                created.add(op.target_id)
            require(op.op_id not in writer_ids, "DUPLICATE_OPERATION_ID", op.op_id)
            writer_ids.add(op.op_id)
            operations.append(op)
        for adj in output.runtime_adjustments:
            require(adj.adjustment_id not in writer_ids, "DUPLICATE_OPERATION_ID", adj.adjustment_id)
            writer_ids.add(adj.adjustment_id)
            adjustments.append(adj)
        temp_ids.update(output.declared_temp_ids)
    bundle = as_bundle(context, intent, operations, adjustments, temp_ids)
    writes = collect_bundle_writes(bundle)
    conflicts = []
    for left, right in combinations(writes, 2):
        if left.writer_id == right.writer_id or not paths_overlap(left.path, right.path):
            continue
        parent, child = sorted((left, right), key=lambda write: len(write.path))
        found, value = get_by_dot_path(parent.value, child.path[len(parent.path):].lstrip("."))
        if not found or json_type_aware_diff(value, child.value, limit=1):
            conflicts.append({"writers": [left.writer_id, right.writer_id], "tasks": [left.task_id, right.task_id],
                              "paths": [left.path, right.path]})
    require(not conflicts, "WRITE_CONFLICT", conflicts)

    # Coalesce equal leaf updates, retaining the first writer in B0 and all writers in the audit.
    seen, duplicates = {}, {}
    for write in writes:
        prior = seen.setdefault(write.path, write)
        if prior is not write and not json_type_aware_diff(prior.value, write.value, limit=1):
            duplicates.setdefault(write.writer_id, {})[write.path] = prior.writer_id
    evidence["deduplicated_writes"] = duplicates
    filtered = []
    for op in operations:
        if op.op_id not in duplicates or op.op not in {PatchOp.UPDATE, PatchOp.DEACTIVATE, PatchOp.REMOVE}:
            filtered.append(op)
            continue
        if op.op == PatchOp.REMOVE:
            continue
        redundant = duplicates[op.op_id]

        def prune(patch, prefix):
            remainder = {}
            for key, value in patch.items():
                path = f"{prefix}.{key}"
                if path in redundant:
                    continue
                if isinstance(value, dict) and value:
                    value = prune(value, path)
                    if not value:
                        continue
                remainder[key] = value
            return remainder

        scope = f"content_definitions.{op.domain.value}.{op.target_id}"
        patch = prune(op.patch, scope)
        if patch or (op.op == PatchOp.DEACTIVATE and f"{scope}.status" not in redundant):
            filtered.append(op.model_copy(update={"patch": patch}))
    adjustments = [adj for adj in adjustments if adj.adjustment_id not in duplicates]
    return bundle.model_copy(update={"operations": filtered, "runtime_adjustments": adjustments})
