"""
app/contracts/experiment.py (migrated from Task 3.10 contracts/models/experiment.py) — Experiment Configuration, Run Records,
Evaluation Annotations (Ground Truth), Evaluation Results, and Metrics (v1.2.0).
Physically & logically separated from WorldContext / Agent inputs.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import Field

from .common import CONTRACT_VERSION, ExecutionTerminationStatus, StrictModel


class ExperimentBudgetConfig(StrictModel):
    total_update_timeout_sec: int = Field(default=60, ge=5, le=600)
    max_llm_calls: int = Field(default=12, ge=1, le=100)
    max_input_tokens: int = Field(default=60000, ge=1000)
    max_output_tokens: int = Field(default=16000, ge=256)
    api_retry_limit: int = Field(default=2, ge=0, le=5)
    rq1_replan_limit: int = Field(default=1, ge=0, le=3)
    rq2_repair_iteration_limit: int = Field(default=3, ge=0, le=5)
    rq2_scope_expansion_limit: int = Field(default=1, ge=0, le=2)
    max_parallel_tasks: int = Field(default=3, ge=1, le=8)


class ExperimentConfig(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    experiment_id: str = Field(min_length=1)
    phase: Literal["E0", "E1", "E2-A", "E2-B", "E3-A", "E3-B"]
    architecture_id: Literal["G1", "G2", "G3", "G4", "R1", "R2", "R3", "R3_NO_DEP"]
    rq2_repair_enabled: bool
    global_regeneration_fallback_enabled: bool = False
    model_id: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    source_commit: str = Field(min_length=1)
    repetitions_per_scenario: int = Field(default=3, ge=1, le=10)
    random_seed: int = 42
    budget: ExperimentBudgetConfig = Field(default_factory=ExperimentBudgetConfig)
    is_synthetic_dry_run: bool = False


class ExperimentRunRecord(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    run_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    world_family_id: str = Field(min_length=1)
    architecture_id: str = Field(min_length=1)
    repetition_index: int = Field(ge=1)
    model_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    dataset_version: str = Field(min_length=1)
    source_commit: str = Field(min_length=1)
    input_hash: str = Field(min_length=1)
    candidate_hash: Optional[str] = None
    config_hash: str = Field(min_length=1)
    is_synthetic: bool = False
    execution_status: Literal["COMPLETED", "API_FAILURE", "TIMEOUT", "BUDGET_EXHAUSTED", "EVALUATION_FAILURE"]
    termination_status: ExecutionTerminationStatus
    termination_reason: str = Field(min_length=1)
    llm_calls_runtime: int = Field(default=0, ge=0)
    llm_calls_oracle: int = Field(default=0, ge=0)
    input_tokens_runtime: int = Field(default=0, ge=0)
    output_tokens_runtime: int = Field(default=0, ge=0)
    input_tokens_oracle: int = Field(default=0, ge=0)
    output_tokens_oracle: int = Field(default=0, ge=0)
    runtime_latency_ms: int = Field(default=0, ge=0)
    estimated_cost_usd: Optional[float] = Field(default=None, ge=0.0)


class RepairAlternativeAnnotation(StrictModel):
    alt_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    exempt_candidate_ops: List[str] = Field(default_factory=list)
    exempt_existing_entities: List[str] = Field(default_factory=list)


class EvaluationAnnotation(StrictModel):
    """Offline Ground Truth annotation — strictly forbidden from agent inputs."""
    contract_version: str = Field(default=CONTRACT_VERSION)
    scenario_id: str = Field(min_length=1)
    experiment_type: Literal["RQ1_COORDINATION", "RQ2_REPAIR"]
    annotation_version: str = Field(min_length=1)
    source: str = Field(min_length=1)
    annotation_status: Literal["DRAFT_REQUIRES_HUMAN_REVIEW", "HUMAN_REVIEWED_FROZEN"]
    reviewer_status: str = Field(min_length=1)
    # RQ1 fields
    no_update_expected: Optional[bool] = None
    must_inspect_entities: List[str] = Field(default_factory=list)
    objectively_invalidated_entities: List[str] = Field(default_factory=list)
    must_modify_entities: List[str] = Field(default_factory=list)
    optionally_modifiable_entities: List[str] = Field(default_factory=list)
    protected_existing_entities: List[str] = Field(default_factory=list)
    protected_facts: List[str] = Field(default_factory=list)
    allowed_new_content_types: List[str] = Field(default_factory=list)
    required_functional_constraints: List[str] = Field(default_factory=list)
    # RQ2 fields
    eligible_for_e2b_repair_rsr: Optional[bool] = None
    confirmed_conflicts: List[Dict[str, Any]] = Field(default_factory=list)
    valid_original_candidate_ops: List[str] = Field(default_factory=list)
    valid_existing_entities: List[str] = Field(default_factory=list)
    protected_history_and_player_facts: List[str] = Field(default_factory=list)
    allowed_repair_alternatives: List[RepairAlternativeAnnotation] = Field(default_factory=list)
    required_post_repair_constraints: List[str] = Field(default_factory=list)
    anti_evasion_rules: List[str] = Field(default_factory=list)
    uncertainty: Literal["low", "medium", "high"] = "low"
    disagreement: Optional[str] = None


class MetricResult(StrictModel):
    metric_name: str = Field(min_length=1)
    value: Optional[float] = None
    numerator: Optional[int] = None
    denominator: Optional[int] = None
    denominator_mode: Literal["fixed", "alternative_exempt", "all_runs", "success_only", "na"] = "fixed"
    status: Literal["COMPUTED", "NA_ZERO_DENOMINATOR", "NA_NOT_ELIGIBLE", "FAILED_RUN"] = "COMPUTED"
    notes: str = ""


class EvaluationResult(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    eval_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    architecture_id: str = Field(min_length=1)
    is_synthetic: bool = False
    oracle_mode: Literal["REAL_DETERMINISTIC", "OFFLINE_ORACLE", "MOCK_SYNTHETIC"] = "REAL_DETERMINISTIC"
    repair_success: Optional[bool] = None
    candidate_rejected: bool = False
    s1_preserved: bool = True
    chosen_alternative_id: Optional[str] = None
    metrics: List[MetricResult] = Field(default_factory=list)
    summary: str = Field(min_length=1)
