# File 01 — Experimental Methodology Review (Task 3.9.1)

本节不重复调研生成或修复算法文献，而是系统梳理实证软件工程、LLM 与多智能体评估、程序/规划修复评价、游戏与玩家体验测量以及小样本配对统计方法，为 Task 3.9 的每项核心实验设计提供可追溯依据（完整证据映射见 `13_evidence_matrix.md`）。

## 1. 实证软件工程与受控配对实验依据
- **Wohlin et al. (2024), *Experimentation in Software Engineering* (Springer)**（`EV-01`, `E2`）：确立了受控实验的五阶段流程（Scoping, Planning, Execution, Analysis, Presentation）、配对比较设计（Paired Comparison Design）以及四类效度威胁分类法（Construct, Internal, External, Conclusion Validity）。本项目将每个测试场景视为配对区组（Block），让 `G1/G4`（E1）与 `R1/R2/R3`（E2-B）在**完全相同的冻结场景输入**上运行，消除场景难度差异带来的组间方差。
- **Runeson & Höst (2009), *Empirical Software Engineering* 14(2), 131–164**（`EV-02`, `E2`）：提供了案例研究与观察性实证评估的报告清单与三角验证（Triangulation）原则。本项目将其用于 **E3-A 连续演化观察**与 **E3-B 探索性真人试玩**，明确 E3 属于系统级行为与体验观察，不替代 E1/E2 的受控因果推断。
- **ACM Artifact Review and Badging Policy, v1.1**（`EV-03`, `E3`）：区分了 Repeatability（同团队复现）、Reproducibility（独立团队用作者制品复现）与 Replicability（独立实现复现）。Task 3.9 依据该规范冻结数据集 SHA-256 哈希、配置哈希、Prompt 版本、模型快照 ID、原始模型输出与分析脚本，目标达到本科 FYP 级别的 *Artifacts Evaluated — Functional* 标准。

## 2. LLM 与多智能体系统评估方法论
- **Liang et al. (2023), *Holistic Evaluation of Language Models (HELM)*, TMLR**（`EV-04`, `E1`）：强调多维评估（除准确性外必须同步报告效率、鲁棒性与成本），并在标准化场景上密集评估所有模型，同时公开原始 Prompt 与补全结果。本项目据此拒绝单一加权总分（已取消 JSPS 主指标），改为并列报告质量、保留率与资源成本（Tokens/Calls/Latency）。
- **Kim et al. (2025/2026), *Towards a Science of Scaling Agent Systems*, arXiv:2512.08296v3**（`EV-05`, `E1`, 预印本）：在 260 组受控配置中标准化工具、Prompt 与算力，揭示了多智能体存在**能力饱和效应**（当单智能体基线表现较高或任务偏强串行时，多智能体协调税可能导致性能持平甚至下降 -70.0%）。本项目据此确立：(1) 绝不预设 `G4 > G1`；(2) 必须采用 **Natural-budget + Supplemental Compute-matched** 双轨对比，防止将额外算力误归因于依赖协调。
- **Cemri et al. (2025), *Why Do Multi-Agent LLM Systems Fail? (MAST)*, NeurIPS 2025 D&B Spotlight**（`EV-06`, `E1`）：将多智能体失败归纳为系统设计、智能体间失配与任务验证三大类 14 种模式，验证了结构化失败分类的价值。本项目在 `10_experiment_runner_specification.md` 中据此区分外部基础设施故障（API Failure/Timeout）与研究系统失败（Invalid Task Plan / Validation Failure / Repair Failure）。
- **Zhang et al. (2025), *Which Agent Causes Task Failures and When? (Who&When)*, ICML 2025**（`EV-07`, `E1`）：表明事后无结构日志归因极难（最优方法步骤级定位仅 14.2%）。因此本项目在 RQ1/RQ2 契约中强制保留 `agent_id` 与 `task_id` 溯源，并将 `R1/R2/R3` 的修复比较建立在相同冻结冲突报告上。

## 3. 自动化评价、LLM-as-a-Judge 与人工审核
- **Zheng et al. (2023), *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, NeurIPS 2023**（`EV-08`, `E1`）：系统揭示了 LLM Judge 的位置偏差（Position Bias）、冗长偏差（Verbosity Bias）与自增强偏差（Self-Enhancement Bias）。本项目据此规定：(1) LLM Judge 仅作为**辅助语义评价工具**，绝不作为无误差 Ground Truth；(2) 若启用，必须固定独立模型版本、隐藏架构身份、随机化呈现顺序、要求逐字引用证据，并与人工抽样核对一致性。

## 4. 修复稳定性与内容保留评估依据
- **Fox, Gerevini, Long, & Serina (2006), *Plan Stability: Replanning versus Plan Repair*, ICAPS 2006**（`EV-09`, `E2`）：经典规划修复文献，确立了“局部修复 vs. 从头重规划”必须同时评估**修复成功率（有效性）**与**方案稳定性（保留既有有效动作）**，而不能仅看是否找到可行解。本项目 RQ2 将 `RSR` 与 `CVOPR`、`EVCPR` 并列为主要终点，直接延续该范式。

## 5. 游戏体验评估与问卷选择批判性审查
- **Law, Brühlmann, & Mekler (2018), *Systematic Review and Validation of the Game Experience Questionnaire (GEQ)*, ACM CHI PLAY 2018**（`EV-10`, `E1`）：通过 73 篇文献系统综述与 $N=633$ 验证研究发现，广为流传的 **GEQ 缺乏正式同行评审发表，且其 7 因子结构在实证中不稳定**，大量研究仅因“流行”而盲目引用。因此，**本项目明确不盲目采用 GEQ**。
- **Vanden Abeele et al. (2020), *Development and validation of the Player Experience Inventory (PXI)*, IJHCS 135**（`EV-11`, `E1`）：提供了经过正式心理测量验证且开源的玩法体验量表（区分功能结果与心理社会结果）。然而考虑到本科 FYP 真人试玩样本极小（探索性评估）且关注点聚焦于“动态内容响应性、剧情连贯性、目标清晰度与更新等待体验”，本项目在 `09_human_participant_evaluation.md` 中明确区分：**参考 PXI 功能维度改编的问题**与**本项目自定义动态生成体验问题**，绝不宣称完整施测了标准化心理量表。

## 6. 随机性控制、统计分析与本科 FYP 实施建议
1. **LLM 随机性控制**：锁定模型精确快照版本、统一低温（`temperature = 0.2`）、记录是否支持 `seed`（不假设同 Seed 即可 100% 确定性复现）、每个场景进行 $k=3$ 次独立重复，并采用**按场景区组、架构交错随机顺序（Blocked-by-Scenario, Interleaved Randomized Architecture Order）**执行以抵消 API 时段波动。
2. **非独立性与小样本统计**：同一场景的 3 次重复运行**不得视为独立样本**（避免伪重复，Pseudoreplication）。分析时先聚合为场景级均值/比例，再采用**配对差值 + 配对 Bootstrap 置信区间（支持按 `world_family_id` 聚类重抽样）**、二元结果用 McNemar 精确检验、连续偏态指标用 Wilcoxon 符号秩检验 + Cliff's $\delta$ 效应量，并以 Primary/Secondary 分层及 Holm–Bonferroni 校正控制多重比较风险。
3. **本科 FYP 最小充分建议**：严格执行“先 Pilot（99 次核心架构运行）→ 校准预算与方差 → 再定正式规模”的渐进策略；优先完成自动化受控实验（E1/E2）与确定性 Oracle，真人试玩（E3-B）保持轻量化探索定位。
