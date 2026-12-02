# File 09 — Experiment Runner & Evaluation Integration（Task 3.10.8）

## 1. E0–E3 分层实验体系与架构适配器

实验运行器通过统一 `ArchitectureAdapter` 在同一共享基础设施（同一 `WorldContext`、同一 `EngineCapabilities`、同一 `SharedValidator`、同一基础安全约束）上调用各实验组，无需复制完整游戏运行时：

| 实验层 | 实验组 | 运行规模（Pilot） | 核心隔离规则 |
|---|---|---|---|
| **E0** | 技术验证 | 全套自动化校验 + 34 单元测试 | 验证契约、补丁语义、锁钥可达性、范围控制与 GT 隔离 |
| **E1 (RQ1)** | `G1` vs `G4`（Pilot 后按需增 `G2`/`G3` 消融） | 6 场景 × 3 次重复 = **36 次** | **强制关闭 RQ2 修复**（`rq2_repair_enabled=false`）；捕获修复前候选包 `B0`；区分自然预算帕累托与匹配算力对照 |
| **E2-A** | 冲突检测器（Layer A + B） | 8 场景 × 3 次重复 = **24 次** | 含 `pilot_rq2_001` 无冲突负例用于测误报率（FPR） |
| **E2-B (RQ2)** | `R1` / `R2` / `R3`（按需增 `R3_NO_DEP`） | 7 合格冲突场景 × 3 次重复 = **63 次** | **冻结相同 S1、玩家行为、原始意图、冲突候选包与冲突报告**；**统一禁用全局回退**；无冲突负例严格排除出 RSR 分母 |
| **E3-A** | 集成连续游玩 | 4 条高层策略自动演进 | 评估多轮连续更新下的状态稳定性与累积漂移 |
| **E3-B** | 轻量探索性真人试玩 | 待伦理审批后确定 | 不承担证明 RQ1/RQ2 因果优势的主要任务；**未获伦理确认前严禁招募**（`MI-025`） |

> **单因素归因边界**：`G1` 与 `G4` 只能支持完整架构对比；若 Pilot 显示显著差异且需独立证明“显式依赖辅助”净贡献，须追加 `G3`（No-Dep-MAS）与 `R3_NO_DEP` 消融。

## 2. 物理与逻辑双重 Ground Truth 隔离（关闭 Task 3.9 #2）

- **物理隔离**：迁移后场景位于 `migration/migrated_datasets/`，18 份标注文件独立存放于 `migration/migrated_ground_truth/`，**严禁**将 `scenario.json` 原样或合并 GT 后发送给模型。
- **双层逻辑门禁（`contracts/engine/metrics_and_isolation.py::validate_isolated_world_context`）**：
  1. 递归扫描任意深度嵌套字典/数组，拦截 `FORBIDDEN_GT_KEYS`（覆盖 `world_flags`、`committed_state_deltas` 等自由字典内的隐藏嵌套键）；
  2. 严格 Pydantic v2 `StrictModel(extra="forbid")` 拒绝任何未在 `WorldContext` 白名单中声明的未知字段。
- **人工防泄露检查**：除代码校验外，人工审核 18 份场景自由文本（如 `summary`/`description`）确保未暗藏答案。

## 3. 18 个候选场景无损迁移成果

`migration/migrate_experiment_datasets.py` 已完整迁移 Task 3.9 全部 **3 个基础世界**（`world_oakwatch_001`, `world_irondeep_002`, 42 实体 `world_valecrest_003`）、**18 个候选场景**（Dev 4 + RQ1 Pilot 6 + RQ2 Pilot 8）与 **18 份独立 Ground Truth** 至 `v1.2.0`，且零改动原始文件：
- 保留全部原场景 ID、研究分类、原始玩家事件与真实冲突；
- 统一 `contract_version="1.2.0"`、`state_stage`、内联溯源及路径数组 `runtime_adjustments`；
- 在 Pydantic 规范化序列化后重算全部 `SHA-256` 哈希并通过 `scripts/verify_migration.py`（`worlds=3/3, scenarios=18/18, ground_truths=18/18, 0 GT leaks`）。
- **未决状态诚实标注**：18 份 GT 仍为 `DRAFT_REQUIRES_HUMAN_REVIEW`（需人工审核 `MI-024`）；全部场景仍为 `NOT_VERIFIED_IN_GODOT_4_3_RUNTIME`；自然 LLM 冲突尚未采集。

## 4. 已修正的评价指标与统计规范（关闭 Task 3.9 #1/#5 & `P1-006`）

在 `contracts/engine/metrics_and_isolation.py` 中实现并通过 `tests/test_metrics.py` 验证：
1. **Impact F1 归零修正**：直接使用 $\text{F1} = \frac{2\text{TP}}{2\text{TP} + \text{FP} + \text{FN}}$。当存在真实必须检查对象（$\text{FN} > 0$）但模型预测为空（$\text{TP}=0, \text{FP}=0$）时，**强制返回 `F1 = 0.0`**（彻底修复旧脚本因 `precision=None` 误返 `null` 导致最差样本被剔除的严重缺陷）；仅当 $2\text{TP}+\text{FP}+\text{FN}=0$（真实无更新场景）时返回 `NA_ZERO_DENOMINATOR` 并独立报告 `no_update_exact_match`。
2. **并列主指标与双轨分母**：正式取消 JSPS 作为主综合指标，并列报告 **`RSR`**、**`CVOPR`**、**`EVCPR`**，并对 `CVOPR`/`EVCPR` 分别报告 **固定分母（`fixed`）** 与 **离线独立评估多替代方案豁免分母（`alternative_exempt`）**（豁免仅由离线标注指定，严禁待测 Agent 自定），且强制断言保留集与修改/删除集互斥（关闭 `P1-006` M09）。
3. **失败感知指标**：安全拒收候选包并完整保留 S1 时，强制记录 `repair_success = False`、`cvopr_all_runs = 0.0`、`evcpr_all_runs = 1.0`、`*_success_only = None`，绝不允许安全拒收冒充修复成功。
4. **完整实验成本与统计**：总实验成本明确涵盖 E1、E2-A、E2-B、API 重试与离线 Oracle 调用，且 `ExperimentRunRecord` 严格区分 Runtime 延迟/Token 与 Oracle 离线成本；统计分析先按 `scenario_id` 聚合多次重复消除伪重复，并显式记录共享 `world_family_id` 聚类相关性。

## 5. 可复现性与数据隔离

每次运行保存完整 `ExperimentRunRecord`（含 `run_id`, `scenario_id`, `architecture_id`, `model_version`, `prompt_version`, `contract_version`, `dataset_version`, `source_commit`, `input_hash`, `candidate_hash`, `config_hash`, `is_synthetic`, `termination_reason`）。**Synthetic 干跑与真实实验结果物理分目录存储，严禁混入或虚构真实实验结果。**
