# 14 — Audit Handoff (Next Independent Reviewer Guide)

本交接文档供下一位独立审核人员或研究人员快速定位全部审核产物、复现全部测试结果并继续跟进未验证项。

---

## 1. 完整文件索引与推荐阅读顺序

### Markdown 审核报告（15 份）
1. `00_audit_executive_summary.md` — 全局结论、验收状态与测试/问题统计总览。
2. `13_final_acceptance_report.md` — 七项研究推进决策与最终推荐保留架构。
3. `10_issue_register.md` — 23 项问题（5 P0 / 10 P1 / 5 P2 / 3 P3）统一台账。
4. `11_recommended_revision_plan.md` — 分阶段最小修订路线。
5. `12_design_decision_review.md` — 15 项原始设计决策逐项审定。
6. `06_code_and_data_audit.md` — 原始复现、正式 Schema 校验、补丁重放与 A01–A30 对抗测试详情。
7. `04_validation_mechanism_audit.md` & `05_repair_mechanism_audit.md` — 5 项 P0 漏洞深度剖析。
8. `07_preservation_metrics_audit.md` & `08_experimental_design_audit.md` — 指标作弊/稀释与实验公平性审计。
9. `09_cross_stage_consistency_audit.md` — Task 3.6/3.7/3.8 契约分裂核查。
10. `01_literature_verification.md`、`02_research_gap_audit.md`、`03_conflict_taxonomy_audit.md` — 文献、原创性与冲突分类审核。

### 机器可读产物（`machine_readable/`，9 份 JSON）
- `acceptance_summary.json`、`issue_register.json`、`decision_review.json`、`literature_verification_matrix.json`
- `original_test_results.json`、`schema_validation_results.json`、`patch_replay_results.json`、`independent_test_results.json`、`metric_verification_results.json`

### 独立审核脚本（`scripts/`，7 份 Python + `requirements.txt`）
- `run_all_audits.py`（总入口）、`audit_archive.py`、`audit_schemas.py`、`audit_cross_file_consistency.py`、`audit_patch_replay.py`、`audit_repair_boundary_cases.py`、`audit_preservation_metrics.py`

### 原始日志与最小复现输入
- `logs/`：`original_test_execution.log`、`archive_integrity.log`、`schema_validation.log`、`cross_file_consistency.log`、`patch_replay.log`、`independent_boundary_tests.log`、`metric_verification.log`。
- `reproduction_cases/`：10 份真实失败的最小复现 JSON（`P0-001_A07.json` 至 `P1-006_A26.json`）。

---

## 2. 最重要的发现与最严重的问题

- **最严重的 5 个 P0 漏洞**（均已由独立脚本实测复现并附最小输入）：
  1. `P0-001` (`A07`)：`op_type="create"` 与 `runtime_adjustments` 均可直接绕过 `immutable_history_ids` 篡改已提交历史。
  2. `P0-002` (`A08`)：`runtime_adjustments` 可直接将 S1 已死 NPC Kane 的 `alive` 改回 `True`。
  3. `P0-003` (`A09`/`A10`)：`enforce_repair_scope` 仅查声明头部，未查 `new_payload.entity_id` 与 `runtime_adjustment_paths`，导致受保护 NPC Torin 被越界杀死。
  4. `P0-004` (`A15`)：清空全部 7 条操作 + 2 条运行态调整后仍被判 `REPAIRED_CANDIDATE_READY`。
  5. `P0-005` (`A30`)：文档声称已实现单层锁-钥匙与 NPC 可达性检查，实测钥匙锁在门后与 NPC 困在停用区域均返回 `overall_valid=True`。
- **最关键的架构与数据风险**：Task 3.8 与 Task 3.6/3.7 契约全面分裂（`P1-007`）；`evaluation_scenarios.json` 仅 3/16 可执行（`P1-008`）；`JSPS` 在全删候选无人工标记时仍得 `0.50` 且双空集返回 `1.0`（`P1-006`）；`IVIE` 3/16 参数超限被错引为玩家越狱（`P1-009`）。

---

## 3. 一键可复现测试命令

在安装了 `jsonschema>=4.23.0` 的 Python 3.9+ 环境中（本次实测环境：macOS，`/usr/local/bin/python3` Python 3.13.0 + `jsonschema 4.23.0`）：

```bash
cd Task_3.8_Independent_Audit
/usr/local/bin/python3 scripts/run_all_audits.py \
  ../Task_3.8_Research.zip \
  "../task 3.6" \
  ../Task_3.7_Research
```

---

## 4. 无法验证的内容、审核局限与后续建议检查项

- **需要真实 LLM API 验证**：Layer B 语义 Critic 的 Precision/Recall/FPR（特别是 `FC-001`–`FC-005` 防误报）、Manager 范围筛选在错误/遗漏语义依赖下的行为（`A12`, `A13`）、`R1/R2/R3` 真实修复成功率与保留率。
- **需要 Godot 4.3 运行时验证**：场景节点实例化、信号副作用隔离、玩家并发操作下的版本 CAS 原子提交与回滚。
- **需要访问受限仓库验证**：`github.com/Cx330-cpu/FYP-Dynamic-Game-Generation`（私有/未索引）与 `github.com/mingyin1/Agents_Failure_Attribution`（检索受限），以及尚未开源的 `ALAS`/`CoAgent`/`CRT`/`G-KMS` 实现细节。
- **建议下一轮重点检查**：(1) 确认全部 5 个 P0 补丁落地后重跑 `audit_repair_boundary_cases.py` 验证 `A01–A30` 达标；(2) 在 Task 3.10 审查统一 v1.2 数据契约；(3) 在 Task 3.9 审核新增的 5 个 Pilot 可执行场景是否人为偏向显式依赖图。
