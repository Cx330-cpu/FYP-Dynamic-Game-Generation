# File 03 — Module Specification（Task 3.10.2）

完整机器可读模块清单见 `machine_readable/module_registry.json`（共 16 个核心逻辑模块，按五层组织，避免过度拆分为独立服务）。

## Layer 1 — Godot Game Runtime

### `MOD-L1-01` WorldRegistry & StateExporter
- **Responsibility**：维护七领域实体与 `RuntimeState`、`WorldHistory` 的唯一权威内存注册表；在 S1 导出完整 `WorldContext` 并计算/校验 `world_version` 与 `state_hash`。
- **Inputs**：玩家真实行为提交事件、已验证的 `ContentUpdateBundle`。
- **Outputs**：权威 `WorldSnapshot`（S0/S1/S2）与 `WorldContext` JSON。
- **Dependencies**：无（底层权威状态层）。
- **State Ownership**：独占权威世界状态（S0/S1/S2）。
- **Public Interface**：`export_world_context(checkpoint_type, observation) -> Dictionary`, `get_world_version() -> int`, `compute_canonical_hash() -> String`。
- **Error Behaviour**：序列化异常或字段缺失时中止导出并返回 `EXPORT_ERROR`，不发送不完整上下文。
- **Resource Budget**：本地导出耗时 $< 50\text{ms}$。
- **Classification**：Engineering Infrastructure。
- **Tests**：Unit（7 领域导出、跨语言哈希向量）；Integration（`AT-GOD-001`）。

### `MOD-L1-02` PlayerObservationRecorder & CheckpointController
- **Responsibility**：捕获玩家真实行为及状态增量（`PlayerObservation`），在检查点发起本地 HTTP 请求，管理等待态/去重/取消与过期响应拒收。
- **Inputs**：Godot 游戏信号（战斗结束、对话结束、任务推进、区域切换）。
- **Outputs**：`PlayerObservation`、HTTP 请求调度与补丁移交。
- **Dependencies**：`MOD-L1-01`。
- **State Ownership**：当前在途请求状态（`in_flight_request_id`, `base_world_version`）。
- **Public Interface**：`record_player_action(action_dict)`, `trigger_checkpoint(type)`, `cancel_in_flight()`。
- **Error Behaviour**：HTTP 超时或网络失败时记录日志、提示非阻塞 HUD 通知并保持 S1 可继续游玩。
- **Resource Budget**：单次检查点最多 1 个在途请求；HTTP 客户端超时 $\ge$ 后端总预算 + 5s。
- **Classification**：Engineering Infrastructure。
- **Tests**：Unit（去重与过期版本拒收）；Integration（`AT-GOD-001`）。

### `MOD-L1-03` ContentLoader & AtomicPatchApplier
- **Responsibility**：对后端返回的 `ContentUpdateBundle` 执行 Preflight（版本/哈希 CAS 检查 + 能力白名单）→ Staging（隔离副本预构建与引用解析）→ Commit（原子切换注册表并刷新场景树）→ Failure Recovery（失败完全回滚，不触发不可逆信号或奖励）。
- **Inputs**：`ContentUpdateBundle` JSON。
- **Outputs**：提交成功（`S2`）或安全拒收（保留 `S1`）。
- **Dependencies**：`MOD-L1-01`。
- **State Ownership**：临时暂存区（Staging Buffer）。
- **Public Interface**：`preflight(bundle) -> Result`, `stage_and_commit(bundle) -> CommitResult`。
- **Error Behaviour**：任一阶段失败立即丢弃暂存区，确保零节点泄漏、零奖励误发、零历史污染。
- **Resource Budget**：提交阶段耗时 $< 100\text{ms}$。
- **Classification**：Engineering Infrastructure。
- **Tests**：Unit（非法/过期补丁拒收）；Integration（`AT-GOD-001` 场景树污染回滚测试）。

### `MOD-L1-04` Domain Runtimes（Region / NPC / Dialogue / Quest / Combat / Event）
- **Responsibility**：复用 Arcane Quest 美术/移动/战斗/对话插件，数据驱动实例化七领域内容并确定性求值声明式 `ConditionPrimitive` 与 `EffectPrimitive`。
- **Inputs**：`WorldRegistry` 中的权威实体定义与运行态。
- **Outputs**：场景节点、交互事件、真实玩家状态变更。
- **Dependencies**：`MOD-L1-01`, `MOD-L1-03`。
- **State Ownership**：仅持有表现层场景节点引用；权威状态一律回写 `MOD-L1-01`。
- **Public Interface**：`load_region(id)`, `start_dialogue(id)`, `evaluate_condition(cond)`, `execute_effect(eff)`。
- **Error Behaviour**：缺失预制体或无效节点回退至安全占位/拒绝加载并上报 `RUNTIME_COMPAT_ERROR`。
- **Resource Budget**：帧率维持 60 FPS（无阻塞主线程的同步 IO）。
- **Classification**：Engineering Infrastructure。
- **Tests**：Integration（`AT-GOD-001` 对话、任务、物品、区域加载与连续更新）。

---

## Layer 2 — Python Shared Infrastructure

### `MOD-L2-01` FastAPI Interface & Contract Validator
- **Responsibility**：暴露本地 REST 端点，使用 `contracts/models/*.py`（Pydantic v2 `v1.2.0`）强制校验所有请求与响应，拒绝不兼容契约版本或未知字段。
- **Inputs**：HTTP JSON 请求。
- **Outputs**：结构化 HTTP JSON 响应（`ContentUpdateBundle` / `ValidationReport` / Error）。
- **Dependencies**：无。
- **State Ownership**：无状态请求层（可选轻量内存任务状态表用于异步轮询）。
- **Public Interface**：`POST /v1/world/update`, `GET /v1/world/update/{request_id}`, `POST /v1/world/update/{request_id}/cancel`, `POST /v1/validate`, `GET /v1/health`。
- **Error Behaviour**：契约校验失败返回 HTTP 422 与结构化错误码；内部异常返回 HTTP 500 且保留 S1。
- **Resource Budget**：受全局 `ExperimentBudgetConfig` 控制。
- **Classification**：Engineering Infrastructure。
- **Tests**：Unit（`AT-CON-001`）；Integration（FastAPI TestClient）。

### `MOD-L2-02` WorldContextBuilder & DependencyExtractor
- **Responsibility**：构建标准 `WorldContext`；确定性扫描七领域外键与条件引用，构建 `ContentDependencyGraph`（区分 `content_explicit` 与 `functional_prereq`，检测并保留合法内容循环）。
- **Inputs**：`WorldSnapshot`（S1）。
- **Outputs**：`ContentDependencyGraph`。
- **Dependencies**：`MOD-L2-01`。
- **State Ownership**：无（纯函数内存投影，每次请求 $< 5\text{ms}$）。
- **Public Interface**：`extract_dependency_graph(snapshot: WorldSnapshot) -> ContentDependencyGraph`。
- **Error Behaviour**：遇到悬空引用记录为边并交由 Validator 报告，不静默丢弃。
- **Resource Budget**：无 LLM 调用；CPU $< 10\text{ms}$。
- **Classification**：Research + Infrastructure（RQ1/RQ2 共享显式图底座）。
- **Tests**：Unit（`AT-DEP-001` 合法循环识别与引用提取）。

### `MOD-L2-03` ModelClient, ExecutionBudget & ProvenanceLogger
- **Responsibility**：封装统一 LLM API 调用（结构化 JSON 输出、有限 API 重试）、统一扣减与拦截单次更新总预算（总超时、LLM 调用数、Token、重试、重规划、修复轮次），以及记录全链路 `ExecutionTrace`（自动脱敏禁止记录 API Key）。
- **Inputs**：Prompt、目标 Pydantic Schema、预算上下文。
- **Outputs**：校验后的模型结构化输出、Token/延迟统计与持久化日志。
- **Dependencies**：`MOD-L2-01`。
- **State Ownership**：单次请求生命周期内的 `ExecutionBudget` 计数器。
- **Public Interface**：`invoke_structured(prompt, schema_cls, budget) -> (Model, Usage)`, `record_trace(trace)`。
- **Error Behaviour**：超预算立即抛出 `BudgetExhaustedError` 终止；API 错误在 `api_retry_limit` 内指数退避重试。
- **Resource Budget**：默认 `total_update_timeout_sec=60`, `max_llm_calls=12`, `api_retry_limit=2`。
- **Classification**：Engineering Infrastructure。
- **Tests**：Unit（预算拦截、日志脱敏）；Integration（`AT-LLM-001`）。

### `MOD-L2-04` PatchProcessor & CanonicalHasher
- **Responsibility**：执行纯函数候选投影（`S1 + ContentUpdateBundle -> Candidate World`）、两阶段 `$tmp_*` 解析（支持合法内容循环）、递归字典合并/数组替换/`__DELETE__` 删除语义、点分路径状态 Diff 与跨语言规范化 SHA-256 哈希。
- **Inputs**：`WorldSnapshot`（S1）、`ContentUpdateBundle`。
- **Outputs**：隔离候选世界字典、错误列表、状态 Diff、SHA-256 哈希。
- **Dependencies**：`MOD-L2-01`。
- **State Ownership**：无（绝不原地修改 S1）。
- **Public Interface**：`resolve_temp_ids_two_phase()`, `apply_bundle_to_candidate()`, `compute_state_diff()`, `compute_world_state_hash()`。
- **Error Behaviour**：返回结构化错误列表，不抛出未捕获异常污染 S1。
- **Resource Budget**：纯内存操作 $< 20\text{ms}$。
- **Classification**：Engineering Infrastructure。
- **Tests**：Unit（`AT-PAT-001`, `AT-CON-001`）。

---

## Layer 3 — RQ1 Dependency-aware Coordination

### `MOD-L3-01` LLMManager（Impact Analyzer & Dynamic DAG / Repair Planner）
- **Responsibility**：在 RQ1 中结合完整 `WorldContext` 与 `ContentDependencyGraph` 执行混合影响识别（产出 `ImpactAnalysis` 与合理 `no_update_needed`）、动态任务分解与 `$tmp_*` 预分配（产出 `TaskPlan`）；在 RQ2 中复用执行依赖感知 `RepairScope` 与 `RepairPlan` 推理。
- **Inputs**：`WorldContext`、`ContentDependencyGraph`（RQ2 额外接收 `ValidationReport` 与候选包）。
- **Outputs**：`ImpactAnalysis`、`TaskPlan`（RQ2：`RepairScope`、`RepairPlan`）。
- **Dependencies**：`MOD-L2-02`, `MOD-L2-03`。
- **State Ownership**：无状态（按请求调用）。
- **Public Interface**：`plan_rq1(ctx, dep_graph)`, `replan_rq1(ctx, failed_trace)`, `plan_rq2_repair(ctx, bundle, report, dep_graph)`。
- **Error Behaviour**：非法 JSON 或非法计划由 `TaskPlanValidator` 拦截，可触发 1 次有界重规划或安全拒收。
- **Resource Budget**：计入统一 `ExecutionBudget`。
- **Classification**：Research Contribution（RQ1 & RQ2 核心协调与范围推理）。
- **Tests**：Unit（Schema 校验）；Integration（`AT-LLM-001`）。

### `MOD-L3-02` TaskPlanValidator & RuleBasedScheduler
- **Responsibility**：纯确定性工程模块（非 LLM Agent）。在执行入口强制校验 `TaskPlan`（重 ID、缺失前置、循环 DAG、未声明输入依赖、同波次并行写冲突、预算上限）；按波次调度就绪任务；校验上游真实输出契约并注入下游；上游失败阻断必要下游；支持最多 1 次有界 RQ1 重规划。
- **Inputs**：`TaskPlan`、任务执行回调函数。
- **Outputs**：执行波次记录、`Dict[task_id, AgentOutput]`、错误列表。
- **Dependencies**：`MOD-L2-01`, `MOD-L3-01`。
- **State Ownership**：单次请求内的隔离候选工作区（区分 S1 事实与上游未提交输出）。
- **Public Interface**：`validate_task_plan(plan)`, `execute_task_plan_waves(plan, executor_fn)`。
- **Error Behaviour**：校验不通过直接拒绝执行；单任务失败阻断下游并按预算决定是否重规划。
- **Resource Budget**：`max_parallel_tasks=3`, `rq1_replan_limit=1`。
- **Classification**：Research Contribution（RQ1 确定性调度底座）。
- **Tests**：Unit（`AT-SCH-001`）。

### `MOD-L3-03` SpecialisedAgents & OutputAggregator
- **Responsibility**：3 个专业领域 Agent（`agent_world_combat` 负责 Regions/Encounters/Items 定义、`agent_npc_narrative` 负责 NPCs/Relationships/Dialogues、`agent_quest_event` 负责 Quests/Objectives/World Events）生成带内联溯源的 `AgentOutput`；`OutputAggregator` 确定性聚合全部操作、路径级 `RuntimeAdjustment` 与 `$tmp_*` 映射，禁止静默 Last-write-wins。
- **Inputs**：`TaskDefinition`、S1 上下文、上游已校验 `AgentOutput`。
- **Outputs**：`AgentOutput` → 聚合后的 `ContentUpdateBundle`。
- **Dependencies**：`MOD-L2-03`, `MOD-L2-04`, `MOD-L3-02`。
- **State Ownership**：仅输出不可变补丁对象，禁止修改 S1 或其他模块状态。
- **Public Interface**：`execute_specialist_task(task, ctx, upstream)`, `aggregate_outputs(outputs, base_s1)`。
- **Error Behaviour**：域越权或聚合写冲突转为显式 `WRITE_CONFLICT` 交由 Validator/RQ2 处理。
- **Resource Budget**：每任务计入总 LLM 调用与 Token 预算。
- **Classification**：Research Contribution（RQ1 多智能体专业化分工）。
- **Tests**：Unit（`AT-PAT-001`, `AT-PAT-002`）；Integration（`AT-LLM-001`）。

---

## Layer 4 — RQ2 Validation & Repair

### `MOD-L4-01` SharedValidator（Layer A Deterministic/Functional + Layer B Semantic）
- **Responsibility**：只读校验候选补丁与投影候选世界：Layer A 执行结构、版本/哈希、不可变历史（含 `create` 与 `runtime_adjustments`）、玩家结果保护（防死亡 NPC 复活与已击败遭遇逆转）、点分路径嵌套写冲突、引用完整性、能力白名单、有限锁钥 Fixpoint BFS 与目标 NPC 可达性、去重 RW 重叠证据；Layer B 执行独立 LLM 语义 Critic（带原文引证与角色认知/客观事实分离）。
- **Inputs**：`WorldSnapshot`（S1）、`ContentUpdateBundle`、`EngineCapabilities`。
- **Outputs**：`ValidationReport`（含 `ConflictRecord[]`）。
- **Dependencies**：`MOD-L2-03`, `MOD-L2-04`。
- **State Ownership**：严格只读，绝不修改输入对象。
- **Public Interface**：`validate_candidate_bundle(s1, bundle, capabilities, ...)`。
- **Error Behaviour**：功能可达性搜索超预算返回 `functional_status="UNKNOWN_INCONCLUSIVE"`；Layer B 超时/异常降级为 `semantic_status="UNCERTAIN"` 并记录。
- **Resource Budget**：Layer A $< 50\text{ms}$；Layer B 计入总预算。
- **Classification**：Research Contribution（RQ2 公共与语义验证底座）。
- **Tests**：Unit（`AT-PAT-002`, `AT-DEP-001`）；Integration（`AT-LLM-001`）。

### `MOD-L4-02` RepairController, Two-Stage ScopeEnforcer & IntentGate
- **Responsibility**：驱动有界 RQ2 修复循环（默认最多 3 轮、1 次范围扩大且计入 3 轮内）；校验 `RepairPlan` DAG；复用现有 Manager/Scheduler/3 Agents 产出 `RepairPatch`；执行两阶段 `ScopeEnforcer`（应用前权限检查 + 应用后隔离状态 Diff 检查）；执行 `IntentPreservationGate`（拦截全删规避与必要任务静默删除，标记等效全局重生成）；局部修复后执行完整候选全局重验。
- **Inputs**：S1、候选 `ContentUpdateBundle`、`ValidationReport`、`ContentDependencyGraph`。
- **Outputs**：`REPAIRED_CANDIDATE_READY`（含修补后 Bundle）或 `REJECTED_KEEP_S1`。
- **Dependencies**：`MOD-L2-04`, `MOD-L3-01`, `MOD-L3-02`, `MOD-L3-03`, `MOD-L4-01`。
- **State Ownership**：仅管理迭代内隔离候选副本，永不修改 S1。
- **Public Interface**：`validate_repair_plan()`, `enforce_repair_scope_two_stage()`, `check_intent_preservation_gate()`, `run_repair_loop()`。
- **Error Behaviour**：范围越权、无进展、振荡或超预算均安全终止并返回 `REJECTED_KEEP_S1`。
- **Resource Budget**：`rq2_repair_iteration_limit=3`, `rq2_scope_expansion_limit=1`。
- **Classification**：Research Contribution（RQ2 依赖感知局部修复核心）。
- **Tests**：Unit（`AT-REP-001`, `AT-REP-002`）；Integration（`AT-LLM-001`）。

---

## Layer 5 — Research Evaluation

### `MOD-L5-01` SingleAgentBaseline & ArchitectureAdapters
- **Responsibility**：提供公平共享基础设施的 `G1` 单智能体基线适配器，以及 `G4`/`R1`/`R2`/`R3`（与可选消融 `G2`/`G3`/`R3_NO_DEP`）统一执行接口。
- **Inputs**：隔离后的 `WorldContext` / 冻结 RQ2 输入。
- **Outputs**：标准 `ContentUpdateBundle` 与 `ExecutionTrace`。
- **Dependencies**：`MOD-L2-01`, `MOD-L2-03`, `MOD-L3-03`, `MOD-L4-02`。
- **State Ownership**：无。
- **Public Interface**：`run_architecture(arch_id, isolated_input, config)`。
- **Error Behaviour**：记录为 `API_FAILURE`/`TIMEOUT`/`BUDGET_EXHAUSTED` 并如实计入评估分母。
- **Classification**：Research Evaluation。
- **Tests**：Integration（`AT-LLM-001`）。

### `MOD-L5-02` ScenarioLoader, GT-Isolator & ExperimentRunner
- **Responsibility**：加载迁移后的 `v1.2.0` 场景集，通过严格 Pydantic `extra="forbid"` + 递归禁用键扫描物理/逻辑隔离 Ground Truth；按 E0–E3 协议执行批量运行（E1 强制 `rq2_repair_enabled=false`；E2-B 强制 `global_regeneration_fallback_enabled=false`）并持久化 `ExperimentRunRecord`（真实与 Synthetic 严格分目录存储）。
- **Inputs**：`ExperimentConfig`、迁移场景目录。
- **Outputs**：`ExperimentRunRecord[]`、原始模型输出与完整追踪日志。
- **Dependencies**：`MOD-L5-01`。
- **State Ownership**：实验运行日志目录。
- **Public Interface**：`load_isolated_scenario(path)`, `run_experiment(config)`。
- **Error Behaviour**：检测到任何 GT 泄露字段立即抛出 `ValueError` 中止运行。
- **Classification**：Research Evaluation。
- **Tests**：Unit（`AT-ISO-001`, `AT-CON-002`）。

### `MOD-L5-03` IndependentOracle & MetricsCalculator
- **Responsibility**：离线加载独立 `EvaluationAnnotation` 执行 Layer C 评估（不参与正常游戏提交）；计算修正后的 Impact F1（完全遗漏返回 `0.0`）、并列主指标 `RSR`/`CVOPR`/`EVCPR`（固定分母与替代方案豁免分母双轨报告、失败感知、集合互斥断言）、场景级配对统计与独立区分 Runtime vs Oracle 成本。
- **Inputs**：`ExperimentRunRecord[]`、`EvaluationAnnotation[]`。
- **Outputs**：`EvaluationResult[]`、`MetricResult[]` 与统计汇总表。
- **Dependencies**：`MOD-L5-02`。
- **State Ownership**：离线评估结果目录。
- **Public Interface**：`compute_impact_f1_fixed()`, `compute_preservation_dual_track()`, `evaluate_run()`。
- **Error Behaviour**：集合互斥校验失败抛出 `ValueError` 拒绝输出畸形指标。
- **Classification**：Research Evaluation。
- **Tests**：Unit（`AT-MET-001`）。
