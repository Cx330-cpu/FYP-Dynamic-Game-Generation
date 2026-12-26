# File 05 — Multi-Agent Coordination Specification（Task 3.7.5）

**设计依据**：综合 LLMCompiler（EV-01）、Flow（EV-11）、CoAgent（EV-12）、Concurrency Position（EV-13）、SagaLLM（EV-14）、Scaling Agent Systems（EV-15）、MAST（EV-16）、Orchestrated Reality（EV-22）与 Collaborating Action by Action（EV-25）。关联决策：`DD-01` 至 `DD-13`。

---

## 1. 候选架构方案比较与实验定位

| 候选架构 | 核心机制 | 优点 | 风险与局限 | 本项目定位 |
| :--- | :--- | :--- | :--- | :--- |
| **Arch A：Single-Agent Baseline** | 单一 LLM 接收完整 `world_context` + `player_observation`，自主分析影响并一次输出完整 `ContentUpdateBundle` | 零跨 Agent 通信开销、无并发写冲突、延迟与 Token 低（EV-15） | 长上下文与多领域复杂更新时易出现注意力收窄（EV-14）或遗漏间接影响 | **正式主要对照组（必须实现，严禁人为削弱）** |
| **Arch B：Fixed Multi-Agent Pipeline** | 3 个专业 Agent 按固定顺序（`world_combat → npc_narrative → quest_event`）依次串行执行 | 实现简单、无并行写冲突 | 无法按实际影响跳过无关 Agent（浪费 Token/延迟），固定顺序无法适配反向因果场景 | **最小必要消融组 1（区分“专业分工”与“动态依赖调度”）** |
| **Arch C：No-Dep-Graph Parallel MAS** | Manager 仅分配任务给专业 Agent 并行执行，不提供显式内容依赖图也不建任务间数据依赖边 | 并行延迟低 | 易遗漏间接影响、产生 Stale Read 与跨 Agent 写/引用冲突（EV-12, EV-15 误差放大 17.2×） | **最小必要消融组 2（隔离“显式依赖感知协调”净贡献）** |
| **Arch D：Proposed Dependency-aware MAS（推荐候选架构）** | 确定性显式依赖投影 → `manager_agent`（Hybrid 影响识别 + 动态 DAG 规划）→ `rule_based_scheduler`（校验 + 读写集并发控制 + 异步波次调度）→ 3 专业 Agent → `output_aggregator`（溯源+冲突检测）→ 公共 `common_validator` | 动态跳过无关域、按真实依赖混合并行/串行、统一快照隔离、完整溯源支持 Task 3.8 | 额外规划调用带来固定开销；在简单单域场景可能不如 Single-Agent（EV-15，待实验验证） | **Proposed 候选研究架构** |

---

## 2. 推荐架构端到端协调生命周期

```text
[Godot 4.3 Engine] (已确定性提交玩家真实行为 → world_version = v, state_hash = H_v)
   │  Export Full WorldContext (展开完整 content_definitions) + PlayerObservation
   ▼
[Stage 1: ExplicitDependencyExtractor] (确定性 Python, O(|V|+|E|))
   │  构建内存 ContentDependencyGraph + 提取客观种子与 1–2 跳显式依赖三元组
   ▼
[Stage 2: LLM Manager (manager_agent)] (结构化输出, T=0.2)
   │  输出 ImpactAnalysisResult + Dynamic TaskPlan (含 preallocated_ids, read_set, write_set, depends_on)
   ├── 若 no_update_needed == true ──► 直接返回空 ContentUpdateBundle (0 内容 Agent 调用)
   ▼
[Stage 3: Rule-based Scheduler & TaskGraphValidator] (确定性 Python, graphlib.TopologicalSorter)
   │  校验：无缺失引用 / 无环 / 写域权限合法 / 同波次并发任务 write_set 互斥
   │  若图非法 ──► 附结构化错误反馈触发 Manager 重规划 (最多 1 次)
   ▼
[Stage 4: Wave-based Asynchronous Execution Engine] (Python asyncio)
   │  Snapshot Isolation：所有 Agent 读取同一只读基线快照 (world_version = v)
   │  同波次就绪任务并发执行；下游任务仅在全部上游 completed 后启动，并注入上游结构化 outputs
   │  若上游失败 ──► 工程重试(≤2次) → 仍失败则阻断传递下游 (blocked_by_upstream)
   ▼
[Stage 5: Deterministic OutputAggregator] (单写入者聚合, 借鉴 EV-22)
   │  收集全部局部 AgentTaskOutput → 检测同实体/同字段互斥写 & 停用-引用冲突
   │  附加 provenance (op_id → task_id, agent_id) → 产出统一 ContentUpdateBundle
   ▼
[Stage 6: Common 5-Layer Content Validator] (Task 3.6 公共验证器, 含 Normalization)
   ├── Valid == true  ──► 返回 Godot Copy-on-Write 双缓冲原子提交 (world_version → v+1)
   └── Valid == false 或聚合冲突 ──► 输出 ConflictReport + Provenance + DependencyGraph 移交 Task 3.8 (RQ2)
                                     (未接入 RQ2 时安全拒收补丁，100% 保留玩家已提交行为！)
```

---

## 3. 信息交换、共享工作区与并发生成控制（DD-11, DD-12）

### 3.1 中间信息交换策略（为什么选择“只读基线快照 + 显式上游输出注入”）
本项目已确定使用 Full World State Context，无需 RAG 检索框架（Section 3.1）。针对多 Agent 中间结果传递，比较五种方式后推荐 **“统一只读基线快照 + 局部任务契约 + 上游结构化输出注入（Shared Workspace Pattern）”** `[Adapted Method — EV-01, EV-12, EV-25]`：
- **所有专业 Agent 接收**：(1) 同一份不可变基线 `world_context`（版本 `v`，保障零版本漂移）；(2) 专属 `TaskNode` 目标与 `preallocated_ids` 契约；(3) 仅当存在显式 `depends_on` 边时，由 `SharedWorkspace` 注入上游已完成任务的精确 JSON `outputs`（而非整段对话日志，避免 Context Growth 与自然语言通信退化 EV-25）。
- **禁止自由文本群聊**：Agent 之间不直接发自然语言消息，全部通过结构化 JSON `AgentTaskOutput` 与 `SharedWorkspace` 交互（EV-25）。

### 3.2 七类并发生成冲突的预防与捕获机制（借鉴 CoAgent EV-12 & Concurrency Position EV-13）
鉴于本项目为单人单进程本地后端且世界状态是内存 JSON 字典，**无需引入重型分布式共识或 2PL 锁**，通过四层轻量机制解决并发问题：

| 并发风险 | 预防/捕获层 | 具体机制 |
| :--- | :--- | :--- |
| 1. 同一对象的重复修改（Lost Update） | Scheduler + Aggregator | 静态写域互斥（DD-07）+ 并发任务 `write_set` 交集检查；聚合期若遇同 `(domain, entity_id, field)` 不同值写入，**禁止静默覆盖**，直接报 `WRITE_WRITE_CONFLICT`。 |
| 2. 同一属性的矛盾修改 | Aggregator | 遵循 Task 3.6 修订第 3 条语义：嵌套字典按键递归合并并检测叶子键冲突；数组整替换检测同数组双写冲突；`null` 显式保留为字段置空，不作删除语义。 |
| 3. 引用不存在的新建 ID | Manager + Scheduler | Manager 预分配 `$tmp_*` 契约；消费方须声明 `data_dependency` 或使用预分配 ID；公共 Validator 第 2 层检查所有 `$tmp_*` 必有对应 `create`。 |
| 4. A 停用对象，B 仍引用该对象 | Aggregator + Validator | 聚合期交叉扫描所有 `deactivate`/`remove` 目标集合与同批 `create`/`update` 的外键引用，捕获 `DEACTIVATE_REFERENCE_CONFLICT`。 |
| 5. 不同 Agent 对同一世界事实理解分歧 | Snapshot Isolation + Manager | 统一只读后动作基线快照 + Manager 统一分发 `ImpactAnalysisResult` 关键事实摘要。 |
| 6. 任务条件与战斗/物品配置不一致 | DAG 串行化 | `agent_quest_event` 通过 `data_dependency` 消费 `agent_world_combat` 已产出的精确 `encounter_id`、`item_id`、`region_id` 字段。 |
| 7. 未声明的隐式语义矛盾 | Common Validator + Task 3.8 | 聚合后交由公共验证器及后续 Task 3.8 语义冲突识别器捕获，本阶段输出完整 `ConflictReport` 与 `provenance`。 |

---

## 4. 失败处理分层规范（严格维护 RQ1/RQ2 边界，DD-13）

| 故障层级 | 典型场景 | 处理策略（Task 3.7 范围内） | 是否触发 RQ2？ |
| :--- | :--- | :--- | :---: |
| **L1：工程执行故障** | API 超时、网络抖动、非法 JSON 语法、Pydantic 局部字段缺失 | 单任务局部重试（`max_retries = 2`，附带 Pydantic 错误提示）；不重跑已完成的其他任务。 | 否 |
| **L2：任务图与调度故障** | Manager 输出环依赖/悬空任务 ID/写集越权/并发写冲突；或上游任务重试耗尽失败 | 入口图非法：带结构化错误触发 Manager 局部重规划（**最多 1 次**）；运行期上游失败：Scheduler 立即将传递后继标为 `blocked_by_upstream` 阻止错误执行，并最多触发 1 次局部重规划。 | 否 |
| **L3：内容与语义冲突** | 聚合期捕获 `WRITE_WRITE_CONFLICT` / `DEACTIVATE_REFERENCE_CONFLICT`；公共 Validator 拒绝补丁；或 Godot 报告世界版本已过期（`base_world_version` 不匹配） | 版本过期直接丢弃过期补丁；内容/验证冲突打包为标准 `ConflictReport`（含 `op_id`, `task_id`, `agent_id`, `entity_ref`, `error_layer`, `dependency_closure`）交由 **Task 3.8**；在未启用 Task 3.8 时安全拒收并保留玩家已提交状态。 | **是（交由 Task 3.8）** |

---

## 5. 最小可实现模块划分与核心伪代码

| 模块 | 来源属性 | 核心输入 → 输出 |
| :--- | :--- | :--- |
| `ExplicitDependencyExtractor` | `Engineering Decision` (基于 `NetworkX`) | `WorldContext` → `ContentDependencyGraph` + 1–2 跳三元组 |
| `ManagerAgent` | `Research Component` | `WorldContext` + `PlayerObservation` + 显式三元组 → `(ImpactAnalysisResult, TaskPlan)` |
| `RuleBasedScheduler` | `Existing Method` (`graphlib` + `asyncio`) | `TaskPlan` + `SharedWorkspace` → `TaskExecutionTrace` + `List[AgentTaskOutput]` |
| `SpecialisedContentAgent` (×3) | `Adapted Method` (Pydantic v2 结构化输出) | `WorldContext` + `TaskNode` + 上游 `outputs` → `AgentTaskOutput` |
| `OutputAggregator` | `Engineering Decision` | `List[AgentTaskOutput]` → `ContentUpdateBundle` + `provenance`（或 `ConflictReport`） |
| `CommonContentValidator` | `Accepted Existing Constraint` (Task 3.6) | `(WorldContext, ContentUpdateBundle)` → `ValidationReport` |

```python
async def coordinate_world_update(world_ctx: WorldContext, obs: PlayerObservation) -> CoordinationOutcome:
    # 1. Deterministic explicit dependency projection (NO hard-coded domain routing)
    dep_graph = ExplicitDependencyExtractor.build(world_ctx)
    seed_triples = dep_graph.extract_seed_neighborhood(obs, max_hops=2)

    # 2. LLM Manager: Impact Identification + Dynamic Task Plan
    impact, plan = await manager_agent.plan(world_ctx, obs, seed_triples)
    if impact.no_update_needed or not plan.tasks:
        return CoordinationOutcome.noop(world_ctx.base_world_version, world_ctx.base_state_hash)

    # 3. Deterministic Task Graph Validation (bounded replan <= 1)
    validation = scheduler.validate_plan(plan, world_ctx)
    if not validation.valid:
        impact, plan = await manager_agent.replan(world_ctx, obs, seed_triples, validation.errors)
        validation = scheduler.validate_plan(plan, world_ctx)
        if not validation.valid:
            return CoordinationOutcome.planning_failed(validation.errors)

    # 4. Asynchronous Wave Execution over Snapshot-Isolated SharedWorkspace
    workspace = SharedWorkspace(base_snapshot=world_ctx, preallocated_ids=plan.preallocated_ids)
    outputs, trace = await scheduler.execute_dag(plan, workspace, specialised_agents)

    # 5. Deterministic Aggregation with Provenance & Conflict Detection
    agg = OutputAggregator.merge(world_ctx, outputs)
    if agg.conflicts:
        return CoordinationOutcome.handoff_to_task_3_8(agg.conflicts, dep_graph, plan, trace)

    # 6. Common 5-Layer Validator (Task 3.6)
    val_report = common_validator.validate(world_ctx, agg.bundle)
    if not val_report.valid:
        return CoordinationOutcome.handoff_to_task_3_8(val_report.errors, dep_graph, plan, trace)
    return CoordinationOutcome.ready_for_godot_commit(agg.bundle, trace)
```

---

## 6. 完整端到端对比案例（Oakwatch Frontier，对应 `examples/` 全套数据）

> **声明**：本案例为人工构造的内部一致端到端演练，旨在清晰展示两套架构在相同输入下的运作方式，**不预设 Single-Agent 必然失败，也不预设 Proposed Multi-Agent 必然成功**。

### 6.1 共享输入（两架构 100% 一致）
- **初始世界**（`examples/world_context.json`，已修复 Task 3.6 已知问题，内联全部内容定义，锚定玩家行为提交后状态 `world_version: 2`, `base_state_hash: sha256:a545a78ee9fecff0c0f1a4d42793216d9ac71e0d512a8ef931167d4960ba3e2c`）：
  - **2 个区域**：`reg_hub_oakwatch`（据点）、`reg_whispering_ruins`（遗迹）；
  - **4 名 NPC**：`npc_elder_rowan`（长老）、`npc_smith_talia`（铁匠，不受影响）、`npc_bandit_kestrel`（土匪首领）、`npc_scout_maren`（哨兵，无指向 Kestrel 的显式外键但台词隐含监视土匪）；
  - **2 个已有任务**：`quest_recover_seal`（夺回第一封印）、`quest_forge_ore`（Talia 矿石任务，明确不受影响）；
  - **4 件物品**：`item_iron_blade`、`item_healing_herb`、`item_ancient_seal`、`item_copper_ore`；
  - **4 段对话**、**2 个战斗遭遇**（`enc_ruins_bandits` 与明确不受影响的 `enc_forest_slimes`）、**1 个世界事件**（`evt_ruins_seal_missing`）。
- **未预设完整分支的合法玩家行为**（`examples/player_observation.json`）：玩家未讨伐土匪，而是在 `reg_whispering_ruins` 与 `npc_bandit_kestrel` 谈判，支付 30 金币和平换取 `item_ancient_seal`，置位 `kestrel_spared_and_paid = true`，完成 `obj_obtain_seal`，且零战斗伤亡。

### 6.2 Proposed Dependency-aware MAS 执行全过程
1. **显式与候选语义依赖**（`examples/content_dependency_graph.json`）：确定性提取 29 条 `confirmed_explicit` 边（图共含 22 个节点、30 条边，含 3 处合法对象循环：`reg_hub_oakwatch ↔ reg_whispering_ruins`、`npc_elder_rowan ↔ npc_bandit_kestrel`、`npc_elder_rowan ↔ dlg_rowan_intro`）；Manager 另提出 1 条带台词证据的 `candidate_semantic` 边 `(dlg_maren_watch → npc_bandit_kestrel)`。
2. **影响识别**（`examples/impact_analysis.json`）：
   - Direct：`npc_bandit_kestrel`, `dlg_kestrel_confront`, `item_ancient_seal`, `quest_recover_seal`；
   - Indirect：`enc_ruins_bandits`（1 跳 `led_by` → 停用）、`reg_whispering_ruins`（1 跳 → 新增暗门出口）、`npc_elder_rowan` & `dlg_rowan_intro`（2 跳 `given_by`/`social_relation` → 更新对话）、`evt_ruins_seal_missing`（1 跳 → 状态演进）、`dlg_maren_watch`（隐式语义 → 归入 `inspect_only`）；
   - Preserved：`npc_smith_talia`, `dlg_talia_shop`, `quest_forge_ore`, `item_iron_blade`, `item_copper_ore`, `enc_forest_slimes`（**100% 保持原样**）。
3. **动态任务图与混合并/串行调度**（`examples/task_plan.json` & `examples/task_execution_trace.json`）：
   - 预分配 `$tmp_reg_smuggler_shrine`, `$tmp_item_sunstone_key`, `$tmp_enc_shrine_warden`, `$tmp_dlg_rowan_truce`, `$tmp_dlg_kestrel_ally`, `$tmp_quest_shrine_pact`, `$tmp_evt_truce_rumor`。
   - **Wave 1（并行）**：`task_01`（`agent_world_combat`：建新神殿/钥匙/守卫、更新遗迹出口、停用土匪营地）∥ `task_02`（`agent_npc_narrative`：更新 Rowan 与 Kestrel 的角色/对话及 Kestrel 好感）。
   - **Wave 2（并行，依赖 Wave 1）**：`task_03`（`agent_quest_event`, `depends_on: [task_01]`：消费 `$task_01` 产出的精确新实体构建 `$tmp_quest_shrine_pact`）∥ `task_04`（`agent_quest_event`, `depends_on: [task_01, task_02]`：创建世界事件 `$tmp_evt_truce_rumor`）。
4. **聚合与候选世界**（`examples/agent_outputs.json` → `examples/aggregated_content_update.json` → `examples/candidate_updated_world.json`）：11 条带 `provenance` 的操作无写冲突合并为统一 `ContentUpdateBundle`，解析全部 `$tmp_*` 为 `*_v3` 规范 ID，保留玩家金币（15）与历史事件，保留所有 6 个未受影响实体。
5. **潜在冲突与 RQ2 交接**（`examples/coordination_conflict_example.json`）：若无写集限制或依赖边缺失，可能出现 `agent_npc_narrative` 与 `agent_quest_event` 同时修改 `npc_bandit_kestrel.role`，或新任务误引用已被 `task_01` 停用的 `enc_ruins_bandits`；此时聚合器/验证器将冲突证据、涉事 `op_id/task_id/agent_id` 与 `ContentDependencyGraph` 一并移交 Task 3.8。

### 6.3 Single-Agent Baseline 在同一输入下的工作方式
- **输入**：完全相同的 `examples/world_context.json` + `examples/player_observation.json`（含完整内联定义、玩家行为后状态与白名单）。
- **执行**：单一 LLM 在一次（或匹配算力变体的多次自省）推理中，自主识别直接与间接影响、规划跨 6 个领域的联动变更，并直接输出同格式的 `ContentUpdateBundle`（11 条操作 + `runtime_adjustments`），经同一个 5 层 `Common Content Validator` 检验。
- **客观优劣权衡**：Single-Agent 仅需 1 次 LLM 调用、无跨 Agent 信息传递损耗且无写冲突风险；但在多跳间接联动（如同时维护双向出口、停用遭遇、更新长老对话、绑定新任务条件谓词且不误改 Talia/Maren）时，是否存在遗漏间接影响或跨字段不一致，正是 RQ1 正式实验需要实证测量的核心问题。
