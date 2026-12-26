# 09 — Cross-stage Architecture Consistency Audit (Task 3.6 vs 3.7 vs 3.8)

**审核范围**：交叉比对 `task 3.6/`、`Task_3.7_Research/` 与 `Task_3.8_Research/` 的核心数据契约、模块职责边界、多层执行预算以及此前 14 项 Outstanding Engineering Issues 的关闭情况。  
**审核依据**：`audit_cross_file_consistency.py` 跨阶段比对输出及三阶段 Schema/示例文件实查。

---

## 1. 数据契约严重分裂清单（`P1-007` Major）

Task 3.8 在构建 PoC 与样例时**未沿用 Task 3.6 / Task 3.7 已定义的数据契约**，而是私自重新发明了一套简化结构，且未在报告中声明任何破坏性变更或转换适配器：

| 契约对象 | Task 3.6 / Task 3.7 规范 | Task 3.8 实际定义 | 冲突严重性 |
|---|---|---|---|
| **Agent 标识符** | `agent_world_combat`, `agent_npc_narrative`, `agent_quest_event`（`task_plan.schema.json`） | `world_combat_agent`, `npc_narrative_agent`, `quest_event_agent`, `llm_manager`（`repair_plan.schema.json`） | **零重叠**，RQ1 输出无法直接映射到 RQ2 |
| **Operation 字段名与枚举** | `op_id`, `op` (`create\|update\|deactivate\|remove\|noop`), `domain`, `temp_id` (`$tmp_*`), `target_id`, `payload`/`patch`, `reason` | `operation_id`, `op_type` (`create\|update\|deactivate\|remove\|no_op`), 无 `domain`, 无 `temp_id`, 合并为 `entity_id` 与 `payload` | **全面不兼容**，`noop` vs `no_op` 亦冲突 |
| **`runtime_adjustments` 类型** | **嵌套字典对象**：`{"npc_runtime": {"npc_bandit_kestrel": {...}}}` | **扁平对象数组**：`[{"adjustment_id": ..., "entity_id": ..., "field": ..., "value": ...}]` | **类型冲突**（`dict` vs `list`） |
| **Provenance 位置** | Task 3.7 `aggregated_content_update.json` 为顶层 `provenance` 映射字典 | Task 3.8 内联至每条 operation/adjustment 的 `agent_id`, `task_id` | 结构不一致 |
| **临时 ID (`$tmp_*`)** | Task 3.6/3.7 核心跨操作创建机制 | Task 3.8 **完全丢弃**，PoC 不支持 `$tmp_*` 解析 | 违反 Task 3.6/3.7 前置契约 |
| **声明式 Condition/Effect 原语** | Task 3.6 已接受核心约束（`allowed_condition_predicates`, `allowed_effect_ops`, 字典键 `objectives`） | Task 3.8 **完全丢弃**，退化为数组 `objectives: [{action, target_*}]` | **违反 Task 3.6 已接受技术约束** |
| **`WorldContext` 结构** | `world_snapshot` (`meta`, `post_action_runtime_state`), `world_history.recent_events`, `inventory` 为 `{id: qty}` 字典 | 扁平 `entities` 字典、`world_history` 为列表、`inventory` 为字符串数组 | Godot 接口无法直接对接 |

---

## 2. 前置 14 项 Outstanding Engineering Issues 交叉检查表

| # | 前置待解决问题（来自 Task 3.6 & 3.7） | Task 3.8 实际关闭状态 | 证据 |
|---|---|---|---|
| 1 | 完整世界上下文必须包含全部必要内容（非外部引用） | **PARTIALLY FIXED** | Task 3.8 `world_context.json` 为全量内联，但丢弃了 Task 3.6 完整域结构 |
| 2 | 候选补丁必须基于玩家行为提交后的版本及哈希 | **FIXED** | `A22`/`A23` PASS，SHA-256 绑定 S1 |
| 3 | 明确递归合并、数组替换、null、删除及重复写入语义 | **NOT FIXED (`P1-002`)** | PoC 仅做顶层浅覆盖，未定义递归合并/数组/null 语义 |
| 4 | 合法游戏对象循环引用不得误判为非法循环 | **FIXED** | `A11` / `ADV-01` PASS |
| 5 | Scheduler 执行入口必须强制验证任务图 | **NOT FIXED (`P1-001`)** | RQ2 `run_bounded_repair_loop` 未校验 `RepairPlan` DAG |
| 6 | 上游任务必须满足输出契约而非仅看是否抛异常 | **NOT FIXED (`P1-001`)** | RQ2 未实现多任务上游输出契约检查 |
| 7 | 区分真实公共 Validator 与 Mock Validator | **PARTIALLY FIXED** | `ValidationReport` 区分 `REAL_DETERMINISTIC` 与 `MOCK_SEMANTIC`，但 Schema 缺 `REAL_LLM_SEMANTIC`（`P1-010`） |
| 8 | `runtime_adjustments` 纳入写入冲突检测 | **PARTIALLY FIXED** | 顶层写冲突已纳入（`A05` PASS），但嵌套路径与 S1 保护绕过未修（`P0-001`, `P0-002`, `P1-002`） |
| 9 | No-op 判断覆盖所有实际修改 | **FIXED** | `is_effective_noop()` 覆盖 `operations` 与 `runtime_adjustments`（`A06` PASS） |
| 10 | 处理 Read-Write Dependency | **PARTIALLY FIXED** | 记录于 `read_write_overlaps`，但存在重复条目 bug（`P2-002`）且无真实语义消费 |
| 11 | 区分单 Agent 输出契约与聚合输出契约 | **PARTIALLY FIXED** | 有 `original_agent_outputs.json` 与 `conflicting_content_update.json`，但未给单 Agent 单独 Schema |
| 12 | 正式实验场景具备完整且合法输入 | **NOT FIXED (`P1-008`)** | 仅 3/16 场景完整可执行 |
| 13 | 消融实验不得同时改变多变量而不说明 | **PARTIALLY FIXED** | `R3` 相对 `R2` 同时加了依赖提示与权限锁，须在 Pilot 后用 `R3-NoEnforce` 分离 |
| 14 | Ground Truth 与待测模型输入隔离 | **FIXED (Static)** | 静态文件零泄露（`A25` PASS），运行态 Prompt 构建待实现后复查 |

---

## 3. 职责边界、执行预算嵌套与过度设计评估

- **职责边界**：Godot（权威状态）→ Python Backend（Dependency Extractor / LLM Manager / Scheduler / 3 Specialist Agents / Aggregator / Layer A+B Validator / Scope Analyzer / Repair Executor）→ Layer C Independent Oracle，整体职责清晰、无循环调用。
- **执行预算嵌套风险**：目前存在 5 层重试/迭代：(1) RQ1 `max_replans=1`；(2) RQ1 单任务 `max_retries=3`（Task 3.7 `task_plan.schema.json`）；(3) RQ2 `max_iterations=3`；(4) RQ2 `max_scope_expansions=1`；(5) API 传输退避重试与可选 Global Regeneration Fallback。若不设定**单次玩家检查点（Checkpoint）全局总 LLM 调用上限与总超时上限**，多层嵌套仍可能导致最坏情况下 15+ 次 LLM 调用，阻塞游戏体验。
- **过度设计评估**：Task 3.8 放弃独立 Repair Agent、放弃图数据库/RAG、放弃在线蒙特卡洛测试，总体复杂度克制；唯一需警惕的是不要在统一契约前同时维护两套互不兼容的 JSON Schema。
- **最终审核状态**：**FAIL**（跨阶段契约分裂 `P1-007` 必须在 Task 3.10 统一冻结为 v1.2 规范，禁止带着两套不兼容契约进入编码）。
