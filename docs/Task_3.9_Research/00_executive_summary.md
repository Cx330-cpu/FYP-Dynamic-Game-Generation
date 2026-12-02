# File 00 — Executive Summary (Task 3.9: Integrated Experimental Design)

## 1. 整体实验设计概述
Task 3.9 在不重新设计任何核心生成、协调或修复算法的前提下，将 Task 3.6（共享世界表示与公共验证）、Task 3.7（RQ1 依赖感知多智能体协调）与 Task 3.8（RQ2 依赖感知冲突识别与局部修复）整合为一套**可实际执行、变量隔离清晰、基线公平、支持负面结果与本科 FYP 资源边界**的实证研究实验体系。

本实验体系不预设 Proposed Method 必然优于 Baseline，而是通过配对受控实验、冻结输入、独立评价（Layer C Oracle）与透明成本记录，使研究人员能够依据真实数据客观回答 RQ1 与 RQ2（包括支持、部分支持或否定原假设）。

## 2. 八项任务完成情况（Task 3.9.1–3.9.8）

| 任务编号 | 任务名称 | 核心交付物 | 当前状态 |
|---|---|---|---|
| **3.9.1** | Experimental Methodology Review | `01_experimental_methodology_review.md`, `13_evidence_matrix.md` | **Completed**（11 项核心权威方法论与指南核验） |
| **3.9.2** | Research Hypotheses & Variables | `02_hypotheses_and_variables.md` | **Completed**（RQ1 3 项 + RQ2 3 项收敛核心假设） |
| **3.9.3** | RQ1 Experiment & Ablation Design | `03_rq1_experiment_protocol.md`, `configs/rq1_*.json` | **Completed**（G1 vs G4 Pilot；G2/G3 条件消融） |
| **3.9.4** | RQ2 Experiment & Ablation Design | `04_rq2_experiment_protocol.md`, `configs/rq2_*.json` | **Completed**（E2-A 检测 + E2-B 冻结候选修复 R1/R2/R3） |
| **3.9.5** | Shared Scenario Dataset & GT | `05_scenario_dataset_specification.md`, `datasets/`, `ground_truth/` | **Partially Completed**（18 完整可执行场景已建；自然冲突与人工审核待完成） |
| **3.9.6** | Metrics, Statistics & Oracle | `06_ground_truth_and_oracle.md`, `07_metrics_and_statistical_analysis.md`, `scripts/compute_metrics.py` | **Completed**（公式、脚本、16 项单元测试一致通过） |
| **3.9.7** | Integrated Gameplay & Human Study | `08_integrated_gameplay_evaluation.md`, `09_human_participant_evaluation.md`, `datasets/continuous_gameplay/` | **Partially Completed**（方案与策略完成；Godot 联调与伦理确认待办） |
| **3.9.8** | Runner & Reproducibility Spec | `10_experiment_runner_specification.md`, `contracts/`, `scripts/` | **Completed**（契约、Runner 规范与自动化检查就绪；待 Task 3.10 统一契约后编码联调） |

## 3. E0–E3 四层实验体系
- **E0 — Technical Verification（工程验收）**：检验数据、契约、隔离与指标代码正确性，**绝不用于证明研究假设**。
- **E1 — Coordination Evaluation（对应 RQ1）**：在关闭 RQ2 修复的条件下，对相同 $S_1$ 世界与玩家观测配对比较 `G1`（Single-Agent Baseline）与 `G4`（Proposed Dependency-aware MAS）；视 Pilot 结果增补 `G2`（Fixed MAS）或 `G3`（Dynamic MAS without Explicit Dependency Assistance）。
- **E2 — Repair Evaluation（对应 RQ2）**：拆分为 **E2-A（冲突检测评估，含无冲突负例）** 与 **E2-B（冻结候选包配对修复对比）**，在完全相同的冲突候选包与公共冲突报告上比较 `R1`（Global Regeneration）、`R2`（Conventional Local Repair）与 `R3`（Dependency-aware Repair），统一禁用全局回退；必要时增补 `R3_NO_DEP`。
- **E3 — Integrated Gameplay & Human Evaluation（端到端系统与体验）**：包含 **E3-A（高层玩家策略驱动的连续多轮演化稳定性测试）** 与 **E3-B（轻量探索性真人试玩与问卷，辅助发现自动化评价盲区，不承担证明 RQ1/RQ2 因果优越性的主任务）**。

## 4. 核心研究假设与主要终点指标（Primary Outcomes）
- **RQ1 主要假设**：`H1.1`（显式依赖辅助对间接影响检查集 Recall/F1 的提升）、`H1.2`（依赖感知多智能体协调对跨领域一致性与首次验证通过率的改善）、`H1.3`（协调开销与延迟/Token 成本权衡）。
  - **Primary Outcomes**：Impact Identification F1（基于检查集 `must_inspect`）、First-pass Common Validation Rate、Bounded Functional Playability Rate。
- **RQ2 主要假设**：`H2.1`（`R3` 相比 `R1` 提高候选有效操作保留率 CVOPR 同时维持可比 RSR）、`H2.2`（`R3` 相比 `R2` 降低新增冲突率并保护既有有效内容 EVCPR）、`H2.3`（范围规划调用在简单冲突中的成本抵消风险）。
  - **Primary Outcomes（三项并列，已正式取消 JSPS 主指标）**：`RSR`（Repair Success Rate）、`CVOPR`（Candidate Valid Operation Preservation Rate）、`EVCPR`（Existing Valid Content Preservation Rate）。

## 5. 实际交付场景数量与验证状态
- **基础世界（3 个独立世界家族）**：`world_oakwatch_001`（18 实体）、`world_irondeep_002`（20 实体）、`world_valecrest_003`（**42 实体中等规模世界**，直接回应独立审核 `P3-001` 小世界天花板风险）。
- **完整可执行场景（共 18 个）**：
  - Development Set：RQ1 2 个 + RQ2 2 个 = 4 个。
  - Pilot Set：RQ1 **6 个**（覆盖 No-op、单域、多域独立、跨领域直接、多跳间接、42 实体隐式语义依赖）+ RQ2 **8 个**（含 1 个严格隔离出 RSR 分母的无冲突负例 `pilot_rq2_001` + 7 个实际注入并经脚本复现的冲突场景）。
  - Held-out Set：提供封存构建协议（`datasets/held_out/held_out_protocol.json`），正式未见场景在 Pilot 后独立编写。
  - 连续游戏策略：4 份机器可读高层策略 JSON（探索、任务、和平交互、战斗）。
- **验证状态**：`scripts/run_all_checks.py` 可运行检查 **5/5 PASS**（数据与哈希校验 26 项、配置公平性 8 组、GT 隔离含 3 组对抗反例、场景 S0→S1 一致性与 10 个 RQ2 实际冲突复现含锁钥 BFS、16 项指标单元测试）。所有场景当前标记为 `Complete Data Fixture` + `Schema-validated Fixture`，**尚未**达到 `Godot Runtime-verified Fixture` 或 `Natural LLM-generated Fixture`。

## 6. Pilot 预算建议与关键决策
- **推荐 Pilot 规模**：RQ1（6 场景 × 2 架构 × 3 重复 = **36 次架构运行**）+ RQ2 E2-B（7 合格冲突场景 × 3 架构 × 3 重复 = **63 次架构运行**）= **99 次核心架构运行**（另加 E2-A 8 场景 × 3 重复 = 24 次独立检测运行，不重复跨修复组运行）。
- **主要风险**：(1) 跨阶段契约分裂（`P1-007`）需在 Task 3.10 统一为 v1.2；(2) 当前 RQ2 场景全为人工注入，需在 RQ1 实跑后采集 Natural Conflicts 分开报告；(3) 全部 18 份 GT 为 `LLM-assisted Draft Annotation — Requires Human Review`；(4) 工作区未发现正式 Project Proposal 原文与伦理审批文件，需研究人员核对。
- **需用户确认事项**：详见 `14_design_decision_register.md`（基座 LLM 快照版本、Proposal RQ 原文核对、E3-B 伦理审批状态、Pilot 后消融触发阈值）。
