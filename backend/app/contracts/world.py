"""
app/contracts/world.py (migrated from Task 3.10 contracts/models/world.py) — Unified 7-domain entity models, WorldSnapshot,
EngineCapabilities, PlayerObservation, and WorldContext (v1.2.0).
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import Field, field_validator

from .common import (
    CONTRACT_VERSION,
    SHA256_PATTERN,
    ConditionPrimitive,
    EffectPrimitive,
    EntityStatus,
    GridCoords,
    GridSize,
    StateStage,
    StrictModel,
)


# --- Domain 1: World & Map ---

class RegionExit(StrictModel):
    target_region_id: str = Field(min_length=1)
    entry_coords: GridCoords
    target_spawn: GridCoords
    locked: bool = False
    lock_item_id: Optional[str] = None
    unlock_condition: Optional[ConditionPrimitive] = None


class PoiAnchor(StrictModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    label: str = Field(min_length=1)


class SpatialLayout(StrictModel):
    """Structured spatial layout specification for Godot TileMapLayer instantiation."""
    layout_template: str = Field(default="open_chamber")
    walkable_bounds: Optional[Dict[str, int]] = None
    blocked_zones: List[Dict[str, Any]] = Field(default_factory=list)
    corridors: List[Dict[str, Any]] = Field(default_factory=list)


class RegionEntity(StrictModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    region_type: Literal["hub", "exploration", "dungeon", "settlement", "wilderness"]
    status: EntityStatus = EntityStatus.ACTIVE
    description: str = Field(min_length=1)
    grid_size: GridSize
    tile_theme: str = Field(min_length=1)
    spawn_point: GridCoords
    exits: Dict[str, RegionExit] = Field(default_factory=dict)
    poi_anchors: Dict[str, PoiAnchor] = Field(default_factory=dict)
    spatial_layout: Optional[SpatialLayout] = None
    managed_by: Literal["developer_base", "llm_generated"] = "developer_base"


# --- Domain 2: NPC & Character ---

class NpcRelationship(StrictModel):
    type: Literal["ally", "neutral", "rival", "hostile", "mentor", "dependent", "subordinate", "sympathizer"]
    affinity: int = Field(ge=-100, le=100)


class NpcEntity(StrictModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    faction: str = Field(min_length=1)
    archetype_prefab: str = Field(min_length=1)
    status: EntityStatus = EntityStatus.ACTIVE
    personality: str = Field(min_length=1)
    home_region_id: str = Field(min_length=1)
    default_position: GridCoords
    active_dialogue_id: Optional[str] = None
    inventory_stock: List[str] = Field(default_factory=list)
    relationships: Dict[str, NpcRelationship] = Field(default_factory=dict)
    goals: List[str] = Field(default_factory=list)
    allowed_behaviors: List[str] = Field(default_factory=list)


# --- Domain 3: Item & Reward ---

class ItemEntity(StrictModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    item_type: Literal["weapon", "consumable", "quest_item", "key", "material", "armor", "relic"]
    archetype_prefab: str = Field(min_length=1)
    status: EntityStatus = EntityStatus.ACTIVE
    description: str = Field(min_length=1)
    value_gold: int = Field(ge=0)
    stackable: bool = True
    effects: List[EffectPrimitive] = Field(default_factory=list)


# --- Domain 4: Narrative & Dialogue ---

class DialogueChoice(StrictModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    condition: Optional[ConditionPrimitive] = None
    next_node: Optional[str] = None
    effects: List[EffectPrimitive] = Field(default_factory=list)


class DialogueNode(StrictModel):
    text: str = Field(min_length=1)
    choices: List[DialogueChoice] = Field(default_factory=list)


class DialogueEntity(StrictModel):
    id: str = Field(min_length=1)
    speaker_npc_id: str = Field(min_length=1)
    status: EntityStatus = EntityStatus.ACTIVE
    entry_node: str = Field(min_length=1)
    nodes: Dict[str, DialogueNode] = Field(min_length=1)


# --- Domain 5: Quest & Objective ---

class QuestObjective(StrictModel):
    description: str = Field(min_length=1)
    completion_condition: ConditionPrimitive
    optional: bool = False


class QuestRewards(StrictModel):
    gold: int = Field(default=0, ge=0)
    items: List[str] = Field(default_factory=list)


class QuestEntity(StrictModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    giver_npc_id: str = Field(min_length=1)
    status: EntityStatus = EntityStatus.ACTIVE
    optional: bool = False
    description: str = ""
    objectives: Dict[str, QuestObjective] = Field(min_length=1)
    rewards: QuestRewards = Field(default_factory=QuestRewards)
    prerequisite_quest_ids: List[str] = Field(default_factory=list)
    failure_condition: Optional[ConditionPrimitive] = None


# --- Domain 6: Combat & Enemy ---

class EnemyGroup(StrictModel):
    archetype_prefab: str = Field(min_length=1)
    count: int = Field(ge=1, le=20)
    hp: int = Field(ge=1)
    damage: int = Field(ge=0)


class EncounterEntity(StrictModel):
    id: str = Field(min_length=1)
    region_id: str = Field(min_length=1)
    status: EntityStatus = EntityStatus.ACTIVE
    trigger_anchor: str = Field(min_length=1)
    leader_npc_id: Optional[str] = None
    enemies: List[EnemyGroup] = Field(min_length=1)
    loot_table: List[str] = Field(default_factory=list)


# --- Domain 7: World Event ---

class WorldEventEntity(StrictModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: EntityStatus = EntityStatus.ACTIVE
    description: str = Field(min_length=1)
    affected_region_ids: List[str] = Field(default_factory=list)
    affected_npc_ids: List[str] = Field(default_factory=list)
    trigger_condition: Optional[ConditionPrimitive] = None
    effects: List[EffectPrimitive] = Field(default_factory=list)
    delay_turns: int = Field(default=0, ge=0)


# --- Content Definitions & Runtime State ---

class ContentDefinitions(StrictModel):
    regions: Dict[str, RegionEntity] = Field(default_factory=dict)
    npcs: Dict[str, NpcEntity] = Field(default_factory=dict)
    items: Dict[str, ItemEntity] = Field(default_factory=dict)
    dialogues: Dict[str, DialogueEntity] = Field(default_factory=dict)
    quests: Dict[str, QuestEntity] = Field(default_factory=dict)
    encounters: Dict[str, EncounterEntity] = Field(default_factory=dict)
    world_events: Dict[str, WorldEventEntity] = Field(default_factory=dict)


class PlayerState(StrictModel):
    current_region_id: str = Field(min_length=1)
    position: GridCoords
    hp: int = Field(ge=0)
    max_hp: int = Field(ge=1)
    gold: int = Field(ge=0)
    equipped_weapon_id: Optional[str] = None
    inventory: Dict[str, int] = Field(default_factory=dict)


class NpcRuntimeState(StrictModel):
    region_id: str = Field(min_length=1)
    position: GridCoords
    alive: bool = True
    disposition_to_player: Literal["friendly", "neutral", "hostile", "wary"] = "neutral"
    affinity_to_player: int = Field(default=0, ge=-100, le=100)


class QuestRuntimeState(StrictModel):
    state: Literal["not_started", "in_progress", "completed", "failed", "abandoned"]
    completed_objectives: List[str] = Field(default_factory=list)


class EncounterRuntimeState(StrictModel):
    defeated: bool = False
    engaged: bool = False


class RuntimeState(StrictModel):
    player_state: PlayerState
    world_flags: Dict[str, Any] = Field(default_factory=dict)
    npc_runtime: Dict[str, NpcRuntimeState] = Field(default_factory=dict)
    quest_runtime: Dict[str, QuestRuntimeState] = Field(default_factory=dict)
    encounter_runtime: Dict[str, EncounterRuntimeState] = Field(default_factory=dict)
    faction_affinity: Dict[str, int] = Field(default_factory=dict)


class WorldHistoryEvent(StrictModel):
    event_seq: int = Field(ge=1)
    world_version: int = Field(ge=1)
    timestamp: str = Field(min_length=1)
    type: str = Field(min_length=1)
    actor: str = Field(min_length=1)
    region_id: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    immutable_entity_refs: List[str] = Field(default_factory=list)


class WorldHistory(StrictModel):
    compressed_summary: str = ""
    recent_events: List[WorldHistoryEvent] = Field(default_factory=list)
    immutable_history_ids: List[str] = Field(default_factory=list)


class WorldMeta(StrictModel):
    world_id: str = Field(min_length=1)
    world_family_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    macro_goal: str = Field(min_length=1)
    created_at: str = Field(min_length=1)
    seed_snapshot: bool = False


class WorldSnapshot(StrictModel):
    contract_version: str = Field(default=CONTRACT_VERSION)
    schema_version: str = Field(default=CONTRACT_VERSION)
    world_version: int = Field(ge=1)
    state_stage: StateStage = StateStage.S1_POST_PLAYER_ACTION
    state_hash: str = Field(min_length=1)
    meta: WorldMeta
    content_definitions: ContentDefinitions
    runtime_state: RuntimeState
    world_history: WorldHistory

    @field_validator("state_hash")
    @classmethod
    def check_hash_format(cls, v: str) -> str:
        if not SHA256_PATTERN.match(v):
            raise ValueError("state_hash must match sha256:<64 hex chars>")
        return v


class EngineCapabilities(StrictModel):
    # v1.2.1: the four lists without min_length are required but may be empty, because
    # the engine must not declare NPC prefabs, predicates, effect ops or patch ops it lacks.
    valid_tile_themes: List[str] = Field(min_length=1)
    valid_npc_prefabs: List[str]
    valid_enemy_prefabs: List[str] = Field(min_length=1)
    valid_item_prefabs: List[str] = Field(min_length=1)
    allowed_condition_predicates: List[str]
    allowed_effect_ops: List[str]
    allowed_patch_ops: List[str]
    immutable_paths: List[str] = Field(min_length=1)
    implemented_player_actions_status: str = "PYTHON_SCHEMA_SPECIFIED_PENDING_GODOT_RUNTIME_VERIFICATION"


class StateDeltaValue(StrictModel):
    from_value: Any = Field(alias="from")
    to_value: Any = Field(alias="to")


class PlayerObservation(StrictModel):
    observation_id: str = Field(min_length=1)
    world_version_before: int = Field(ge=1)
    world_version_after: int = Field(ge=1)
    action_type: str = Field(min_length=1)
    actor: str = "player"
    region_id: str = Field(min_length=1)
    target_ids: List[str] = Field(default_factory=list)
    committed_state_deltas: Dict[str, Any] = Field(default_factory=dict)
    summary: str = Field(min_length=1)


class WorldContext(StrictModel):
    """
    Authoritative full world context sent from Godot (S1) to Python LLM Backend.
    Strictly forbids Ground Truth fields via StrictModel (extra='forbid').
    """
    contract_version: str = Field(default=CONTRACT_VERSION)
    request_id: str = Field(min_length=1)
    checkpoint_type: Literal[
        "quest_milestone",
        "combat_resolved",
        "dialogue_completed",
        "region_transition",
        "world_event_triggered",
        "item_interaction",
        "manual_debug",
    ] = "dialogue_completed"
    world_snapshot: WorldSnapshot
    player_observation: PlayerObservation
    engine_capabilities: EngineCapabilities
