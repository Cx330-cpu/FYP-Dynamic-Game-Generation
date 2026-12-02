# File 15 — Technical Verification Report (Task 3.9)

> **核心原则（E0 边界）**：本报告记录的自动化脚本验证仅用于证明实验数据集、配置、隔离机制与指标代码在工程层面准确可执行，**不构成**对 RQ1 或 RQ2 研究假设的任何实证证明。所有未执行项均明确标为 `BLOCKED`、`NOT VERIFIED` 或 `NOT IMPLEMENTED`，**绝不计入通过率**。

## 1. 执行环境与可复现命令
- **执行时间**：`2026-12-02`（完整 UTC 时间戳记录于 `scripts/verification_run_log.json`）
- **Python 版本**：`Python 3.9.6`（macOS arm64，核心验证套件 0 外部依赖）
- **主复现命令**：
```bash
cd Task_3.9_Research
python3 scripts/run_all_checks.py
python3 scripts/estimate_experiment_budget.py
```

## 2. 实际执行测试汇总（Runnable Checks: 5/5 PASS）

| Check ID | 执行脚本 | 检查内容 | 实测结果 | 详细输出摘要 |
|---|---|---|---|---|
| `V-01` | `scripts/validate_dataset.py` | JSON 语法、`manifest.json` Schema、3 个世界与 18 个场景文件存在性、SHA-256 文件与世界状态哈希、世界内部无悬空引用、18 份 GT Schema 与 4 份连续策略路径 | **PASS** | 26 项检查全部通过，0 错误 |
| `V-02` | `scripts/validate_experiment_configs.py` | 8 份架构配置与 2 份 Pilot 配置 Schema、全组共享安全约束一致、控制变量一致、E1 关闭 RQ2 修复、E2-B 统一禁用全局回退、负例排除出 RSR 分母、`G3/G4` 与 `R3_NO_DEP/R3` 单变量隔离 | **PASS** | 8 组架构 + Pilot 配置全部通过，0 公平性/隔离错误 |
| `V-03` | `scripts/verify_ground_truth_isolation.py` | 扫描全部 18 个场景无 GT 字段；验证白名单构建器 `build_agent_input()` 剥离非白名单键；运行 3 组人为注入 GT 泄露的对抗反例测试 | **PASS** | 18 场景零静态泄露 + **3/3 对抗泄露反例成功拦截** |
| `V-04` | `scripts/verify_scenario_consistency.py` | 检查 8 个 RQ1 场景的 $S_0 \to S_1$ 历史只增不改与状态增量一致；独立确定性复现 10 个 RQ2 场景的实际冲突（含嵌套写冲突、不可变路径、死亡 NPC、非法 Prefab、停用区域与不动点锁-钥匙 BFS 死锁），并验证负例 `pilot_rq2_001` 零冲突 | **PASS** | 8/8 RQ1 一致 + 10/10 RQ2 实际冲突/负例精准复现（注：初版曾自动检出 `pilot_rq2_008` 玩家初始区域偏差并已修正复测通过） |
| `V-05` | `scripts/test_metrics.py` | 使用显式标记的 Synthetic Inputs 对 `compute_metrics.py` 进行 16 项单元测试（精确率/召回/F1、无更新场景、空分母、失败运行、6 条件 RSR、全删规避拒绝、候选拒绝非成功、未满足意图、负例排除、新增操作不入分母、多替代解豁免、Strict vs Semantic 模式、安全拒绝保留 $S_1$ 的 EVCPR、既有修改、场景级聚合防伪重复、配对 Bootstrap CI） | **PASS** | **16/16** 单元测试全部通过 |

## 3. 未执行 / 受阻 / 待验证检查清单（Excluded from Pass Rate）

| Check ID | 项目 | 当前状态 | 原因与解除条件 |
|---|---|---|---|
| `U-01` | Godot 4.3 真实引擎重放与场景树原子性验证 | **BLOCKED** | 当前工作区未连接实际 Godot 4.3 仓库与运行环境；待 Task 3.10 统一契约与 Phase 4 集成后执行 |
| `U-02` | 真实 LLM API 试跑（E1/E2 Pilot）与真实 Token 采集 | **NOT VERIFIED** | Task 3.9 阶段未接入实时模型 API；待研究人员确认 `model_id`/`model_version` 后执行 |
| `U-03` | Natural Conflicts 采集与标注 | **NOT IMPLEMENTED** | 需由 E1 真实多智能体运行产出失败候选包后筛选冻结；当前 RQ2 场景均为人工注入 |
| `U-04` | 18 份 Ground Truth 人工审核与标注者间一致性 | **NOT VERIFIED** | 当前全部为 `LLM-assisted Draft Annotation — Requires Human Review` |
| `U-05` | E3-B 真人试玩与伦理合规核验 | **BLOCKED** | 工作区未发现伦理审批文件；须研究人员确认已批准的伦理范围后方可开展 |
| `U-06` | 运行态真实 LLM Runner Prompt 装配层 GT 隔离 | **NOT VERIFIED** | 静态与 `build_agent_input()` 已通过，但完整 Runner 须待 Task 3.10 统一契约后实现并复测 |

## 4. 前期独立审核问题（Task 3.8 Audit）实验侧闭环情况
- 已在 Task 3.9 实验设计与验证脚本中直接闭合：`P0-004`（全删规避判定，指标测试 T06）、`P0-005`（锁-钥匙 BFS 冲突复现，V-04）、`P1-006`（取消 JSPS 主指标、零分母 `null`、失败感知双轨报告，T10–T15）、`P1-008`（补齐 8 个完整可执行 RQ2 Pilot 场景与多替代解豁免分母，V-01/T12）、`P2-005`（E2-B 统一禁用全局回退与预算对等表，V-02）、`P3-001`（新增 42 实体中等世界 `world_valecrest_003`）。
- 明确移交 Task 3.10 统一系统契约修复：`P0-001`–`P0-003`（生产级 Validator/Scope Enforcement 补丁）、`P1-001`/`P1-002`/`P1-005`/`P1-007`/`P1-010`（v1.2 统一 Schema 与 PoC 迁移）。
