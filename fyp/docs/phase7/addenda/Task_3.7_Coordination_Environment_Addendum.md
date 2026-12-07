# Task 3.7 RQ1 协调设计：环境增补（IMP-702）

- 日期：2026-12-05；状态：当前有效增补；原文 `docs/Task_3.7_Research/*`（DD-01..DD-16）保持冻结不变
- 决策：RD-008、RD-013、RD-016

## 不变的核心机制

LLM Manager；显式依赖图与语义推理；动态 Task DAG；三个专业 Agent（world_combat、npc_narrative、quest_event）；Rule-based Scheduler；并行执行；共享状态；最多一次受控重新规划。IMP-702 不实现其中任何部分（IMP-801）。

## 新实验环境约束

1. 完整世界状态包含全局目标：`meta.macro_goal` 与权威背包中的宝珠；Manager 可据此判断剩余宝珠与实际推进需求。
2. 不预定义“某颗宝珠由某个 Agent 负责”；不按章节、事件类型或宝珠路由任务。
3. 新地区、出口连接以及宝珠获取依赖（区域 → 遭遇 → 掉落；NPC → 对话 → 效果；任务 → 奖励；事件 → 效果）可以成为真实协调对象，进入依赖图。
4. 检查点时机对 G1 与 G4 相同（统一 CheckpointPolicy）；G4 的内部多次调用计入同一检查点预算，比较口径按 Task 3.9 自然资源 / 匹配资源两种方式保留。
5. G4 与 G1 共用 `/v1/world/update` 边界、Shared Validator、AtomicPatchApplier 与胜利规则；没有额外执行权限。
