# Legacy Contract to Unified v1.2.0 Mapping (`migration/contract_mapping.md`)

本表记录 Task 3.6、Task 3.7、Task 3.8 及 Task 3.9 Bridge (`1.1.0-task3.9-bridge`) 向统一契约 **`v1.2.0`** 的完整无损字段与枚举映射规则。禁止静默丢弃无法识别的字段；凡发生语义转换或不可逆假设处，均在 `migration_report.json` 中显式登记。

## 1. Agent ID 映射
| Legacy Source | Legacy Value | Unified `v1.2.0` Value | Lossless? |
|---|---|---|---|
| Task 3.8 | `world_combat_agent` | `agent_world_combat` | Yes |
| Task 3.8 | `npc_narrative_agent` | `agent_npc_narrative` | Yes |
| Task 3.8 | `quest_event_agent` | `agent_quest_event` | Yes |
| Task 3.7 / 3.9 | `agent_world_combat` / `agent_npc_narrative` / `agent_quest_event` | 原样保留 | Yes |
| Task 3.7 / 3.8 | `manager` / `coordinator` | `llm_manager` | Yes |

## 2. ContentOperation 字段与操作类型映射
| Legacy Source | Legacy Field / Value | Unified `v1.2.0` Field / Value | Notes |
|---|---|---|---|
| Task 3.8 | `operation_id` | `op_id` | 唯一操作标识 |
| Task 3.8 | `op_type` (`no_op`) | `op` (`noop`) | 统一 5 动词：`create|update|deactivate|remove|noop` |
| Task 3.8 | `entity_id` | `target_id` | 统一目标实体 ID（支持 `$tmp_*`） |
| Task 3.8 | `payload` | `patch` | 统一补丁载荷 |
| Task 3.8 | 缺失 `domain` | 依实体前缀（`reg_`→`regions`, `npc_`→`npcs`, `item_`→`items`, `dlg_`→`dialogues`, `quest_`→`quests`, `enc_`→`encounters`, `evt_`→`world_events`）或目标世界查表推断 | 若无法唯一推断则报错，禁止猜测 |
| Task 3.6 / 3.7 | `provenance` 独立字典 | 内联 `agent_id` + `task_id` 至每条 `ContentOperation` 与 `RuntimeAdjustment` | 满足 Audit `P1-005` |

## 3. RuntimeAdjustments 映射
| Legacy Source | Legacy Format | Unified `v1.2.0` Format |
|---|---|---|
| Task 3.6 / 3.7 | 嵌套字典 `{"world_flags": {"k": true}}` | 展平为路径数组 `[{"adjustment_id": "adj_001", "path": "world_flags.k", "value": true, "agent_id": "...", "task_id": "...", "reason": "..."}]` |
| Task 3.8 | 扁平对象数组 `[{"entity_id": "npc_x", "field": "alive", "value": false}]` | 转为标准点分路径 `path: "npc_runtime.npc_x.alive"`（或依据实体领域归属映射） |
| Task 3.9 Bridge | 路径数组 `[{"adjustment_id", "path", "value", "agent_id", "task_id", "reason"}]` | 直接校验并保留（零损） |

## 4. WorldSnapshot 与状态阶段映射
- `post_action_runtime_state`（Task 3.6/3.7）统一为 `runtime_state`，并通过 `state_stage`（`S0_PRE_PLAYER_ACTION` | `S1_POST_PLAYER_ACTION` | `CANDIDATE_UNCOMMITTED` | `S2_COMMITTED`）明确语义阶段。
- 新增 `contract_version: "1.2.0"`、`schema_version: "1.2.0"`，并依据统一跨语言规范（键排序、整数浮点规范化、UTF-8 无空白 JSON）重新计算 `state_hash`。

## 5. ValidationReport 与 RepairScope 枚举补齐（Audit `P1-010`）
- `ValidationMode` 补齐 `REAL_LLM_SEMANTIC` 与 `OFFLINE_ORACLE`。
- `RepairGranularity` 补齐 `FIELD_LEVEL`。
- `RepairAction` 增加按 `action_type` 条件校验（`ADD_OPERATION` 必含非空 `new_operation`；`REPLACE_OPERATION` 强制 `new_operation.target_id == target_entity_id`）。
