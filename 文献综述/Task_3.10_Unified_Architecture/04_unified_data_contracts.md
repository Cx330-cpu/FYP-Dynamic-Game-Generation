# File 04 — Unified Domain Model & Data Contracts（Task 3.10.3）

## 1. 唯一权威源与版本体系（`v1.2.0`）

- **唯一权威源（Single Source of Truth）**：`contracts/models/*.py`（**Pydantic v2** 严格模型，基类 `StrictModel` 强制 `extra="forbid"`）。
- **JSON Schema 自动导出**：`contracts/export_schemas.py` 自动导出 22 份 Draft 2020-12 Schema 至 `contracts/schemas/*.schema.json`，严禁手工并行维护多套 Schema。
- **GDScript 校验边界**：Godot 4.3 读取 JSON 后校验 `contract_version == "1.2.0"`、检查必选顶层键与类型、拒绝不支持版本并转换为 Godot 资源/字典对象；复杂跨对象引用与业务约束由公共 Validator 执行。
- **五类版本概念严格区分（见 `contracts/contract_version.json`）**：`contract_version` (`1.2.0`)、`schema_version` (`1.2.0`)、`world_version`（权威修订号）、`experiment_dataset_version` (`1.0.0-pilot-migrated-v1.2`)、`source_commit`（Git Commit，待 `IMP-400` 填入）。

## 2. 已解决的全部跨阶段命名与结构冲突

| 冲突项 | Task 3.6/3.7 旧表示 | Task 3.8 旧表示 | Unified `v1.2.0` 最终规范 |
|---|---|---|---|
| **Agent ID** | `agent_world_combat` 等 | `world_combat_agent` 等 | 统一为 `llm_manager`, `agent_world_combat`, `agent_npc_narrative`, `agent_quest_event`, `single_agent_baseline`, `system_deterministic` |
| **Operation ID** | `op_id` | `operation_id` | 统一为 `op_id` |
| **Operation Type** | `op` (`noop`) | `op_type` (`no_op`) | 统一为 `op` (`create \| update \| deactivate \| remove \| noop`) |
| **Target Entity** | `target_id` | `entity_id` | 统一为 `target_id`（支持 `$tmp_*`） |
| **Domain** | 必填 `domain` | 部分操作缺失 | 必填 `domain: DomainName` |
| **Runtime Adjustments** | 嵌套字典 | `entity_id` + `field` 扁平数组 | 统一为路径数组 `RuntimeAdjustment(adjustment_id, path, value, agent_id, task_id, reason)` |
| **Provenance** | 独立字典映射 | 混合/缺失 | 强制内联 `agent_id` + `task_id` 至每条 `ContentOperation` 与 `RuntimeAdjustment`（关闭 `P1-005`） |
| **Runtime State** | `post_action_runtime_state` | `runtime_state` | 统一字段名 `runtime_state`，以 `state_stage` 区分 S0/S1/Candidate/S2 |
| **Temporary ID** | `$tmp_*` | PoC 丢弃 | 恢复 `$tmp_*` 并实现两阶段注册+引用解析，支持合法内容循环 |
| **Validation/Repair 枚举** | — | 缺失 `REAL_LLM_SEMANTIC` / `FIELD_LEVEL` | 全部补齐，并在 `RepairAction` 中强制按 `action_type` 条件校验载荷（关闭 `P1-010`） |

## 3. 七大动态内容领域实体规范与 22 份逻辑契约

22 份逻辑契约全部位于 `contracts/models/` 并同步导出至 `contracts/schemas/`：`WorldSnapshot`, `EngineCapabilities`, `PlayerObservation`, `WorldContext`, `ContentDependencyGraph`, `ImpactAnalysis`, `TaskPlan`, `AgentOutput`, `ContentOperation`, `RuntimeAdjustment`, `ContentUpdateBundle`, `ValidationReport`, `ConflictRecord`, `RepairScope`, `RepairPlan`, `RepairPatch`, `ExecutionTrace`, `ExperimentConfig`, `ExperimentRunRecord`, `EvaluationAnnotation`, `EvaluationResult`, `MetricResult`。

| 领域 | 契约模型 | 固定定义与核心可变属性 | 运行态与不可变约束 | 合法删除/停用语义 |
|---|---|---|---|---|
| **1. World & Map** | `RegionEntity` | `grid_size`, `tile_theme`, `spawn_point`, `exits`, `poi_anchors`, `spatial_layout` | 玩家当前所在区域禁止 `remove`/`deactivate` | 优先 `deactivate`；无外部引用方可 `remove` |
| **2. NPC & Character** | `NpcEntity` | `role`, `faction`, `archetype_prefab`, `personality`, `home_region_id`, `active_dialogue_id`, `relationships`, `goals`, `allowed_behaviors` | `npc_runtime[id]` 维护 `alive`/`affinity`；**已死亡 NPC 禁止复活** | 死亡/离场优先 `deactivate` |
| **3. Item & Reward** | `ItemEntity` | `item_type`, `archetype_prefab`, `value_gold`, `stackable`, `effects`（定义归 `agent_world_combat`） | **真实归属仅由 `player_state.inventory` 维护，严禁 LLM 篡改库存** | 玩家持有或任务引用物品禁止 `remove` |
| **4. Narrative & Dialogue** | `DialogueEntity` | `speaker_npc_id`, `entry_node`, `nodes`（`choices`, `ConditionPrimitive`, `EffectPrimitive`） | 条件实时求值 | 原地更新 `nodes` 或 `deactivate` |
| **5. Quest & Objective** | `QuestEntity` | `giver_npc_id`, `optional`, `objectives`, `rewards`, `prerequisite_quest_ids`, `failure_condition` | `quest_runtime[id]` 维护状态；**已完成任务不可逆转** | 必要任务（`optional=false`）禁止修复中静默删除 |
| **6. Combat & Enemy** | `EncounterEntity` | `region_id`, `trigger_anchor`, `leader_npc_id`, `enemies`, `loot_table` | `encounter_runtime[id]` 维护 `defeated`；**已击败遭遇不可重置** | 和平解决后 `deactivate` |
| **7. World Event** | `WorldEventEntity` | `affected_region_ids`, `affected_npc_ids`, `trigger_condition`, `effects`, `delay_turns` | 由 `world_flags` 与延迟计数器驱动 | 结束后置 `completed` 或 `inactive` |

## 4. 形式化补丁语义、两阶段 `$tmp_*` 解析与跨语言哈希

1. **补丁语义（`contracts/engine/patch_processor.py`）**：对象递归合并（`recursive_merge`）；数组原子替换；`null` 保留用于可空字段，键删除使用 `"__DELETE__"`；同路径同值幂等，同路径或父子路径异值报 `WRITE_CONFLICT`（`P1-002`）；`is_effective_noop()` 同时校验 `operations` 与 `runtime_adjustments`。
2. **两阶段 `$tmp_*` 解析**：Phase 1 注册全部新建 `$tmp_*` 并检测重名冲突；Phase 2 全量重写引用并检测未解析 `$tmp_*`。无需拓扑排序，原生支持合法对象循环（如双向区域出口）。
3. **跨语言规范化哈希**：仅对 `world_version`, `state_stage`, `content_definitions`, `runtime_state`, `world_history` 递归键排序、整数浮点统一归一化为整数、非整数保留 6 位小数、无空白 UTF-8 JSON 计算 `SHA-256`。`tests/test_contracts.py` 已通过 Python `int` vs Godot `float` 一致性测试向量。
