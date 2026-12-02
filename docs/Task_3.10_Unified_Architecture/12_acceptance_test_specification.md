# File 12 — Acceptance Test Specification（Task 3.10.9）

本规范将全部 P0/P1 需求与 28 项主问题映射为可执行验收测试矩阵（机器可读版本见 `machine_readable/acceptance_test_matrix.json`）。**纪律要求：未实际运行的测试严禁标为 `PASS`；依赖尚未实现的 Godot 或真实 LLM 能力的测试诚实标为 `NOT_VERIFIED` 或 `NOT_EXECUTED`。**

## 1. 验收测试总矩阵

| Test ID | 类别 | 关联需求 | 关联主问题 | 所需环境 | 自动化实现位置 | 当前实测结果 |
|---|---|---|---|---|---|---|
| `AT-CON-001` | Contract Tests | `REQ-DATA-001` | `MI-007`, `MI-010` | Python 3.14 + Pydantic v2 | `tests/test_contracts.py` + `scripts/validate_contracts.py` | **PASS**（22/22 Schema + 5/5 单测） |
| `AT-CON-002` | Migration & Hash Tests | `REQ-DATA-001` | `MI-016`, `MI-024` | Python 3.14 + Pydantic v2 | `scripts/verify_migration.py` | **PASS**（3 世界 + 18 场景 + 18 GT） |
| `AT-PAT-001` | Patch & State Semantics | `REQ-DATA-001`, `REQ-DATA-002` | `MI-006`, `MI-013`, `MI-017` | Python 3.14 + Pydantic v2 | `tests/test_patch_semantics.py` | **PASS**（4/4 单测） |
| `AT-PAT-002` | State Protection & Validator | `REQ-DATA-002` | `MI-001`, `MI-002`, `MI-009` | Python 3.14 + Pydantic v2 | `tests/test_state_protection.py` | **PASS**（5/5 对抗单测） |
| `AT-SCH-001` | Scheduler & DAG Tests | `REQ-RES-001` | `MI-006`, `MI-018`, `MI-019` | Python 3.14 + Pydantic v2 | `tests/test_scheduler_contracts.py` | **PASS**（4/4 单测） |
| `AT-DEP-001` | Functional Reachability Tests | `REQ-VAL-001` | `MI-005`, `MI-017`, `MI-023` | Python 3.14 + Pydantic v2 | `tests/test_dependency_graph.py` | **PASS**（2/2 单测含锁钥死锁） |
| `AT-REP-001` | Repair Scope & Anti-Evasion | `REQ-RES-002`, `REQ-REP-001` | `MI-003`, `MI-004`, `MI-008`, `MI-011` | Python 3.14 + Pydantic v2 | `tests/test_scope_enforcement.py` | **PASS**（5/5 对抗单测） |
| `AT-REP-002` | Live End-to-End & Failure Replay | `REQ-REP-001` | `MI-013`, `MI-014` | Python 3.14 + Pydantic v2 | `scripts/replay_end_to_end_example.py` | **PASS**（实时重放哈希完全一致） |
| `AT-MET-001` | Experiment Metrics Tests | `REQ-EXP-001` | `MI-012`, `MI-021`, `MI-022` | Python 3.14 + Pydantic v2 | `tests/test_metrics.py` | **PASS**（5/5 单测含 F1=0 修正） |
| `AT-ISO-001` | Ground Truth Isolation Tests | `REQ-EXP-001` | `MI-022` | Python 3.14 + Pydantic v2 | `tests/test_ground_truth_isolation.py` | **PASS**（4/4 对抗单测） |
| `AT-LLM-001` | Live LLM Semantic & Pilot Tests | `REQ-VAL-001`, `REQ-EXP-001` | `MI-015`, `MI-020`, `MI-024`, `MI-025` | 真实 LLM API | 待 `IMP-901`/`IMP-1002` 实现 | **NOT_EXECUTED** |
| `AT-GOD-001` | Godot 4.3 Runtime Integration | `REQ-FUNC-001`, `REQ-RT-001` | `MI-016`, `MI-026`, `MI-027` | Godot 4.3 + FastAPI | 待 `IMP-401`/`IMP-501` 实现 | **NOT_VERIFIED** |
| `AT-LIT-001` | Thesis Literature Accuracy Check | `REQ-RES-002` | `MI-028` | 人工论文核查 | 人工复核清单 | **NOT_EXECUTED** |

## 2. 七大专项测试覆盖要点

1. **Contract Tests（`AT-CON-001`/`002`）**：正常正例、缺失必选字段、非法枚举、未知字段拒绝、跨对象引用、`$tmp_*`、合法循环、契约版本、`REAL_LLM_SEMANTIC`/`FIELD_LEVEL`、`ADD_OPERATION` 空载荷拒绝、Python `int` vs Godot `float` 跨语言哈希向量、18 场景迁移无损核验。
2. **Scheduler Tests（`AT-SCH-001`）**：合法波次 DAG 执行、入口环检测拒绝、并行写集冲突拒绝、上游失败阻断下游、越权领域写入拦截、有界重规划（$\le 1$）。
3. **Patch & State Tests（`AT-PAT-001`/`002`）**：`create`/`update`/`deactivate`/`remove`/`noop`、递归合并、数组整体替换、`__DELETE__` 键删除、纯 `runtime_adjustments` 不误判为 No-op、父子路径嵌套写冲突、`op='create'` 与 `runtime_adjustments` 篡改不可变历史拦截（`P0-001`）、复活 S1 死亡 NPC 拦截（`P0-002`）、过期世界版本号拒绝、候选投影更新 `state_stage` 且零污染 S1（`P2-003`）。
4. **Repair Tests（`AT-REP-001`/`002`）**：局部字段级修复保留有效操作、多领域冲突、Payload `target_id` 不一致拦截（`P0-003 A09`）、未授权 `runtime_adjustment_paths` 拦截（`P0-003 A10`）、全删候选规避拦截（`P0-004 A15`）、必要任务静默删除拦截（`P1-003 A16`）、环状 `RepairPlan` 拦截（`P1-001`）、等效全局重生成标记（`P2-001`）、修复失败保留 S1 且 `repair_success=False`。
5. **Functional Validation Tests（`AT-DEP-001`）**：锁-钥匙死锁检测（`P0-005 A30`）、不可达/死亡任务 NPC 检测、物品可获得性检查、替代路径合法性、超出搜索预算返回 `UNKNOWN_INCONCLUSIVE`。
6. **Godot Integration Tests（`AT-GOD-001` — `NOT_VERIFIED`）**：完整世界导出、本地 HTTP 异步轮询与取消、七领域实例化、对话/任务运行、原子提交与 Staging 回滚（验证零节点污染、零奖励误发、零历史篡改）、过期补丁 CAS 拒绝、连续多轮内容更新。
7. **Experiment Tests（`AT-MET-001`, `AT-ISO-001`, `AT-LLM-001`）**：E1 关闭 RQ2、E2-B 冻结输入且统一禁用全局回退、嵌套未知 GT 键拦截、Impact F1 完全遗漏为 `0.0`、无冲突负例不入 RSR 分母、固定分母 vs 替代方案豁免分母并列报告、集合互斥断言、Runtime vs Oracle 成本分账。
