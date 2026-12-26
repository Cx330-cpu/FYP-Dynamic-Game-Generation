# File 06 — RQ1 Dependency-aware Multi-Agent Coordination Specification（Task 3.10.5）

## 1. 端到端协调流程

`WorldContext (S1)` → `DependencyExtractor (ContentDependencyGraph)` → `LLMManager (ImpactAnalysis)` → `LLMManager (TaskPlan DAG)` → `TaskPlanValidator (Mandatory Entry Check)` → `RuleBasedScheduler (Wave Execution + Max 1 Replan)` → `3 Specialist Agents (AgentOutput)` → `Task Output Validation` → `OutputAggregator (Conflict-checked Merge + Two-Phase $tmp_*)` → `Candidate ContentUpdateBundle (B0)`。

## 2. LLM Manager 输入与输出契约

- **输入**：完整客观 `WorldContext`（S1 完整七领域定义 + `runtime_state` + `PlayerObservation` + `world_history` + `EngineCapabilities`）、确定性提取的 `ContentDependencyGraph`（标注 `content_explicit` / `functional_prereq` 与合法循环）以及允许的输出 Schema。**严禁包含任何人工 Ground Truth。**
- **输出**：
  - `ImpactAnalysis`：包含 `no_update_needed: bool`（合理支持无需更新短路退出，不强制调用任何专业 Agent）、逐实体分桶（`impact_level: direct|indirect|none`；`action_disposition: inspect|update|preserve|uncertain`；`evidence`）以及 `candidate_semantic_dependencies`（LLM 推断的隐式语义关联，仅作临时候选不默认持久化）。
  - `TaskPlan`：包含 `temp_id_preallocations`（跨任务新建实体的 `$tmp_*` 预分配契约）与 `tasks[]`（`task_id`, `agent_id`, `depends_on`, `required_inputs`, `produced_outputs`, `read_set`, `write_set`, `allowed_domains`）。

## 3. 混合影响识别边界

- 确定性 `DependencyExtractor` 仅提供客观引用与关联候选范围，**严禁**替代 LLM 完成最终影响判断，也**严禁**将全部依赖邻居自动视为必须修改对象。
- 依赖邻域展示深度（如初始 1–2 跳）作为可配置工程参数在 Pilot 中校准，且因为完整 `WorldContext` 已全量提供，Manager 始终可结合语义检查更远实体。

## 4. 三类依赖严格分离与动态任务图校验

- **Content Dependency**：实体间引用与叙事关系，**允许合法循环**（例如区域 A 与区域 B 双向出口）。
- **Generation Task Dependency**：`TaskPlan.tasks[].depends_on`，**必须是严格无环 DAG**。
- **Functional Dependency**：任务前置条件与物品/区域可达性，交由 Layer A 功能验证器检验。
- **强制入口校验（`contracts/engine/scheduler.py::validate_task_plan`，关闭 Task 3.7 #1）**：
  1. 拒绝 `replan_count > 1`；
  2. 拒绝重复 `task_id` 与不存在的 `depends_on`；
  3. 拒绝环状 DAG（`graphlib.CycleError`）；
  4. 拒绝未在 `depends_on` 中声明的 `$task_id.output` 输入引用；
  5. 拒绝同一并行波次内两个任务声明相同 `write_set`（`PARALLEL_WRITE_CONFLICT`）；
  6. Read-Write 重叠仅作为潜在依赖或校验证据记录，不机械判错。

## 5. 确定性波次调度器（Rule-based Scheduler）

- 采用 Python 标准库 `graphlib.TopologicalSorter` 实现**波次调度（Wave-based Execution）**，第一版简洁可靠，最大并发 `max_parallel_tasks = 3`（对应 3 个专业 Agent）。
- **严格执行纪律**：
  - 执行入口强制调用 `validate_task_plan()`；
  - 上游任务完成后校验 `AgentOutput` Pydantic 契约及 `allowed_domains` 写入权限（关闭 Task 3.7 #2），**绝不以“未抛异常”判定成功**；
  - 向下游注入上游已验证输出，并明确区分 *Original S1 Facts* 与 *Upstream Uncommitted Candidate Outputs*；
  - 上游失败时自动阻断所有依赖下游（`DOWNSTREAM_BLOCKED`）；
  - 若发生任务失败且 `replan_count == 0` 且总预算充足，触发**最多 1 次有界 RQ1 重规划**。

## 6. 三个专业 Agent 职责与物品归属边界

| Agent ID | 负责领域 | 职责与核心约束 |
|---|---|---|
| `agent_world_combat` | `regions`, `encounters`, `items` | 区域空间布局/出口/锚点、敌人遭遇与掉落表、**物品定义**；不得直接篡改玩家真实库存 |
| `agent_npc_narrative` | `npcs`, `dialogues` | NPC 定义/关系/目标/行为、对话节点与声明式条件/效果；可合法引用已有或预分配 `$tmp_*` 物品 |
| `agent_quest_event` | `quests`, `world_events` | 任务定义/目标条件/奖励、世界事件与延迟触发；可合法引用已有或预分配 `$tmp_*` 实体 |

## 7. 冲突检测聚合器（OutputAggregator）

- 统一合并全部 `AgentOutput` 的 `operations`、`runtime_adjustments` 与 `declared_temp_ids` 为 `ContentUpdateBundle`，保留每条操作内联 `agent_id` 与 `task_id`。
- **严禁静默 Last-write-wins**：对相同路径写入相同值幂等去重；对同路径或父子路径异值写入、删除与修改并存、重复 `$tmp_*` 定义或 `runtime_adjustments` 冲突，一律记录为显式 `WRITE_CONFLICT` 供 Validator / RQ2 处理。
- **No-op 判定**：调用 `bundle.is_effective_noop()` 同时核查 `operations`（排除 `noop`）与 `runtime_adjustments` 均为空。

## 8. 公平 Single-Agent Baseline（G1）规范

`G1` 与 `G4` 共享同一 `WorldContext`、同一 `EngineCapabilities`、同一 `ContentUpdateBundle` 输出契约、同一 `SharedValidator` 与同一基础安全约束。允许 `G1` 在单次（或计算匹配对比时的多次）推理中自主理解全部七领域与依赖关系，不人为削弱其上下文或推理能力。
