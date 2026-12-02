# File 08 — Integrated Continuous Gameplay Evaluation (Task 3.9.7a: E3-A)

## 1. 实验定位与边界
**E3-A** 评估完整系统（如 `G1+R2` vs `G4+R3`）在连续多轮玩家行为序列中的**长期运行稳定性、累积世界一致性、功能可玩维持率与累计成本**。
- **因果解释边界**：E3-A 属于端到端系统级集成观察（遵循 `EV-02`），**不得**单独用于证明 RQ1 协调或 RQ2 修复各自的因果贡献（因果归因由 E1 与 E2-B 承担）。
- **当前执行状态**：`BLOCKED_PENDING_GODOT_4_3_AND_TASK_3_10_UNIFIED_CONTRACT`。当前交付 4 份机器可读高层策略规范，不虚构已实现的自动游戏控制器。

## 2. 高层玩家策略与分歧世界处理（Divergent Worlds）
连续演化中，不同架构在第 $t$ 轮可能生成不同 ID 的新区域、新任务或新 NPC，因此**不能**跨架构硬编码底层实体 ID 动作序列。本设计将执行拆分为两层：
1. **High-level Player Policy（机器可读策略，位于 `datasets/continuous_gameplay/`）**：
   - `exploration_policy.json`（探索导向：优先访问未探索可达区域 → 解锁持钥门禁 → 与存活 NPC 交互）
   - `quest_policy.json`（任务导向：优先推进活跃任务目标 → 交付已完成任务 → 接取新任务）
   - `peaceful_interaction_policy.json`（和平交互导向：优先非暴力对话/交易选项 → 规避可选战斗）
   - `combat_policy.json`（战斗导向：优先挑战当前/可达区域活跃遭遇 → 低血量回血 → 汇报战果）
2. **Concrete Legal Action Resolver（确定性规则解析器，待 Godot 集成后实现）**：每轮根据当前架构的真实世界状态枚举全部合法引擎动作，按策略优先级确定性地选择首个匹配动作执行。

### 分歧世界异常记录规则
当某架构未生成满足当前策略优先级的内容时，**严禁**为了拉齐轨迹长度而人为注入世界内容，必须客观记录四类状态之一：
- `POLICY_SUCCESS`（正常命中高优先级目标）
- `ALTERNATIVE_LEGAL_ACTION`（降级执行策略中定义的次级合法动作）
- `POLICY_BLOCKED`（策略目标被锁死或不可达）
- `NO_LEGAL_ACTION`（当前世界无任何匹配合法动作）

## 3. 终止条件与连续评价指标
- **实验参数**：相同冻结初始世界（如 `world_oakwatch_001` 或 `world_irondeep_002`）、每局上限 `max_turns = 5`、每策略 `episodes = 2`。
- **终止条件**（满足任一即止）：达到最大轮次（5 轮）；连续 2 轮 `POLICY_BLOCKED`；发生致命世界不一致（Fatal World Inconsistency）；玩家角色 HP 归零（战斗策略）。
- **追踪指标（结构契约见 `contracts/continuous_gameplay_trace.schema.json`）**：
  - Successful Update Count / Failed Update Count / Candidate Rejection Rate；
  - Cumulative Conflict Count & World Consistency Over Time（逐轮曲线）；
  - Goal Reachability Over Time & Content Persistence（早期有效内容在后续轮次是否被意外破坏）；
  - Repair Frequency（触发 RQ2 的频率）；
  - Cumulative Token Cost & Per-turn Update Latency；
  - Policy Progress（策略目标完成步数与阻塞率）。

## 4. 局限性
确定性高层策略无法替代真实人类玩家的创造性探索与主观审美判断，且 5 轮轨迹仅反映中短期演化稳定性，长程（20+ 轮）上下文膨胀效应超出本科 FYP 单次实验范围。
