# 05 — Local Repair & Iterative Revalidation Mechanism Specification (Task 3.8.5)

本规范依据 `LIT-01` (ALAS)、`LIT-02` (CoAgent)、`LIT-04` (Kretschmer21)、`LIT-10` (IVIE) 与 `LIT-13` (CRT)，设计复用 Task 3.7 现有架构、具备权限强制与有界终止保障的局部修复执行机制。

---

## 1. 候选修复架构比较与推荐（`DEC-07`）

| 候选架构 | 描述 | 优点 | 缺点与风险 | 实施成本 |
|---|---|---|---|---|
| **A. Manager-led Reuse of Existing Specialist Agents** | 现有 LLM Manager 规划 `RepairPlan`，调度已有 3 个专业 Agent 执行局部修复 | 复用既有领域提示与契约，无需新增 Agent 角色 | 若无确定性范围强制，专业 Agent 可能顺手改写无关内容 | 低 |
| **B. Dedicated Repair Agent** | 新增独立 Repair Agent 负责所有领域修复 | 单点集中修改，调用少 | 丧失领域专业化；需维护第四个全能 Agent 提示；违反最小必要复杂度原则 | 中 |
| **C. Hybrid Deterministic-Guided Manager + Specialist Agents（推荐）** | **确定性模块**提取依赖邻域、强制校验 `allowed_write_set` 与振荡检测；**LLM Manager** 制定 `RepairPlan`；**原有专业 Agent** 产出结构化 `RepairPatch` | **零新增 Agent**；权限边界由代码硬性执行；完整复用 Task 3.7；与 `R2` 对比公平清晰 | 多一次 Manager 范围决策调用（需在成本实验中如实计量） | 低–中 |
| **D. Direct Structured Patch by Single LLM** | 单次 LLM 调用直接对整个 Bundle 输出 JSON Diff | 延迟低 | 缺少领域隔离与范围硬约束，易发生越界修改（可作为 `R2` 基线实现参考） | 低 |

**推荐选择**：采用 **Architecture C（Hybrid Deterministic-Guided Manager + Existing Specialist Agents）**，**不新增**独立 Repair Agent、Judge Agent 或 Supervisor Agent（遵守 Principle 11）。

---

## 2. 修复目标（Repair Target）与修复操作原语

### 2.1 修复目标选择（`DEC-08`）
修复直接作用于 **Original Candidate `ContentUpdateBundle`（操作级 + 运行态调整级补丁）**，而**非**直接篡改候选世界快照，也**非**盲目重跑整个 RQ1 生成任务：
- 保留每条原始操作的 `operation_id`, `agent_id`, `task_id` 与追加式 `repair_history[]`（完整 Provenance）。
- 通过纯函数 `apply_candidate_bundle(S1, repaired_bundle)` 投影出候选世界 $S_2^{\text{cand}}$，权威世界 $S_1$ 在验证全部通过前**绝对不可变**。

### 2.2 通用修复操作原语（对应 `contracts/repair_patch.schema.json`）
开发者仅定义通用结构原语，**严禁硬编码具体游戏剧情答案**（Principle 4）：
- `MODIFY_OPERATION_PAYLOAD`：局部更新某条候选操作的 `payload` 字段。
- `REPLACE_OPERATION`：替换某条无效候选操作的 `op_type` 与 `payload`（如 Oakwatch 中将 `op_wc_001` 从 `deactivate` 改为 `update` 保持 `reg_sunken_crypt` 活跃）。
- `REMOVE_OPERATION`：移除非法候选操作（如移除已死亡 NPC Kane 的活体对话 `op_nn_002`）。
- `ADD_OPERATION`：补充缺失的必要前置实体/操作。
- `MODIFY_RUNTIME_ADJUSTMENT` / `REMOVE_RUNTIME_ADJUSTMENT`：修正或移除冲突的运行态调整（如 `rt_qe_001`）。

---

## 3. 端到端修复流程与范围权限强制（Scope Enforcement）

```
Original Candidate ContentUpdateBundle (on S1)
   │
   ▼
[1. Layer A + B Validation] ──(Valid)──► Ready for Godot Atomic Commit
   │ (Conflicts Found)
   ▼
[2. Non-repairable Gate] ──(e.g., STALE_WORLD_VERSION)──► REJECT_PRESERVE_S1
   │ (Repairable)
   ▼
[3. Dependency-aware Scope Analysis] ──► Candidate Inspection Scope + Proposed Repair Scope
   │
   ▼
[4. Manager Repair Planning] ──► RepairPlan (repair_tasks + allowed_write_set + protected_content + budget)
   │
   ▼
[5. Specialist Agent Local Repair] ──► RepairPatch (with mandatory provenance)
   │
   ▼
[6. Deterministic Scope Enforcement] ──(Out-of-scope / Empty / Protected Write)──► REJECT PATCH (Never silently accept!)
   │ (Scope OK)
   ▼
[7. Candidate Merge & Oscillation Check] ──(Fingerprint Seen Before)──► OSCILLATION_DETECTED → REJECT_PRESERVE_S1
   │ (New State)
   ▼
[8. Full Global Revalidation (Layer A + B)]
   ├──(All Resolved)──► REPAIRED_CANDIDATE_READY (Submit to Godot)
   └──(Remaining / Newly Introduced Conflicts)
         ├──(iter < max_iterations & scope_expansions < max_scope_expansions)──► Bounded Scope Expansion (Goto 3)
         └──(Budget Exhausted)──► Fallback: Optional Bounded Global Regen (if configured) OR REJECT_PRESERVE_S1
```

### 3.1 Scope Enforcement 硬规则（已于 `repair_engine_poc.py::enforce_repair_scope` 实装）
1. **禁止空修复**：`repair_actions` 为空时直接拒绝（防止空操作规避修复）。
2. **白名单写集合**：除显式授权的 `ADD_OPERATION` 外，所有 `target_operation_id` 与 `target_entity_id` 必须在 `RepairPlan.allowed_write_set` 内。
3. **黑名单保护集合**：任何触及 `protected_operations`、`protected_entities`、`immutable_history_ids` 或 `player_state` 受保护字段的修改立即拒绝（`OUT_OF_SCOPE_REJECTION`），**绝不静默接受**。

### 3.2 级联修复（Cascading Repair）与有界范围扩大
局部修复可能引入新冲突（如 `examples/cascading_repair_example.json`：第 1 轮删除引用无效洞穴的 `op_c_01` 后，导致 `op_c_02` 对 `item_dup_key` 出现新的悬空引用）。系统在每轮合并后对比前后冲突签名集合，显式识别 `newly_introduced_conflicts`；若存在新冲突且 `scope_expansions < max_scope_expansions`（默认 `1`），则触发**有界范围扩大**（例如跳数 $h_{\max}: 1 \to 2$ 或纳入新报错实体），进入下一轮修复。

### 3.3 局部重验 vs 全局重验（`DEC-09`）
- **决策**：对于本项目小型 RPG 世界（数十至数百实体），Layer A 确定性校验耗时在毫秒级，**每轮修复后均执行完整候选世界全局重验**（`require_final_global_validation: true`），无需引入易出错的增量验证缓存。这样既保持修复范围局部化，又确保提交前全局一致。

---

## 4. 终止条件、振荡检测与原子提交

### 4.1 明确终止条件与预算（独立于 RQ1 Replan 预算）
- **预算建议（待 Pilot Study 校准）**：`max_iterations = 3`、`max_scope_expansions = 1`、`max_llm_calls = 6`、`max_tokens = 12000`、`timeout_seconds = 30.0`。注意：此预算与 RQ1 的 `max_replans = 1` 独立计数。
- **振荡检测（借鉴 `LIT-13` CRT）**：对候选补丁包的**语义内容视图**（排除 `repair_history` 元数据，仅保留 `operations` 与 `runtime_adjustments`）计算规范化 SHA-256 指纹；一旦修复后的指纹出现在历史集合 `seen_fingerprints` 中，立即以 `OSCILLATION_DETECTED` 终止。
- **七类终止原因**：`ALL_CONFLICTS_RESOLVED`、`MAX_ITERATIONS_REACHED`、`BUDGET_EXHAUSTED`、`OSCILLATION_DETECTED`、`NON_REPAIRABLE_CONFLICT`、`OUT_OF_SCOPE_REJECTION`、`WORLD_VERSION_MISMATCH`。

### 4.2 失败回退与原子性边界（S0 / S1 / S2）
- 修复全过程仅在 Python 后端内存中操作 `copy.deepcopy(S1)`，**不向 Godot 发送任何节点副作用、不提前发奖、不修改真实背包**。
- 若修复失败，返回 `final_status = "REJECTED_PRESERVE_S1"`，真实游戏世界安全停留在 $S_1$（玩家真实行为 100% 保留）。
- **评测区分**：`REJECTED_PRESERVE_S1` 是安全的工程兜底，但**在 RQ2 评测中记为修复失败（`repair_success = false`）**，绝不计为成功修复。

---

## 5. 端到端 Oakwatch 对比案例（Synthetic Example）

对应数据文件：`examples/world_context.json` → `conflicting_content_update.json` → `repair_execution_trace.json` → `repaired_content_update.json`（明确标记为 `SYNTHETIC_EXECUTION_TRACE`）。

- **S1 背景**：玩家在 `reg_whispering_woods` 击败 `npc_bandit_leader_kane`（`alive=false`），拾取唯一物品 `item_iron_key` 与 `item_sealed_letter`，完成 `quest_clear_woods`。无关内容 `npc_blacksmith_torin` 与 `quest_herbs_for_torin` 保持活跃。
- **RQ1 冲突包（7 条操作 + 2 条运行态调整）**：
  - 有效候选操作（6 项）：`op_wc_002`（新建狼群遭遇）、`rt_wc_001`（林区威胁度降为 `low`）、`op_nn_001`（Rowan 庆功对话）、`op_nn_003`（Lyra 地穴传闻对话——依赖 `reg_sunken_crypt` 但仍有效）、`op_qe_001`（新建地穴探索任务）、`op_qe_002`（村镇庆典事件）。
  - 冲突项（3 处）：`CONF-001`（`rt_wc_001` 与 `rt_qe_001` 对 `threat_level` 互斥写入）、`CONF-002`（`op_nn_002` 让已死 Kane 说话）、`CONF-003`（`op_wc_001` 停用 `reg_sunken_crypt` 导致 `quest_explore_crypt` 不可达）。
- **三种方法对比分析**：
  1. **R1 — Global Regeneration**：将整个冲突包连同报错反馈发回重新生成。虽可能产出合法新包，但极易连带改写或丢弃 `op_wc_002`、`op_nn_001`、`op_nn_003`、`op_qe_002` 等原本有效的候选成果（CVOPR 下降，Token 成本高）。
  2. **R2 — Conventional Local Repair**：LLM 直接阅读完整上下文与冲突报告决定修复。具备语义推理能力，同样可能找到合理修复；但在缺少显式依赖邻域与写集合权限锁定时，可能误改 `dlg_lyra_crypt_rumor` 或在多冲突耦合时漏改关联项（需实验验证，**不预设 R2 必然失败**）。
  3. **R3 — Dependency-aware Repair**：确定性依赖分析将 `dlg_lyra_crypt_rumor`、`enc_crypt_guardian`、`quest_explore_crypt` 列入 `candidate_inspection_scope`；Manager 评估后决定仅修改 `op_wc_001`（改停用为“拱门受损但可用铁钥匙开启”）、移除 `op_nn_002`、移除 `rt_qe_001`，同时通过 `allowed_write_set` 硬性锁定保护其余 6 项有效候选操作与全部既有有效实体。1 轮通过全局重验，EVCPR=1.0、CVOPR=1.0、UMR=0.0。
