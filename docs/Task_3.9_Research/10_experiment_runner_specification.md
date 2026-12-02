# File 10 — Experiment Runner and Reproducibility Specification (Task 3.9.8)

## 1. Runner 架构边界与模块归属
本阶段定义可执行的实验运行器接口与日志规范，**不在** Task 3.10 统一数据契约前提前编写与 Godot 强耦合的自动化控制器。

```
Scenario Loader → Whitelist Input Builder → Architecture Adapter (G1/G4/R1/R2/R3)
    → Execution Controller (Ordering / Timeout / Retry / Budget Cap)
    → Raw Output Recorder → Common Validator (Layer A+B)
    → Independent Evaluation Oracle (Layer C) → Metrics Calculator → Result Exporter
```

| 模块 | 归属与状态 | 说明 |
|---|---|---|
| Scenario Loader & Whitelist Input Builder | **独立实验模块（原型已实现）** | 参见 `scripts/validate_dataset.py` 与 `scripts/verify_ground_truth_isolation.py` |
| Architecture Adapters (`G1`–`G4`, `R1`–`R3`) | **复用现有 Python 研究系统（待 Task 3.10 统一契约后适配）** | 严禁直接修改底层研究算法逻辑，仅通过配置开关控制变量 |
| Execution Controller & Raw Output Recorder | **独立实验模块（待 Phase 2 实现）** | 负责随机区组顺序、API 重试退避、单次预算硬上限与原始 Prompt/Response 落盘 |
| Common Validator (Layer A+B) | **复用共享基础设施** | 需先修复 Audit `P0-001`–`P0-005` 后接入 |
| Independent Oracle & Metrics Calculator | **独立实验模块（核心计算已实现）** | 参见 `scripts/compute_metrics.py` 与 `scripts/verify_scenario_consistency.py` |
| Godot 4.3 Runtime Replay Bridge | **等待实际 Godot 4.3 接口** | 用于 E3-A 连续演化与 E0 引擎事务原子性冒烟测试 |

## 2. 统一运行记录契约（Experiment Run Record）
每条运行必须生成符合 `contracts/experiment_run_record.schema.json` 的 JSON 记录，至少包含：`run_id`, `experiment_id`, `scenario_id`, `scenario_family_id`, `architecture_id`, `repetition`, `model_id`, `model_version`, `prompt_version`, `source_commit`, `contract_version`, `input_snapshot_hash`, `input_candidate_hash`（RQ2）, `config_hash`, `started_at`, `completed_at`, `input_tokens`, `output_tokens`, `llm_call_count`, `wall_clock_latency_ms`, `execution_status`, `raw_output_reference`, `validation_report_reference`, `oracle_result_reference`, `metric_result_reference`, `termination_reason`。

> **严禁伪造**：`synthetic_examples/` 中的样例全部标注 `Synthetic Data — Not Research Results`，时间/Token 字段均为 `null`、`execution_status = "NOT_EXECUTED"`。

## 3. 标准化失败分类与外部故障隔离（参考 MAST `EV-06`）
- **外部基础设施故障**（允许按统一 `retry_policy` 最多重试 2 次；若仍失败则保留记录并单独标注，不混入模型质量分子，但在全样本完备率中透明披露）：`API_FAILURE`, `TIMEOUT`, `EVALUATION_FAILURE`。
- **研究系统表现失败**（**绝不删除**，完整计入分母）：`INVALID_MODEL_OUTPUT`, `INVALID_TASK_PLAN`, `GENERATION_FAILURE`, `VALIDATION_FAILURE`, `SEMANTIC_CONFLICT`, `REPAIR_FAILURE`, `RUNTIME_APPLICATION_FAILURE`, `UNKNOWN`。

## 4. 执行顺序与随机性控制（Run Ordering）
- 采用 **`BLOCKED_BY_SCENARIO_INTERLEAVED_RANDOMIZED_ARCH`**：按场景分块，在每个场景内部对各架构执行顺序做随机交错（如 Scene 1 跑 `G4→G1`，Scene 2 跑 `G1→G4`），抵消云端 LLM API 时段负载抖动与隐性服务端波动。
- 完整记录实际执行时间戳、模型快照 ID、服务状态异常；不假设相同 `temperature` 或 `seed` 即可 100% 确定性复现。

## 5. 冻结清单与 ACM 制品可复现性规范（`EV-03`）
正式实验开始前冻结并计算 SHA-256 哈希：(1) `datasets/manifest.json`；(2) `configs/*.json`；(3) Prompt 模板文件；(4) `ground_truth/`（已人工审核版）；(5) 源码 `git commit` 与 `requirements.txt`；(6) 指标与统计脚本。若实验期间确需修正 Bug，必须登记变更日志（原因、时间、受影响 Run、是否重跑）。**严禁**在任何实验制品或日志中保存 API Key、Access Token 或个人隐私凭证。
