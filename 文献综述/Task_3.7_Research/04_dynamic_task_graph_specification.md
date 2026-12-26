# File 04 — Dynamic Generation Task Graph Specification（Task 3.7.4）

**设计依据**：基于 LLMCompiler（EV-01）、Flow（EV-11）、AutoWorldBuilder（EV-04）、Scaling Agent Systems（EV-15）、MAST（EV-16）、VillagerAgent（EV-17）与 `graphlib.TopologicalSorter`（EV-27）。关联决策：`DD-07`、`DD-08`、`DD-09`、`DD-10`。

---

## 1. Agent 专业分工研究与最小可行配置（DD-07）

### 1.1 候选 Agent 组织方案比较
当前游戏覆盖 7 个动态内容领域（Regions, NPCs, Dialogues, Quests, Encounters, Items, World Events），但文献提供了强有力的反面证据：**绝不应为体现“多智能体”而机械拆分出 7 个独立 Agent**。
- **Scaling Agent Systems（EV-15）** 在 260 组受控实验中证明，多智能体协调轮数随 Agent 数量呈超线性幂律增长 $T = 2.72(n+0.5)^{1.724}$，超过 **3–4 个 Agent** 后协调税迅速压倒并行收益；
- **VillagerAgent（EV-17）** 在 Table 2 与 Table 6 中证明，过多 Agent（8 个）与过度分散的异构能力会显著拉低任务完成率（56.67% → 36.67%）；
- **MAST（EV-16）** 揭示职责边界重叠（FM-1.2）与信息传递遗漏（FM-2.4）是跨 Agent 失败主因。

| 候选配置 | Agent 组成 | 领域耦合处理 | 跨 Agent 写冲突风险 | Token 与延迟开销 | 推荐结论 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **方案 1：7 领域 1:1 拆分**（7 内容 + 1 Manager = 8 Agents） | Region, NPC, Dialogue, Quest, Encounter, Item, Event + Manager | 极差：NPC 与 Dialogue 强耦合、Region/Encounter/Item 强耦合，跨 Agent 依赖边激增 | **极高** | 极高（违背 EV-15 拐点） | **不推荐** |
| **方案 2：3 高内聚内容 Agent + 1 Manager（共 4 LLM Agents）** | (1) `agent_world_combat`（Regions, Encounters, Items）；(2) `agent_npc_narrative`（NPCs, Dialogues）；(3) `agent_quest_event`（Quests, World Events）；(4) `manager_agent` | **极佳**：同层强耦合实体内聚在同一 Agent 内，跨 Agent 仅保留清晰的层级数据契约 | **低（写域互斥）** | **低-中（处于 EV-15 最佳 3–4 Agent 区间）** | **推荐最小可行方案（`Requires User Approval`）** |
| **方案 3：动态自由生成 Agent 角色**（Flow / AutoGen 模式） | 每次运行时由 LLM 发明新角色名 | 不可控：角色写域无固定 Schema 权限边界 | 高 | 中-高 | **不推荐**（不利于实验可重复性与写集权限检查） |

### 1.2 推荐 3+1 Agent 写域权限边界（Deny-First，借鉴 Orchestrated Reality EV-22）
- **`manager_agent`**（温度 `0.2`）：只读完整 `world_context` 与显式依赖图；负责影响识别、任务分解、预分配 `$tmp_*` 契约与提议任务 DAG；**不直接输出游戏内容补丁**。
- **`agent_world_combat`**（温度 `0.3` 空间/数值收敛）：独占写域 `regions`, `encounters`, `items`；负责空间拓扑、POI 锚点、遭遇配置、掉落表与物品定义。
- **`agent_npc_narrative`**（温度 `0.7` 叙事表达）：独占写域 `npcs`, `dialogues` 与白名单 `runtime_adjustments.npc_runtime`；负责 NPC 状态/关系与分支对话树。
- **`agent_quest_event`**（温度 `0.4` 逻辑+叙事平衡）：独占写域 `quests`, `world_events`；负责组合声明式可执行条件/动作原语构建任务目标与世界事件。

---

## 2. 任务分解原则与粒度控制（Task Decomposition）

- **最小合理粒度**：采用 **“按（受影响聚合目标 × 专业 Agent 写域）”** 划分任务，而非“1 个实体 = 1 个任务”或“1 个领域固定 1 个任务”。
  - 例：`task_01`（`agent_world_combat`）在单次调用内统筹创建 `$tmp_reg_smuggler_shrine`、`$tmp_item_sunstone_key`、`$tmp_enc_shrine_warden` 并更新 `reg_whispering_ruins.exits` 与停用 `enc_ruins_bandits`——因为它们共享空间坐标与 POI 锚点，合并为一个高内聚任务可消除 4 次冗余 LLM 调用与坐标漂移风险。
- **单 Agent 多任务支持**：允许同一专业 Agent 承担多个独立任务（例如 `task_03` 创建新任务 `$tmp_quest_shrine_pact`，`task_04` 创建世界事件 `$tmp_evt_truce_rumor`，两者均分配给 `agent_quest_event` 且互无写集重叠，可按依赖波次并行执行，借鉴 Flow 克隆实例思想 EV-11）。
- **无更新短路（No Update Needed）**：当 `ImpactAnalysisResult.no_update_needed == true` 时，Manager 返回 `tasks: []`，Scheduler 0 次调用任何内容 Agent，直接产出空 `ContentUpdateBundle(no_update_needed=true)`。

---

## 3. 生成任务依赖语义与合法对象循环解耦（DD-09）

依据 **Flow Theorem 3.1（EV-11）**，每增加一条不必要的任务依赖边都会严格降低任务图期望完成率并牺牲并行度。因此，**仅在满足以下四类实质约束之一时，才允许建立有向任务边 `(t_src → t_dst)`**：

| 任务依赖类型 (`dep_type`) | 触发条件 | 示例 |
| :--- | :--- | :--- |
| **`data_dependency`** | 下游任务 `t_dst` 需要消费上游任务 `t_src` 生成的**具体结构化字段**（如新区域 POI 锚点、新遭遇 ID/条件、新物品定义），通过 `$task_id.outputs.<key>` 引用（EV-01） | `task_03`（创建任务目标）依赖 `task_01`（创建区域、遭遇、物品） |
| **`write_after_read` / `write_after_write`** | 两个任务声明的 `read_set`/`write_set` 在同一实体上存在 RW 或 WW 交集，必须序列化以防 Stale Read / Lost Update（EV-12） | 若两任务均需修改 `npc_elder_rowan`，必须显式串行 |
| **`lifecycle_order`** | 上游任务停用或变更某实体状态，下游任务需基于该变更决定后续内容 | `task_01` 停用 `enc_ruins_bandits` 后，`task_04` 撰写停战流言事件 |
| **`semantic_coordination`** | 上游先确立核心叙事决策或契约，下游再据此细化（仅在无法通过预分配 ID 契约解耦时使用） | `task_02` 确定 Kestrel 转为线人后，`task_04` 汇总涉及双方阵营的世界事件 |

### 合法对象循环引用的解耦机制（EV-28, DD-09）
当游戏内容存在合法循环（如 `npc_elder_rowan ↔ dlg_rowan_truce`、`reg_whispering_ruins ↔ $tmp_reg_smuggler_shrine`，或新 NPC 与新 Quest 互指）时：
1. **域内闭环**：同属一个 Agent 写域的互指（如 `npc_elder_rowan` 与 `$tmp_dlg_rowan_truce` 同属 `agent_npc_narrative`；双向区域出口同属 `agent_world_combat`）直接由单一任务一次生成，零任务环。
2. **跨 Agent 互指**：由 `manager_agent` 在 `TaskPlan.preallocated_ids` 中**提前分配稳定临时 ID（`$tmp_*`）及最小共享契约（ID + 名称 + 领域类型）**。例如，若 `agent_npc_narrative` 仅需在台词中提及新神殿名称与位置，则消费预分配契约即可与 `agent_world_combat` **并行执行**；若 `agent_quest_event` 需绑定可执行条件 `encounter_defeated($tmp_enc_shrine_warden)`，则添加单向 `data_dependency` 边 `task_01 → task_03`，保持任务图严格无环（DAG）。

---

## 4. 动态任务图级别选型与 Scheduler 职责边界（DD-08, DD-10）

### 4.1 动态性级别对比
- **静态固定工作流**（DepPrompt-RPG）：无法跳过无关 Agent，无并行收益。
- **运行前一次性动态 DAG + 有限失败重规划（Max Replan = 1，推荐，DD-08）**：借鉴 LLMCompiler（EV-01）与 AutoWorldBuilder（EV-04），规划开销固定为 1 次 Manager 调用，延迟低、实验可重复性强，同时保留 1 次局部重规划应对任务图校验失败或关键上游失败。
- **每步全局重规划**（Flow 每批重算）：延迟与 Token 显著上升（Flow Table 9），对单次游戏检查点属过度设计。
- **自由多轮对话协商**：已被证明降低成功率 >15%（EV-25）且产生 41%–86.7% 失败率（EV-16）。

### 4.2 Manager vs. Rule-based Scheduler 职责边界（DD-10）

| 职责项 | LLM Manager | Rule-based Scheduler（纯确定性 Python） |
| :--- | :---: | :---: |
| 理解玩家行为、识别受影响实体 | **负责** | 禁止 |
| 决定需要创建哪些任务、分配给哪个专业 Agent | **负责** | 禁止（严禁硬编码业务规则） |
| 提议任务依赖边与预分配 `$tmp_*` 契约 | **负责** | 禁止 |
| 校验任务 ID 唯一性、不存在的依赖引用、自依赖、非法任务环（`graphlib.CycleError`） | 禁止 | **负责** |
| 校验 Agent 写域权限（Deny-first）与并发任务的 `write_set` 写集冲突 | 禁止 | **负责** |
| 计算就绪任务集（`TopologicalSorter.get_ready()`）并异步并行调度（`asyncio.gather`） | 禁止 | **负责** |
| 校验并注入 `$task_id.outputs.*` 上游结果 | 禁止 | **负责** |
| 管理任务生命周期状态机（`pending → ready → running → completed | failed | blocked_by_upstream | cancelled`） | 禁止 | **负责** |
| 上游任务失败时自动将所有传递后继标为 `blocked_by_upstream`（绝不错误执行）并决定是否请求 Manager 有限重规划（≤1 次） | 接收重规划请求 | **负责阻断与触发** |

---

## 5. 任务图数据契约与典型结构示例

完整机器可读 Schema 见 `contracts/task_plan.schema.json`。核心节点字段：`task_id`, `assigned_agent`, `objective`, `target_domains[]`, `read_set[]`, `write_set[]`, `creates_temp_ids[]`, `depends_on[]`（含 `upstream_task_id`, `dep_type`, `required_outputs[]`）, `max_retries`, `timeout_sec`。

### 覆盖全部七类典型任务图结构（对应 `examples/` 机器可读文件）
1. **无更新需求（No Update Needed）**：`no_update_needed: true, tasks: []`（见 `examples/evaluation_scenarios.json` 场景 `SC-01` 及 PoC 测试 `T1`）。
2. **单一任务**：单节点无边，如仅更新 `npc_elder_rowan` 对话（PoC 测试 `T2`）。
3. **纯并行任务**：`task_A`（`write_set: [reg_whispering_ruins]`）∥ `task_B`（`write_set: [npc_elder_rowan]`），无依赖边、写集互斥，同一 Wave 并发执行（PoC 测试 `T3/T5`）。
4. **纯串行任务**：`task_01` → `task_03`（`data_dependency` 引用 `$tmp_enc_shrine_warden` 与 `$tmp_item_sunstone_key`）（PoC 测试 `T4`）。
5. **混合依赖（主端到端案例，见 `examples/task_plan.json`）**：
   - Wave 1（并行）：`task_01`（`agent_world_combat`）∥ `task_02`（`agent_npc_narrative`）
   - Wave 2（并行，依赖 Wave 1）：`task_03`（`agent_quest_event`, `depends_on: [task_01]`）∥ `task_04`（`agent_quest_event`, `depends_on: [task_01, task_02]`）
6. **合法游戏对象循环不导致任务环**：`examples/content_dependency_graph.json` 中存在 3 处合法对象环（`reg_hub_oakwatch ↔ reg_whispering_ruins`、`npc_elder_rowan ↔ npc_bandit_kestrel`、`npc_elder_rowan ↔ dlg_rowan_intro`），但 `examples/task_plan.json` 经 `graphlib.TopologicalSorter` 验证严格无环（PoC 测试 `T9`）。
7. **非法任务图反例（见 `examples/invalid_task_graph.json`）**：包含 (a) 指向不存在任务 `task_99`、(b) 2 节点任务循环 `task_a ↔ task_b`、(c) 自依赖 `task_self → task_self`、(d) 缺失必需上游输出契约，均由 Scheduler 入口校验器精确拦截并拒绝执行（PoC 测试 `T7`）。

---

## 6. 与 `ContentUpdateBundle` 及 Task 3.8（RQ2）的接口
- 每个已完成的 `task_id` 产出局部 `AgentTaskOutput`（`contracts/agent_output.schema.json`），经 `OutputAggregator` 合并为符合 Task 3.6 修订契约的统一 `ContentUpdateBundle`，并在 `provenance` 中保留 `op_id → {task_id, agent_id, upstream_task_ids}` 映射。
- 若后续聚合或公共 Validator 报出冲突，Task 3.8（RQ2）可直接联合 `TaskPlan`、`TaskExecutionTrace` 与 `ContentDependencyGraph` 定位肇事任务、污染传播下游及最小修复子图。
