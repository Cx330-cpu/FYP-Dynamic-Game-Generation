# File 03 — RQ1 Experiment and Ablation Protocol (Task 3.9.3)

## 1. 主实验设计（E1 — 配对受控实验）
E1 旨在评价不同协调架构在单一玩家检查点上完成增量内容更新的能力。所有实验组在每个场景上接收**完全一致的冻结输入**：
- **Public Objective Information（公共客观信息）**：$S_0$ 快照、玩家观测 $O_p$、玩家行为已提交后的权威世界 $S_1$（含完整 `content_definitions`、`runtime_state`、`world_history`）、`engine_capabilities`、`legitimate_action_constraints`、`update_request` 与统一输出契约 `ContentUpdateBundle`。
- **Method-specific Derived Information（方法内部派生信息）**：仅允许各架构在运行期自行派生（例如 `G4` 内部由 Dependency Extractor 基于公开 $S_1$ 计算显式依赖图），绝不预先注入任何人工标注信息。
- **Evaluation-only Ground Truth（仅限离线评价）**：存放于 `ground_truth/rq1/`，由 `scripts/verify_ground_truth_isolation.py` 强制隔离。

## 2. Pilot 对照组与候选消融组

| 组别 | 阶段 | 架构构成 | 公平性约束 | 可回答的因果问题 |
|---|---|---|---|---|
| **`G1`** | **Pilot 必需** | Single-Agent Baseline：单 LLM 接收完整 $S_1+O_p$，自主推理影响、依赖与增量补丁 | **不限制**单一领域写入、**不强制**重写整个世界、**不禁止**自主依赖推理；同步输出 `inspected_entity_ids` 以可比方式评测 Impact Identification（不强加额外格式负担） | 建立单智能体基线性能与算力基准 |
| **`G4`** | **Pilot 必需** | Proposed Dependency-aware MAS：Dependency Extractor → LLM Manager → Dynamic Task DAG（至多 1 次有界重规划）→ Rule-based Scheduler → 3 专业 Agent → Aggregator | 与 `G1` 相同基座模型、温度、安全约束与公共验证器；**关闭 RQ2 修复** | **`G1` vs `G4`**：检验完整依赖感知多智能体体系相对单智能体的端到端净收益与成本权衡（但不能单独拆解分工 vs 依赖图贡献） |
| **`G2`** | Post-Pilot 可选 | Fixed Multi-Agent Pipeline：相同 3 专业 Agent 按固定顺序执行，无 Manager 动态 DAG 与显式依赖图 | 同模型、同安全约束 | **`G2` vs `G3`**：隔离“动态按需任务组织与并行调度”相对“固定流水线”的贡献 |
| **`G3`** | Post-Pilot 可选 | Dynamic MAS without Explicit Dependency Assistance：保留 Manager、3 专业 Agent、动态 DAG、Scheduler 与**上下游结果交换**，仅移除显式依赖图辅助 | 严格遵守单变量隔离原则（不连带关闭任务依赖或中间结果传递） | **`G3` vs `G4`**：隔离“显式依赖图辅助”本身的独立贡献 |

**当前分组无法回答的问题（诚实边界）**：在 Pilot 阶段仅跑 `G1` 与 `G4` 时，无法将观察到的差异单独归因于“显式依赖图”、“多角色分工”或“更多推理 Token”中的某一项；因此 Pilot 后需依据差异幅度决定是否加跑 `G1-ComputeMatched` 及 `G3`/`G2`。

## 3. E1 中禁用 RQ2 修复与错误边界界定
E1 的主对比必须基于 **RQ1 完成、RQ2 修复之前**的冻结候选补丁。为防止隐性不公平，严格区分六类机制：
1. **Generation（生成）**：正常产出候选补丁。
2. **Task Replanning（有界任务重规划，仅 `G4`/`G3` 至多 1 次）**：仅用于任务图非法或上游任务执行失败时的结构重排，**不得**在候选补丁已生成且未通过内容验证后借“重规划”之名行 RQ2 语义修复之实；触发次数单独记录。
3. **API Retry（传输层重试）**：全组统一至多 2 次指数退避（2s, 5s），不计入质量失败但记入日志。
4. **Format Correction（纯 JSON 语法纠偏）**：全组统一至多 1 次 Schema 解析重试，仅修正语法不注入内容冲突反馈。
5. **Semantic Repair（RQ2 修复）**：**在 E1 中全部架构强制关闭（`rq2_repair_enabled: false`）**。
6. **Global Regeneration**：在 E1 中全部关闭。

## 4. 开放式游戏的影响识别评价设计（Impact Identification）
由于开放式 RPG 对同一玩家行为存在多种合法剧情演进，RQ1 Ground Truth 将实体严格划分为六类集合：
1. `must_inspect_entities`（客观受波及、必须检查的实体）；
2. `objectively_invalidated_entities`（因玩家行为已客观失效的实体）；
3. `must_modify_entities`（必须修改或停用的实体）；
4. `optionally_modifiable_entities`（可改可不改的中性区实体，预测命中不计 FP，未改不计 FN）；
5. `protected_existing_entities`（无关且必须保持逐字段不变的实体）；
6. `allowed_new_content_types`（允许自由创建的新实体类型，不预设唯一剧情）。

**主指标口径**：Impact Precision/Recall/F1 统一评价 **`must_inspect_entities`（检查集）** 而非强行规定唯一更新剧情；对于无需更新的场景（`pilot_rq1_001`），因分母为零，F1 标记为 `NA_ZERO_DENOMINATOR`，另行报告 `no_update_exact_match` 二元指标。

## 5. 可执行步骤（RQ1 Execution Protocol）
1. 加载并校验场景文件（`validate_dataset.py`）与哈希。
2. 通过白名单构建器（`verify_ground_truth_isolation.py`）生成同一 $S_1$ Agent 输入。
3. 冻结并记录 `model_id`、`model_version`、`prompt_version`、`config_hash` 与随机化后的架构执行顺序。
4. 依次调用指定架构（`G1` 或 `G4`），捕获完整原始 Prompt/Response 与 Token/耗时元数据。
5. 冻结 RQ2 修复前的候选 `ContentUpdateBundle` 并计算 `candidate_hash`。
6. 运行公共确定性 Validator 记录 First-pass Validation Rate 与去重冲突列表。
7. 运行离线独立 Layer C Oracle 计算 Impact F1、Functional Playability 与人工审核队列。
8. 依据标准失败分类表记录 `execution_status` 与 `termination_reason`（缺失与异常运行完整保留，不得静默剔除）。
9. 完成每个场景 $k=3$ 次重复运行。
10. 先按 `scenario_id` 聚合重复运行均值，再输出配对比较结果。

## 6. Pilot 后消融触发条件
- 若 `G4` 在 Pilot 上相比 `G1` 的场景级 First-pass Validation Rate 或 Impact F1 提升 $\ge 10\text{pp}$：优先增补 **`G1-ComputeMatched`**（排查算力混淆）与 **`G3`**（隔离显式依赖图贡献）。
- 若 `G4` 与 `G1` 表现持平或更差：优先进行 MAST 失败模式诊断与世界规模分层分析（对比 18 实体 vs 42 实体），不盲目扩大消融组数。
