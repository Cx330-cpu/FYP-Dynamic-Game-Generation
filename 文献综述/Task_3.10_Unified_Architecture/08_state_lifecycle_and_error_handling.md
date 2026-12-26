# File 08 — State Lifecycle, Error Handling & Budget Control（Task 3.10.7）

## 1. 统一更新生命周期状态机

| 状态 | 合法进入条件 | 合法退出条件 | 可修改数据 | 负责模块 | 允许重试 / 恢复 |
|---|---|---|---|---|---|
| `Idle` | 初始态或上一请求终结 | 玩家完成真实行为 | 无 | Godot `CheckpointController` | — |
| `PlayerActionCommitted` | Godot 提交真实行为形成 S1 | 导出 `WorldContext` | 权威 S1（只读锁定） | Godot `WorldRegistry` | 不可回滚至 S0 |
| `ContextCaptured` | `WorldContext` 校验通过 | 发起 `/v1/world/update` | 请求元数据 | Godot / FastAPI | 幂等去重 |
| `Generating` | 请求入队且预算充足 | 产出 `B0` / `NO_UPDATE_NEEDED` / 失败 | 隔离候选工作区 | RQ1 / G1 | API 重试 <=2；RQ1 重规划 <=1 |
| `CandidateGenerated` | `OutputAggregator` 聚合完成 | 进入 `Validating` | 候选包 `B0` | `OutputAggregator` | 否 |
| `Validating` | 收到候选包 | `ReadyToCommit` / `Repairing` / `Rejected` | 仅产出只读报告 | `SharedValidator` | Layer B 瞬断 <=1 |
| `Repairing` | 存在阻塞冲突且启用 RQ2 | `ReadyToCommit` / `Rejected` | 隔离候选包副本 | `RepairController` | <=3 轮（含 <=1 次范围扩大） |
| `ReadyToCommit` | 全局重验与意图门禁通过 | Godot 开始 `Committing` | 只读最终候选包 | FastAPI → Godot | 否 |
| `Committing` | Godot CAS 版本/哈希一致 | `Committed` / `Stale` / `Rejected` | Godot Staging → 场景树 | Godot `AtomicPatchApplier` | 失败即回滚保留 S1 |
| `Committed` | Godot 场景树提交成功 | 形成 S2 返回 `Idle` | 权威 S2 | Godot `WorldRegistry` | 终态 |
| `Rejected` / `Stale` / `Cancelled` / `Failed` | 校验/修复/预算/版本/取消失败 | 清理暂存返回 `Idle` | 丢弃候选，**S1 零变更** | Pipeline / Godot | 终态，安全可玩 |

## 2. 统一资源预算控制（`ExperimentBudgetConfig`）

所有模块共享同一单次请求预算实例，**严禁**不同模块各自嵌套无限重试：

| 预算参数 | 默认值 | 作用域与越界行为 |
|---|---|---|
| `total_update_timeout_sec` | `60` s | 单次请求端到端硬上限；超时立即取消在途调用并返回 `FAILED_BUDGET_EXHAUSTED` |
| `max_llm_calls` | `12` | 单次更新内 Manager + 3 Agents + Layer B + Repair 合计调用上限 |
| `max_input_tokens` / `max_output_tokens` | `60000` / `16000` | 累计输入/输出 Token 硬上限 |
| `api_retry_limit` | `2` | 仅限网络 5xx/429 瞬断重试；每次重试均计入真实实验成本统计 |
| `rq1_replan_limit` | `1` | RQ1 任务失败有界重规划上限（与 RQ2 分别计数，共享总调用上限） |
| `rq2_repair_iteration_limit` | `3` | RQ2 局部修复最大迭代轮次（默认，待 Pilot 校准） |
| `rq2_scope_expansion_limit` | `1` | RQ2 最大范围扩大次数（计入上述 3 轮上限内） |
| `max_parallel_tasks` | `3` | 同波次最大并发专业 Agent 数 |

## 3. 12 类故障分类与处理矩阵

| 故障类别 | 错误码 | 可否重试 | 消耗研究预算 | 返回 S1 | 评估归类 |
|---|---|---|---|---|---|
| API Failure | `ERR_API_FAILURE` | 是（<=2） | 是 | 是 | `API_FAILURE`（计入分母） |
| Timeout | `ERR_TIMEOUT` | 否 | 是 | 是 | `TIMEOUT`（计入分母） |
| Invalid Model Output | `ERR_INVALID_OUTPUT` | 格式重试 <=1 | 是 | 是 | 视最终结果或 `FAILED` |
| Invalid Task Plan | `ERR_INVALID_TASK_PLAN` | RQ1 重规划 <=1 | 是 | 是 | RQ1 规划失败 |
| Missing Upstream Output | `ERR_MISSING_UPSTREAM` | RQ1 重规划 <=1 | 是 | 是 | 阻断下游 |
| Aggregation Conflict | `ERR_AGGREGATION_CONFLICT` | 转交 RQ2 | 是 | 视修复结果 | 记为 `WRITE_CONFLICT` |
| Validation Failure | `ERR_VALIDATION_FAILED` | 转交 RQ2（若开启） | 是 | 视修复结果 | E1 拒收 / E2 进入修复 |
| Repair Failure | `ERR_REPAIR_EXHAUSTED` | 否 | 是 | **是（强制保留 S1）** | `repair_success = False` |
| Scope Violation | `ERR_SCOPE_VIOLATION` | 消耗 1 轮修复 | 是 | 视后续轮次 | 记入越权审计 |
| Stale World | `ERR_STALE_WORLD` | 否（拒收过期补丁） | 是 | 保留最新权威世界 | `STALE_WORLD_REJECTED` |
| Runtime Application Failure | `ERR_RUNTIME_COMMIT` | 否（Staging 回滚） | 是 | **是（强制保留 S1）** | 运行时提交失败 |
| Experiment Evaluation Failure | `ERR_EVAL_FAILURE` | 离线重跑 | 仅 Oracle 成本 | — | `EVALUATION_FAILURE` |

## 4. 全链路溯源日志与敏感凭证保护

- **完整追踪链**：`PlayerObservation.observation_id` → `ImpactAnalysis` → `TaskPlan.plan_id` → `TaskDefinition.task_id` → `AgentOutput` → `ContentOperation.op_id` / `RuntimeAdjustment.adjustment_id` → `ConflictRecord.conflict_id` → `RepairAction.repair_action_id` → `ContentUpdateBundle.bundle_id` → `ExecutionTrace.trace_id` → `ExperimentRunRecord.run_id` → `EvaluationResult.eval_id`。
- **日志内容边界**：保存结构化输出、公开解释字段、实际状态 Diff 与 Token/延迟元数据；**不要求保存模型私有思考链**；日志中间件强制过滤环境变量、HTTP Authorization Header 与任何 API Key。
