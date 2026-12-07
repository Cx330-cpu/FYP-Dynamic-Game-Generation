# IMP-702 人工输出对照报告（Human Output Control）

- 日期：2026-12-05（同日反馈轮增补 §7）；决策：RD-007（Decision G）、RD-008、RD-015、RD-019、RD-020
- 真实 LLM API 调用：0
- 定位：工程正向 / 负向对照。人工或回放响应不是 RQ1/RQ2 的模型基线，不计入 G1 或 RQ2 成功（A1/A2 结果文件 `counts_as_llm_success=false`、`counts_as_rq2=false`）。

## 1. 注入位置与链路

注入点是模型响应边界：`ReplayModelClient`（`backend/app/services/g1_replay.py`）作为 `SingleAgentBaseline` 的模型客户端，用脚本返回“模型原文”。之后的处理与真实模型完全相同：

原文 → 严格 JSON 解析 → BaselineProposal 契约 → B0 → Shared Validator（`unknown_policy=reject`）→ `/v1/world/update` 作业 → Godot 轮询 → CAS → staging → AtomicPatchApplier 原子提交 → S2 哈希复核。

- 启用：`FYP_G1_MODE=replay`、`FYP_G1_REPLAY_SCRIPT=<script.json>`；记账为 `MOCK_MODEL_CALL`，上游调用 0。
- 来源标签写入后端审计 `generation_source`：`ARCHIVED_MODEL_OUTPUT`、`HUMAN_CORRECTED_MODEL_OUTPUT`、`HUMAN_AUTHORED_CONTROL`（mock 书记员为 `MOCK_PLAYTEST_OUTPUT`，真实模型为 `REAL_MODEL_OUTPUT`）。
- 脚本步骤按顺序消费；`when`（动作类型、目标、区域、状态哈希、版本）不匹配时返回合法 `no_update` 且不前进；`require`（物品、任务、遭遇、flag、实体）不满足时记录 `REPLAY_PRECONDITION_MISMATCH`。脚本从不根据意外状态改写内容。原文以 `expected_sha256` 固定，加载时校验。
- 没有在 Godot 侧预载内容，没有直接 apply envelope，没有隐藏修复或重试。

## 2. Experiment A1 — Archived Original Model Output（旧环境）

- 环境：`legacy_arcane_v1`，场景 `imp701_quest_demo.tscn`，Prompt v1.2，PRO 诊断限制（与 R5 相同）。
- 输入：R5 审计 `model_call.raw_text` 原文（JSON 指针读取，审计文件只读，记录 sha256）。
- 绑定：重建的 S1 上下文与 R5 记录上下文一致（除 request_id），状态哈希 `sha256:c372a0f0…b730`（R02）。
- 结果：`REJECTED_KEEP_S1`，冲突 `QUEST_FEASIBILITY_UNMODELLED`，与 R5 原审计一致；S1 版本与哈希不变；拒绝后玩家继续在 S1 上游戏，无隐藏剧情、无重试（A1-1–A1-3，7/7）。
- 证据：`fyp/results/phase7/imp702/human-control-legacy/a1-archived/`

## 3. Experiment A2 — Human-corrected Model Output（旧环境）

- 输入：R5 解析结果加上 IMP-701 功能诊断中记录的两处人工修改（`human_edit_diff.json`），等于 `corrected_bundle.json` 的 `generation_intent`、`operations`、`runtime_adjustments`（`fixtures/r5_corrected/derivation.json` 记录全部来源哈希）。标签 `HUMAN_CORRECTED_MODEL_OUTPUT`。
- 结果：同一 S1 上通过 Validator 并提交为 S2（版本 7）；S2 内容与 IMP-701 离线反事实 S2 一致（`sha256:d62aa171…626b`）；钥匙经真实对话选择获得；新增火钥任务被接受并完成；药草任务保持完成，奖励保留（A2-1–A2-6，10/10）。
- 证据：`fyp/results/phase7/imp702/human-control-legacy/a2-corrected/`

**A1 + A2 的有限结论：** R5 的失败可在不变的链路中确定地复现；针对诊断指出的问题做最小人工修改后，同一链路能形成真实 S2 并支持玩家交互。这说明 R5 失败与候选内容有关，而不是运行时无法执行该类更新；但人工修改不是模型能力，也不是 RQ2 修复结果。功能诊断本身的局限（U-21、U-22、U-23）依然存在：`UNKNOWN` 不等于不可玩。

## 4. Experiment B1 — Human-authored Full Adventure（正式环境）

- 环境：`goal_world_v1`，主场景，Prompt v1.2（仅影响记录的输入规模），默认限制。
- 作者：编码代理按 IMP-702 任务说明编写（`fyp/tests/imp702/author_fixtures.py`，每个文件含 `author_note`）。这是工程正向对照，引用为研究者设计内容前需审核（U-31）。
- 四个响应（全部经正式链路验证并提交）：

| 步骤 | 触发检查点 | 新内容 | 宝珠 |
|---|---|---|---|
| b1_ash_wastes | 开场完成 | 圣殿东门 → 灰烬荒原；守望者塞拉；灰烬遭遇（掉落火之宝珠） | 火：击败遭遇后拾取（`item_pickup`） |
| b2_tide_caves | 拾取火之宝珠 | 圣殿西门 → 潮汐洞窟；渔夫洛恩；必做任务“平息潮汐”（奖励水之宝珠）；更新塞拉对话 | 水：任务完成奖励（`quest_completed`） |
| b3_wind_highland | 完成潮汐任务 | 潮汐洞窟 → 风语高地；风之隐士伊芙；持有水之宝珠才可选择的对话 | 风：对话选择效果（`dialogue_choice`） |
| b4_earth_awakening | 与隐士对话 | 风语高地新遭遇；世界事件“大地苏醒”（遭遇击败触发） | 土：世界事件效果（`enemy_defeated`） |

- 运行（Godot 探针，B00–B15，16/16）：10 个检查点中 4 次 VALIDATED_UPDATE、6 次合法 no_update；3 个生成区域、6 个出口（均可返回）；回访潮汐洞窟时敌人仍为击败、任务仍为完成、NPC 保留；3/4 时无胜利；第四颗宝珠后一次 `goal_completed`，胜利界面显示顺序与最终状态（v28，`sha256:6cb94fc7…ed95`，游戏时间 92.58 s）。
- 编写过程中的一次失败：第一版 b3 在第二个响应中引用了前一响应的临时 ID，被同一链路以 `UNRESOLVED_TEMP_ID` 拒绝（S1 保持），说明人工内容也不享有特殊权限；保留于 `fyp/results/phase7/imp702/full-adventure-authoring-attempts/attempt-01/`。
- 证据：`fyp/results/phase7/imp702/human-control-full-adventure/`、`dynamic-regions/region_topology.json`、`continuous-generation/budget_measurement.json`

## 5. 宝珠完整性对照（正式环境，人工对照脚本）

`fixtures/orb_objective`（`HUMAN_AUTHORED_CONTROL`）：试炼 NPC 的真实对话选择发放宝珠（顺序火、风、水、土），后续检查点依次尝试伪造进度：写背包（`PROTECTED_PATH_WRITE`）、写胜利 flag（`ENGINE_RESERVED_FLAG_WRITE`）、世界事件效果写胜利 flag（`ENGINE_RESERVED_FLAG_EFFECT`）、把火之宝珠改为可堆叠（`IMMUTABLE_ENTITY_MODIFIED`）、停用土之宝珠（`REFERENCE_TO_UNAVAILABLE_ENTITY`）。全部 REJECTED_KEEP_S1；重复宝珠被拒；对话宣告胜利无效（OC00–OC15，16/16）。后两类拒绝依赖当时的引用状态（U-25）。

## 6. 结论边界

可以支持：在受测条件下，运行时架构能够执行合法的增量游戏内容更新，并支持一局目标导向的完整冒险直至引擎判胜。

不能支持：
- 当前单智能体生成过程能在无人干预时可靠地产生有效、可玩的更新（IMP-701 未出现未经人工修正的真实候选完整提交）。
- 所有 IMP-701 失败都是模型问题，或底层架构没有缺陷（U-21、U-22、U-23、U-25、U-27 均为系统侧已知局限）。
- 任意动态内容都能正确运行（B1 只覆盖一条路线与当前 EngineCapabilities 的一部分；无独立拾取物/宝箱，U-28）。
- 人类玩家能顺利完成这条冒险（Gate G 时未人工试玩，U-32；反馈轮中研究人员通关一次，见 §7，但一名开发研究者的一次通关不代表一般玩家）。
- Multi-Agent 更优，或 RQ1/RQ2 实验已完成。

## 7. 研究人员人工试玩反馈（2026-12-05，零真实 API）

人工试玩与自动化探针分开记录。分析：`fyp/results/phase7/imp702/manual-playtest/analysis/manual_playtest_analysis.json`；完整核查表见 `IMP-702_Implementation_Report.md` §13.1–§13.3。

**B1（正式环境，键盘游玩）**：研究人员确认可正常游玩完成、有生成的后续内容、已通关，体验粗糙但动态冒险可运行。会话证据：`goal_world_v1`；9 个检查点中 4 次 VALIDATED_UPDATE（v2、v7、v16、v21）、5 次合法 no_update；三个生成区域均被进入，未访问任何旧关卡；火（掉落拾取）、水（任务奖励）、风（对话选择）、土（战斗后世界事件）；goal_completed 于 4/4（v25），距新游戏开始 90.9 s；全部审计 `MOCK_MODEL_CALL` / `HUMAN_AUTHORED_CONTROL`，真实调用 0。胜利界面内容未报告；死亡复活与新游戏重置未试。MP 逐项：PARTIAL 8、NOT EXECUTED 4，无一项仅凭“已通关”记 PASS。

**r5-corrected（旧环境，键盘游玩）**：HUD 显示的「MOCK_MODEL_CALL 已提交 S2 v7」属实（两次会话均 COMMITTED、S2 哈希校验通过）。研究人员未能找到后续任务入口；证据显示：会话 1 已接受「火焰之匙」并经艾琳的「我去取钥匙。」获得钥匙（目标完成），未提交；会话 2 在新任务节点选择了「以后再说。」。未发现运行时缺陷：任务只能经艾琳入口节点的注入选项接受，钥匙来自她的对话选项而不是火焰之境，完成方式为再次对话选择「提交任务：火焰之匙」。困难来自引导缺口：继承自 R5 候选的叙事与机制不符（文本称钥匙在火焰之境）、原序章东出口单向（离开后无法回到艾琳）、IMP-701 演示在 S2 后无 HUD 引导、取钥匙选项可重复（U-33）。A2 自动化探针直接选择对话选项，因此掩盖了可发现性问题，但没有掩盖运行时缺陷。精确步骤见试玩指南 §4.1；最小修正范围（S2 后通用 HUD 提示，只改 `Scenes/Debug/imp701_quest_demo.gd`，不改候选与证据）待研究人员决定，本轮未实施。原始 R5 候选、人工修正候选与历史证据均未修改。

**解释（RD-020）**：B1 是新四宝珠正式环境的完整工程可行性验证；r5-corrected 是旧环境中真实模型输出的人工修正对照。两者不构成严格控制的同环境实验。B1 有真实人工通关反馈；r5-corrected 有观察到的 S2 提交，后续交互待人工确认。

**规则集 IMP-702.1 对 §5 的影响**：宝珠定义保护不再依赖引用状态：任何 S1 宝珠的修改或删除均为 `OBJECTIVE_ITEM_DEFINITION_IMMUTABLE`（RD-015、U-25）。Gate G 的 §5 结果保留为历史记录；反馈轮重跑中 OC07、OC09 由新规则拒绝（`fyp/results/phase7/imp702/rerun-20261205-feedback-2/orb-objective/`）。

**下一步对照（RD-019，待授权）**：在 goal_world_v1 中以同一圣殿、目标、初始状态、EngineCapabilities、Full WorldContext、契约、Shared Validator、CheckpointPolicy、Applier 与运行时，比较开发者整理的脚本对照（B1）与真实 Single-Agent 多轮生成。B1 的预编写剧情不提供给模型。配置、预算与启动方式见实施报告 §13.6；本轮未调用真实 API。

## 8. 与首次真实 Single-Agent 通关的对照（2026-12-05，RD-022，零真实 API）

研究人员在实流程轮中亲自游玩真实会话 `real-20261205T120925Z` 并通关。全部提交内容为 `REAL_MODEL_OUTPUT`，未经人工修正。本节只做描述性对照；完整对照表见 `IMP-702_First_Real_Single_Agent_Victory_Report.md` §9。

B1 是开发者整理的脚本对照（由编码代理编写，U-31），不是独立的人工编写模型基准。两局内容、玩家行为和部分预算配置都不同，因此不构成正式受控的模型性能实验。

| 维度 | B1 | 真实 Single-Agent |
|---|---|---|
| 来源 | HUMAN_AUTHORED_CONTROL，真实调用 0 | REAL_MODEL_OUTPUT，16 次上游发送 |
| 生成区域 | 3 | 5（全部来自开场一次响应） |
| 检查点结果 | 4 提交、5 无更新 | 7 提交、3 无更新、2 拒绝、1 无效输出、3 取消、2 次 422 |
| 宝珠机制 | 4 种（人为设计） | 1 种（守护者掉落拾取） |
| 通关 | v25，90.9 s | v34，179.7 s |

§6 的边界据此更新如下：
- “IMP-701 未出现未经人工修正的真实候选完整提交”仍是 IMP-701 的历史事实，不改写。
- 新环境中，未经人工修正的真实提交和一局可通关冒险已出现。
- 仍不能支持“单智能体能可靠地生成”：只有一局，且有拒绝、无效输出和取消。
- 也不能支持“Multi-Agent 更优”。
