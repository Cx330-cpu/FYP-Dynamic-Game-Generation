# Task 3.8 RQ2 修复设计：环境增补（IMP-702）

- 日期：2026-12-05；状态：当前有效增补；原文 `docs/Task_3.8_Research/*`、`docs/Task_3.8_Independent_Audit/*` 保持冻结，修复算法不变
- 决策：RD-013、RD-014、RD-015

1. **宝珠相关依赖。** 修复范围识别应把宝珠获取链（获取实体 → 条件/效果 → 宝珠 ID）视为普通内容依赖；宝珠 ItemDefinition 与已获宝珠记录属于受保护状态，修复不得改写。
2. **全局目标与历史保护。** 修复不能触碰 `player_state`、引擎保留 flag（`__goal__*`、`__evt__*`、`__loot__*`、`__exit__*`）与历史实体受保护字段；`unknown_policy=reject` 不变。
3. **完整冒险中的有效内容保留。** 已生成且已被玩家访问或完成的区域、NPC、任务与剧情具有更高保留价值；保留度指标按 Task 3.8 原定义计算，不另设权重（待 RQ2 实施时复核）。
4. **R2–R5 样本。** NCC-IMP701-R2..R5 为 development/diagnostic 样本，不是 held-out，没有 Gold Standard；R4/R5 人工修正不计入 RQ2 修复结果。
5. **U-21。** 功能诊断文本对已完成前置任务的归因不准确（不影响搜索判定）。
6. **U-22。** 未建模机制的相关性过宽，导致 UNKNOWN 而非 PROVEN_INFEASIBLE；UNKNOWN 不等于不可玩。
7. **Symbolic Feasibility ≠ Runtime Executability。** U-23（非堆叠重复奖励未建模）与 U-25（静态物品定义只在 Godot staging 受保护）说明符号可行（FOUND）不保证运行时可执行；修复评估须分别记录 Structural、Referential、World-state、Symbolic Feasibility、Runtime Executability、Functional Playability、Semantic、Terminal Objective 各层结果。
