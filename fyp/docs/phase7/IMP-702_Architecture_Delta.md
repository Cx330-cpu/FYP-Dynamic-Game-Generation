# IMP-702 Architecture Delta（相对 Task 3.10 v1.2.0）

- 日期：2026-12-05
- 基线：`docs/Task_3.10_Unified_Architecture/`（v1.2.0，冻结，不修改）
- 性质：实验游戏载体（L1 Godot 运行时层）的增量；五层研究架构、契约 v1.2.1、Shared Validator 语义、RQ1/RQ2 设计均不变。不提升契约版本。
- 决策：RD-001..RD-018

## 1. 变化摘要

| # | 主题 | v1.2.0 | IMP-702 delta | 层 |
|---|---|---|---|---|
| 1 | 统一实验游戏环境 | 原 Arcane Quest 全部关卡 | 环境 profile：`goal_world_v1`（正式）/ `legacy_arcane_v1`（历史） | L1 |
| 2 | 最小固定初始世界 | 五区域 S0 | 单区域 `reg_sanctuary` S0 | L1 |
| 3 | 全局目标上下文 | `meta.macro_goal`（线性战役文本） | 同一字段，四宝珠目标文本（不加新字段） | 契约数据（值） |
| 4 | 权威收集进度 | 无 | 由已提交背包派生；引擎保留 `__goal__orb__*` 记录获得因果 | L1 |
| 5 | 确定性胜利 | epilogue 场景 | GoalObjective：`goal_completed` + `__goal__victory` + 胜利界面 | L1 |
| 6 | 多轮生成生命周期 | 单检查点（IMP-701 诊断） | CheckpointPolicy：触发、去重、合并、延后、软锁、结果记录 | L1 |
| 7 | Human Control 注入边界 | 无（诊断直接 apply envelope） | 后端 ReplayProvider（模型响应边界），`FYP_G1_MODE=replay` | L3 模型调用层（测试专用） |
| 8 | 原始关卡隔离 | 可达且急加载 | 正式 profile 不注册、不加载、不导出 | L1 |
| 9 | 统一 G1/G4 接口 | `/v1/world/update`（G1） | 不变；G4 在 IMP-801 替换 `jobs_for` 工厂 | L2/L3 |
| 10 | 完整冒险评价 | 冻结 S1 + E3 | 增加完整冒险系统评价层与会话遥测 | L5 |
| 11 | 预算风险 | 单次检查点 40k | 全流程上下文增长（U-27）、逐会话预算未定（U-29） | L3/L5 |

## 2. 数据流（正式环境，一次检查点）

```
玩家动作 → WorldRegistry 事务（含 ContentRuntime 派生状态、GoalObjective 宝珠记录）→ S1 提交
  → CheckpointPolicy（可触发？去重 / 合并 / 延后）→ 软锁 → GeneratedCheckpoint.generate()
  → POST /v1/world/update → G1（mock | replay | real）→ 原文 → 严格 JSON → BaselineProposal → B0
  → Shared Validator（unknown_policy=reject）→ envelope → 轮询 → AtomicPatchApplier（CAS / staging / 原子提交）
  → S2（哈希复核）→ 解锁 → 玩家与新内容交互 → 下一次 S1 …
  → 四宝珠齐全 → GoalObjective.goal_completed → 胜利界面（无 LLM）
```

## 3. 不变量

- 所有内容来源同一链路；无来源拥有特殊执行权限；Human Control 不预载为完整世界。
- 候选不能写 `player_state`、引擎保留 flag、宝珠记录或胜利状态（既有规则）。
- `unknown_policy=reject`；无隐藏修复、隐藏重试或固定剧情兜底。
- legacy profile 下的 S0/S1、对象 ID 与状态哈希与 IMP-501/701 证据一致（A1 以 R5 S1 哈希绑定验证）。

## 4. 新组件

| 组件 | 文件 | 职责 |
|---|---|---|
| WorldProfiles | `Scripts/World/world_profiles.gd` | profile 表与解析 |
| GoalObjective | `Scripts/World/goal_objective.gd` | 进度、宝珠记录、胜利 |
| CheckpointPolicy | `Scripts/World/checkpoint_policy.gd` | 何时生成 |
| SessionTelemetry | `Scripts/World/session_telemetry.gd` | 会话 JSONL |
| VictoryScreen | `Scenes/UI/victory_screen.tscn` | 结局界面 |
| ReplayModelClient | `backend/app/services/g1_replay.py`（复用 `MockProvider`，以脚本响应函数作为默认响应；Gate A 计划中的独立 `providers/replay.py` 未创建） | 模型响应边界注入（测试/对照专用） |

## 4a. 实施结果（Gate G，2026-12-05）

上表组件均已实现并由 Godot 探针验证（`fyp/results/phase7/imp702/runtime-tests/summary.json`，7 个探针 90/90）。与 Gate A 计划的差异：

- 回放注入实现为 `ReplayModelClient`（`MockProvider` + 脚本响应函数），模型调用记账仍为 `MOCK_MODEL_CALL`；脚本在每个引擎会话（request_id 前缀 `<run_id>_g<n>`）从第 1 步开始，`experiment_reset` 后重放；步骤原文以 `expected_sha256` 固定。
- `/v1/world/update` 的作业响应增加描述性字段 `generation_source`（只在作业完成后填写；被取消的请求为 null）；Godot `GeneratedCheckpoint` 只记录，不据此接受响应。
- `DynamicPickup` 为四颗宝珠选择各自的贴图（仅表现层）。
- 未修改：契约 v1.2.1、Shared Validator 与规则、`unknown_policy=reject`、AtomicPatchApplier、PROMPT v1/v1.1/v1.2、实模式守卫（`one_shot`、`max_calls=1`、`FYP_G1_SINGLE_CHECKPOINT`）。

## 5. 待审核

宝珠定义完整性规则（U-25）：`IMP-702_Objective_Integrity_Rule_Proposal.md`。审核前 Shared Validator 不变。

## 6. IMP-801 接入约束

1. G4 只替换生成器（`jobs_for` 中的 G1 工厂），沿用 CheckpointPolicy、WorldContext、Validator、Applier、胜利规则与遥测。
2. G4 获得的目标信息与 G1 相同（`meta.macro_goal` + 完整世界）；不得只给 G4 额外目标说明。
3. 不把人工完整冒险路线（B1 fixture）写入任何 Prompt；不针对 NCC-R2..R5 注入答案。
4. G4 内部调用计入同一检查点预算；预算口径待 U-29 决定。
5. DEC-U10 仍 Open。

## 7. 首次真实 Single-Agent 通关后的架构观察（2026-12-05，RD-022）

真实会话 `real-20261205T120925Z` 走通了 §2 的完整数据流：

> 检查点 → 真实模型 → 严格 JSON → 契约 → Shared Validator → 绑定检查 → CAS → 原子发布 → 确定性胜利

本节不改变架构，只记录三处实际行为。它们对 G1 和 G4 相同：

| 观察 | 位置 | 处理 |
|---|---|---|
| 失败交互追加了一条无版本变化的观察，检查点导出它而不是触发它的已提交动作，后端 422，原因被丢弃 | `WorldRegistry.export_world_context`（最后一条观察）、`CheckpointPolicy` 的 REQUEUE_CODES 与 served_versions | U-37（P1），IMP-801 正式运行前修复，不放宽 `/v1/world/update` 的检查 |
| 功能模型只在击败转移时发放 loot，“已掉落未拾取”不被表示 | `functional_validation.py` | U-38（P2），后续 Validator 任务审核；`unknown_policy` 仍为 reject |
| 遥测在 goal_completed 关闭，迟到的生成结果只在内存；无最终快照 | `SessionTelemetry.close_session` | U-39（P2），只改遥测，不改玩法 |

已确认正确的保护（不修改）：
- 生成期间状态推进时，`GeneratedCheckpoint.invalidate` 取消后端令牌，迟到结果被丢弃；
- 请求绑定检查（base version、hash、request_id、generation）和 CAS 阻止迟到提交；
- 原因重新排队。

IMP-801 接入补充：G4 需复用同一取消与绑定路径，其多次内部调用在取消时的未知用量同样按上界计入账本。
