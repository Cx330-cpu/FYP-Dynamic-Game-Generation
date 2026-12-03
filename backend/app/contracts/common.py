"""
app/contracts/common.py — Shared enums, primitives and provenance for Unified Contract v1.2.0.
Migrated from Task 3.10 contracts/models/common.py; canonical hashing now lives in
app/core/hashing.py and is re-exported here for API compatibility.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.hashing import canonical_json_bytes, compute_world_state_hash  # noqa: F401
from app.core.version import CONTRACT_VERSION

TEMP_ID_PATTERN = re.compile(r"^\$tmp_[a-z][a-z0-9_]{1,60}$")
SHA256_PATTERN = re.compile(r"^sha256:[a-f0-9]{64}$")


class StrictModel(BaseModel):
    """Base model forbidding unknown fields to enforce strict contracts and GT isolation."""
    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=True)


class AgentId(str, Enum):
    LLM_MANAGER = "llm_manager"
    AGENT_WORLD_COMBAT = "agent_world_combat"
    AGENT_NPC_NARRATIVE = "agent_npc_narrative"
    AGENT_QUEST_EVENT = "agent_quest_event"
    SINGLE_AGENT_BASELINE = "single_agent_baseline"
    SYSTEM_DETERMINISTIC = "system_deterministic"


class DomainName(str, Enum):
    REGIONS = "regions"
    NPCS = "npcs"
    ITEMS = "items"
    DIALOGUES = "dialogues"
    QUESTS = "quests"
    ENCOUNTERS = "encounters"
    WORLD_EVENTS = "world_events"


class PatchOp(str, Enum):
    CREATE = "create"
    UPDATE = "update"
    DEACTIVATE = "deactivate"
    REMOVE = "remove"
    NOOP = "noop"


class EntityStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    COMPLETED = "completed"
    FAILED = "failed"
    REMOVED = "removed"


class StateStage(str, Enum):
    S0_PRE_PLAYER_ACTION = "S0_PRE_PLAYER_ACTION"
    S1_POST_PLAYER_ACTION = "S1_POST_PLAYER_ACTION"
    CANDIDATE_UNCOMMITTED = "CANDIDATE_UNCOMMITTED"
    S2_COMMITTED = "S2_COMMITTED"


class ValidationMode(str, Enum):
    REAL_DETERMINISTIC = "REAL_DETERMINISTIC"
    REAL_LLM_SEMANTIC = "REAL_LLM_SEMANTIC"
    MOCK_SEMANTIC = "MOCK_SEMANTIC"
    OFFLINE_ORACLE = "OFFLINE_ORACLE"


class EvidenceStatus(str, Enum):
    DETERMINISTICALLY_PROVEN = "DETERMINISTICALLY_PROVEN"
    CANDIDATE_SEMANTIC = "CANDIDATE_SEMANTIC"
    SUSPECTED_UNCERTAIN = "SUSPECTED_UNCERTAIN"


class ConflictCategory(str, Enum):
    STRUCTURAL = "STRUCTURAL"
    WRITE_CONFLICT = "WRITE_CONFLICT"
    WORLD_STATE = "WORLD_STATE"
    FUNCTIONAL = "FUNCTIONAL"
    SEMANTIC = "SEMANTIC"


class ConflictSeverity(str, Enum):
    BLOCKING = "BLOCKING"
    WARNING = "WARNING"
    INFO = "INFO"


class RepairGranularity(str, Enum):
    OPERATION_LEVEL = "OPERATION_LEVEL"
    FIELD_LEVEL = "FIELD_LEVEL"


class RepairActionType(str, Enum):
    MODIFY_OPERATION_PAYLOAD = "MODIFY_OPERATION_PAYLOAD"
    REPLACE_OPERATION = "REPLACE_OPERATION"
    REMOVE_OPERATION = "REMOVE_OPERATION"
    ADD_OPERATION = "ADD_OPERATION"
    MODIFY_RUNTIME_ADJUSTMENT = "MODIFY_RUNTIME_ADJUSTMENT"
    REMOVE_RUNTIME_ADJUSTMENT = "REMOVE_RUNTIME_ADJUSTMENT"


class ExecutionTerminationStatus(str, Enum):
    COMMITTED = "COMMITTED"
    CANDIDATE_READY = "CANDIDATE_READY"
    REPAIRED_CANDIDATE_READY = "REPAIRED_CANDIDATE_READY"
    NO_UPDATE_NEEDED = "NO_UPDATE_NEEDED"
    REJECTED_KEEP_S1 = "REJECTED_KEEP_S1"
    STALE_WORLD_REJECTED = "STALE_WORLD_REJECTED"
    CANCELLED = "CANCELLED"
    FAILED_BUDGET_EXHAUSTED = "FAILED_BUDGET_EXHAUSTED"
    FAILED_SYSTEM_ERROR = "FAILED_SYSTEM_ERROR"


class GridCoords(StrictModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)


class GridSize(StrictModel):
    width: int = Field(ge=4, le=256)
    height: int = Field(ge=4, le=256)


class ConditionPrimitive(StrictModel):
    """Declarative condition primitive preserved from Task 3.6 and unified in v1.2."""
    predicate: Literal[
        "has_item",
        "in_region",
        "flag_equals",
        "encounter_defeated",
        "player_gold_gte",
        "npc_affinity_gte",
        "npc_alive",
        "all_of",
        "any_of",
    ]
    item_id: Optional[str] = None
    quantity: Optional[int] = Field(default=None, ge=1)
    region_id: Optional[str] = None
    key: Optional[str] = None
    value: Optional[Any] = None
    encounter_id: Optional[str] = None
    amount: Optional[int] = Field(default=None, ge=0)
    npc_id: Optional[str] = None
    min_affinity: Optional[int] = None
    conditions: Optional[List["ConditionPrimitive"]] = None

    @model_validator(mode="after")
    def validate_predicate_args(self) -> "ConditionPrimitive":
        p = self.predicate
        if p == "has_item" and not self.item_id:
            raise ValueError("has_item requires item_id")
        if p == "in_region" and not self.region_id:
            raise ValueError("in_region requires region_id")
        if p == "flag_equals" and self.key is None:
            raise ValueError("flag_equals requires key")
        if p == "encounter_defeated" and not self.encounter_id:
            raise ValueError("encounter_defeated requires encounter_id")
        if p == "player_gold_gte" and self.amount is None:
            raise ValueError("player_gold_gte requires amount")
        if p == "npc_affinity_gte" and (not self.npc_id or self.min_affinity is None):
            raise ValueError("npc_affinity_gte requires npc_id and min_affinity")
        if p == "npc_alive" and not self.npc_id:
            raise ValueError("npc_alive requires npc_id")
        if p in ("all_of", "any_of") and not self.conditions:
            raise ValueError(f"{p} requires non-empty conditions list")
        return self


class EffectPrimitive(StrictModel):
    """Declarative effect primitive executed deterministically by Godot 4.3."""
    op: Literal[
        "set_flag",
        "give_item",
        "remove_item",
        "modify_gold",
        "modify_npc_affinity",
        "trigger_encounter",
        "unlock_exit",
        "heal_player",
    ]
    key: Optional[str] = None
    value: Optional[Any] = None
    item_id: Optional[str] = None
    quantity: Optional[int] = Field(default=None, ge=1)
    delta: Optional[int] = None
    npc_id: Optional[str] = None
    encounter_id: Optional[str] = None
    region_id: Optional[str] = None
    exit_id: Optional[str] = None
    amount: Optional[int] = Field(default=None, ge=1)


class ProvenanceRecord(StrictModel):
    """Mandatory inline provenance (closes Audit P1-005)."""
    agent_id: AgentId
    task_id: str = Field(min_length=1)
    origin_op_id: Optional[str] = None
    repair_task_id: Optional[str] = None
    repair_iteration: Optional[int] = Field(default=None, ge=1)


ConditionPrimitive.model_rebuild()
