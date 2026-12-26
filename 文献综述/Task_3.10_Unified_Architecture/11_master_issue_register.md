# File 11 — Master Issue Register（Task 3.10.9）

本总账整合了 **Task 3.8 独立审核全部 23 项问题（5 P0 / 10 P1 / 5 P2 / 3 P3）** 以及 **Task 3.6（8 项）、Task 3.7（9 项）、Task 3.9（12 项 + 伦理门禁）** 的全部未决问题，合并为 **28 项统一主问题（`MI-001`–`MI-028`）**，并保留全部原始 Issue ID。完整机器可读版本见 `machine_readable/master_issue_register.json`，已通过 `scripts/verify_issue_traceability.py` 100% 校验。

> **状态纪律声明**：本阶段在参考验证引擎中通过单元测试的问题标为 **`Unit-tested`**（绝不提前标为 `Closed`）；仅在规范层面解决的问题标为 **`Addressed in Design`**；依赖真实仓库/Godot/LLM/人工审核的问题诚实标为 **`Open`** 或 **`Not Verified`**。只有在正式 FYP 仓库实施并通过集成测试后，Coding Agent 方可将状态更新为 `Closed`。

| Master ID | Original IDs | 严重级 | 核心问题描述 | 影响模块 | 实施任务 | 验收测试 | 阻塞阶段 | 当前状态 |
|---|---|---|---|---|---|---|---|---|
| `MI-001` | `P0-001` | **P0** | `op='create'` 与 `runtime_adjustments` 绕过不可变历史检查 | `MOD-L4-01` | `IMP-602` | `AT-PAT-002` | Phase 6 | `Unit-tested` |
| `MI-002` | `P0-002` | **P0** | 通过 `runtime_adjustments` 复活 S1 已死亡 NPC 绕过玩家结果保护 | `MOD-L4-01` | `IMP-602` | `AT-PAT-002` | Phase 6 | `Unit-tested` |
| `MI-003` | `P0-003`, `T3.9-03` | **P0** | Payload `entity_id` 不一致、未检 `runtime_adjustment_paths` 与父对象替换绕过修复范围控制 | `MOD-L4-02` | `IMP-901` | `AT-REP-001` | Phase 9 | `Unit-tested` |
| `MI-004` | `P0-004` | **P0** | 删除全部候选操作/运行态调整被误判为修复成功 | `MOD-L4-02` | `IMP-901` | `AT-REP-001` | Phase 9 | `Unit-tested` |
| `MI-005` | `P0-005`, `T3.9-04` | **P0** | 缺失锁-钥匙死锁与目标 NPC 可达性检查；有限搜索被过度解释为完整可玩性 | `MOD-L4-01` | `IMP-602` | `AT-DEP-001` | Phase 6 | `Unit-tested` |
| `MI-006` | `P1-002`, `T3.6-03`, `T3.7-04`, `T3.7-05` | **P1** | 嵌套写冲突漏检、补丁合并语义不明、`runtime_adjustments` 静默覆盖、纯运行态更新误判 No-op | `MOD-L2-04`, `MOD-L3-03`, `MOD-L4-01` | `IMP-601` | `AT-PAT-001`, `AT-PAT-002` | Phase 6 | `Unit-tested` |
| `MI-007` | `P1-007`, `T3.7-07` | **P1** | Task 3.6/3.7/3.8 跨阶段契约严重分裂；单 Agent 与聚合 Schema 不一致 | `MOD-L2-01` | `IMP-601` | `AT-CON-001`, `AT-CON-002` | Phase 6 | `Unit-tested` |
| `MI-008` | `P1-001` | **P1** | `RepairPlan` DAG 校验与多任务依赖执行缺失 | `MOD-L4-02` | `IMP-902` | `AT-REP-001` | Phase 9 | `Unit-tested` |
| `MI-009` | `P1-005` | **P1** | 缺失 `agent_id` / `task_id` 溯源的操作被验证器放行 | `MOD-L2-01`, `MOD-L4-01` | `IMP-601` | `AT-PAT-002` | Phase 6 | `Unit-tested` |
| `MI-010` | `P1-010` | **P1** | Schema 拒绝 `REAL_LLM_SEMANTIC`/`FIELD_LEVEL` 且放行 `ADD_OPERATION` 空载荷 | `MOD-L2-01` | `IMP-601` | `AT-CON-001` | Phase 6 | `Unit-tested` |
| `MI-011` | `P1-003`, `P2-001` | **P1** | 修复中静默删除必要任务（`optional=false`）；缺失等效全局重生成标记 | `MOD-L4-02` | `IMP-901` | `AT-REP-001` | Phase 9 | `Unit-tested` |
| `MI-012` | `P1-006`, `T3.9-05` | **P1** | 保留率空集返回 1.0、JSPS 0.50 稀释、缺集合互斥校验、多替代方案分母混淆 | `MOD-L5-03` | `IMP-1001` | `AT-MET-001` | Phase 10 | `Unit-tested` |
| `MI-013` | `P2-002`, `P2-003` | **P2** | `deactivate` 产生重复 `read_write_overlaps`；候选投影未更新 `state_stage` 致哈希不匹配 | `MOD-L2-04`, `MOD-L4-01` | `IMP-602` | `AT-PAT-001`, `AT-REP-002` | Phase 6 | `Unit-tested` |
| `MI-014` | `P2-004` | **P2** | PoC 测试中 `T10`/`T20` 读取静态 JSON 冒充实时运行 | `MOD-L4-02` | `IMP-902` | `AT-REP-002` | Phase 9 | `Unit-tested` |
| `MI-015` | `P1-004` | **P1** | Layer B 真实 LLM 语义 Critic 与 Manager 范围选择器尚未实现 | `MOD-L3-01`, `MOD-L4-01` | `IMP-901` | `AT-LLM-001` | Phase 9 | `Addressed in Design` |
| `MI-016` | `T3.6-01/02/05/06` | **P1** | 完整 `WorldContext`、行为后版本/哈希、过期补丁与跨语言 Python/Godot 哈希一致性 | `MOD-L1-01`, `MOD-L2-02`, `MOD-L2-04` | `IMP-401` | `AT-CON-002`, `AT-GOD-001` | Phase 4 | `Addressed in Design` |
| `MI-017` | `T3.6-04` | **P1** | 合法内容对象循环与非法任务 DAG 循环混淆 | `MOD-L2-04`, `MOD-L3-02` | `IMP-601` | `AT-PAT-001`, `AT-DEP-001` | Phase 6 | `Unit-tested` |
| `MI-018` | `T3.7-01/02/03/06` | **P1** | 调度器可执行未校验 DAG、缺上游契约检查、使用 Mock Validator、RW 重叠处理不足 | `MOD-L3-02`, `MOD-L4-01` | `IMP-801` | `AT-SCH-001` | Phase 8 | `Unit-tested` |
| `MI-019` | `T3.7-08/09`, `T3.9-06` | **P2** | 依赖邻域跳数需 Pilot 校准；单因素机制贡献需按需触发 `G3`/`R3_NO_DEP` 消融 | `MOD-L5-01`, `MOD-L5-02` | `IMP-1002` | `AT-SCH-001`, `AT-LLM-001` | Phase 10 | `Addressed in Design` |
| `MI-020` | `P2-005`, `P3-001` | **P2** | `R1/R2/R3` 预算与回退对等细化；小世界天花板效应风险（已加入 42 实体 `world_valecrest_003`） | `MOD-L5-02` | `IMP-1001` | `AT-LLM-001` | Phase 10 | `Addressed in Design` |
| `MI-021` | `T3.9-01` | **P1** | Impact F1 在完全遗漏正例时误返回 `null` 而非 `0.0` | `MOD-L5-03` | `IMP-1001` | `AT-MET-001` | Phase 10 | `Unit-tested` |
| `MI-022` | `T3.9-02/10/11` | **P1** | GT 嵌套未知字段泄露风险；实验成本遗漏 E2-A/Oracle/重试；世界家族相关性统计 | `MOD-L5-02`, `MOD-L5-03` | `IMP-1001` | `AT-ISO-001`, `AT-MET-001` | Phase 10 | `Unit-tested` |
| `MI-023` | `P1-008` | **P1** | Task 3.8 仅 3/16 可执行场景且 `SCN-010` GT 矛盾（已由 18 个迁移后 Task 3.9 场景取代） | `MOD-L5-02` | `IMP-1001` | `AT-CON-002`, `AT-DEP-001` | Phase 10 | `Unit-tested` |
| `MI-024` | `T3.9-07/08/09` | **P1** | 18 份 GT 尚未人工审核；自然 LLM 冲突尚未采集；Held-out 数据集尚未构建 | `MOD-L5-02` | `IMP-1002` | `AT-CON-002`, `AT-LLM-001` | Phase 10 | `Open` |
| `MI-025` | `T3.9-ETHICS` | **P1** | 工作区缺少 Research Ethics 正式批准范围文件，阻塞 E3-B 真人招募 | `MOD-L5-02` | `IMP-1002` | `AT-LLM-001` | Phase 10 (E3-B) | `Open` |
| `MI-026` | `P3-002`, `T3.9-12` | **P2** | Python deepcopy 无法证明 Godot 4.3 场景树原子性；Godot 运行时未验证 | `MOD-L1-03`, `MOD-L1-04` | `IMP-501` | `AT-GOD-001` | Phase 5 | `Not Verified` |
| `MI-027` | `T3.6-07/08` | **P2** | 地图空间布局实例化与完整 NPC/任务/事件生命周期待 Godot 实机确认 | `MOD-L1-04` | `IMP-1101` | `AT-GOD-001` | Phase 5 / 11 | `Not Verified` |
| `MI-028` | `P1-009`, `P3-003` | **P1** | 论文文献错引修正（IVIE 3/16 实为世界尺寸超限；ALAS 摘要 60% vs 表 14 -52.3% 口径）及 2026 预印本标注 | `MOD-L5-03` | `IMP-1101` | `AT-LIT-001` | Phase 11 (Thesis) | `Open` |
