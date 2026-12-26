# 11 — Recommended Revision Plan (Minimal Targeted Roadmap)

无需重写全部 14 份 Task 3.8 报告。以下按风险阻塞阶段划分**最小针对性修订路线**，所有修订建议均需待研究人员确认后执行。

---

## 1. Must Fix Before Design Confirmation（设计确认前必改 — 轻量文档/指标勘误）

1. **`P1-009`（文献勘误）**：修正 `00`/`01`/`08` 中 `IVIE` 3/16 错引（改为“3/16 超出世界规模配置参数，定性观察到 LLM 偶尔绕过谜题约束”），注明 `ALAS` Abstract(60%) 与 Table 14(-52.3%) 口径差异，补充 `Marchezan26` 正式 DOI。
2. **`P1-006`（指标公式修订，`DEC-10`）**：确定 RSR / CVOPR / EVCPR 并列主指标、拆分 `UMR_existing` 与 `UMR_candidate`、明确双空集返回 `null` 与全毁候选 `JSPS=0.0`。
3. **用户确认关键设计决策**：由研究人员书面确认 `DEC-04`、`DEC-07`、`DEC-10`（修订版）与 `DEC-12`。

---

## 2. Must Fix Before Implementation（进入 Coding Agent 实现前必改 — 全部 P0 + 核心 P1）

1. **`P0-001` & `P0-002`（封堵 S1 历史与玩家状态绕过）**：在 Layer A 验证器中对所有 `op_type`（含 `create`）与所有 `runtime_adjustments` 强制校验 `immutable_history_ids` 与死亡 NPC 保护，并增加投影后 S1→S2 状态不变量断言。
2. **`P0-003`（封堵权限拦截绕过）**：升级 `enforce_repair_scope()` 校验 `new_payload.entity_id == target_entity_id`、`runtime_adjustment_paths` 与受保护玩家字段，并在补丁应用后基于**实际状态 Diff**做二次写权限强校验。
3. **`P0-004` & `P1-003`（在线意图底线门控）**：在 `run_bounded_repair_loop()` 中禁止将非空候选包清空为空包后报成功，禁止静默删除 `optional=false` 的必要任务。
4. **`P0-005`（实装真实锁钥与 NPC 可达性）**：将 `_check_spatial_reachability()` 升级为有界不动点锁-钥匙 BFS，并校验 `target_npc_id` 存活与所在区域可达。
5. **`P1-001`, `P1-002`, `P1-005`（内核契约补全）**：新增 `validate_repair_plan()`（DAG + 写/保护互斥）、点路径嵌套写冲突与明确合并语义、强制 `agent_id`/`task_id` 非空 Provenance。
6. **`P1-007` & `P1-010`（Task 3.10 契约统一）**：统一 Task 3.6 / 3.7 / 3.8 的 Agent ID、`ContentUpdateBundle`（恢复 `$tmp_*` 与声明式 `Condition/Effect`）、`runtime_adjustments` 结构，并修复 `validation_report`、`repair_patch`、`repair_scope`、`preservation_evaluation` 四份 Schema 缺口。

---

## 3. Must Fix Before Formal Experiment（Pilot 与正式实验前必改）

1. **`P1-008`（补齐可执行数据集与修正 GT）**：将 `evaluation_scenarios.json` 与 `evaluation_ground_truth.json` 从 3 个扩充至 **8 个完整可执行 Pilot 场景**（含 2 个 40–60 实体规模测试场景），修复 `SCN-010` GT 与 `ALT-B` 及真实 S1 修改的口径冲突。
2. **`P1-004`（接入真实 LLM Layer B 与 Runner）**：实现带逐字证据校验的 Layer B 语义 Critic，先在 `false_conflict_examples.json` 上实测 FPR，再启动 Exp A/B Pilot。
3. **`P2-005`（冻结预算与回退对等规则）**：在 Task 3.9 协议中统一 Exp B 全局回退策略（建议全组禁用）及 Compute-matched 算力换算规则，并绑定 `R3-NoEnforce` 条件消融。

---

## 4. Optional Improvement & Deferred Engineering Work（后续工程迭代项）

- **Optional Improvement**：`P2-001`（全局重生成比例标记）、`P2-002`（`read_write_overlaps` 去重）、`P2-003`（`apply_candidate_bundle` 设置 `state_stage`）、`P2-004`（替换 `T10`/`T20` 静态伪测试为实时循环断言）。
- **Deferred Engineering Work**：`P3-002`（Phase 4 Godot 4.3 场景树原子提交与版本 CAS 联调）、多步复杂状态空间规划离线测试、Natural Conflicts 批量收集流水线。
