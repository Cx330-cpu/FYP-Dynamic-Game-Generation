# File 04 — RQ2 Experiment and Ablation Protocol (Task 3.9.4)

## 1. 冻结候选输入原则（Frozen Candidate Design）
为彻底隔离 RQ1 生成质量波动对 RQ2 修复评价的干扰，RQ2 所有修复方法在每个场景上接收**逐字节一致的冻结输入**：
- 权威世界 `authoritative_world`（$S_1$，含唯一 `state_hash`）；
- `player_observation`；
- `original_generation_intent`、`original_task_plan`、`original_agent_outputs`；
- 包含真实冲突的冻结 `conflicting_content_update`（`base_state_hash == S1.state_hash`）；
- `relevant_dependency_information`（仅 `R3` 显式消费依赖辅助）；
- 同一份公共 `conflict_report`。

## 2. E2-A（冲突检测评估）与 E2-B（受控修复评估）解耦
- **E2-A — Conflict Detection Evaluation**：在全部 8 个 RQ2 Pilot 场景（含 1 个真实无冲突负例 `pilot_rq2_001`）上独立评测：
  1. Layer A 确定性校验器的工程正确性（应达到 100% 检出确定性冲突且在负例上 0 误报）；
  2. Layer B 语义检测器（待真实 LLM 接入后）的 Precision、Recall、FPR 与冲突定位准确率。
  3. 因 `R1/R2/R3` 共享同一检测前端，E2-A **仅独立运行 1 套（8 场景 × 3 重复 = 24 次）**，不为每个修复组重复计次。
- **E2-B — Controlled Repair Evaluation**：仅在 **7 个存在真实冲突的合格场景**（`pilot_rq2_002`–`pilot_rq2_008`）上配对比较修复组。**无冲突负例 `pilot_rq2_001` 明确排除出 RSR 分母**（`eligible_for_e2b_repair_rsr: false`），避免稀释修复难度。

## 3. 实验组定义、共享安全约束与变量隔离

| 组别 | 定位 | 核心机制 | 公平性保障 |
|---|---|---|---|
| **`R1`** | Pilot 必需 | **Global Regeneration**：基于完整 $S_1$、原始意图、原始候选包与冲突报告，重新生成本轮完整候选更新（非重写整个世界） | 不强制丢弃原有有效内容；若重生成结果语义等价，支持人工 Semantic Preservation 口径对比 |
| **`R2`** | Pilot 必需 | **Conventional Local Repair**：LLM 接收完整 $S_1$、原始候选包与冲突报告，自主推理修复范围并输出局部补丁 | 允许完整语义推理、间接关联检查与合理扩大范围；不人为阉割能力 |
| **`R3`** | Pilot 必需 | **Dependency-aware Repair**：显式依赖邻域提供候选检查范围（非自动全改）→ Manager 语义筛选修复范围 → 复用 3 专业 Agent 局部修补（Operation-level 为主，Field-level 为辅）→ 基于状态 Diff 的权限检查 → 全局重验 | 与 `R1/R2` 共享同一模型、公共安全约束与迭代上限；**统一禁用全局重生成回退**（修复审核 `P2-005`） |
| **`R3_NO_DEP`** | Post-Pilot 可选 | 保留 `R3` 的 Manager、3 专业 Agent、权限检查与调用预算，**仅移除显式依赖辅助信息** | 隔离显式依赖辅助与多智能体权限锁的耦合贡献 |

**共享安全约束（所有组 100% 强制启用）**：Immutable History、Player Outcome Protection、Authoritative World Version、Valid `ContentUpdateBundle` Contract、Basic Write Permission、Engine Compatibility、Functional Constraints。绝不通过关闭基线安全检查来抬高 `R3`。

## 4. 修复预算公平性表（解决 Audit `P2-005`）

| 预算参数 | `R1` | `R2` | `R3` | 说明 |
|---|---|---|---|---|
| `max_repair_iterations` | 3 | 3 | 3 | Pilot 后可依据收敛曲线统一校准 |
| `max_scope_expansions` | 0 (N/A) | 1 | 1 | 仅局部修复适用 |
| `max_llm_calls` (Natural-budget) | 3 | 6 | 12 | 诚实记录 `R3` 的自然算力优势；若 `R3` 占优须补跑 Compute-matched 对照 |
| `global_regeneration_fallback` | **False** | **False** | **False** | E2-B 全组统一禁用，消除回退不公 |
| `api_transient_retries` | 2 | 2 | 2 | 仅限网络/限流故障，不计质量失败 |
| `timeout_seconds`（单次调用） | 60s | 60s | 60s | 超时记为 `TIMEOUT` 并保留在分母中 |

## 5. 修复成功的六项必要条件（防作弊红线）
单次运行仅当**同时满足**以下 6 条时判定为 Repair Success：
1. 原有已确认冲突全部消除；
2. 未引入违反必要游戏约束的新阻断冲突；
3. 功能目标在有界锁-钥匙 BFS 与条件检查下仍存在合法完成路径；
4. 真实玩家行为结果与不可变历史事实受到 100% 保护；
5. 原始更新意图得到合理满足或合法替代（不接受删除非可选主线任务规避冲突）；
6. 最终候选包满足合法提交条件且未被拒绝。

**反规避条款**：将非空候选包清空（Delete-all）或因验证失败而安全拒绝提交，**均不得判定为修复成功**。

## 6. Natural Conflicts 与 Injected Conflicts 采集与偏差控制
- **当前状态**：由于尚未在真实 LLM 环境运行 RQ1，当前 `datasets/pilot/rq2/` 中的 7 个冲突场景全部为 **Injected Conflicts**（标记 `INJECTED_CONFLICT_FIXTURE_NOT_NATURAL_LLM`），Natural Conflicts 明确标记为 `NOT_YET_COLLECTED`。
- **未来采集流程**：在 E1 正式运行 `G4`/`G1` 后，自动收集所有 Layer A/B 未首次通过的候选包 → 经人工筛选去重并标注 `confirmed_conflicts` 与 `allowed_repair_alternatives` → 冻结哈希纳入 `Natural Conflict Set`，与 `Injected Conflict Set` **分开统计报告**。
- **注入偏差缓解**：若仅使用人工注入冲突，可能无意间偏向显式依赖图可捕获的模式；因此 `pilot_rq2_003`（写冲突）、`pilot_rq2_004`（语义/死亡 NPC 冲突）与 `pilot_rq2_007`（42 实体复合冲突）同时覆盖了无需显式依赖图也可由强 LLM 局部识别的情形，保证对比客观。
