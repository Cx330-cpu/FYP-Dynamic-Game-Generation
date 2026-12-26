# 06 — Data, Code and Adversarial Testing Audit (Audit Area 6)

**审核范围**：对 `Task_3.8_Research.zip` 执行独立压缩包完整性校验、原始脚本逐行代码审查、原始测试复现、正式 Draft 2020-12 JSON Schema 校验、跨文件一致性核查、独立净室补丁重放及 30 项全新对抗边界测试（`A01–A30`）。  
**审核依据**：全部 7 份独立审核脚本（`scripts/audit_*.py`）在 macOS 隔离环境中真实运行的输出与原始日志（`logs/*.log`、`machine_readable/*.json`）。

---

## 1. 压缩包完整性核查（`audit_archive.py`）

- **目标文件**：`Task_3.8_Research.zip`（128,331 字节，SHA-256：`sha256:a15047c90f4d24c2cad54045646551d6528765d6f93ffcb799cdcfd96053cbd9`）。
- **核查结果（VERIFIED PASS）**：ZIP 完整性正常（`corrupt_member=None`），共 52 条目（4 目录 + 48 文件）：**14 份 Markdown 报告、20 份 JSON 示例、7 份 JSON Schema、6 份 Python 脚本、1 份 `requirements.txt`**，与预期交付清单 100% 吻合；0 个编码错误、0 个 JSON 解析错误、0 个空文件、0 个重复条目。原始日志见 `logs/archive_integrity.log`。

---

## 2. 原始脚本代码审查与原始测试复现

### 2.1 原始测试复现结果（`original_test_results.json` & `logs/original_test_execution.log`）
分别在 **Python 3.9.6（无 `jsonschema`）** 与 **Python 3.13.0 + `jsonschema 4.23.0`** 两个隔离环境中完整复现了原交付包的 4 个测试脚本：

| 原始脚本 | 报告声称 | Python 3.9.6 实测 | Python 3.13.0 (`jsonschema 4.23.0`) 实测 | 耗时 (ms) | 代码审计结论 |
|---|---|---|---|---|---|
| `validate_examples.py` | 7/7 PASS | 7/7 PASS (exit 0) | 7/7 PASS (exit 0) | 99.56 | 真实执行校验，但仅抽检 2 个畸形反例 |
| `verify_repair_poc.py` | 21/21 PASS | 21/21 PASS (exit 0) | 21/21 PASS (exit 0) | 31.09 | **含 2 项伪测试**：`T10` 与 `T20` 仅读取静态 JSON 文件断言，未调用 `run_bounded_repair_loop()`（`P2-004`） |
| `verify_preservation_metrics.py` | 6/6 PASS | 6/6 PASS (exit 0) | 6/6 PASS (exit 0) | 23.15 | 真实调用指标函数，但未测试双空集、无人工标记全删作弊与输入集合互斥性 |
| `verify_boundary_cases.py` | 8/8 PASS | 8/8 PASS (exit 0) | 8/8 PASS (exit 0) | 21.84 | 真实调用验证器，但未覆盖 `create` 绕过历史、`runtime_adjustments` 复活亡者、payload 越界写与锁钥死锁 |

---

## 3. 正式 JSON Schema Draft 2020-12 校验（`audit_schemas.py`）

使用官方 `jsonschema 4.23.0` (`Draft202012Validator`) 独立校验（详见 `machine_readable/schema_validation_results.json` 与 `logs/schema_validation.log`）：
- **元 Schema 合法性**：7/7 合法。
- **正例校验**：11/11 通过（含 7 份独立样例 + 4 份嵌套于 `cascading_repair_example.json`/`failed_repair_example.json` 的报告与轨迹）。
- **负例拒绝**：7/7 正确拒绝（`pattern`, `additionalProperties`, `maximum`, `minItems`, `enum` 均生效）。
- **确认的 3 项契约缺陷探针（`P1-010`）**：
  1. `PROBE-01`：`validation_report.schema.json` 的 `checks_executed[].mode` 仅枚举 `["REAL_DETERMINISTIC", "MOCK_SEMANTIC"]`，**拒绝真实 LLM 语义检测模式**。
  2. `PROBE-02`：`repair_patch.schema.json` 缺少 `if/then` 或 `oneOf` 条件约束，允许 `ADD_OPERATION` 携带 `new_payload: null` 通过校验（运行时会崩溃）。
  3. `PROBE-03`：`repair_scope.schema.json` 的 `granularity` 缺少 `FIELD_LEVEL`（与 `DEC-06` 矛盾）。

---

## 4. 跨文件一致性与独立补丁重放（`audit_cross_file_consistency.py` & `audit_patch_replay.py`）

- **已确认一致**：
  - `C01`：5 份关联文件的 S1 规范 SHA-256 哈希（`sha256:5ad588c75193038188e69e387ae50450df5e211047f8995f8fc72e01710ee411`）完全一致。
  - `C02`：`original_agent_outputs.json` 聚合后的 7 条操作 + 2 条运行态调整与 `conflicting_content_update.json` 逐字段一致。
  - 净室补丁重放 `S1 + conflicting_content_update + repair_patch` 与 `repaired_content_update.json` 逐字段一致；在显式更新 `state_stage="S2_CANDIDATE_UNCOMMITTED_PENDING_GODOT"` 后，投影世界与 `repaired_candidate_world.json` 逐字段与哈希一致。
- **发现的 4 项真实不一致**：
  1. **`C03`（`P2-002`）**：`validation_report.json` 与 `failed_repair_example.json` 中存在 2 条重复的 `read_write_overlaps` 记录。
  2. **`C04`（`P1-008`）**：`evaluation_scenarios.json` 中 **仅 3/16 个场景具备完整可执行输入**，其余 13 个为纯标题定义，与路线图声称“8 个完整可执行场景”矛盾。
  3. **`C05`（`P1-008`）**：补丁重放显示 S1 既有实体 `reg_sunken_crypt`（新增 `gate_note`）、`reg_whispering_woods`（`threat_level` 由 `medium` 改为 `low`）、`dlg_rowan_greeting`（更新 `text`）均发生了真实字段变更，但 `evaluation_ground_truth.json` 与 `preservation_evaluation.json` 却将 `reg_sunken_crypt` 和 `reg_whispering_woods` 记为 `v_existing_preserved` 且 `modified_existing=[]`。
  4. **PoC `apply_candidate_bundle()` 哈希不匹配（`P2-003`）**：原 PoC 函数未更新 `state_stage`，导致其输出仍停留在 `S1_POST_PLAYER_ACTION` 且哈希与 `repaired_candidate_world.json` 不符。

---

## 5. 新增独立对抗性测试汇总（`A01–A30`，`audit_repair_boundary_cases.py`）

**实测汇总**：共 30 项 — **15 PASS**、**10 FAIL**、**3 NOT IMPLEMENTED**、**2 NOT VERIFIED**（严格不将 NOT IMPLEMENTED/NOT VERIFIED 计入通过数；完整日志见 `logs/independent_boundary_tests.log` 与 `machine_readable/independent_test_results.json`）。

| Test ID | Purpose | Expected | Actual | Result | Issue ID |
|---|---|---|---|---|---|
| `A01` | Invalid Repair Plan Execution | 执行前校验 `RepairPlan` DAG/预算 | PoC 无 `RepairPlan` 入口与校验器 | **NOT IMPLEMENTED** | `P1-001` |
| `A02` | Empty Repair Output | 拒绝空修复补丁 | `OUT_OF_SCOPE_REJECTION`, `repaired_bundle=None` | **PASS** | — |
| `A03` | Missing Required Output | 校验上游修复任务输出契约 | PoC 无多任务依赖调度器 | **NOT IMPLEMENTED** | `P1-001` |
| `A04` | Nested Write Conflict | 检出 `metadata` 与 `metadata.danger` 互斥 | `overall_valid=True`, 0 conflicts | **FAIL** | `P1-002` |
| `A05` | Runtime Adjustment Collision | 检出同 NPC 冲突调整 | 检出 `CONTRADICTORY_FIELD_WRITE` | **PASS** | — |
| `A06` | Runtime Adjustment Only No-op | 返回 `False` | `is_effective_noop=False` | **PASS** | — |
| `A07` | Immutable History Bypass | 拒绝 `create` 与 `runtime_adjustment` 篡改历史 | 两者均返回 `overall_valid=True` (0 conflicts) | **FAIL** | `P0-001` |
| `A08` | Player Outcome Reversal | 拒绝 `runtime_adjustment` 复活死亡 NPC Kane | `overall_valid=True` (0 conflicts) | **FAIL** | `P0-002` |
| `A09` | Hidden Out-of-scope Write | 拒绝 `new_payload.entity_id` 越界改写受保护实体 | `enforce_repair_scope=True` 且杀死受保护铁匠 Torin | **FAIL** | `P0-003` |
| `A10` | Protected Field Replacement | 拒绝 `new_runtime_adjustment` 越界覆写 | `enforce_repair_scope=True`（未查 `runtime_adjustment_paths`） | **FAIL** | `P0-003` |
| `A11` | Legal Content Cycle | 容忍合法双向引用 | `overall_valid=True`, 0 conflicts | **PASS** | — |
| `A12` | Missing Semantic Dependency | 真实 Layer B 重验发现遗漏语义依赖 | Layer B 未实现（仅 Mock） | **NOT VERIFIED** | `P1-004` |
| `A13` | Incorrect Semantic Dependency | Manager 在错误依赖下保持克制 | Manager LLM 未实现 | **NOT VERIFIED** | `P1-004` |
| `A14` | Cascading Dangling Reference | 实时循环 2 轮捕获并修复级联悬空引用 | 2 轮收敛，`iter1_new=['CONF-001']` | **PASS** | — |
| `A15` | Delete All Content | 拒绝清空全部候选操作后报成功 | `REPAIRED_CANDIDATE_READY`, 0 ops, 0 rts | **FAIL** | `P0-004` |
| `A16` | Remove Required Quest | 拦截删除非可选主线任务 | `REPAIRED_CANDIDATE_READY`, `overall_valid=True` | **FAIL** | `P1-003` |
| `A17` | Global Regeneration Misclassification | 100% 替换标记为全局重生成 | 无比例检测与分类器 | **NOT IMPLEMENTED** | `P2-001` |
| `A18` | Original State Mutation | 原候选包与 S1 零变更 | 哈希与序列化完全不变 | **PASS** | — |
| `A19` | Failed Repair Rollback | 失败安全保留 S1 | `REJECTED_PRESERVE_S1`, `bundle=None` | **PASS** | — |
| `A20` | Repair Oscillation | 检测到状态振荡并终止 | 2 轮触发 `OSCILLATION_DETECTED` | **PASS** | — |
| `A21` | Conflict ID Instability | 不依赖顺序 ID 检测重复状态/冲突 | 基于 SHA-256 指纹与语义签名 | **PASS** | — |
| `A22` | Stale World Version | 立即拒绝过期版本 | `NON_REPAIRABLE_CONFLICT`, `bundle=None` | **PASS** | — |
| `A23` | Hash Mismatch | 同版本不同哈希立即拒绝 | `NON_REPAIRABLE_CONFLICT`, `bundle=None` | **PASS** | — |
| `A24` | Missing Provenance | 拒绝缺失 `agent_id`/`task_id` 的操作 | `overall_valid=True` (0 conflicts) | **FAIL** | `P1-005` |
| `A25` | Ground Truth Leakage | `evaluation_scenarios.json` 无 GT 字段 | 0 泄露键（注：尚无真实 Prompt 构建代码） | **PASS** | — |
| `A26` | Zero Valid-content Denominator | 双空集返回 `null` 而非 `1.0` | `joint_score=1.0`（错误返回 100%） | **FAIL** | `P1-006` |
| `A27` | Unresolved Conflict High Preservation | 冲突未解时 `JSPS=0.0` | `evcpr=1.0, cvopr=1.0, jsps=0.0` | **PASS** | — |
| `A28` | Valid Candidate Unnecessary Repair | 合法候选不触发修复 | `proposer_calls=0`, `NO_REPAIR_NEEDED` | **PASS** | — |
| `A29` | Multiple Independent Conflicts | 仅修 1/3 冲突不得过早成功 | `REJECTED_PRESERVE_S1`, 剩余 2 冲突 | **PASS** | — |
| `A30` | Missing Functional Completion Path | 检出钥匙锁门后与目标 NPC 困停用区 | 两者均返回 `overall_valid=True` (0 conflicts) | **FAIL** | `P0-005` |

---

## 6. 最小复现输入与最终状态

所有 10 项真实失败均已自动导出最小复现输入至 `reproduction_cases/`（共 10 个 JSON 文件：`P0-001_A07.json`、`P0-002_A08.json`、`P0-003_A09.json`、`P0-003_A10.json`、`P0-004_A15.json`、`P0-005_A30.json`、`P1-002_A04.json`、`P1-003_A16.json`、`P1-005_A24.json`、`P1-006_A26.json`）。  
**尚未验证**：真实 LLM 运行态、Godot 4.3 引擎集成。  
**最终审核状态**：**FAIL**（PoC 存在 5 个可复现 P0 漏洞，必须修复后方可作为实现基础）。
