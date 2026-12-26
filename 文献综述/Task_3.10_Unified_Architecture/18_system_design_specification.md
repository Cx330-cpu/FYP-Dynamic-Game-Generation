# File 18 — Unified System Design Specification (SDS Master Entry Document, `v1.2.0`)

**文档定位**：本文件是计算机科学本科毕业设计《基于大型语言模型的依赖感知多智能体动态游戏内容生成与更新机制》的**唯一最终系统设计主规范（Unified SDS）**，作为 Coding Agent 的直接主入口。实施时只需以本文件及本交付包内的专题文档与 `contracts/` 为准，**无需回溯阅读旧的 Task 3.6–3.9 历史文档**。

---

## 1. 研究目标、研究问题与设计红线

- **核心原则**：*Fixed Mechanics, Generative Content, Persistent History*。游戏引擎确定性执行固定机制与真实玩家行为；LLM 理解行为与世界状态并增量生成/修改七大动态内容领域（World & Map、NPC & Character、Narrative & Dialogue、Quest & Objective、Combat & Enemy、Item & Reward、World Event）。
- **RQ1 — Dependency-aware Multi-Agent Coordination**：研究如何识别玩家行为所影响的游戏内容，并依据内容依赖及生成任务依赖协调多个专业 Agent 完成增量更新。
- **RQ2 — Dependency-aware Conflict Identification and Repair**：研究如何识别多智能体游戏内容更新中的冲突，并利用验证结果及依赖关系确定必要修复范围，同时保留仍然有效的内容。（注：最终论文定稿前须与最新正式 Proposal 原文核对精确措辞，`DEC-U11`。）
- **明确非目标（红线）**：不引入独立图数据库、向量数据库、外部 RAG、独立 World Understanding Agent、常驻 Repair Agent、分布式消息队列或运行时 GDScript 代码生成。

---

## 2. 最终五层最小充分架构与模块边界

详见 `02_system_architecture.md`（7 幅 Mermaid 视图）与 `03_module_specification.md`（16 个逻辑模块）：
1. **Layer 1 — Godot 4.3 Game Runtime（权威状态唯一所有者）**：`WorldRegistry & StateExporter`（`MOD-L1-01`）、`PlayerObservationRecorder & CheckpointController`（`MOD-L1-02`）、`ContentLoader & AtomicPatchApplier`（`MOD-L1-03`）、七领域 `Domain Runtimes`（`MOD-L1-04`）。
2. **Layer 2 — Python Shared Infrastructure**：`FastAPI Interface & v1.2 Contracts`（`MOD-L2-01`）、`WorldContextBuilder & DependencyExtractor`（`MOD-L2-02`）、`ModelClient & ExecutionBudget & ProvenanceLogger`（`MOD-L2-03`）、`PatchProcessor & CanonicalHasher`（`MOD-L2-04`）。
3. **Layer 3 — RQ1 Coordination**：`LLMManager`（`MOD-L3-01`）、确定性 `TaskPlanValidator & RuleBasedScheduler`（`MOD-L3-02`）、3 个专业 Agent + 冲突检测 `OutputAggregator`（`MOD-L3-03`）。
4. **Layer 4 — RQ2 Validation & Repair**：只读 `SharedValidator`（Layer A 确定性+有限功能可达性 + Layer B 真实 LLM 语义 Critic，`MOD-L4-01`）、`RepairController` + 两阶段 `ScopeEnforcer` + `IntentPreservationGate`（`MOD-L4-02`，复用现有 1 Manager + 3 Agents）。
5. **Layer 5 — Research Evaluation**：公平 `SingleAgentBaseline`（G1）与 `ArchitectureAdapters`（`MOD-L5-01`）、`ScenarioLoader` + 双层 `GroundTruthIsolator` + `ExperimentRunner`（`MOD-L5-02`）、离线 `IndependentEvaluationOracle`（Layer C）与 `MetricsCalculator`（`MOD-L5-03`）。

---

## 3. 唯一权威数据契约（`v1.2.0`）

权威代码：`contracts/models/*.py`（Pydantic v2 `StrictModel(extra="forbid")`），自动导出 22 份 JSON Schema 至 `contracts/schemas/`（详见 `04_unified_data_contracts.md`）：
- **统一 Agent ID**：`llm_manager`, `agent_world_combat`（Regions/Encounters/Items 定义）, `agent_npc_narrative`（NPCs/Relationships/Dialogues）, `agent_quest_event`（Quests/Objectives/World Events）, `single_agent_baseline`, `system_deterministic`。
- **统一操作契约**：`ContentOperation(op_id, op, domain, target_id, patch, agent_id, task_id, reason)`，支持 5 动词 `create|update|deactivate|remove|noop` 与两阶段 `$tmp_*` 解析（原生支持双向区域出口等合法内容循环）。
- **统一运行态调整**：路径数组 `RuntimeAdjustment(adjustment_id, path, value, agent_id, task_id, reason)`，与 `operations` 统一受不可变路径与嵌套写冲突检查。
- **形式化补丁语义**：对象递归合并、数组整体替换、`null` 保留可空字段、键删除使用 `"__DELETE__"`、`is_effective_noop()` 同时核查 `operations` 与 `runtime_adjustments`。
- **跨语言哈希**：对 `world_version`, `state_stage`, `content_definitions`, `runtime_state`, `world_history` 递归键排序并把整数浮点归一化为整数（消除 GDScript `10.0` vs Python `10` 差异）后计算 UTF-8 无空白 JSON `SHA-256`。

---

## 4. 状态保护与 Godot ↔ Python 协议

详见 `05_godot_backend_protocol.md` 与 `08_state_lifecycle_and_error_handling.md`：
- **四阶段状态生命周期**：`S0`（行为前）→ `S1`（Godot 提交真实玩家行为后）→ `CANDIDATE_UNCOMMITTED`（Python 纯函数隔离投影与局部修复）→ `S2`（Godot CAS 检查 + Staging + Atomic Commit 成功后）。**任何失败一律保留 S1，严禁回滚 S0 或逆转玩家真实结果。**
- **本地 REST 接口**：`POST /v1/world/update`（支持 `202 Accepted` 轻量异步轮询）、`GET /v1/world/update/{request_id}`、`POST /v1/world/update/{request_id}/cancel`、`POST /v1/validate`、`GET /v1/health`。
- **统一资源预算**：默认 `total_update_timeout_sec=60`, `max_llm_calls=12`, `api_retry_limit=2`, `rq1_replan_limit=1`, `rq2_repair_iteration_limit=3`, `rq2_scope_expansion_limit=1`（计入 3 轮内）, `max_parallel_tasks=3`。

---

## 5. RQ1 与 RQ2 核心执行机制

- **RQ1（`06_rq1_coordination_specification.md`）**：显式 `DependencyExtractor` 提供客观引用范围 → `LLMManager` 混合推理产出 `ImpactAnalysis`（支持 `no_update_needed` 短路）与 `TaskPlan` DAG → `RuleBasedScheduler` 入口强制校验环/并行写冲突/未声明输入依赖，波次并发执行并校验上游真实输出契约，失败阻断下游并最多触发 1 次重规划 → `OutputAggregator` 冲突检测合并（严禁静默 Last-write-wins）。
- **RQ2（`07_rq2_repair_specification.md`）**：
  - Layer A 强制覆盖不可变历史（含 `create` 与 `runtime_adjustments`，`P0-001`）、死亡 NPC 禁复活与已击败遭遇保护（`P0-002`）、点分路径嵌套写冲突（`P1-002`）、强制内联溯源（`P1-005`）与有界锁钥 Fixpoint BFS + 目标 NPC 可达性（`P0-005`）；
  - Layer B 独立语义 Critic 使用 `REAL_LLM_SEMANTIC` 模式，要求原文引证并区分角色主观认知与客观事实；
  - 复用现有 Manager + Scheduler + 3 Agents 按 `OPERATION_LEVEL`（主）/`FIELD_LEVEL`（辅）执行局部修复，强制通过 `validate_repair_plan()`（`P1-001`）、**两阶段范围控制**（应用前权限 + 应用后隔离状态 Diff，`P0-003`）、**意图保护门禁**（拦截全删规避 `P0-004` 与静默删必要任务 `P1-003`）及**完整候选全局重验**。

---

## 6. 实验边界、工程验收与开发起步顺序

- **实验边界（`09_experiment_integration.md`）**：E1（`G1` vs `G4`，6×3=36 次，强制关 RQ2）；E2-A（8×3=24 次含负例）；E2-B（`R1/R2/R3`，7×3=63 次，冻结相同输入且统一禁全局回退，负例不入 RSR 分母）；物理+双层逻辑 GT 隔离；修正 Impact F1 完全遗漏为 `0.0`；并列报告双轨分母 `RSR`/`CVOPR`/`EVCPR`。18 场景已全部无损迁移至 `migration/migrated_datasets/`。
- **工程验收（`11_master_issue_register.md`, `12_acceptance_test_specification.md`）**：28 项主问题（含 Task 3.8 独立审核全部 23 项问题）均已关联具体实施任务与 `AT-*` 测试；Python 侧参考引擎 5/5 校验脚本与 34/34 单测已实测 `PASS`；Godot 实机（`AT-GOD-001`）与真实 LLM（`AT-LLM-001`）须在后续阶段关闭。
- **Coding Agent 起步路线（`13_implementation_roadmap.md`, `14_coding_agent_instructions.md`）**：
  1. 立即领取 **`IMP-400`**（实地盘点 `Cx330-cpu/FYP-Dynamic-Game-Generation` 仓库现状）；
  2. 并行实施 **`IMP-601`**（移植 `v1.2.0` 契约与 PatchProcessor）与 **`IMP-401`**（Godot `WorldRegistry` 与跨语言哈希）；
  3. 推进 **`IMP-602`** + **`IMP-501`** → **`IMP-701`**（G1 Thin Vertical Slice 实机打通）→ **`IMP-801/802`**（RQ1）→ **`IMP-901/902`**（RQ2）→ **`IMP-1001/1002`**（Pilot 与正式实验）→ **`IMP-1101`**（七领域完善与论文修正）。
