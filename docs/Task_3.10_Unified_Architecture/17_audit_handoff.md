# File 17 — Audit & Development Handoff（Task 3.10）

本文件面向审稿人、导师与后续 Coding Agent，提供完整交付索引、推荐阅读顺序、已解决与未解决冲突、一键复现命令与阻塞项清单。

## 1. 完整文件索引与推荐阅读顺序

1. **总览与入口**：`00_executive_summary.md` → `18_system_design_specification.md`（Coding Agent 主入口）→ `14_coding_agent_instructions.md`
2. **需求、架构与模块**：`01_confirmed_requirements.md` → `02_system_architecture.md` → `03_module_specification.md` → `10_repository_structure.md`
3. **契约与协议**：`04_unified_data_contracts.md` → `05_godot_backend_protocol.md` → `contracts/models/*.py` + `contracts/schemas/*.schema.json`（22 份）
4. **核心研究机制**：`06_rq1_coordination_specification.md` → `07_rq2_repair_specification.md` → `08_state_lifecycle_and_error_handling.md` → `09_experiment_integration.md`
5. **质量、追踪与路线**：`11_master_issue_register.md` → `12_acceptance_test_specification.md` → `13_implementation_roadmap.md` → `15_design_traceability_matrix.md` → `16_technical_verification_report.md`
6. **可执行制品**：`contracts/engine/`、`migration/`（含 3 世界 + 18 场景 + 18 物理隔离 GT）、`examples/`（20 步成功链 + 8 步失败拒收链）、`tests/`（8 测试模块 34 用例）、`scripts/`（6 校验脚本）、`implementation_tasks/`（13 份任务卡）、`machine_readable/`（8 份 JSON 登记表）。

## 2. 已解决的核心跨阶段冲突

- **契约大统一（`v1.2.0`）**：统一 `AgentId`（`agent_world_combat` 等）、`ContentOperation`（`op_id`, `op`, `domain`, `target_id`, `patch`, 内联 `agent_id`/`task_id`）、路径数组 `RuntimeAdjustment`、`runtime_state` + `state_stage`、恢复两阶段 `$tmp_*`（支持合法内容循环）与声明式 `Condition/Effect` 原语、补齐 `REAL_LLM_SEMANTIC` 与 `FIELD_LEVEL` 及 `RepairAction` 条件校验。
- **全部 5 项 Task 3.8 P0 漏洞参考引擎闭环**：`P0-001`（不可变历史全覆盖）、`P0-002`（死亡 NPC 禁复活）、`P0-003`（两阶段应用前+应用后状态 Diff 范围控制）、`P0-004`（意图门禁拦截全删规避）、`P0-005`（有界迭代锁钥 BFS + 目标 NPC 可达性）。
- **Task 3.9 指标与隔离缺陷闭环**：修复 Impact F1 完全遗漏误返 `null` 缺陷（现强制返回 `0.0`）；取消 JSPS 主指标，并列报告双轨分母 `RSR`/`CVOPR`/`EVCPR`；双层 GT 隔离拦截嵌套自由字典内的隐藏键。

## 3. 尚未解决的外部冲突 / 待用户确认事项

| 项目 ID | 类型 | 说明与影响 |
|---|---|---|
| `DEC-U10` | **需用户批准** | 锁定正式基座 LLM 的精确 `model_id`、`model_version` 及预算单价（阻塞 `IMP-1002` Pilot） |
| `DEC-U11` | **需用户批准** | 与最新正式 Project Proposal 原文核对 Aim/RQ1/RQ2 措辞（工作区未提供 Proposal 原文） |
| `DEC-U15` | **需用户批准** | 确认正常游玩模式修复失败时是否保持默认“安全保留 S1”（E2-B 实验已统一禁用全局回退） |
| `DEC-U12` / `IMP-400` | **需仓库核查** | `Cx330-cpu/FYP-Dynamic-Game-Generation` 在沙箱不可访问，Coding Agent 首要任务为实地盘点 |
| `MI-024` | **需人工标注审核** | 18 份迁移后 GT 仍为 `DRAFT_REQUIRES_HUMAN_REVIEW`，须在 Pilot 前完成人工审核 |
| `MI-025` | **需伦理审批确认** | 工作区无 Research Ethics 批准文件，E3-B 真人招募保持阻塞 |

## 4. 一键复现验证命令

```bash
cd Task_3.10_Unified_Architecture
/opt/homebrew/bin/python3.14 contracts/export_schemas.py
/opt/homebrew/bin/python3.14 migration/migrate_experiment_datasets.py
/opt/homebrew/bin/python3.14 scripts/run_all_checks.py
```

实测结果：5/5 校验脚本 `PASS`，34/34 单元与对抗回归测试 `PASS`（0 失败，0 错误）。
