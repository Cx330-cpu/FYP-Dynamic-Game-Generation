"""
app/contracts/coordination.py (migrated from Task 3.10 contracts/models/coordination.py) — RQ1 Coordination & Content Update Contracts (v1.2.0).
Resolves Task 3.6/3.7/3.8 naming conflicts:
- AgentId: agent_world_combat | agent_npc_narrative | agent_quest_event | llm_manager
- Operation: op_id, op, domain, target_id, patch, agent_id, task_id
- RuntimeAdjustment: path-scoped typed array with mandatory provenance
- Supports $tmp_* temporary IDs and two-phase reference resolution.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import Field, field_validator, model_validator

from .common import (
    CONTRACT_VERSION,
    SHA256_PATTERN,
    TEMP_ID_PATTERN,
    AgentId,
    DomainName,
    ExecutionTerminationStatus,
    PatchOp,
    StrictModel,
)


# --- Content Dependency Graph ---

class DependencyNode(StrictModel):
    entity_id: str = Field(min_length=1)
    domain: DomainName
    status: str = "active"


class DependencyEdge(StrictModel):
    src: str = Field(min_length=1)
    dst: str = Field(min_length=1)
    edge_type: str = Field(min_length=1)
    dependency_kind: Literal["content_explicit", "functional_prereq", "semantic_candidate"] = "content_explicit"
    change_sensitivity: Literal[
        "structural_ref",
        "functional_prereq",
        "narrative_context",
        "soft_association",
    ] = "structural_ref"
    confidence_status: Literal["confirmed", "candidate"] = "confirmed"
    evidence: Optional[str] = None


class ContentDependencyGraph(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    world_version: int = Field(ge=1)
    world_state_hash: str
    nodes: List[DependencyNode] = Field(default_factory=list)
    edges: List[DependencyEdge] = Field(default_factory=list)
    legal_cycles_detected: List[List[str]] = Field(default_factory=list)

    @field_validator("world_state_hash")
    @classmethod
    def check_hash(cls, v: str) -> str:
        if not SHA256_PATTERN.match(v):
            raise ValueError("world_state_hash must match sha256:<64 hex>")
        return v


# --- Impact Analysis ---

class ImpactEntityDecision(StrictModel):
    entity_id: str = Field(min_length=1)
    domain: Optional[DomainName] = None
    impact_level: Literal["direct", "indirect", "none"]
    action_disposition: Literal["inspect", "update", "preserve", "uncertain"]
    evidence: str = Field(min_length=1)
    dependency_hops: Optional[int] = Field(default=None, ge=0)


class ImpactAnalysis(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    request_id: str = Field(min_length=1)
    observation_id: str = Field(min_length=1)
    no_update_needed: bool = False
    update_rationale: str = Field(min_length=1)
    entity_decisions: List[ImpactEntityDecision] = Field(default_factory=list)
    candidate_semantic_dependencies: List[DependencyEdge] = Field(default_factory=list)


# --- Dynamic Task Plan (DAG) ---

class TempIdPreallocation(StrictModel):
    temp_id: str
    domain: DomainName
    owner_task_id: str = Field(min_length=1)
    summary: str = Field(min_length=1)

    @field_validator("temp_id")
    @classmethod
    def validate_temp_id(cls, v: str) -> str:
        if not TEMP_ID_PATTERN.match(v):
            raise ValueError("temp_id must match ^\\$tmp_[a-z][a-z0-9_]{1,60}$")
        return v


class TaskDefinition(StrictModel):
    task_id: str = Field(min_length=1)
    agent_id: AgentId
    objective: str = Field(min_length=1)
    depends_on: List[str] = Field(default_factory=list)
    required_inputs: List[str] = Field(default_factory=list)
    produced_outputs: List[str] = Field(default_factory=list)
    read_set: List[str] = Field(default_factory=list)
    write_set: List[str] = Field(default_factory=list)
    allowed_domains: List[DomainName] = Field(min_length=1)
    expected_output_contract: str = "AgentOutput"
    status: Literal["pending", "ready", "running", "completed", "failed", "blocked", "skipped"] = "pending"


class TaskPlan(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    plan_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    base_world_version: int = Field(ge=1)
    base_state_hash: str
    no_update_needed: bool = False
    replan_count: int = Field(default=0, ge=0, le=1)
    temp_id_preallocations: List[TempIdPreallocation] = Field(default_factory=list)
    tasks: List[TaskDefinition] = Field(default_factory=list)

    @field_validator("base_state_hash")
    @classmethod
    def check_hash(cls, v: str) -> str:
        if not SHA256_PATTERN.match(v):
            raise ValueError("base_state_hash must match sha256:<64 hex>")
        return v


# --- Content Operations & Runtime Adjustments ---

class ContentOperation(StrictModel):
    """Canonical unified operation (resolves Task 3.6/3.7/3.8 divergence & P1-005)."""
    op_id: str = Field(min_length=1)
    op: PatchOp
    domain: DomainName
    target_id: str = Field(min_length=1)
    patch: Dict[str, Any] = Field(default_factory=dict)
    agent_id: AgentId
    task_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    repaired_from_op_id: Optional[str] = None

    @model_validator(mode="after")
    def validate_op_payload(self) -> "ContentOperation":
        if self.op == PatchOp.CREATE and not self.patch:
            raise ValueError("create operation requires non-empty patch")
        if self.op == PatchOp.UPDATE and not self.patch:
            raise ValueError("update operation requires non-empty patch")
        return self


class RuntimeAdjustment(StrictModel):
    """Unified path-scoped runtime adjustment with mandatory provenance (fixes P0-001, P0-002, P1-002, P1-005)."""
    adjustment_id: str = Field(min_length=1)
    path: str = Field(min_length=1, description="Canonical dot-path under runtime_state, e.g. 'world_flags.quest_unlocked'")
    value: Any
    agent_id: AgentId
    task_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class AgentOutput(StrictModel):
    """Individual specialist agent output prior to aggregation."""
    contract_version: str = Field(default=CONTRACT_VERSION)
    task_id: str = Field(min_length=1)
    agent_id: AgentId
    status: Literal["completed", "failed", "no_op"] = "completed"
    operations: List[ContentOperation] = Field(default_factory=list)
    runtime_adjustments: List[RuntimeAdjustment] = Field(default_factory=list)
    declared_temp_ids: Dict[str, str] = Field(default_factory=dict)
    summary: str = Field(min_length=1)


class ContentUpdateBundle(StrictModel):
    """Aggregated candidate update bundle validated by Layer A/B and committed atomically by Godot."""
    contract_version: str = Field(default=CONTRACT_VERSION)
    schema_version: str = Field(default=CONTRACT_VERSION)
    bundle_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    base_world_version: int = Field(ge=1)
    base_state_hash: str
    operations: List[ContentOperation] = Field(default_factory=list)
    runtime_adjustments: List[RuntimeAdjustment] = Field(default_factory=list)
    temp_id_map: Dict[str, str] = Field(default_factory=dict)
    generation_intent: str = Field(min_length=1)
    is_repaired: bool = False
    repair_iterations_used: int = Field(default=0, ge=0)

    @field_validator("base_state_hash")
    @classmethod
    def check_hash(cls, v: str) -> str:
        if not SHA256_PATTERN.match(v):
            raise ValueError("base_state_hash must match sha256:<64 hex>")
        return v

    def is_effective_noop(self) -> bool:
        """Checks BOTH operations and runtime_adjustments (fixes Task 3.7 runtime-only no-op bug)."""
        non_noop_ops = [op for op in self.operations if op.op != PatchOp.NOOP]
        return len(non_noop_ops) == 0 and len(self.runtime_adjustments) == 0


# --- Execution Trace ---

class TaskExecutionRecord(StrictModel):
    task_id: str = Field(min_length=1)
    agent_id: AgentId
    wave_index: int = Field(ge=0)
    status: Literal["completed", "failed", "blocked", "skipped", "timeout"]
    duration_ms: int = Field(ge=0)
    llm_calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    produced_op_ids: List[str] = Field(default_factory=list)
    error_code: Optional[str] = None


class ExecutionTrace(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    trace_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    architecture_id: str = Field(min_length=1)
    base_world_version: int = Field(ge=1)
    base_state_hash: str
    rq1_replan_count: int = Field(default=0, ge=0)
    rq2_repair_iterations: int = Field(default=0, ge=0)
    rq2_scope_expansions: int = Field(default=0, ge=0)
    effective_global_regeneration_flagged: bool = False
    touched_op_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    total_llm_calls: int = Field(default=0, ge=0)
    total_input_tokens: int = Field(default=0, ge=0)
    total_output_tokens: int = Field(default=0, ge=0)
    total_latency_ms: int = Field(default=0, ge=0)
    task_records: List[TaskExecutionRecord] = Field(default_factory=list)
    termination_status: ExecutionTerminationStatus
    termination_reason: str = Field(min_length=1)
