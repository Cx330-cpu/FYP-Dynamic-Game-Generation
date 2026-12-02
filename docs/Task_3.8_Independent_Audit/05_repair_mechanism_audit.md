# 05 — Repair Mechanism Audit (Audit Area 5)

**审核范围**：审核 `04_repair_scope_identification_specification.md`、`05_local_repair_mechanism_specification.md`、`contracts/repair_scope.schema.json`、`repair_plan.schema.json`、`repair_patch.schema.json`、`repair_execution_trace.schema.json` 及 `scripts/repair_engine_poc.py` 中的依赖范围分析、权限强制、补丁合并与迭代循环。  
**审核依据**：对抗测试 `A01–A03, A09–A10, A12–A21, A28–A29` 与静态架构审计。

---

## 1. 已确认正确的内容

1. **五集合分离原则准确**：严格区分 Direct Conflict Locations、Failure Attributions、Candidate Inspection Scope、Proposed Repair Scope 与 Preservation Scope，并明确“依赖不等于重生（Dependency Does Not Imply Regeneration）”。
2. **零新增 Agent 架构克制**：复用 Task 3.7 既有的 LLM Manager 与 3 个专业 Agent，未引入冗余的第四/第五个常驻 Agent，符合 Task 3.7 Decision 2。
3. **语义指纹振荡检测有效（`A20`, `A21` PASS）**：`compute_bundle_fingerprint()` 剔除 `repair_history` 后计算规范化 SHA-256，且 `newly_introduced_conflicts` 基于 `(category, sub_category, involved_entities)` 签名而非易变的顺序 `CONF-NNN` ID，可有效抵御 Conflict ID 漂移与 A→B→A 振荡。
4. **候选态与权威 S1 内存隔离有效（`A18`, `A19` PASS）**：Python 后端全流程在 `copy.deepcopy(S1)` 上执行，失败时返回 `REJECTED_PRESERVE_S1` 且 `repaired_bundle=None`，未污染原始 S1 字典与原始候选包。
5. **局部修复 + 全局重验合理（`DEC-09`）**：小型 RPG 中每轮完整重验成本极低，避免增量验证缓存一致性缺陷；且无冲突候选包不会触发多余修复（`A28` PASS），部分解决多冲突不会过早终止（`A29` PASS）。

---

## 2. 发现的关键缺陷与逻辑风险

### 2.1 权限强制可被彻底绕过（`P0-003` — Critical）
- **证据位置**：`scripts/repair_engine_poc.py` 第 494–525 行（`enforce_repair_scope`）与第 550–585 行（`apply_repair_patch`）；测试 `A09`、`A10`；复现文件 `reproduction_cases/P0-003_A09.json`、`P0-003_A10.json`。
- **实际行为**：
  1. `enforce_repair_scope()` 仅检查动作头部的声明字段 `act["target_operation_id"]` 与 `act["target_entity_id"]`，**不检查实际写入内容**。当 `REPLACE_OPERATION` 声明合法的 `target_entity_id="reg_sunken_crypt"`，但在 `new_payload.entity_id` 中填入受保护实体 `npc_blacksmith_torin` 与 `{"alive": false}` 时，`enforce_repair_scope()` 返回 `True`（0 违规），随后 `apply_repair_patch()` 未强制覆写 `entity_id`，直接杀死了受保护的铁匠 Torin！
  2. `enforce_repair_scope()` **完全没有检查 `allowed_write_set.runtime_adjustment_paths` 与 `protected_player_state_fields`**；`MODIFY_RUNTIME_ADJUSTMENT` 可通过 `new_runtime_adjustment` 改写任意实体的任意字段（`A10` FAIL）。
- **研究影响**：破坏了 `R3`（依赖感知局部修复）最核心的确定性安全卖点（Scope Enforcement）。

### 2.2 原始生成意图保护缺失：全删内容与删必要任务均被判成功（`P0-004` Critical / `P1-003` Major）
- **证据位置**：`scripts/repair_engine_poc.py` 第 670–715 行；测试 `A15`、`A16`；复现文件 `P0-004_A15.json`、`P1-003_A16.json`。
- **实际行为**：
  - `A15`：通过 `REMOVE_OPERATION` 与 `REMOVE_RUNTIME_ADJUSTMENT` 删除全部 7 条操作和 2 条运行态调整，得到空补丁包，竟然通过全局重验并返回 `final_status="REPAIRED_CANDIDATE_READY"`！
  - `A16`：删除主线必要任务 `quest_explore_crypt`（`optional=false`）以消除区域不可达冲突，同样返回 `REPAIRED_CANDIDATE_READY`。
- **研究影响**：若在线循环缺乏意图底线门控，LLM 在遇到难修冲突时可通过“删除任务/清空补丁”轻松骗取虚假修复成功。

### 2.3 `RepairPlan` 校验与任务依赖调度未实现（`P1-001` Major）
- **证据位置**：`scripts/repair_engine_poc.py` 第 588 行；测试 `A01`、`A03`（`NOT IMPLEMENTED`）。
- **实际行为**：`run_bounded_repair_loop()` 不接收也不校验 `RepairPlan`，无 DAG 环检测、无 `allowed_write_set` 与 `protected_content` 互斥检查、无多修复任务 `depends_on` 调度与上游输出契约验证。

### 2.4 依赖传播与粒度设计的工程假设与隐患
1. **无向 1-hop 传播与参数校准**：`compute_candidate_inspection_scope()` 将有向依赖图转为无向邻接表并固定默认 `max_hops=1`。虽然对小型图能兼顾上下游，但**不区分引用关系与真正变更依赖**，且 `max_hops=1`、`max_iterations=3`、`max_scope_expansions=1` 均为未经实验验证的工程启发参数（须明确标为 `Requires Pilot Verification`，不可宣称获文献证明最优）。
2. **`ADD_OPERATION` 契约与运行时风险**：`repair_patch.schema.json` 对 `ADD_OPERATION` 仍强制要求 `original_operation_id`/`original_agent`/`original_task_id`（逻辑矛盾），且未约束 `new_payload` 非空（`PROBE-02`）；若 `target_operation_id` 不存在于 `ops_by_id`，`apply_repair_patch()` 直接抛出未捕获 `KeyError`。
3. **全局重生成误分类（`P2-001`, `A17` NOT IMPLEMENTED）**：当局部修复实质替换 100% 原始操作时，日志仍将其归为局部修复而非全局重生成。
4. **Python 内存隔离不等于 Godot 运行时原子性（`P3-002`）**：`copy.deepcopy` 仅保护 Python 字典，尚未在 Godot 4.3 场景树中验证提交原子性。

---

## 3. 推荐修订方案与验收条件

- **推荐修订**：
  1. **后置状态 Diff 权限审计（修 `P0-003`）**：`enforce_repair_scope()` 除检查声明字段外，强制要求 `new_payload.entity_id == target_entity_id`（`REPLACE_OPERATION`）、校验 `runtime_adjustment_paths` 与 `protected_player_state_fields`，并在应用补丁后对比 `diff(orig_bundle, candidate_next)`，确认实际变更集合严格落入 `allowed_write_set` 且与 `protected_content` 零交集。
  2. **在线意图底线门控（修 `P0-004`, `P1-003`）**：禁止将原本非空的候选包修复为空操作集（`is_effective_noop(candidate_next) == True`）；禁止静默删除 `optional=false` 的必要任务（除非显式走升级/重规划）。
  3. **补齐 `validate_repair_plan()` 与异常保护（修 `P1-001`）**：执行前强制校验 `RepairPlan` Schema、DAG 无环性、写集合与保护集合互斥性；安全处理缺失 `target_operation_id` 而非抛 `KeyError`。
- **验收条件**：`A01`, `A03`, `A09`, `A10`, `A15`, `A16`, `A17` 全部通过。
- **尚未验证**：真实 LLM Manager 在不完整或错误语义依赖下的范围筛选表现（`A12`, `A13`）；Godot 4.3 端真实提交回滚。
- **最终审核状态**：**FAIL**（存在 `P0-003` 权限绕过与 `P0-004` 空包成功两项阻塞级缺陷）。
