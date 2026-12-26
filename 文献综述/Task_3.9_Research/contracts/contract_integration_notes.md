# Contract Integration Notes for Task 3.10

## 1. Current Bridge Contract (`1.1.0-task3.9-bridge`)
To prevent further contract divergence (Audit Issue `P1-007`), Task 3.9 aligns all world snapshots and candidate bundles with the canonical **Task 3.6 / Task 3.7** structure:
- **World Representation**: `content_definitions` (7 domains: `regions`, `npcs`, `items`, `dialogues`, `quests`, `encounters`, `world_events`), `runtime_state` (`player_state` with `{item_id: qty}` inventory dict, `world_flags`, `npc_runtime`, `quest_runtime`, `encounter_runtime`), and `world_history.recent_events`.
- **Agent Identifiers**: `agent_world_combat`, `agent_npc_narrative`, `agent_quest_event` (plus `llm_manager` for coordination/scope selection).
- **Operation Contract**: `op_id`, `op` (`create|update|deactivate|remove|noop`), `domain`, `target_id`, `patch`, plus inline provenance (`agent_id`, `task_id`) to satisfy Audit `P1-005`.
- **Declarative Condition/Effect Primitives**: Preserved verbatim from Task 3.6 (`has_item`, `in_region`, `flag_equals`, `npc_alive`, `all_of`, etc.).

## 2. Mandatory Task 3.10 Unification Requirements
Before live LLM / Godot 4.3 execution, Task 3.10 MUST freeze unified contract **v1.2** resolving:
1. **Task 3.8 Alignment**: Migrate Task 3.8 PoC fields (`operation_id` → `op_id`, `op_type` → `op`, `no_op` → `noop`, `world_combat_agent` → `agent_world_combat`) and restore `$tmp_*` temporary ID resolution + declarative Condition/Effect primitives.
2. **`runtime_adjustments` Canonical Format**: Standardize on list of typed path-scoped adjustments (`adjustment_id`, `path`, `value`, `agent_id`, `task_id`, `reason`) so immutable-path checks (`P0-001`, `P0-002`) and nested write conflict checks (`P1-002`) apply uniformly.
3. **Patch Merge & Delete Semantics**: Formalize recursive merge vs. array replacement vs. `null` deletion rules (`P1-002`).
4. **Single-Agent vs. Aggregated Bundle Schema**: Separate per-agent output schema from aggregated `ContentUpdateBundle` schema while retaining `provenance`.
5. **ValidationReport Schema Upgrade**: Add `REAL_LLM_SEMANTIC` and `FIELD_LEVEL` enums and conditional `RepairPatch` constraints (`P1-010`).
6. **Godot 4.3 Checkpoint API**: Freeze exact FastAPI request/response payloads and state-hash canonicalization between GDScript and Python.

## 3. Fields Marked for Post-3.10 Migration
- `world_snapshot_after_action.runtime_state` vs. Task 3.7 `world_snapshot.post_action_runtime_state` (unify field name in v1.2).
- `model_id`, `model_version`, `prompt_version`, `source_commit` in `configs/*.json` (currently `TBD_*`).
