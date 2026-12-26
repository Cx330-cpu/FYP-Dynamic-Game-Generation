# File 16 — Independent Audit Handoff (Task 3.9)

本文件为独立研究助手审核 Task 3.9 交付物提供快速索引、验证状态总览、阻塞项清单及对 Task 3.10 的正式接口移交要求。

## 1. 交付文件索引与推荐阅读顺序
1. **总体概览**：`00_executive_summary.md` → `14_design_decision_register.md` → `15_technical_verification_report.md`
2. **方法论与变量**：`01_experimental_methodology_review.md` → `13_evidence_matrix.md` → `02_hypotheses_and_variables.md`
3. **核心实验协议**：`03_rq1_experiment_protocol.md`（E1） → `04_rq2_experiment_protocol.md`（E2-A/E2-B）
4. **数据、真值与指标**：`05_scenario_dataset_specification.md` → `06_ground_truth_and_oracle.md` → `07_metrics_and_statistical_analysis.md`
5. **端到端、真人与运行规范**：`08_integrated_gameplay_evaluation.md` → `09_human_participant_evaluation.md` → `10_experiment_runner_specification.md` → `11_pilot_and_resource_budget.md` → `12_threats_to_validity.md`
6. **机器可读制品与脚本**：`datasets/manifest.json`、`ground_truth/annotation_manifest.json`、`configs/`、`contracts/contract_integration_notes.md`、`scripts/run_all_checks.py`、`synthetic_examples/`

## 2. 主要实验设计结论与数据统计
- **实验架构**：E0（工程验证）+ E1（RQ1 配对受控，禁 RQ2 修复）+ E2-A（冲突检测含负例）+ E2-B（冻结候选包配对修复，禁全局回退）+ E3-A（高层策略连续演化）+ E3-B（轻量探索性真人试玩）。
- **完整可执行场景数量**：共 **18 个**（3 个独立世界家族含 42 实体中等规模世界；RQ1 2 Dev + 6 Pilot；RQ2 2 Dev + 8 Pilot 其中 1 负例 + 7 冲突实例），另含 4 份连续游戏高层策略与 Held-out 封存协议。
- **场景验证状态**：全部达到 `Complete Data Fixture` + `Schema-validated Fixture` + Python 独立重放校验；**均未**达到 `Godot Runtime-verified Fixture` 或 `Natural LLM-generated Fixture`。
- **实测自动化检查**：`python3 scripts/run_all_checks.py` **5/5 可运行项 PASS**（含 16/16 指标单元测试与 3/3 对抗泄露拦截）；5 项外部/运行态依赖诚实标为 `BLOCKED` / `NOT VERIFIED` / `NOT IMPLEMENTED`。

## 3. 核心文献依据（11 项核验来源）
Wohlin et al. (2024)、Runeson & Höst (2009)、ACM Artifact Review & Badging v1.1 (2020)、Liang et al. HELM (2023)、Zheng et al. LLM-as-a-Judge (2023)、Kim et al. Scaling Agent Systems (2025/2026 预印本)、Cemri et al. MAST (NeurIPS 2025)、Zhang et al. Who&When (ICML 2025)、Fox et al. Plan Stability (ICAPS 2006)、Law et al. GEQ Systematic Review (CHI PLAY 2018)、Vanden Abeele et al. PXI (IJHCS 2020)。

## 4. 工程阻塞项与需用户确认决策
- **工程阻塞项**：(1) Task 3.10 统一 v1.2 数据契约；(2) 修复 Task 3.8 PoC 中的 `P0-001`–`P0-005` 生产验证器漏洞；(3) 接入真实 Godot 4.3 仓库与 FastAPI 检查点接口；(4) 接入真实 LLM API 并采集 Natural Conflicts。
- **需研究人员确认**：(1) 核对正式 Project Proposal 中的 Aim/RQ 原文（`ED-06`）；(2) 锁定 Pilot 基座模型快照 ID 与费率（`ED-05`）；(3) 人工审核全部 18 份 GT 草案（`ED-09`）；(4) 确认 E3-B 真人试玩的正式伦理批准文件与范围（`ED-10`）。

## 5. Task 3.10 必须统一的接口契约要求（摘要）
详见 `contracts/contract_integration_notes.md`：
1. 统一 Agent ID（采用 `agent_world_combat`, `agent_npc_narrative`, `agent_quest_event`, `llm_manager`）；
2. 统一 Operation 字段（`op_id`, `op`, `domain`, `target_id`, `patch`, `agent_id`, `task_id`）并恢复 `$tmp_*` 与声明式 Condition/Effect 原语；
3. 统一 `runtime_adjustments` 为路径数组结构以支持不可变路径与嵌套写冲突检查；
4. 明确补丁递归合并、数组替换与 `null` 删除语义；
5. 统一 `WorldContext` 中 `runtime_state` vs `post_action_runtime_state` 命名及 Godot 4.3 FastAPI 检查点协议；
6. 补齐 `ValidationReport` 的 `REAL_LLM_SEMANTIC` 与 `FIELD_LEVEL` Schema 枚举。
