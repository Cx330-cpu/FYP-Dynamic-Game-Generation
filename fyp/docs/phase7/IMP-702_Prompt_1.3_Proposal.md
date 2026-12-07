# Prompt 1.3 修改建议（草案，未实施）

- 日期：2026-12-05；状态：Proposed - Requires Review（RD-023）；实施状态：Not Started
- 依据：开场失败诊断 `fyp/results/phase7/imp702/opening-failure-diagnosis/opening_failure_diagnosis.md`（10 次真实开场，提交 3 次）；问题 U-40
- 本文件只是建议。`backend/app/llm/prompts.py` 与 `backend/app/services/single_agent.py` 未修改，Prompt 1.1（IMP-701 冻结）与 1.2 保持可复现。

## 1. 原则

- **只补契约与引擎事实。** 不写剧情、不指定宝珠位置或获取机制（RD-022：不强制多样机制）、不引入 B1 内容（Architecture Delta §6 第 3 条）。
- **放在共享语义段。** 新增内容放在 `SHARED_CONTRACT_AND_RUNTIME_SEMANTICS` 的新版本里，G1 与将来的 G4 收到相同的文字，保证公平。
- **不改变 Validator、`unknown_policy` 或契约。** Prompt 只能降低违规率，不能替代校验。

## 2. 逐项建议

下表的“1.2 现状”说明该规则是否已经写在 1.2 中。已写明但仍被违反的规则，加入具体示例；1.2 没有的规则，作为新增信息。

| # | 观察到的失败 | 1.2 现状 | 建议 |
|---|---|---|---|
| P1 | `153354Z`：NPC 运行时状态多写 `npc_id`，结构不合法 | 只说“写完整 NpcRuntimeState 对象”，没给字段；该结构不在发送的实体 schema 中 | 新增：列出 NpcRuntimeState 的全部字段 |
| P2 | `153456Z`：同一提案先创建对话，又用另一个操作改同一节点，写冲突 | 未说明 | 新增：每个实体字段在一个提案中只写一次 |
| P3 | `153644Z`：出口写成 `""`，并用 `{"__DELETE__": null}` | 1.2 第 4 条已写明 `{"__DELETE__": null}` 非法；出口结构只在 schema 中 | 补充：出口的最小合法形式，以及目标区域必须已存在或在同一提案中创建 |
| P4 | `095325Z`：标志初始化为 `false`，触发条件却要求 `null`，事件永不触发 | 1.2 第 2 条分别写了“未设置为 null”和“在 runtime_adjustments 中初始化”，没有说明两者的关系 | 补充：条件必须与初始化值一致 |
| P5 | `153611Z`、`122136Z`：必做任务要四颗宝珠，候选中没有任何来源 | 1.2 第 3 条末尾已写明“必做任务必须可通过已建模的出口、遭遇掉落或对话效果完成” | 补充：任务目标所需物品必须有可达来源；只出现在目标里等于不可完成。不指定用哪种来源 |
| P6 | `153354Z`、`153644Z`、`122009Z`：开场没有建立玩家可到达的新区域 | 未说明可达性 | 新增：玩家只能经出口到达区域；不可达的内容无法游玩 |
| P7 | `122009Z`：任务与全部目标标为 optional，接受即完成 | 未说明 | 新增：目标全部 optional 的任务在接受时即完成 |

截断（`095036Z`）已由输出上限 8,192 处理（RD-021），不需要 Prompt 修改。

**第二轮补充（2026-12-06，15 次开场，见 `IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`）：**

| # | 观察到的失败 | 1.2 现状 | 建议 |
|---|---|---|---|
| P8 | 11 个失败提案中有 9 个在开场创建“集齐四宝珠”的必做任务，却没有在同一提案中放齐可达来源；模型的意图与对白显示它打算以后的检查点再放宝珠 | 只写了“必做任务必须可完成”，没有说明只按本次候选判断、引擎已追踪四宝珠目标、已提交任务不能再修改 | 新增：可完成性只按本次候选判断；引擎自行追踪四宝珠并判定胜利；已提交任务不可修改，可以以后另建新任务 |

- P1 的出现次数由 1 次增至 4 次（`153354Z`、`153456Z`、`163147Z`、`163237Z`）。建议把可调整运行时根节点（如 `NpcRuntimeState`）的 JSON schema 一并放进 `{entities}`，不只是文字列举。
- P3 新增一例：`163112Z` 的出口指向未创建的区域。
- 建议优先级：P8 > P1 > P3 > P2 > P4 > P5–P7。P8 与 P5 重叠，P8 是更具体的表述。

## 3. 建议文字（英文，追加在 1.2 共享语义之后）

```text
5) Runtime state shapes: npc_runtime.<npc_id> is exactly {"region_id", "position": {"x","y"}, "alive",
"disposition_to_player", "affinity_to_player"}; the NPC ID is the path key, never a field. Write each entity field
at most once per proposal: put a complete definition in its create and do not also update the same entity in the
same proposal.
6) Exits are objects {"target_region_id", "entry_coords": {"x","y"}, "target_spawn": {"x","y"}} (optional locked,
lock_item_id, unlock_condition); the target region must already exist or be created in the same proposal.
7) Consistency: a flag set in runtime_adjustments has that value, not null, so conditions on it must compare against
the initialised value. Every item a required objective needs must be obtainable from content the player can reach
(an encounter loot_table, a give_item effect or a quest reward); an item named only in the objective cannot be
obtained. The player reaches regions only through exits from the current region; content in unreachable regions
cannot be played. A quest whose objectives are all optional completes as soon as it is accepted.
8) Scope of checks: each proposal is validated on its own candidate world; later checkpoints are never assumed
(they may not happen). The engine already tracks the four-orb goal and declares victory itself, so no quest is needed
to track it. A required quest may depend only on items, flags and regions this candidate makes obtainable or
reachable. Committed quests cannot be modified later; a new quest can be created by a later proposal.
```

估计增加约 250 输入 tokens（P1–P7），P8 再增加约 80 tokens（每次调用合计约 +4.5 %，以 1.2 开场 7,327 tokens 计）。

## 4. 影响与代价

- **可比性。** 1.3 是新版本。现有 IMP-702 真实运行（含已接受的通关局）都是 1.2，不与 1.3 的结果合并统计。IMP-701 仍为 1.1，不受影响。
- **公平性。** 文字放在共享语义段，G4 也使用同一版本；不得只给某一架构。
- **效果未知。** 能否降低开场失败只能通过真实调用评估。按 RD-022 不做以通关为目标的反复试错，评估应纳入 Pilot 方案（DEC-U10），并需要研究人员授权。
- **不能解决停滞。** Prompt 只能降低开场失败率。开场失败后无路可走的问题（U-40）仍需单独决定。

## 5. 待研究人员决定

1. 是否采用 1.3，以及采用哪些条目（P1–P8 可单独取舍；第二轮建议至少 P8 + P1 + P3）。
2. 1.3 是否作为 IMP-801 共享基线（替代 1.2），及其评估方式与预算。
3. U-40 的处理（作为停滞结果记录，或允许玩家在圣殿内再次触发开场检查点）。

## 实施结果（2026-12-06）

RD-023 已在 G1 采用 P1、P3、P8 与单次写入规则。共享语义从权威模型导出 NPC 状态和出口结构。新版 `G1ProposalV1_3` 提供定向区域连接和 NPC 定义加状态的类型化操作，生成后编译为同一 Shared Validator 的 B0。版本 1.2 的归档用原契约回放。自动化已核验类型化转换与离线主菜单流程，真实模型行为及正式实验配置仍待独立评估。参见实施报告第 18 节。
