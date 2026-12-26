# File 00 — Executive Summary（Task 3.7 研究与技术设计总览）

**编制日期**：2026-12-02  
**研究任务**：Task 3.7 — World State & Dependency-aware Coordination（服务于 RQ1：依赖感知多智能体动态游戏内容协调机制）  
**证据与决策索引**：所有结论均可在 `07_evidence_matrix.md`（`EV-01`–`EV-30`）与 `10_design_decision_register.md`（`DD-01`–`DD-16`）中精确溯源。

---

## 1. 六项子任务完成状态

| 子任务 | 交付报告 | 状态 | 说明与边界 |
| :--- | :--- | :---: | :--- |
| **Task 3.7.1** 文献与开源实现调查 | `01_literature_and_implementation_review.md` | **Partially Completed** | 16 篇高相关研究核查（10 篇深度剖析，7 篇开放获取全文 HTML 核实）；RPGAgent/Ashby-KG 受付费墙限仅核实摘要；项目仓库 `Cx330-cpu` 不可访问；开源仓库为 Static Inspection Only。 |
| **Task 3.7.2** 内容依赖表示规范 | `02_content_dependency_specification.md` | **Completed** | 严格区分 Content/Functional/Task 三类依赖，建立显式+带证据临时候选语义边模型及 4 级变化敏感度。 |
| **Task 3.7.3** 玩家行为影响识别规范 | `03_impact_identification_specification.md` | **Completed** | 提出无硬编码规则的 Hybrid 两阶段分桶影响识别规范及 7 类对比场景。 |
| **Task 3.7.4** 动态生成任务图规范 | `04_dynamic_task_graph_specification.md` | **Completed** | 提出 3+1 高内聚 Agent 配置、`$tmp_*` 预分配契约、合法对象环解耦与 Scheduler 边界。 |
| **Task 3.7.5** 多智能体协调机制规范 | `05_multi_agent_coordination_specification.md` | **Completed** | 完成 4 架构对比、端到端生命周期、快照隔离与并发控制、溯源聚合、3 层故障边界与完整对比案例。 |
| **Task 3.7.6** 初步 RQ1 评估与技术验证 | `06_preliminary_rq1_evaluation_design.md` + `sample_validation_report.md` | **Completed (无 LLM PoC 已实测)** | 完成 H1–H4、2 主对照 + 2 消融、12 类多合法解场景设计；Python 脚本实测 **13/13 样例一致性检查** 与 **14/14 Mock-Agent PoC 测试全部通过**；真实 LLM 与 Godot 运行验证留待后续阶段。 |

---

## 2. 最重要的文献发现与对当前候选架构的独立批判

1. **多智能体并不必然优于单智能体（EV-15, *Scaling Agent Systems*, 2026）**：260 组受控配置表明 MAS 相对 SAS 均值仅 −0.3%（范围 −70% 到 +80.8%）；轮数随 Agent 数呈 $T=2.72(n+0.5)^{1.724}$ 超线性增长，**超过 3–4 个 Agent 后协调税急剧稀释收益**；单智能体基线 >45% 时出现能力饱和；无中心验证的独立并行误差放大 **17.2×**，中心化协调可压降至 **4.4×**。
2. **自动语义关系图远未成熟（EV-05, *AutoWorldBuilder*, 2026）**：该论文虽形式化了 16 类语义关系，但在实验中**关系解析器未激活（边覆盖率 0%）**，且 Auditor 通过率 100% 暴露审查过宽。因此**绝不能将 LLM 自动抽取的语义图作为持久化事实底座**。
3. **显式依赖图 + 强制证据输出显著提升变更影响分析（EV-06, EV-07, *DRILS*, 2026）**：引入 RDG 将 F1 从 76.7% 提至 81.0%、标准差减半（0.05→0.026）；强制输出 Rationale 与 Change Location 将 Recall 从 71.6% 提至 87.1%；且小数据集（31 需求）上全量输入优于聚类（F1 88.6% > 84.8%），直接印证本项目 Full World State Context 决策。
4. **冗余任务边降低成功率，并发共享状态必须防 Stale Read 与 Lost Update（EV-11 *Flow*, EV-12 *CoAgent*, EV-13）**：Flow Theorem 3.1 证明多余任务依赖边严格降低期望完成率；CoAgent 证明仅靠静态写划分无法防 Stale Read，且传统 2PL/OCC 在 LLM 长推理下死锁/中止开销巨大。
5. **对项目候选架构的独立评价**：原候选架构“LLM Manager + Rule-based DAG Scheduler + Specialised Agents + Shared World State + Common Validator”整体方向**科学合理**，但必须作出三项关键修正：(a) **不可拆分 7 个内容 Agent**，应收敛为 **3 个高内聚内容 Agent + 1 Manager（共 4 个）**；(b) **不可将通用 DAG 调度包装为创新**，核心研究价值在于面向开放多合法解 RPG 的混合依赖感知影响识别、合法对象环解耦及跨领域协调成本-收益边界的实证检验；(c) **必须增加 2 个最小消融组**，仅比较 Single-Agent 与 Proposed 无法隔离依赖感知协调的独立贡献。

---

## 3. 核心推荐技术方案总览

- **依赖表示（DD-02, DD-03, DD-04）**：单源规范 JSON 世界快照 + 每次更新即时投影轻量内存 `ContentDependencyGraph`（确定性提取 `confirmed_explicit` 边 + 4 级 `change_sensitivity` 标注，原生兼容合法对象循环；LLM 隐式语义边仅作带原文证据的临时候选边 `candidate_semantic`，默认不持久化且禁止多跳级联）。
- **玩家行为影响识别（DD-05, DD-06）**：无硬编码业务映射的 **Hybrid 两阶段识别**（Stage 1 确定性提取客观种子与 1–2 跳显式三元组 → Stage 2 LLM 基于完整快照分桶输出 `direct`/`indirect`/`recommended_updates`/`inspect_only`/`preserved`/`uncertain`，显式支持 `no_update_needed` 短路退出）。
- **Agent 分工与动态任务图（DD-07, DD-08, DD-09, DD-10）**：推荐 **3 专业内容 Agent + 1 Manager**：`agent_world_combat`（Regions/Encounters/Items）、`agent_npc_narrative`（NPCs/Dialogues）、`agent_quest_event`（Quests/World Events）；运行前一次性生成动态 `TaskDAG` + 失败时最多 1 次有界重规划；通过 Manager 预分配 `$tmp_*` 契约解耦合法对象循环；Rule-based Scheduler（Python `graphlib` + `asyncio`）严格负责 DAG 校验、写集冲突检查、异步波次并发与上游失败阻断。
- **并发协调与溯源聚合（DD-11, DD-12, DD-13）**：统一只读基线快照（Snapshot Isolation）+ 显式 `read_set`/`write_set` + 结构化 JSON 上游注入（禁止自由文本群聊）+ 确定性 `OutputAggregator` 检测互斥写/停用引用冲突并附加 `provenance`（`op_id → task_id, agent_id`），统一输出兼容 Task 3.6 修订契约的 `ContentUpdateBundle`。
- **RQ1 实验设计（DD-14, DD-15, DD-16）**：2 主对照（Single-Agent Baseline + 匹配算力变体 `G1-Matched` vs Proposed MAS）+ 2 最小消融（Fixed-Order Pipeline + No-Dep-Graph Parallel MAS）；双轨资源评价（自然运行帕累托曲线 + 匹配算力对照）；12 类多合法解受控场景（物理隔离 Ground Truth）+ 5 轮连续演化轨迹补充实验。

---

## 4. 向 Task 3.8（RQ2）提供的标准接口与输入

本阶段严格止步于冲突预防、检测与结构化报错，不提前实现局部修复算法，向 Task 3.8 稳定移交五类输入：
1. `ContentDependencyGraph`（含显式边、4 级 `change_sensitivity` 与 `candidate_semantic` 边）；
2. `TaskPlan` 与 `TaskExecutionTrace`（任务依赖 DAG、波次、各任务状态与读写集）；
3. `ContentUpdateBundle.provenance`（每条 `op_id` 精确溯源至 `task_id`、`agent_id` 与消费的上游输出）；
4. `ConflictReport`（聚合期捕获的 `WRITE_WRITE_CONFLICT` / `DEACTIVATE_REFERENCE_CONFLICT`，样例见 `examples/coordination_conflict_example.json`）；
5. 公共 5 层 `ValidationReport`（错误层级、违背约束与涉事 `op_id`/`entity_ref`）。

---

## 5. 主要风险、尚待确认决策与下一步建议

- **主要风险**：(1) 强前沿单模型在中小规模 RPG 世界上可能达到能力饱和，使 MAS 相对 SAS 收益有限甚至被 Token 成本抵消（EV-15）；(2) 外部项目仓库 `Cx330-cpu` 尚未对齐；(3) 人工标注多合法解需确保 $\kappa \ge 0.75$。
- **需研究人员明确审批的 4 项核心决策（`Requires User Approval`）**：
  - `DD-07`：批准将专业内容 Agent 收敛为 3 个高内聚 Agent（+ 1 Manager = 4 LLM Agents）；
  - `DD-08`：批准“运行前一次性动态 DAG + 失败最多 1 次重规划”动态性级别；
  - `DD-14`：批准“2 主对照 + 2 最小消融”的 4 组 RQ1 实验矩阵；
  - `DD-15`：批准“自然运行帕累托 + 匹配算力 Single-Agent”的双轨公平性对比方案。
- **下一步实施建议**：立即按 `09_implementation_roadmap.md` 启动 **Phase 0（Task 3.6 五项底座修订）→ Phase 1（确定性依赖提取+调度+聚合）→ Phase 2（Python 端 MVP 与 6 场景 Pilot Study）**，在接入 Godot 美术关卡前尽早获得 RQ1 实证数据。
