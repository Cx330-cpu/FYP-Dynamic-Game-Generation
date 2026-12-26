# 07 — Preliminary RQ2 Evaluation Design (Task 3.8.7)

本实验设计遵循 **Isolated RQ2 Evaluation**、**Fair Baseline**、**Resource Transparency** 与 **Independent Oracle** 原则，用于科学检验 RQ2 依赖感知冲突识别与局部修复机制的真实效果与代价（包括负面结果的可能）。

---

## 1. 待检验研究假设（Candidate Research Hypotheses）

> 所有以下陈述均为待实证检验的假设（证据等级 `H`），**非**已证实结论。

| ID | 假设内容 | 文献依据 | 自变量 | 因变量 | 可能被否定的情形（负面结果） | 混淆变量 |
|---|---|---|---|---|---|---|
| **`H1`** | 在相同冲突报告下，Dependency-aware Repair (`R3`) 相比 Global Regeneration (`R1`) 能显著提高候选有效操作保留率（CVOPR）并降低不必要修改率（UMR），同时保持相当的修复成功率（RSR）。 | `LIT-01`, `LIT-08` | 修复方法 (`R3` vs `R1`) | CVOPR, UMR, RSR, JSPS | `R3` 因范围约束过紧导致 RSR 显著低于 `R1`，致使联合指标 JSPS 不占优 | 候选包大小、冲突密度 |
| **`H2`** | 在跨领域耦合冲突与多跳依赖场景中，`R3` 相比 Conventional Local Repair (`R2`) 能降低修复后新增冲突率（New Conflict Rate）并减少越界修改率（Out-of-Scope Write Rate）。 | `LIT-03`, `LIT-15` | 是否引入显式依赖范围提示与写集合硬约束 (`R3` vs `R2`) | New Conflict Rate, Out-of-Scope Rate, CVOPR | 当世界规模较小时（如 $<25$ 实体），前沿 LLM 在 `R2` 中已能仅凭完整上下文做出同样准确的局部判断，`R3` 无显著增益 | 基础 LLM 能力、世界规模 |
| **`H3`** | `R3` 的确定性依赖提取与权限检查额外开销极低，但多一次 Manager 范围规划调用可能在简单单点冲突中抵消局部修复节省的 Token 成本。 | `LIT-01` Table 12–14 | 冲突复杂度 × 修复方法 | Total Tokens, LLM Calls, Wall-clock Latency | 在单一局部结构错误上，`R3` Token 反而高于 `R2` | 模型上下文长度与缓存命中 |

---

## 2. 实验拆分与 RQ1/RQ2 贡献隔离（`DEC-11`）

为防止 RQ1 生成质量差异污染 RQ2 修复结论，采用**冻结候选包配对受控实验**：
- **Experiment A — Conflict Detection Evaluation（检测能力独立评估）**：在标注冲突集上分别评估 Layer A 确定性校验与 Layer B 语义 Critic 的 Precision、Recall、F1 与误报率（FPR，特别关注 `false_conflict_examples.json` 场景）。
- **Experiment B — Isolated Repair-only Evaluation（RQ2 核心对照实验）**：冻结相同输入（相同 $S_1$、$O_p$、原始冲突 `ContentUpdateBundle`、Agent 输出与相同冲突报告），配对运行各修复方法，纯粹比较修复机制本身。
- **Experiment C — End-to-End Integrated Evaluation（RQ1 + RQ2 联合验证）**：将 RQ1 协调架构与 RQ2 修复模块串联运行于连续玩家行为序列，评估最终世界一致性与功能可达性。**严禁**仅凭 End-to-End 优于 Single-Agent 就宣称 RQ2 有效。

---

## 3. 实验对照组设计（公平性原则，`DEC-12`）

| 组别 | 名称 | 核心机制 | 公平性保障 | 定位 |
|---|---|---|---|---|
| **`R1`** | **Global Regeneration** | 基于完整 $S_1$ 上下文、原始需求、冲突候选包与冲突报告，重新生成本轮完整候选更新（不重写整个游戏世界） | 共享相同基础 LLM、温度、验证器与完整世界上下文 | 主要对照组（上限灵活度基准） |
| **`R2`** | **Conventional Local Repair** | 基于完整 $S_1$ 上下文、原始候选包与冲突报告，由 LLM 自主决定修改哪些部分并输出局部补丁；**允许完整语义推理，绝不人为限制其只能改报错实体** | 与 `R3` 享有完全相同的冲突报告与世界上下文，仅移除显式依赖邻域传播与写集合范围锁 | 主要对照组（检验依赖机制真实增量） |
| **`R3`** | **Dependency-aware Local Repair (Proposed)** | 显式依赖图提取 $S_{\text{inspect}}$ + Manager 筛选 $S_{\text{repair}}$ + 专业 Agent 局部修补 + 确定性 `allowed_write_set` 强制 + 振荡检测与有界范围扩大 | 同一模型、同一迭代上限与全局重验规则 | 待测候选方法 |
| **`R3-NoEnforce`** | **Ablation（可选，视 Pilot 结果引入）** | 保留显式依赖提示，移除确定性写集合硬拦截 | 仅变动单一变量（权限强制），避免同时移除多个变量（遵守 Task 3.7 P1 #9） | Pilot 后决定是否增补 |

> **Pilot 启动建议**：先运行 `R1`、`R2`、`R3` 三组（或先 `R2` vs `R3` 核心双组再补 `R1`），推荐 **3 组同步进入小规模 Pilot** 以直接建立全局重生成、常规局部修复与依赖感知修复的区分度基线。

---

## 4. 资源公平性与受控记录

采用与 Task 3.7 一致的 **Natural-budget Comparison + Supplemental Compute-matched Experiments**：
- **Natural-budget**：各方法按自身设计自然运行（均受 `max_iterations=3` 与统一超时上限约束），完整记录 `model_version`, `temperature`, `seed`（若支持）, `input_tokens`, `output_tokens`, `llm_calls`, `wall_clock_latency_ms`, `repair_iterations`, `scope_expansions`。
- **Supplemental Compute-matched**：若 `R3` 消耗更多 LLM 调用次数，在补充实验中给予 `R1`/`R2` 等额重试/自省预算，以区分“依赖机制增益”与“单纯多花算力增益”。

---

## 5. 数据来源：Natural Conflicts vs Injected Conflicts

| 维度 | Natural Conflicts（RQ1 真实运行自然产出） | Injected Conflicts（基于合法包受控注入） |
|---|---|---|
| **优势** | 真实反映多智能体自然失配分布，无人工偏向 | 覆盖罕见高危冲突（如级联冲突、钥匙锁门、S1 撤销），可精确复现 |
| **局限** | 难以凑齐全部 16 类场景，标注 Ground Truth 耗时 | 若过度设计偏向依赖图的注入样例，可能人为抬高 `R3` |
| **本项目策略** | **两者结合**：Pilot 先用 16 类代表性场景清单（`examples/evaluation_scenarios.json`）中的受控注入样例验证流水线与区分度，同时收集 RQ1 真实运行产生的 Natural Conflicts 作为高生态效度验证集，分开统计报告。 |

---

## 6. 多合法修复的 Ground Truth 与独立评测（Layer C）

由于开放式 RPG 存在多种合理修复方案（例如 `SCN-010` 中既可保持 `reg_sunken_crypt` 活跃，也可将任务目标改道至林区废墟），`evaluation_ground_truth.json` **不规定唯一标准补丁**，而是存储：
1. `confirmed_conflicts`（必须消除的客观冲突）；
2. `must_preserve_existing` / `must_preserve_candidate`（有效内容分母）；
3. `allowed_repair_alternatives`（参考合法路径，且人工评审可接受列表之外但满足全部约束的合理方案）；
4. `forbidden_modifications`（S1 保护与反作弊红线）。

严格实行 **Ground Truth 物理隔离**（已由 `validate_examples.py` T23 自动验证）。

---

## 7. 核心评价指标汇总（精简可测集合）

- **冲突检测（Exp A）**：Precision, Recall, F1, False Positive Rate (FPR)。
- **修复有效性（Exp B/C）**：Repair Success Rate (RSR, 全样本), Remaining Conflict Count, New Conflict Rate, Bounded Functional Playability Pass Rate, Intended Update Fulfilment（人工 3 级量表：完整/部分/未满足）。
- **内容保留（Exp B/C）**：EVCPR, CVOPR, UMR, **JSPS（主联合指标）**。
- **资源成本**：Input/Output Tokens, LLM Calls, Latency (ms), Repair Iterations, Scope Expansions。
- **鲁棒性**：Out-of-Scope Write Rate, Oscillation Termination Rate, Rejected Candidate Rate。

---

## 8. Pilot Study 与统计分析计划

- **Pilot 规模**：选取 `evaluation_scenarios.json` 中最具代表性的 **6–8 个场景**（覆盖无冲突控制、结构/写冲突、跨领域功能冲突、级联冲突、不可修复冲突与反例控制），每场景每方法运行 3 次重复（$3 \text{ methods} \times 8 \text{ scenarios} \times 3 \text{ runs} = 72$ 次修复调用）。
- **Pilot 目标**：实测自然冲突发生率、单次 Token 与延迟、迭代收敛轮数（验证 `max_iterations=3` 与 `max_hops=1` 是否合理）以及 `R1/R2/R3` 的实际效应量，**待 Pilot 完成后再据此估算正式实验样本量**（不提前拍脑袋承诺精确大样本数）。
- **统计方法（适配配对与非独立结构）**：
  - 同一场景的多次重复运行先聚合为场景级均值/比例，避免伪重复（pseudoreplication）；
  - 二元配对结果（RSR）使用 **McNemar's test**（配对二项精确检验）+ 风险差（Risk Difference）与 Wilson 95% 置信区间；
  - 连续偏态指标（CVOPR, JSPS, Tokens, Latency）使用 **Wilcoxon signed-rank test** + **Cliff's $\delta$ / 配对中位数差**效应量；
  - 多组比较采用 Holm-Bonferroni 校正。

---

## 9. 效度威胁（Threats to Validity）
- **内部效度**：同一模型担任生成与语义 Critic 可能导致共同盲区 → 通过 Layer C 独立确定性复检与跨模型/人工盲评缓解。
- **构造效度**：Layer A5 仅验证有界符号可达性而非完整战斗/数值可玩性 → 明确界定报告口径，不夸大为完整游戏测试。
- **外部效度**：Oakwatch 属于中小型 2D RPG，结论不一定线性外推至超大型开放世界商业游戏。
