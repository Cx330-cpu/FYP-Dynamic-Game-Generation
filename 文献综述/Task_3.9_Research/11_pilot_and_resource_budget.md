# File 11 — Pilot Study Plan and Resource Budget Model (Task 3.9.8b)

## 1. 修正后的 Pilot 实验配置
原候选预算建议共 108 次运行（RQ1 36 次 + RQ2 72 次）。但在严格隔离无冲突负例 `pilot_rq2_001`（仅用于 E2-A 检测，不进入 E2-B 修复分母）后，推荐的精确 Pilot 规模如下：

| 实验子项 | 场景数 | 架构组 | 重复次数 | 架构运行次数 | 定位说明 |
|---|---|---|---|---|---|
| **E1 Pilot (RQ1)** | 6 (`pilot_rq1_001`–`006`) | `G1`, `G4` | 3 | **36** | 探索协调增益、波动与实际 Token 消耗 |
| **E2-B Pilot (RQ2 Repair)** | 7 (`pilot_rq2_002`–`008`) | `R1`, `R2`, `R3` | 3 | **63** | 在真实冲突集上建立修复成功率与保留率基线 |
| **E2-A Pilot (RQ2 Detection)** | 8 (`pilot_rq2_001`–`008`) | 共享检测前端（1 套） | 3 | **24** | 独立测 Layer A/B Precision/Recall/FPR，不重复跨修复组计次 |
| **合计（核心 E1 + E2-B）** | 13 独立任务实例 | — | 3 | **99 次修复/生成运行**（+24 检测） | **仅用于校准与可行性探针，不作为正式假设检验** |

## 2. Pilot 核心目标
1. 检验数据契约与 Runner 端到端可执行性；
2. 实测同场景 3 次重复的输出方差（评估 LLM 随机性）；
3. 收集 E1 真实运行中的 **Natural Conflicts** 出现率与分布；
4. 校准 `max_repair_iterations = 3` 与 `max_scope_expansions = 1` 是否足够收敛；
5. 获取各架构真实的 `llm_calls/run`、`input_tokens`、`output_tokens` 与延迟；
6. 评估人工审核与标注耗时；
7. 决定是否触发可选消融组（`G1-ComputeMatched`, `G3`, `G2`, `R3_NO_DEP`）。

## 3. 参数化资源预算估算（假设参数，非真实费用）
> **声明**：当前尚未接入真实 LLM API，以下数字完全由 `scripts/estimate_experiment_budget.py` 基于 `configs/resource_budget.json` 中的**假设参数**算出，研究人员应在选定模型与费率后通过 CLI 参数 `--input-price-per-1m` / `--output-price-per-1m` 重新计算。

基于当前假设（`G1`: 1.2 calls/run, `G4`: 4.5 calls/run, `R1`: 1.8 calls/run, `R2`: 2.2 calls/run, `R3`: 4.8 calls/run）：
- **E1 + E2-B 总假设 LLM 调用数**：约 **287.4 次**（远大于 99 次架构运行数，因为每次运行含 Manager、专业 Agent、验证与修复多轮调用）。
- **总假设输入 Token**：约 **1.07M tokens**；**总假设输出 Token**：约 **0.23M tokens**。
- **美元费用**：`null`（待确认具体模型 API 单价后代入）。

## 4. 正式实验样本量确定方法（绝不提前无依据承诺）
在缺乏 Pilot 实测效应量与场景间方差前，**不宣称**任何固定样本量具备 80% 统计效力。Pilot 完成后按以下原则确定正式 Held-out 规模：
1. **优先增加独立场景数（而非盲目增加重复次数）**：统计推断的有效样本量受限于独立场景与世界家族数量；将 $k$ 保持在 $3$ 次重复，把预算优先投入到增加不同依赖结构与世界家族的新 Held-out 场景（例如 RQ1 目标 12–18 个独立场景，RQ2 目标 12–16 个含 Natural + Injected 冲突的场景）。
2. **小样本分析适配**：若 FYP 预算仅允许 10–15 个独立场景，正式论文应以**效应量 + 配对 Bootstrap 95% 置信区间 + 分层案例误差分析**为主，辅以精确非参数检验，诚实说明统计检验力边界。
3. **消融组增补门槛**：仅当 Pilot 中 `G4` 与 `G1`（或 `R3` 与 `R2`）在主指标上呈现 $\ge 10\text{pp}$ 差异且预算允许时，才按优先级依次增补 Compute-matched 对照与单变量消融（`G3` / `R3_NO_DEP`）。
