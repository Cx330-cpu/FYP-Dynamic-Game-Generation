"""
app/contracts/validation_repair.py (migrated from Task 3.10 contracts/models/validation_repair.py) — RQ2 Validation, Conflict Records, Repair Scope,
Repair Plan, and Repair Patch Contracts (v1.2.0).
Resolves Audit P0-003, P0-004, P1-001, P1-010, P2-002.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import Field, field_validator, model_validator

from .common import (
    CONTRACT_VERSION,
    SHA256_PATTERN,
    AgentId,
    ConflictCategory,
    ConflictSeverity,
    DomainName,
    EvidenceStatus,
    RepairActionType,
    RepairGranularity,
    StrictModel,
    ValidationMode,
)
from .coordination import ContentOperation, RuntimeAdjustment


class ConflictRecord(StrictModel):
    conflict_id: str = Field(pattern=r"^CONF-[0-9]{3,}$")
    category: ConflictCategory
    subtype: str = Field(min_length=1)
    severity: ConflictSeverity
    detection_layer: Literal["LAYER_A_DETERMINISTIC", "LAYER_A_FUNCTIONAL", "LAYER_B_SEMANTIC", "LAYER_C_ORACLE"]
    detection_mode: ValidationMode
    evidence_status: EvidenceStatus
    involved_entities: List[str] = Field(default_factory=list)
    involved_operations: List[str] = Field(default_factory=list)
    involved_adjustments: List[str] = Field(default_factory=list)
    related_tasks: List[str] = Field(default_factory=list)
    violated_constraint: str = Field(min_length=1)
    evidence: str = Field(min_length=1)
    epistemic_note: Optional[str] = None


class ValidationCheckSummary(StrictModel):
    layer: Literal["LAYER_A_DETERMINISTIC", "LAYER_A_FUNCTIONAL", "LAYER_B_SEMANTIC"]
    check_name: str = Field(min_length=1)
    passed: bool
    mode: ValidationMode
    inconclusive: bool = False
    details: str = ""


class ReadWriteOverlap(StrictModel):
    entity_id: str = Field(min_length=1)
    reader_operation: str = Field(min_length=1)
    writer_operation: str = Field(min_length=1)
    field_path: str = Field(min_length=1)
    is_conflict: bool = False
    note: str = ""


class ValidationReport(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    report_id: str = Field(min_length=1)
    bundle_id: str = Field(min_length=1)
    world_version: int = Field(ge=1)
    world_state_hash: str
    overall_valid: bool
    deterministic_valid: bool
    functional_status: Literal["PASSED", "FAILED", "UNKNOWN_INCONCLUSIVE", "SKIPPED"] = "PASSED"
    semantic_status: Literal["PASSED", "CONFLICTS_FOUND", "UNCERTAIN", "SKIPPED", "MOCK_SIMULATED"] = "SKIPPED"
    checks_executed: List[ValidationCheckSummary] = Field(min_length=1)
    conflicts: List[ConflictRecord] = Field(default_factory=list)
    read_write_overlaps: List[ReadWriteOverlap] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    @field_validator("world_state_hash")
    @classmethod
    def check_hash(cls, v: str) -> str:
        if not SHA256_PATTERN.match(v):
            raise ValueError("world_state_hash must match sha256:<64 hex>")
        return v


class AllowedWriteScope(StrictModel):
    allowed_operation_ids: List[str] = Field(default_factory=list)
    allowed_entity_ids: List[str] = Field(default_factory=list)
    allowed_field_paths: Dict[str, List[str]] = Field(default_factory=dict)
    allowed_runtime_adjustment_paths: List[str] = Field(default_factory=list)
    allow_add_operations_in_domains: List[DomainName] = Field(default_factory=list)


class RepairScope(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    scope_id: str = Field(min_length=1)
    bundle_id: str = Field(min_length=1)
    iteration: int = Field(ge=1)
    granularity: RepairGranularity = RepairGranularity.OPERATION_LEVEL
    conflict_locations: List[str] = Field(min_length=1)
    failure_attribution: Dict[str, str] = Field(default_factory=dict)
    candidate_inspection_scope: List[str] = Field(default_factory=list)
    proposed_repair_scope: List[str] = Field(default_factory=list)
    actual_repair_scope: AllowedWriteScope
    preservation_scope_entities: List[str] = Field(default_factory=list)
    preservation_scope_operations: List[str] = Field(default_factory=list)
    scope_expanded: bool = False
    rationale: str = Field(min_length=1)


class RepairTaskDefinition(StrictModel):
    repair_task_id: str = Field(min_length=1)
    agent_id: AgentId
    target_conflict_ids: List[str] = Field(min_length=1)
    target_operation_ids: List[str] = Field(default_factory=list)
    depends_on: List[str] = Field(default_factory=list)
    allowed_write_scope: AllowedWriteScope
    protected_entities: List[str] = Field(default_factory=list)
    protected_operations: List[str] = Field(default_factory=list)
    repair_intent: str = Field(min_length=1)
    granularity: RepairGranularity = RepairGranularity.OPERATION_LEVEL


class RepairPlan(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    repair_plan_id: str = Field(min_length=1)
    bundle_id: str = Field(min_length=1)
    scope_id: str = Field(min_length=1)
    iteration: int = Field(ge=1, le=3)
    max_iterations: int = Field(default=3, ge=1)
    scope_expansions_used: int = Field(default=0, ge=0, le=1)
    repair_tasks: List[RepairTaskDefinition] = Field(min_length=1)


class RepairActionProvenance(StrictModel):
    repair_task_id: str = Field(min_length=1)
    executing_agent: AgentId
    original_operation_id: Optional[str] = None
    original_agent: Optional[AgentId] = None
    original_task_id: Optional[str] = None
    rationale: str = Field(min_length=1)


class RepairAction(StrictModel):
    """Conditional payload validation closes Audit P1-010 (PROBE-02)."""
    repair_action_id: str = Field(min_length=1)
    action_type: RepairActionType
    target_operation_id: Optional[str] = None
    target_adjustment_id: Optional[str] = None
    target_entity_id: str = Field(min_length=1)
    resolves_conflicts: List[str] = Field(min_length=1)
    field_patch: Optional[Dict[str, Any]] = None
    new_operation: Optional[ContentOperation] = None
    new_runtime_adjustment: Optional[RuntimeAdjustment] = None
    provenance: RepairActionProvenance

    @model_validator(mode="after")
    def validate_conditional_payloads(self) -> "RepairAction":
        t = self.action_type
        if t == RepairActionType.MODIFY_OPERATION_PAYLOAD:
            if not self.target_operation_id or not self.field_patch:
                raise ValueError("MODIFY_OPERATION_PAYLOAD requires target_operation_id and non-empty field_patch")
        elif t == RepairActionType.REPLACE_OPERATION:
            if not self.target_operation_id or self.new_operation is None:
                raise ValueError("REPLACE_OPERATION requires target_operation_id and new_operation")
            if self.new_operation.target_id != self.target_entity_id:
                raise ValueError("REPLACE_OPERATION new_operation.target_id must equal target_entity_id (P0-003 guard)")
        elif t == RepairActionType.ADD_OPERATION:
            if self.new_operation is None:
                raise ValueError("ADD_OPERATION requires non-null new_operation (P1-010 PROBE-02)")
            if self.new_operation.target_id != self.target_entity_id:
                raise ValueError("ADD_OPERATION new_operation.target_id must equal target_entity_id")
        elif t == RepairActionType.REMOVE_OPERATION:
            if not self.target_operation_id:
                raise ValueError("REMOVE_OPERATION requires target_operation_id")
        elif t == RepairActionType.MODIFY_RUNTIME_ADJUSTMENT:
            if not self.target_adjustment_id or self.new_runtime_adjustment is None:
                raise ValueError("MODIFY_RUNTIME_ADJUSTMENT requires target_adjustment_id and new_runtime_adjustment")
        elif t == RepairActionType.REMOVE_RUNTIME_ADJUSTMENT:
            if not self.target_adjustment_id:
                raise ValueError("REMOVE_RUNTIME_ADJUSTMENT requires target_adjustment_id")
        return self


class RepairPatch(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    repair_patch_id: str = Field(min_length=1)
    repair_plan_id: str = Field(min_length=1)
    bundle_id: str = Field(min_length=1)
    world_version: int = Field(ge=1)
    iteration: int = Field(ge=1)
    repair_actions: List[RepairAction] = Field(min_length=1)
