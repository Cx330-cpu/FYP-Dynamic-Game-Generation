# File 07 — Metrics Specification and Statistical Analysis Plan (Task 3.9.6b)

本文件中的所有指标公式、分子分母、零分母处理、失败处理与聚合规则均与可执行代码 `scripts/compute_metrics.py` 及 16 项单元测试 `scripts/test_metrics.py` **100% 一致**。

## 1. 核心评价指标统一规范表

| Metric ID | Metric Name | RQ | 公式（分子 / 分母） | 单位 | 粒度与聚合 | 零分母策略 | 失败运行策略 | 局限性 |
|---|---|---|---|---|---|---|---|---|
| `M_RQ1_IMP_F1` | Impact Identification Precision / Recall / F1 | RQ1 | $P=\frac{TP}{TP+FP}$, $R=\frac{TP}{TP+FN}$, $F1=\frac{2PR}{P+R}$（基于 `must_inspect`；`optionally_modifiable` 计中性区） | 比例 `[0,1]` | 单次→场景均值→跨场景配对 | 返回 `null` (`NA_ZERO_DENOMINATOR`)；无更新场景另报 `no_update_exact_match` | 标记 `FAILED_RUN`，`value=null` | 仅评检查范围，不评生成文笔 |
| `M_RQ1_VAL_PASS` | First-pass Common Validation Rate | RQ1 | 首次通过公共确定性校验运行数 / 总有效运行数 | 比例 `[0,1]` | 二元→场景通过率 | `NA_ZERO_DENOMINATOR` | 系统失败计 `0`；外部 API 故障单列 | 确定性通过不代表剧情高质 |
| `M_RQ1_PLAY` | Bounded Functional Playability Rate | RQ1 | 满足有界锁-钥匙 BFS 与目标条件可达的运行数 / 总运行数 | 比例 `[0,1]` | 二元→场景比例 | `NA_ZERO_DENOMINATOR` | 搜索超时记 `UNKNOWN_TIMEOUT`，不判不可玩 | 不覆盖战斗数值平衡与主观乐趣 |
| `M_RQ2_RSR` | **Repair Success Rate (RSR)** | RQ2 | 同时满足 6 项成功条件的运行数 / 合格冲突运行数（**排除无冲突负例**） | 比例 `[0,1]` | 二元→场景通过率 | `NA_ZERO_DENOMINATOR` | 拒绝提交、全删规避、API 失败均计 `0`（不计成功） | 二元结果不区分局部保留程度，须与 CVOPR/EVCPR 并列 |
| `M_RQ2_CVOPR` | **Candidate Valid Operation Preservation Rate (CVOPR)** | RQ2 | $\frac{\lvert \text{Preserved} \cap (V_{\text{cand}} \setminus E_{\text{alt}}) \rvert}{\lvert V_{\text{cand}} \setminus E_{\text{alt}} \rvert}$（新增操作**绝不进入分母**） | 比例 `[0,1]` | 单次→场景均值 | `NA_ZERO_DENOMINATOR`（绝不填 1.0） | **双轨报告**：拒绝提交时 `all_runs=0.0`，`success_only=null` | 严格模式（`strict`）可能低估 `R1` 语义等价重写，必要时辅以人工 `semantic` 模式 |
| `M_RQ2_EVCPR` | **Existing Valid Content Preservation Rate (EVCPR)** | RQ2 | $\frac{\lvert \text{Preserved}_{S_1} \cap (V_{\text{exist}} \setminus E_{\text{alt}}) \rvert}{\lvert V_{\text{exist}} \setminus E_{\text{alt}} \rvert}$（**严格以 $S_1$ 为基准，非 $S_0$**） | 比例 `[0,1]` | 单次→场景均值 | `NA_ZERO_DENOMINATOR` | **安全拒绝保护 $S_1$ 时 `all_runs=1.0`**，`success_only=null`（不隐藏失败） | 大世界中无关实体多会抬高数值，故同步报告未受影响实体修改绝对计数 |
| `M_COST` | Cost & Latency Suite | RQ1/RQ2 | Input/Output/(Reasoning/Cached) Tokens、LLM Calls、Wall-clock Latency (ms)、Iterations、Scope Expansions | 计数 / ms | 中位数 + IQR（偏态分布） | N/A | 完整保留失败运行消耗的真实成本 | 严格分离生成、验证、修复与离线 Oracle 开销 |

> **冲突去重规则（World-state Consistency）**：同一 `(entity_id, field_path, conflict_category)` 若同时被多层检出，合并计为 **1 个独立冲突**，并按结构、引用、客观事实、语义、功能五类分别统计，不构造缺乏理论依据的加权总分。已正式取消 JSPS 作为主要综合指标。

## 2. 功能可玩性的六层区分
1. **Structural Validity**（JSON/Schema 合法）
2. **Runtime Compatibility**（Prefab/谓词/效果白名单合规）
3. **Spatial Reachability**（地图图连通）
4. **Goal Reachability**（本项目 Python 离线 Oracle 核心层：有界不动点锁-钥匙 BFS + 物品获取/消耗 + NPC 存活与所在区域可达 + 替代路径，超时标记 `UNKNOWN_TIMEOUT`）
5. **Actual Gameplay Execution**（Godot 4.3 真实引擎重放 — 待 Phase 4 集成验证）
6. **Subjective Player Experience**（E3-B 探索性真人试玩）

## 3. 失败感知报告规范（Failure-aware Reporting）
为防止只统计成功样本掩盖高失败率，也防止把安全拒绝误判为破坏真实世界，每个 RQ2 实验组必须并列输出四项统计：
1. **All-runs RSR** 与 **Repair Failure / Safe Rejection Rate**；
2. **All-runs CVOPR**（被拒候选包记 `0.0`，反映有效候选成果的端到端保留）；
3. **Success-only CVOPR & EVCPR**（条件于修复成功样本，反映成功修复的局部精细度）；
4. **All-runs EVCPR**（安全拒绝后 $S_1$ 完好记 `1.0`，区分“候选成果流失”与“真实既有世界受损”）。

## 4. 统计分析方案（适配配对、非独立与小样本）
1. **杜绝伪重复（Pseudoreplication）**：同一场景的 $k=3$ 次重复运行存在强相关性，**绝不**将 $N_{\text{scenarios}} \times 3$ 当作独立样本直接做检验。所有主检验均先经 `aggregate_scenario_level()` 聚合为场景级均值/比例。
2. **核心推断方法（最小合理集）**：
   - **描述统计**：均值/标准差 + 中位数/四分位距（IQR，适配偏态 Token 与延迟）。
   - **效应量与不确定性**：场景级配对差值（Paired Differences）+ **配对 Bootstrap 95% 置信区间**（`compute_metrics.py` 已实现；当正式实验跨多个世界家族时，附加按 `world_family_id` 聚类的 Cluster-aware Bootstrap）。
   - **非参数配对检验**（仅在正式实验样本量达标后作为辅助参照，Pilot 阶段**不做**显著性宣称）：二元配对用 **McNemar 精确检验**；两架构连续配对用 **Wilcoxon Signed-rank Test** + **Cliff's $\delta$**；三组及以上（`R1/R2/R3`）用 **Friedman Test** + 事后配对 Holm–Bonferroni 校正。
3. **负面与中性结果报告准则**：
   - 若 Proposed Method 表现不如 Baseline 或置信区间跨越 0，必须如实报告原数据与失败模式（如 `R3` 范围过紧导致 RSR 下降，或小世界下 `R2` 与 `R3` 无差异）；
   - 当质量提升伴随成本增加，或保留率提升伴随成功率下降时，采用**成本–质量 / RSR–CVOPR 二维权衡图**呈现，严禁仅凭 $p$-value 宣称优劣或选择性删减不利场景。
