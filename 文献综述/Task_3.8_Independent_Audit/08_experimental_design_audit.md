# 08 — Experimental Design and Fairness Audit (Audit Area 8)

**审核范围**：审核 `07_preliminary_rq2_evaluation_design.md`、`examples/evaluation_scenarios.json`、`examples/evaluation_ground_truth.json` 及 `10_implementation_roadmap.md` 中的实验分组、变量隔离、数据集可执行性、资源公平性、Pilot 规模与统计分析方案。  
**审核依据**：跨文件核查（`C04`, `C05`）、统计方法审计与 RQ1/RQ2 分离及公平性核查。

---

## 1. 已确认正确的内容

1. **实验拆分严谨（Exp A / B / C）**：将冲突检测评估（Exp A）、冻结候选包的纯修复对比（Exp B）与 RQ1+RQ2 端到端串联（Exp C）明确解耦，避免检测质量差异或 RQ1 生成质量差异污染 RQ2 结论。
2. **Baseline `R2` 定义公平**：明确规定 `R2`（Conventional Local Repair）与 `R3` 享有完全相同的完整 S1 世界上下文、原始候选包与公共冲突报告，并允许完整语义推理，不人为阉割 `R2` 仅能改直接报错对象。
3. **资源对比遵循 Task 3.7 Decision 5**：明确采用 Natural-budget Comparison + Supplemental Compute-matched Experiments，并记录完整 Token/调用数/延迟指标。
4. **统计方法适配配对与小样本**：明确提出先将同场景重复运行聚合为场景级统计以避免伪重复（pseudoreplication），采用 McNemar's test + Wilcoxon signed-rank test + Cliff's $\delta$ + Holm-Bonferroni 校正，且诚实定位 8×3 Pilot 为工程可行性探针而非高统计效力正式实验。
5. **Ground Truth 物理隔离**：`evaluation_scenarios.json` 与 `evaluation_ground_truth.json` 物理分离，无泄露键（`A25` PASS），且 GT 设计支持多个合法修复替代方案（`allowed_repair_alternatives`）。

---

## 2. 自变量与控制变量审计矩阵

| 维度 | `R1` (Global Regen) | `R2` (Conventional Local) | `R3` (Dependency-aware) | 公平性风险评估 |
|---|---|---|---|---|
| **基础 LLM / 温度 / S1 / 冲突报告** | 相同 | 相同 | 相同 | **公平** |
| **公共 Layer A (+B) 验证器** | 相同 | 相同 | 相同 | **公平** |
| **显式依赖检查范围 ($S_{\text{inspect}}$)** | 无 | 无 | **有（自变量 1）** | 待测变量 |
| **确定性写集合硬拦截 (`allowed_write_set`)** | 无 | 无 | **有（自变量 2）** | **混淆风险**：`R3` 相对 `R2` 同时改变“依赖提示”与“硬权限锁”两个变量；若 `R3 > R2`，必须跑 `R3-NoEnforce` 消融才能归因！ |
| **每轮 LLM 调用次数** | 1 次（或按 Agent 分工） | 1 次 | **Manager + 1–3 专业 Agent (2–4 次)** | **算力不对等风险（`P2-005`）**：Natural-budget 下 `R3` 天然消耗更多推理算力，必须严格执行 Compute-matched 补充对照。 |
| **全局重生成回退（Fallback）** | 本身即全局重生 | **未明确是否允许回退** | 文档提及预算耗尽后可选全局回退 | **严重公平性隐患（`P2-005`）**：若 `R3` 允许 3 轮局部修+1 次全局回退，而 `R2` 无回退，比较直接失效！Exp B 必须统一禁用全局回退，或在所有组同等开放。 |

---

## 3. 发现的关键缺陷

1. **数据集可执行性严重缺口（`P1-008` Major）**：
   - `evaluation_scenarios.json` 共列 16 个场景，但经 `audit_cross_file_consistency.py (C04)` 实测，**仅 3 个（`SCN-001`, `SCN-010`, `SCN-013`）为 `EXECUTABLE_FULL_INPUT`**，其余 13 个均为只有标题和 1 行约束的 `SCENARIO_DEFINITION_ONLY`（无 `world_context`、无 `candidate_bundle`、无 `evaluation_ground_truth.json` 条目）。
   - 这与 `10_implementation_roadmap.md` Phase 2 声称的“输入：`evaluation_scenarios.json` 中 8 个完整可执行场景”**直接矛盾**。
2. **`SCN-010` Ground Truth 内部自相矛盾（`P1-008` Major）**：
   - `SCN-010` 允许两种合法方案：`ALT-A`（保持地穴活跃）和 `ALT-B`（地穴保持停用，改道 `quest_explore_crypt`）。但 `must_preserve_candidate` 固定包含 `op_qe_001`（`quest_explore_crypt`），若某方法采用完全合法的 `ALT-B`，将被误判为修改有效候选操作而扣分！
   - `must_preserve_existing` 包含 `reg_sunken_crypt` 与 `reg_whispering_woods`，但合法修复本身修改了这两个区域的属性，导致 `modified_existing=[]` 与真实状态 Diff 矛盾。
3. **数据集偏差与小世界规模风险（`P3-001`）**：
   - 现有 3 个可执行场景全为人工注入（0 个 Natural Conflicts），且 Oakwatch 仅 17 个实体，极易出现 `R2` 直接媲美 `R3` 的天花板效应；若人工构造的其余 5 个 Pilot 场景过度贴合显式依赖图传播规则，则会人为偏向 `R3`。
4. **Prompt 装配层的 Ground Truth 隔离尚未验证**：目前尚无真实 LLM Runner 代码，`A25` 仅验证了静态 JSON 文件未泄露，正式实现时必须对 Prompt 构造器做单元测试。

---

## 4. 最小充分实验修订方案与待用户确认决策

- **最小充分方案（适配本科 FYP）**：
  1. **补齐 8 个完整可执行 Pilot 场景及对应 GT**：覆盖无冲突控制、单点结构/写冲突、跨领域多冲突、级联冲突、锁钥/NPC 可达冲突、不可修复冲突、误判压力测试，并新增 **2 个中等规模（40–60 实体）** 场景检验规模效应。
  2. **冻结预算与回退对等规则**：Exp B 中 **R1/R2/R3 全部禁用额外全局回退**；Natural-budget 统一设 `max_iterations=3`；Compute-matched 中给予 `R1`/`R2` 与 `R3` 等额的 LLM 调用/Token 重试预算。
  3. **绑定条件消融**：若 Pilot 中 `R3` 显著优于 `R2`，必须补跑 `R3-NoEnforce`（仅去权限锁）以分离依赖信息与权限锁各自贡献。
  4. **GT 支持按替代方案分派分母**：为每个 `allowed_repair_alternatives` 明确豁免的必要联动修改集合。
- **验收条件**：8 个 Pilot 场景均通过可执行性与 Schema 校验；预算与回退对等表写入 Task 3.9 实验协议；指标修订（`P1-006`）落地。
- **尚未验证**：真实 LLM Pilot 数据、Natural Conflicts 分布、Layer C 人工标注者间一致性（Cohen's $\kappa$）。
- **最终审核状态**：**CONDITIONAL PASS**（方法论框架扎实，补齐可执行数据集与预算对等细则即可进入 Task 3.9）。
