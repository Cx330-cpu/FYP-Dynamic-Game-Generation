# File 07 — RQ2 Conflict Identification & Dependency-aware Repair Specification（Task 3.10.6）

## 1. 端到端修复流程

`Candidate ContentUpdateBundle (B0)` → `SharedValidator (Layer A + Layer B)` → `ConflictRecords` → `LLMManager (Dependency-aware RepairScope Analysis)` → `LLMManager (RepairPlan)` → `validate_repair_plan()` → `RuleBasedScheduler + 3 Specialist Agents (RepairPatch)` → `Two-Stage ScopeEnforcer (Pre-check + Post-application Diff)` → `IntentPreservationGate` → `Full Candidate Revalidation` → `REPAIRED_CANDIDATE_READY` 或有界继续 / `REJECTED_KEEP_S1`。

## 2. 三层验证架构（严格隔离）

1. **Layer A — Deterministic & Bounded Functional Validator（`contracts/engine/validator.py`）**：
   - **结构与版本**：契约 Schema、`base_world_version` / `base_state_hash`、两阶段 `$tmp_*` 解析、强制内联溯源（关闭 `P1-005`）。
   - **不可变历史与玩家结果保护**：在**全部 `op` 类型（含 `create`）与全部 `runtime_adjustments`** 上统一强制校验 `immutable_history_ids`、`immutable_paths`（含父路径重叠）、S1 已死亡 NPC 禁止复活、S1 已击败遭遇禁止重置、S1 已完成任务不可逆转（彻底关闭 `P0-001` 与 `P0-002`）。
   - **点分路径嵌套写冲突**：展平 `operations` 与 `runtime_adjustments` 至规范点分路径，检测同路径与父/子祖先路径异值写冲突（关闭 `P1-002`）；去重 `read_write_overlaps`（关闭 `P2-002`）。
   - **引用完整性与引擎能力白名单**：校验全部跨领域外键及 `EngineCapabilities` 预制体/主题白名单。
   - **有限符号功能可达性（关闭 `P0-005` 与 Task 3.9 #4）**：实现有界迭代锁-钥匙 Fixpoint BFS（`max_steps=200`）与活动任务发布者/目标 NPC 存活及可达性检查；明确区分**有限符号可达性**与**完整实机可玩性**；超过搜索预算返回 `functional_status="UNKNOWN_INCONCLUSIVE"`。
2. **Layer B — Semantic Validator（独立 LLM Critic）**：
   - 在 `ValidationReport` 中使用 `mode="REAL_LLM_SEMANTIC"`（关闭 `P1-010`）。
   - 必须提供具体原文/字段引证、相关实体与操作引用、三态证据状态（`DETERMINISTICALLY_PROVEN` / `CANDIDATE_SEMANTIC` / `SUSPECTED_UNCERTAIN`）。
   - **严格区分角色主观认知与世界客观事实**：NPC 观点分歧、未获知某事件的角色对话、合理的任务失败或替代分支**不得**自动判为语义冲突。
3. **Layer C — Offline Independent Evaluation Oracle**：仅用于离线科研评估，严禁参与正常游戏提交决策。

## 3. 五类冲突与六集合范围分离

- **冲突分类**：`STRUCTURAL`, `WRITE_CONFLICT`, `WORLD_STATE`, `FUNCTIONAL`, `SEMANTIC`（RW 重叠仅作证据，不自动判冲突）。
- **RepairScope 六集合分离**：明确区分 `conflict_locations`（冲突表象位置）、`failure_attribution`（溯源归因）、`candidate_inspection_scope`（显式依赖提供的候选检查集）、`proposed_repair_scope`（Manager 建议修改集）、`actual_repair_scope`（经预算与保护集裁剪后的可执行 `AllowedWriteScope`）与 `preservation_scope`（必须保护的有效既有实体与有效候选操作）。**严禁将候选检查集全部自动重生成。**

## 4. 复用现有 Agent 与操作级/字段级修复粒度

- **零新增常驻修复 Agent**：复用 `LLMManager`、`RuleBasedScheduler` 与 3 个专业 Agent，通过 `RepairPlan`（须经 `validate_repair_plan()` 校验无环 DAG、预算上限及写集/保护集互斥，关闭 `P1-001`）组织局部修复。
- **粒度**：`OPERATION_LEVEL` 为主，`FIELD_LEVEL` 为辅（已在 `RepairGranularity` 枚举中补齐，关闭 `P1-010`）。
- **RepairPatch 条件载荷约束**：`MODIFY_OPERATION_PAYLOAD`（修改字段）、`REPLACE_OPERATION`（强制 `new_operation.target_id == target_entity_id`）、`REMOVE_OPERATION`、`ADD_OPERATION`（强制非空 `new_operation`）、`MODIFY_RUNTIME_ADJUSTMENT`、`REMOVE_RUNTIME_ADJUSTMENT`，全量保留修复溯源链。

## 5. 两阶段范围强制控制（关闭 `P0-003`）

在 `contracts/engine/repair_engine.py::enforce_repair_scope_two_stage()` 中实现：
- **Stage 1（Pre-application Check）**：校验每条 `RepairAction` 的 `target_operation_id`、`target_entity_id`、`new_operation.target_id` 一致性及 `allowed_runtime_adjustment_paths`。
- **Stage 2（Post-application State Diff Check）**：在隔离候选空间分别投影 `S1 + B0` 与 `S1 + B_repaired`，计算全量点分路径 Diff，**核实实际状态变化 100% 落入 `AllowedWriteScope`（实体、字段与运行态路径），零越权、零父对象替换绕过、零 `world_history` 修改**。

## 6. 意图保护门禁与反规避规则（关闭 `P0-004`, `P1-003`, `P2-001`）

在 `check_intent_preservation_gate()` 中强制执行：
1. **反全删规避（`P0-004`）**：若原候选包非空而修复后变为有效空包（`is_effective_noop() == True`），除非原始意图显式允许无更新，否则直接拦截，绝不判为 `REPAIRED_CANDIDATE_READY`。
2. **必要任务保护（`P1-003`）**：禁止在修复中静默删除原候选包创建的必要任务（`optional == False`）。
3. **等效全局重生成标记（`P2-001`）**：计算 `touched_op_ratio`，若多操作候选包被 100% 替换，在 `ExecutionTrace` 中显式标记 `effective_global_regeneration_flagged = True`。

## 7. 有界修复循环、全局重验与回退策略

- **预算规则（`DEC-U09` — Engineering Default）**：默认 `max_iterations = 3`、`max_scope_expansions = 1`；**1 次范围扩大计入 3 轮总上限内**（例如第 1 轮小范围失败 → 第 2 轮扩大范围 → 第 3 轮收尾），绝不产生嵌套超额轮次。
- **异常终止条件**：检测到非法 `RepairPlan`、空修复、连续无进展、冲突签名重复（状态振荡）、范围越权或总资源预算耗尽，立即终止并返回 `REJECTED_KEEP_S1`。
- **完整全局重验**：每次局部修复合并后必须对**整个候选包**重新执行完整 Layer A + Layer B 验证，绝不因局部目标通过而默认全局合法。
- **回退策略分离（`DEC-U15`）**：E2-B 受控实验中 `R1/R2/R3` **统一禁用**全局重生成回退（`global_regeneration_fallback_enabled = False`）；正常游玩模式默认安全拒收并保留 S1（安全拒收绝不计为修复成功）。
