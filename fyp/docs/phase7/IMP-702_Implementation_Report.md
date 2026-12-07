# IMP-702 实施报告：目标导向动态游戏环境、人工输出对照与文档同步

- 日期：2026-12-05（Gate A–G）
- 分支 / HEAD：`development` / `795204c`（工作树含研究人员未提交的 IMP-701 修改；本任务未 reset、clean、暂存、提交或推送）
- 真实 LLM API 调用：0
- 任务说明：`IMP-702_Coding_Agent_Prompt.md`；Gate A 审计：`IMP-702_Gate_A_Audit.md`；验收：`IMP-702_Acceptance_Matrix.md`

## 1. 完成状态

**IMP-702：PARTIAL — 自动化验收完成，待研究者审核与人工试玩。**

正式游戏现在只有固定的序章圣殿与固定的四宝珠终点；后续地图、NPC、任务、剧情与宝珠获取全部经正式生成链路动态创建；胜利由引擎依据已提交背包判定。七个 Godot 探针（90/90 检查）在真实引擎中验证了这些行为，包括一局由人工对照响应驱动、经三个生成区域、四次有效更新、四种获取机制直至引擎判胜的完整冒险（B1）。验收矩阵 AC-01..AC-42：PASS 37、PARTIAL 5、FAIL 0；人工试玩 MP-01..MP-12 NOT EXECUTED。

不能据此得出的结论：真实模型能在该环境中产生可玩更新（未运行真实模型）；完整冒险对人类玩家可玩（未人工试玩）；B1 内容代表研究者设计（由编码代理编写，U-31）。

**反馈轮更新（同日，见 §13）**：研究人员以键盘人工通关 B1（零真实 API），验收矩阵改为 PASS 40、PARTIAL 2（AC-04、AC-27）；MP-01..MP-12 逐项记录为 PARTIAL 8、NOT EXECUTED 4（无一项仅凭“已通关”记 PASS）。r5-corrected 的 S2 v7 确已提交，后续任务可经键盘完成，但缺少引导（U-33）。规则集 IMP-702.1（宝珠定义不可变）与多轮 Adventure Session 已实施并验证（无真实调用）；正式四宝珠 Single-Agent 测试的配置、预算与启动方式已准备，等待研究人员授权。IMP-702 仍为 PARTIAL。上段“未人工试玩”一句保留为 Gate G 时的历史表述。

## 2. 代码修改清单

### 2.1 新增（运行时）

| 文件 | 职责 |
|---|---|
| `Scripts/World/world_profiles.gd` | 环境 profile 表（`goal_world_v1` 默认、`legacy_arcane_v1` 历史）与解析顺序：`--fyp-world=` > `FYP_WORLD_PROFILE` > 项目设置 > 默认 |
| `Scripts/World/goal_objective.gd` | 宝珠进度（已提交背包派生）、获得因果记录 `__goal__orb__<id>`、开场 `__goal__opening_done`、一次性 `goal_completed` 与 `__goal__victory`、胜利界面切换、游戏时间累计 |
| `Scripts/World/checkpoint_policy.gd` | 何时生成（RD-016）：触发资格、按版本去重、并发 1、合并、对话/切换延后、过期重排、失败不重试、推进状态启发式、F9 开发热键（默认关闭） |
| `Scripts/World/session_telemetry.gd` | 会话 JSONL（`user://imp702_sessions/` 或 `FYP_TELEMETRY_DIR`） |
| `Scenes/Levels/sanctuary_start.tscn`、`Scripts/sanctuary_opening.gd`、`Dialogues/sanctuary_opening.dialogue` | 固定初始世界：序章地图复制，删除 LevelExit；开场只说明四宝珠目标 |
| `Scenes/UI/victory_screen.tscn`、`Scripts/UI/victory_screen.gd` | 胜利界面（收集顺序与方式、游玩时长、生成次数、最终状态哈希） |
| `backend/app/services/g1_replay.py` | Human Output Control：`ReplayScript`、`replay_responder`、`ReplayModelClient`（`MockProvider` 上的脚本响应，记账 `MOCK_MODEL_CALL`） |

### 2.2 修改（运行时）

| 文件 | 修改 |
|---|---|
| `Scripts/World/world_catalog.gd`、`world_registry.gd` | 按 profile 构建区域表与配置；`select_profile`、`start_new_game`、`start_scene`、`note_respawn`；起始装备（RD-017） |
| `Scripts/Runtime/content_runtime.gd` | 区域表改为实例引用；挂载 GoalObjective 与 CheckpointPolicy |
| `Scripts/Runtime/region_builder.gd` | 地块参考场景改为 `sanctuary_start.tscn`（与原序章相同地块；IMP-501 动态区域 27/27、A2 S2 内容一致） |
| `Scripts/Runtime/dynamic_pickup.gd` | 四颗宝珠使用各自贴图（仅表现） |
| `Scripts/UI/player_hud.gd` | 正式环境显示四个宝珠槽（未获得者暗显）与“宝珠 n/4” |
| `Scripts/Entities/Characters/Player/player.gd` | 正式环境死亡后圣殿复活（RD-018）；legacy 保持回主菜单 |
| `Scripts/main_menu.gd`、`Scenes/main_menu.tscn` | 起始场景改为 profile 提供的字符串路径，主菜单不再持有序章 PackedScene |
| `Scripts/World/generated_checkpoint.gd` | 记录后端返回的描述性 `generation_source`（不参与接受判断） |
| `backend/app/services/single_agent.py` | `FYP_G1_MODE=replay`、`FYP_G1_REPLAY_SCRIPT`、`replay_limits`（`FYP_G1_REPLAY_LIMITS`） |
| `backend/app/api/world_update.py` | replay 模式；作业响应增加 `generation_source`（完成后填写；取消为 null） |
| `Scenes/Debug/imp501_demo.gd`、`imp701_demo.gd`、`imp701_quest_demo.gd`、`fyp/tests/imp401/run_imp401.py`、`fyp/tests/original_game/run_tests.py` | 显式固定 `legacy_arcane_v1` |
| `project.godot` | Godot 导入自动把新对话加入 POT 列表（编辑器行为） |

### 2.3 未修改（经核对）

（Gate G 时的核对结果；反馈轮对 Validator、后端作业与 CheckpointPolicy 的修改见 §13.8。）

契约 v1.2.1（`backend/app/core/version.py`、`backend/app/contracts/*`）；Shared Validator 及全部规则文件；`unknown_policy=reject`；`AtomicPatchApplier`、`EffectExecutor`、`ConditionExecutor`；`backend/app/llm/prompts.py` 与 PROMPT v1/v1.1/v1.2 定义（默认仍 v1.1）；实模式守卫 `one_shot`、`max_calls=1`、`FYP_G1_SINGLE_CHECKPOINT`、`REAL_LIMITS`；原关卡场景与对象 ID；冻结 `docs/Task_3.*`；`fyp/results/**` 历史证据（495 个文件哈希不变）；fixture 17。

### 2.4 测试与工具

`fyp/tests/imp702/`：`run_imp702.py`（7 个探针）、`probes/*.gd`、`author_fixtures.py`（`--check`）、`build_replay_fixtures.py`、`measure_budget.py`、`start_playtest.zsh`、`evidence_hashes.py`、`append_handoff.py`、`audit_orb_integrity.py`、`register_gate_{a,g}_*.py`、`export_acceptance.py`；`backend/tests/test_imp702_replay.py`（10）、`test_decision_register.py`、`test_issue_register.py`（范围扩至 U-32 并新增 IMP-702 状态测试）；`backend/scripts/render_decision_register.py`（新增可选 `implementation_note` 字段）。

## 3. 复用组件

WorldRegistry 事务、哈希与历史；ContentRuntime、RegionBuilder、DynamicExit、DynamicPickup；EffectExecutor、ConditionExecutor、AtomicPatchApplier；GeneratedCheckpoint、CheckpointClient；`/v1/world/update`、SingleAgentBaseline、B0、Shared Validator；MockProvider；IMP-701 的 R5 证据与反事实 S2（只读）。均未改变语义（复用矩阵见 Gate A 审计 §7）。

## 4. 原始关卡的隔离

| 关卡 | 处理 |
|---|---|
| 序章圣殿 `prologue_start.tscn` | 保留文件；正式环境由 `sanctuary_start.tscn` 替代 |
| 火焰之境、水流之境、终焉之地、尾声 | 保留文件；正式环境不引用、不加载、不注册、不导出 |

没有删除任何关卡文件。`legacy_arcane_v1` 完整复现原五区域、原配置与原死亡行为（LI00–LI11）。正式探针全程检查四个原关卡均未进入资源缓存（IW03、IW17）。

## 5. 四宝珠目标

- 固定 ID：`item_orb_fire/water/wind/earth`（Catalog 静态物品）。进度 = 已提交背包中不同宝珠数。
- 每次获得由真实运行时执行，同一事务写入 `__goal__orb__<id> = "v<版本>:<观测>:<动作>:<目标>"`；胜利结果列出顺序、动作与观测 ID。
- 生成候选不能写背包、保留 flag 或胜利状态（既有规则）；重复宝珠被拒且不计数；已获宝珠不可移除。
- 4/4 时一次 `goal_completed` 提交，之后不再生成；文字宣告、伪造写入均不能获胜；3/4 不能获胜。
- 宝珠定义的验证层保护仍依赖引用状态（U-25），规则提案未实施。

## 6. 动态冒险与连续生成

CheckpointPolicy 在每次已提交的有意义动作后决定是否发起一次生成；生成内容完全由生成方根据 Full WorldContext 与最新 PlayerObservation 决定，检查点不路由。B1 一局 10 个检查点：4 次 VALIDATED_UPDATE、6 次合法 no_update（脚本下一步的 `when` 未匹配）。生成区域：灰烬荒原、潮汐洞窟、风语高地；连接：圣殿↔灰烬、圣殿↔潮汐、潮汐↔风语（`fyp/results/phase7/imp702/dynamic-regions/region_topology.json`）。

## 7. 测试结果

| 套件 | 结果 | 证据 |
|---|---|---|
| IMP-702 Godot 探针 | 7 个 COMPLETED；检查 90/90；Python 复验 22/22；上游调用 0 | `fyp/results/phase7/imp702/runtime-tests/summary.json` |
| initial_world | 18/18 | `initial-world/` |
| legacy_isolation | 12/12（1 条脚本错误：探针在原序章强制伤害时原相机无 shake 插件，`player.gd:59` 原代码；正常游戏中序章不受伤） | `legacy-isolation/` |
| orb_objective | 16/16（顺序火、风、水、土） | `orb-objective/` |
| checkpoint_policy | 11/11 | `continuous-generation/` |
| A1 / A2 | 7/7、10/10 | `human-control-legacy/` |
| B1 | 16/16；胜利 v28，`sha256:6cb94fc7…ed95`，游戏时间 92.58 s | `human-control-full-adventure/` |
| pytest | 3.13.18：703 passed；3.14.9：703 passed | `regression/pytest_venv*.txt` |
| 原游戏（legacy） | 57 PASS / 3 FAIL / 0 ERROR；与基线逐项比较仅 `shutdown_leak` FAIL→PASS，其余 3 项为既有失败 | `regression/original_game/` |
| IMP-401 | 退出 0；`capabilities_truthful`、`registry_mirrors_reloaded_scene` 为 IMP-501 起的既有失败（IMP-701 已在 `795204c` 复现） | `regression/imp401/` |
| IMP-501 | 132/132；能力准入 33/33 | `regression/imp501/` |
| IMP-701 | coin 8/8 案例；quest_milestone PASS | `regression/imp701*/` |

B1 的最终状态哈希随运行变化（两次运行分别为 `sha256:f086a942…` 与 `sha256:6cb94fc7…`）：探针按帧推进战斗，生命值与位置等运行时数值在运行间可能不同；判定只依赖检查项，不依赖固定哈希。

## 8. 预算（离线测量，无真实调用）

`fyp/results/phase7/imp702/continuous-generation/budget_measurement.json`：B1 估算输入 25,954 → 36,573 tokens（10 个检查点，4 次有效更新），达 40,000 真实上限的 0.914；每次有效更新约 +3,528 tokens，余量 3,427，不足以再容纳一次同等更新；Prompt 固定开销 20,737 字符；`recent_events` 由 1 增至 19（无上限）。对照：R5 legacy 39,060（0.977）；正式初始世界 25,411。结论：Full WorldContext 不截断的前提下，真实模型的完整四宝珠冒险会超出当前单次输入上限（U-27），需要研究者决定上下文管理或预算口径。本任务未改变任何预算。

## 9. IMP-801 就绪评估

| 条件 | 状态 |
|---|---|
| 统一环境、检查点、WorldContext、Validator、Applier、胜利规则 | 就绪（自动化验证） |
| G4 接入点 | `jobs_for` 的生成器工厂；G4 不需要新的环境接口（Architecture Delta §6） |
| 目标信息公平 | `meta.macro_goal` 与完整世界对所有架构相同；B1 路线未写入任何 Prompt |
| 运行时能力证据 | Human Control 证明合法增量更新可完成完整冒险（受测条件下） |
| 研究者审核 IMP-702 | 待定 |
| 人工试玩 | NOT EXECUTED（U-32） |
| 宝珠完整性规则 | 提案待审（U-25） |
| 真实全流程预算 | 未决（U-27、U-29）：只影响真实全流程运行，不阻塞 IMP-801 的 mock/replay 开发 |
| DEC-U10（正式模型） | Open |

判断：IMP-801 的工程前提已具备，可在研究者审核本矩阵并对 U-32（试玩或接受自动化证据）作出决定后开始；U-25、U-27、U-29 需在任何真实全流程运行前决定。

## 10. 当前阻塞项与未关闭风险

- 阻塞 IMP-801 开始：研究者审核（验收矩阵、U-31、U-32）。
- 阻塞真实完整冒险：U-27 输入增长、U-29 逐会话预算、DEC-U10。
- 阻塞参与者研究：U-30 时长与伦理范围、MI-025。
- 研究风险：U-21、U-22（功能诊断）、U-23（非堆叠重复奖励）、U-25（宝珠定义）、U-28（无独立拾取物/宝箱）、U-15/U-16/U-18/U-19/U-20（既有）。
- IMP-701 仍为 PARTIAL — Accepted for progression：未经人工修正的真实候选尚无成功提交并试玩的证据。

## 11. 过程中的失败与修正（均已保留）

- B1 第一次编写：b3 在第二个响应中引用了前一响应的临时 ID `$tmp_tide`，同一链路以 `UNRESOLVED_TEMP_ID` 拒绝；改用永久 ID `region_gen_tide`。原尝试保留在 `fyp/results/phase7/imp702/full-adventure-authoring-attempts/attempt-01/`。
- 增加 `generation_source` 后 `test_imp701::test_cancel_before_completion` 失败一次（取消响应与后续轮询的来源字段不一致）；改为作业完成后才填写来源。
- 回归首轮：原游戏、IMP-401、IMP-501 runner 使用了不存在的默认 Godot 路径，未执行任何测试即退出；以 `--godot` 重跑（`regression/logs/chain.log`）。
- 探针开发中的 GDScript 类型错误、键名错误、等待条件过早等均在探针层修正，见 Handoff Gate G 追加段。
- 宝珠探针顺序在 Gate G 改为火、风、水、土（原与 B1 相同），以便以两个不同顺序验证 AC-09。

## 12. 人工试玩入口

`fyp/tests/imp702/start_playtest.zsh {r5-archived|r5-corrected|b1} [--port N] [--dev-hotkey] [--check]`。零真实调用（清除 `FYP_LLM_API_KEY`，`FYP_LLM_REAL_CALLS=0`，replay 模式）；每次运行独立证据目录 `fyp/results/phase7/imp702/manual-playtest/<mode>-<UTC>/`。完整路线、按键与检查表见 `IMP-702_Manual_Playtest_Guide.md`。状态：NOT EXECUTED（Gate G）；反馈轮结果见 §13。

## 13. 研究人员人工试玩反馈轮（2026-12-05）

本轮零真实 API 调用；未实施 IMP-801；未创建 commit、push 或暂存。Gate A–G 的证据与结果全部保留；新结果写入新目录。分析脚本 `fyp/tests/imp702/analyse_manual_playtest.py` 只读会话目录，并把 IMP-701 演示写在 Godot `user://` 中的交互日志复制（附 SHA-256）到 `fyp/results/phase7/imp702/manual-playtest/analysis/quest-logs/`；结论汇总在 `manual-playtest/analysis/manual_playtest_analysis.json`。

### 13.1 B1：研究人员键盘试玩（与自动化传送探针分开）

研究人员反馈：能以正常人工游玩完成冒险；确有生成的后续剧情；已通关；体验粗糙但动态冒险可运行。会话 `manual-playtest/b1-20261205T063251Z/` 的证据：

| 核查项 | 结果 |
|---|---|
| 环境 profile | `goal_world_v1`（replay 模式，F9 热键关闭） |
| 生成检查点 | 11 次符合条件、7 次延后、9 次生成：v2 开场完成、v4 首次进入灰烬荒原、v6 击败敌人、v7 获得火之宝珠、v12 首次进入潮汐洞窟、v15 击败敌人与任务状态、v16 获得水之宝珠、v20 首次进入风语高地、v21 获得风之宝珠 |
| 有效更新 | 4 次 VALIDATED_UPDATE（v2、v7、v16、v21），5 次合法 no_update |
| 动态区域 | 生成 3 个：`region_gen_ash`、`region_gen_tide`、`region_gen_wind` |
| 玩家区域访问 | 灰烬荒原（首访 v4、回访 v10）、圣殿（v9、v11、v18）、潮汐洞窟（首访 v12、回访 v19）、风语高地（首访 v20） |
| 宝珠获得方式 | 火：遭遇掉落拾取（v7）；水：完成「平息潮汐」任务奖励（v16）；风：与风之隐士的对话选择（v21）；土：击败山顶石灵后的世界事件（v24） |
| 最终宝珠进度 | 4/4 |
| goal_completed | 已记录（v25） |
| 胜利界面 | 遥测不记录界面显示；按代码路径在 goal_completed 后出现，由研究人员“已通关”确认；界面内容未报告 |
| 旧固定关卡 | 未使用：访问区域只有圣殿与三个生成区域 |
| 真实 API | 0：9 份后端审计全部 `MOCK_MODEL_CALL`、标签 `HUMAN_AUTHORED_CONTROL`；启动器清除了 API Key |
| 实际游玩时间 | 新游戏开始至 goal_completed 90.9 s（遥测 `t_ms` 为墙钟时间）；含主菜单的窗口时间上限约 2 分 42 秒（下一次启动的时间差）；无死亡、无重置 |

结论：B1 在正式四宝珠环境中经人工键盘游玩完整通关，这是该环境工程可行性的完整验证。它不证明 B1 内容质量或研究者作者身份（U-31），也不证明真实模型能产生可玩冒险。MP 逐项结果见验收矩阵与试玩指南 §5。

### 13.2 r5-corrected：只读证据分析

两次会话（`063533Z` 与 `063907Z`）都在提交药草委托后提交了 S2 v7。

| # | 问题 | 结论 |
|---|---|---|
| 1 | 是否使用 legacy_arcane_v1 | 是；场景 `imp701_quest_demo.tscn`，`FYP_G1_SINGLE_CHECKPOINT=1` |
| 2 | 保留原关卡是否属预期 | 是：该模式复现 R5 所在的旧环境与同一 S1，原序章、原单向出口与原关卡链按设计保留 |
| 3 | S2 v7 是否真实提交 | 是：两次会话均 `status=COMMITTED`、`s2_hash_verified=true`、base v6 → v7；更新 `npc_gen_warden`、`dialogue_gen_warden_talk`，创建 `quest_gen_fire_key_quest` |
| 4 | 火钥任务状态 | 会话 1：已接受，目标 `retrieve_key` 已完成，状态 in_progress（未提交）；会话 2：未接受 |
| 5 | 艾琳当前对话 | 入口节点 `quest_done`「是你啊。药草已经送到……」：选项「还有其他需要帮忙的事吗？」→ `new_quest`、「那我先走了。」，运行时注入「接受任务：火焰之匙」/「提交任务：火焰之匙」与「离开」；`new_quest` 节点：「我去取钥匙。」（设置 `fire_key_quest_offered`、给予 `item_key`，可重复）、「以后再说。」 |
| 6 | 如何接受新任务 | 只能经入口节点的注入选项「接受任务：火焰之匙」（候选中名为 `accept_fire_key_quest` 的选项只给钥匙，不接受任务） |
| 7 | 钥匙实际来源 | 艾琳对话选项「我去取钥匙。」，不是火焰之境 |
| 8 | 正常键盘能否到达 | 能：会话 1 以键盘接受任务并获得钥匙 |
| 9 | 能否正常完成 | 能：持钥匙（目标已锁存）后再与艾琳对话，选「提交任务：火焰之匙」，奖励 5 金币；会话中尚未执行这一步 |
| 10 | 探针是否掩盖可玩性问题 | 是，掩盖的是引导与可发现性问题：A2 探针直接选择对话选项，不经过玩家阅读与寻找；未掩盖运行时缺陷 |
| 11 | 是否有真实运行时缺陷 | 未发现：提交、注入、背包、目标锁存与提交路径均按代码执行 |
| 12 | 是否只是引导缺口 | 主要是：(a) 继承自 R5 候选的叙事/机制不符（任务文本称钥匙在火焰之境，实际由对话给出）；(b) 原序章东出口单向，离开后无法回到艾琳；(c) IMP-701 演示在 S2 后无 HUD 引导；(d) 「我去取钥匙。」可重复 |

准确手动步骤（写入试玩指南 §4.1）：开始游戏 → 读完序章开场 → 在 (4,2) 与艾琳对话选「接受任务：药草委托」→ 到 (2,2) 与米拉对话选「守林人需要一株月光草。」→ 回到艾琳并站在 (3,2) 选「提交任务：药草委托」（触发唯一检查点，HUD 显示 S2 v7）→ 再与艾琳对话选「接受任务：火焰之匙」→ 再对话选「还有其他需要帮忙的事吗？」→「我去取钥匙。」（获得钥匙，目标完成）→ 再对话选「提交任务：火焰之匙」（+5 金币）。后两步顺序可互换。提交前不要走序章原出口。

最小修正范围（未实施，等待研究人员决定，U-33）：只在 `Scenes/Debug/imp701_quest_demo.gd` 增加一条可选的通用 S2 后 HUD 提示（依据已提交 S2 的变更列表，例如“已更新：守林人艾琳；新任务：火焰之匙——与相关 NPC 对话”），不修改 R5 原始候选、人工修正候选、回放脚本或任何历史证据，不改变运行时规则。本轮按要求只以文档（精确步骤）处理。

### 13.3 B1 与 r5-corrected 的解释（RD-020）

B1 是新四宝珠正式环境的完整工程可行性验证；r5-corrected 是旧环境中真实模型输出的人工修正对照。两者环境、内容来源与证据类型不同，不构成严格控制的同环境实验。B1 有真实的人工通关反馈；r5-corrected 有观察到的 S2 提交，后续交互仍待人工确认（MP-03 PARTIAL）。

### 13.4 Objective Integrity Rule：规则集 IMP-702.1（RD-015、U-25）

依研究人员“完成之前已经要求的 Objective Integrity Rule”的指示，按 `IMP-702_Objective_Integrity_Rule_Proposal.md` §2 实施：

- `backend/app/services/validation_rules.py::check_objective_items`：S1 中 `item_type=relic` 且 `archetype_prefab=orb` 的物品为目标物品；候选对其任何字段的修改或删除产生 BLOCKING WORLD_STATE 发现 `OBJECTIVE_ITEM_DEFINITION_IMMUTABLE`（约束 `objective_item_definitions_unchanged`，阶段 `world_state_integrity`）。新建物品（包括外观相似的冒充物）与无关物品编辑不受影响；胜利仍只按固定 ID 计数。
- `ValidationConfig.objective_item_integrity=True`（默认）；`False` 复现旧规则集，`fingerprint()` 在 `False` 时与 R5 存档指纹 `sha256:f01d75ad…` 一致。
- 对所有生成来源相同（Human Control、G1、未来 G4、RQ2）；不放宽任何规则，`unknown_policy=reject` 与契约 v1.2.1 不变。
- 验证：`backend/tests/test_imp702_objective_rule.py` 19 项（legacy R5 S1 与目标世界 B1 上下文）；`fyp/tests/imp702/replay_objective_rule.py` 对 67 份存档审计以新旧规则集各验证一次，判定变化 0，仅两份本已被拒的宝珠探针审计多出该发现，存档无漂移（`objective-rule/historical_replay.json`）；`audit_orb_integrity.py` 新输出 `objective-rule/orb_integrity_audit_rule_imp702_1.json`（Gate A 审计文件保留）；Godot 重跑中 OC07（改 stackable）与 OC09（停用）由新规则拒绝。

### 13.5 Adventure Session 与预算保护（RD-019、U-29）

- 新模块 `backend/app/services/adventure_session.py`；`FYP_G1_SESSION_MODE=adventure` 显式开启，默认仍为 one_shot（单次诊断模式保留）。
- 开启条件：`FYP_G1_MODE=real`、非 Pro 诊断 profile、显式 `FYP_G1_PROMPT_VERSION`、无回放脚本；必须设置 `FYP_G1_SESSION_MAX_CALLS` 与 `FYP_G1_SESSION_MAX_COST_USD`（无默认值），`FYP_G1_SESSION_MAX_SESSIONS` 默认 1。
- 每次检查点仍是一次 SingleAgentBaseline 调用，单次限额不变（1 次调用、0 重试、估算输入 40,000、输出 2,048、60 s、0.01446 USD）。会话准入：调用数 +1 不超过上限，且已结算 + 已预留 + 一次单次上限不超过会话成本上限；准入即预留一次单次上限，完成后以实际成本结算。只接受目标世界（`world_goal_orbs_001`），否则 422。
- 拒绝返回 429 `SESSION_BUDGET_EXHAUSTED`；CheckpointPolicy 收到 429 *BUDGET_EXHAUSTED 后本会话不再生成（`generation_budget_exhausted`，后续 `checkpoint_skipped`），游戏继续，不出现任何隐藏内容或宝珠。新游戏 = 新会话（受会话数上限约束）。每会话台账 `<evidence>/sessions/<key>.json`。
- 验证：`backend/tests/test_imp702_adventure_session.py` 18 项（含未授权真实客户端链路：两次调用本地阻断，第三次 429，calls_sent 0，成本 0；开场检查点渲染的 Prompt 不含任何 B1 编写的 ID 或名称）；Godot 干跑 `adventure_dry_run` 6/6（真实调用禁用，上游 0）。

### 13.6 正式四宝珠 Single-Agent 测试：配置方案、预算与启动方式（待授权）

同环境比较：goal_world_v1 中开发者整理的脚本对照（B1，HUMAN_AUTHORED_CONTROL）与真实 Single-Agent 生成，共享圣殿、四宝珠目标、初始玩家状态、EngineCapabilities、Full WorldContext、契约、Shared Validator、CheckpointPolicy、AtomicPatchApplier 与真实运行时。B1 的预编写剧情不提供给模型（Prompt 只由世界状态渲染，已测试）。

建议配置（均需研究人员确认；DEC-U10 仍 Open，`deepseek_flash_dev` 只是开发试点 profile）：Prompt v1.2、`deepseek_flash_dev`、会话数 1、单次限额不变、F9 关闭。

预算（`fyp/results/phase7/imp702/single-agent-adventure/budget_plan.json`，`plan_single_agent_budget.py` 离线生成）：

| 项目 | 数值 |
|---|---|
| 单次预留上限 | 0.0144576 USD（40,000 估算输入 + 2,048 输出，flash 峰值价）；会话按 profile 上限 0.01446 预留 |
| 存档 flash 真实调用 | 计费输入为估算的 0.305–0.309；输出最多 978 tokens；单次 ≤ 0.0042 USD；请求 ≤ 11.2 s |
| 期望单次上界 | 约 0.0046 USD |
| 会话选项（调用数 / 最坏成本 / 期望上界） | 8 / 0.11568 / 0.0366；12 / 0.17352 / 0.0548；16 / 0.23136 / 0.0731；20 / 0.28920 / 0.0914 USD |
| B1 轨迹参考 | 10 个检查点期望上界合计约 0.041 USD |

40k 输入上限（U-27）：B1 式增长在 4 次有效更新后只剩 3,427 估算 tokens；更长的真实冒险会被本地拒绝（BUDGET_EXHAUSTED，calls_sent 0、成本 0，但占用一次会话调用）。选项：保持 40k；提高到 60k（单次上限 0.0204576 USD）；或以校准估算预留。每项都需研究人员决定，本轮未改。

启动方式（`fyp/tests/imp702/start_single_agent_adventure.zsh`，仓库根目录）：

```zsh
# 自检：始终禁用真实调用（即使带 --authorize），后端健康 + 配置预检 + 无头冒烟，不开窗口
zsh fyp/tests/imp702/start_single_agent_adventure.zsh --max-calls 16 --max-cost-usd 0.23136 --check

# 干跑窗口：完整链路，真实调用在发送前全部阻断（零上游、零成本）
zsh fyp/tests/imp702/start_single_agent_adventure.zsh --max-calls 16 --max-cost-usd 0.23136

# 授权后的真实运行（需研究人员授权；需环境变量 FYP_LLM_API_KEY；profile 与 prompt 必须显式）
zsh fyp/tests/imp702/start_single_agent_adventure.zsh --max-calls 16 --max-cost-usd 0.23136 \
  --profile deepseek_flash_dev --prompt 1.2 --authorize "<研究人员> <日期>"
```

启动器拒绝：缺少会话上限（退出 2）、授权但无 API Key 或未显式 profile/prompt（退出 2）、成本上限低于一次单次上限或使用 Pro profile（配置预检退出 2，不创建证据目录）。证据写入 `single-agent-adventure/<real|dry-run>-<UTC>/`（`session.txt`、`session_limits.txt`、后端审计与会话台账、遥测、日志）。本轮只执行了 `--check` 与拒绝路径，未以 `--authorize` 运行。

### 13.7 测试结果与过程中的失败（均已保留）

- 反馈轮全量重跑 `fyp/results/phase7/imp702/rerun-20261205-feedback-2/`：IMP-702 八个探针 96/96、后端审计 26 份、上游 0；pytest 3.13 / 3.14 均 740 passed；IMP-401 日志与 Gate F 一致；IMP-501 132/132、能力准入 33/33；IMP-701 coin 8/8、quest_milestone PASS；原游戏 56 PASS / 4 FAIL（`shutdown_leak` 再次 FAIL，经在全新副本中复现为非确定性退出泄漏，基线亦为 FAIL）。
- 第一次重跑 `rerun-20261205-feedback/`（保留）：B1 自动化探针 4/16，原因是无头 `--fixed-fps` 下 HTTP 轮询超时按游戏时间计算，5 s 在约 35 ms 墙钟内到期（U-34）。`Engine.max_fps` 在 `--fixed-fps` 下无效（已试）；最终只在探针基类中于请求进行期间每帧等待 2 ms，B1 连续 6/6 通过。修正前 7 次运行中 3 次失败。
- 同一次重跑因 `--output` 为相对路径，后端审计写到了 `backend/fyp/results/...`；已移回对应目录，`run_imp702.py` 现将 `--output` 解析为绝对路径。
- 干跑探针 AD02/AD03 首次失败：失败的生成不改变 S1，手动触发停留在已服务版本；改为每次手动检查点前先提交一次非触发动作。
- 启动器：以 `--` 开头的提示文本被 zsh `print` 当作选项；改用 `print -u2 --`。预算方案：会话上限须按 profile 单次上限 0.01446 计算（四舍五入向下会拒绝最后一次调用），已改为向上取整并验证 16 次准入。

### 13.8 代码修改清单（反馈轮）

| 文件 | 修改 |
|---|---|
| `backend/app/services/validation_rules.py`、`validator.py` | 规则集 IMP-702.1（§13.4） |
| `backend/app/services/adventure_session.py`（新） | 会话上限、预留与结算、台账 |
| `backend/app/api/world_update.py` | `adventure_sessions` 配置与准入；作业结算 |
| `Scripts/World/checkpoint_policy.gd` | 429 *BUDGET_EXHAUSTED 后本会话停止生成并记录；配置记录 `session_mode` |
| `backend/tests/test_imp702_objective_rule.py`、`test_imp702_adventure_session.py`（新）、`test_issue_register.py` | 新测试；登记范围扩至 U-34 |
| `fyp/tests/imp702/`：`replay_objective_rule.py`、`analyse_manual_playtest.py`、`plan_single_agent_budget.py`、`start_single_agent_adventure.zsh`、`register_feedback_round.py`、`probes/adventure_dry_run_probe.gd`（新）；`probes/goal_probe_base.gd`、`run_imp702.py`、`export_acceptance.py`（修改） | 分析、预算、启动、登记、干跑探针；探针节流（U-34）；绝对输出路径与会话台账；MP 逐项导出 |

未修改：契约 v1.2.1、Prompt 定义、`unknown_policy`、AtomicPatchApplier、EffectExecutor、R1–R5 原始证据、历史 S1/B0/ValidationReport、NCC、Gold Standard 标记、冻结 Task 3.x 文档、fixture 17、IMP-701 状态（PARTIAL — Accepted for progression）、DEC-U10（Open）。

## 14. 实流程轮：真实 Single-Agent 冒险试运行（2026-12-05，RD-021）

研究人员指示：“暂时不限制调用成本，线下首要的任务是跑通流程”。本轮据此第一次在 goal_world_v1 中以真实模型运行多轮 Single-Agent 冒险。这些运行用于跑通流程，不是正式比较（RD-019 的正式方案仍待审核；DEC-U10 Open）。IMP-801 未开始；未 commit、push 或暂存。

### 14.1 结论

真实链路已端到端跑通：Godot 检查点 → 真实 DeepSeek 调用 → 严格 JSON 解析 → 契约 → Shared Validator → CAS 原子提交 → 新内容在游戏中出现，玩家可以进入生成的区域。运行中暴露并修复了一个真实可玩性缺陷（U-35）。尚未证明真实模型能生成一局可通关的四宝珠冒险（U-36）：三次自动试运行都没有获得宝珠，而自动探针本身也不会对话或接任务。

### 14.2 试运行结果（`fyp/results/phase7/imp702/single-agent-adventure/`）

| 运行 | 单次上限（输入 / 输出 / 时长） | 调用 | 结果 | 估算成本 USD |
|---|---|---|---|---|
| `real-smoke-20261205T094829Z` | 120,000 / 2,048 / 60 s | 7 | 2 VALIDATED_UPDATE（开场生成区域 `reg_whisper_paths`「低语回廊」及 NPC、对话、遭遇、任务；之后一次对话更新），3 NO_UPDATE，1 REJECTED_KEEP_S1（PATCH_ID_MISMATCH），1 INVALID_JSON；RA04 FAIL：进入区域后立即被弹回（U-35） | 0.01297 |
| `real-smoke-20261205T095036Z` | 120,000 / 2,048 / 60 s | 7 | 开场 OUTPUT_TRUNCATED（输出达到 2,048），其后 6 次 NO_UPDATE | 0.00714 |
| `real-smoke-20261205T095325Z` | 120,000 / 8,192 / 150 s | 9 | 开场 REJECTED_KEEP_S1（QUEST_COMPLETION_INFEASIBLE，输出 4,756 tokens），其后 8 次 NO_UPDATE | 0.01186 |

合计 23 次真实调用，约 0.032 USD。估算输入 25,954–32,414 tokens，计费 7,327–9,718；输出最多 4,756 tokens。全部失败均保持 S1，无重试、无修补、无固定剧情兜底。另有一次零成本干跑 `dry-smoke-20261205T094807Z` 用于检查探针流程。

### 14.3 代码修改

| 文件 | 修改 |
|---|---|
| `backend/app/services/adventure_session.py` | `adventure_overrides` / `adventure_per_call_limits` / `adventure_profile_update`：仅冒险会话可用的单次输入、输出、时长上限（`FYP_G1_SESSION_MAX_{INPUT_TOKENS,OUTPUT_TOKENS,WALL_CLOCK_S}`），按 profile 价格重算单次成本上限（向上取整到 1e-5）；调用 1 次、重试 0 不变；one_shot 不可用 |
| `backend/app/api/world_update.py`、`backend/app/services/single_agent.py` | 应用上述上限；`development_client(profile_update=)` 把输出上限与 HTTP 超时传给模型请求 |
| `Scripts/Runtime/dynamic_exit.gd` | U-35：生成出口在玩家不站在其上时才启用（出现后两个物理帧检查，或 `body_exited`）；到达出口格不再触发；内容与校验不变 |
| `fyp/tests/imp702/start_single_agent_adventure.zsh` | 授权运行时从 `.env` 读取 Key（只传后端）；新增 `--max-input-tokens`、`--max-output-tokens`、`--max-wall-clock-s` |
| `fyp/tests/imp702/run_real_adventure.py`、`probes/adventure_real_probe.gd`（新） | 授权的真实自动试运行（含 `--dry-run`）：探索可达生成区域、战斗、拾取、人工检查点，只记录不干预 |
| `fyp/tests/imp702/probes/exit_arrival_probe.gd`、`fixtures/real_exit_arrival/script.json`（新）；`run_imp702.py` | 确定性回放第一次试运行的真实开场输出（ARCHIVED_MODEL_OUTPUT，直接读取审计，零调用），验证 U-35 |
| `backend/tests/test_imp702_adventure_session.py`、`test_issue_register.py`；`register_real_flow_round.py`（新） | +3 测试；登记范围扩至 U-36；登记 RD-021、U-35、U-36 |

### 14.4 验证

- pytest 3.13 / 3.14 各 743 passed。
- IMP-702 Godot 探针 9 个，100/100，含 exit_arrival 4/4。负对照：用修复前的 `dynamic_exit.gd` 运行时 EA01–EA03 FAIL（`exit-arrival-prefix-control/`）。
- 历史回归与反馈轮一致：IMP-501 132/132、能力准入 33/33；IMP-701 coin 8/8、quest_milestone PASS；IMP-401 日志一致；原游戏 56 PASS / 4 FAIL（同样四项）。见 `rerun-20261205-real-flow/regression/regression_summary.json`。
- 启动器 `--check`（真实调用禁用）通过。

### 14.5 下一步

研究人员按 Manual Playtest Guide §8 的命令在窗口中试玩真实冒险，并记录区域、宝珠、通关及卡住的位置（U-36）。正式同环境比较的 profile、上限与协议仍需研究人员决定（RD-019、RD-021）。

## 15. 首次真实 Single-Agent 通关：证据审查（2026-12-05，RD-022）

研究人员亲自游玩真实会话 `real-20261205T120925Z` 并通关，确认并接受其为首次对未经人工修正的真实模型内容完成的通关。本轮只做离线证据审查：
- 未调用真实 API，未重跑；
- 未修改原始输出、游戏证据、Prompt、Validator、CAS 或游戏逻辑；
- 未开始 IMP-801，未开展 RQ2；
- 未 commit、push 或暂存。

完整分析见 `IMP-702_First_Real_Single_Agent_Victory_Report.md`。

### 15.1 结论

- 开场一次响应（v2）生成了全部五个区域、守卫 NPC 与对话、四宝珠任务和四个持有宝珠的守护者遭遇。这是通关所需的全部结构。
- 之后 6 次玩家触发的提交新增 1 个 NPC 与对话、3 个无效果事件，并修改了对话和描述，没有改变通关条件。
- 四颗宝珠都通过击败守护者后拾取获得（风 → 水 → 火 → 土），v34 `goal_completed`，用时 179.7 s。
- 18 次检查点：7 提交、3 无更新、2 拒绝、1 无效输出、3 取消、2 次 422。
- 计量：16 次上游发送，已计量 146,862 / 12,266 tokens、0.03699 USD；3 次取消调用的费用 UNKNOWN，外部对账 EXTERNAL_VERIFICATION_PENDING。

### 15.2 新发现（已登记，本轮未修复）

| 问题 | 优先级 | 内容 |
|---|---|---|
| U-37 | P1 | 失败交互后检查点导出不匹配的观察，后端 422，触发原因被丢弃；两次对话驱动的检查点未到达模型 |
| U-38 | P2 | 功能校验不表示“已击败未拾取”的掉落，导致 v18 被判 UNKNOWN 拒绝 |
| U-39 | P2 | 通关后遥测文件关闭、无最终快照、stale 行无 request_id、只读对话不记录 |

U-36 关闭，仅限于其登记的问题（已由研究人员亲自游玩证明可通关），不推断成功率。

### 15.3 新增工具（只读）

| 文件 | 内容 |
|---|---|
| `fyp/tests/imp702/trace_region_provenance.py`（重写） | 区域逐项来源：创建操作、原始与 S2 定义、请求输入与重渲染 Prompt、初始世界、回放脚本与仓库搜索、后续修改、首次进入、外部核对状态 |
| `fyp/tests/imp702/analyse_real_victory.py`（新） | 归档清单（原始文件 SHA-256，`--verify` 复核）、提交 A–F 分类、失败候选离线反事实、并发、计量、多样性、最终状态、B1 对照、NCC 开发样本 |
| `fyp/tests/imp702/register_first_victory_round.py`（新） | 登记 RD-022、U-36 关闭、U-27/U-30/U-32 进展、U-37–U-39（幂等） |
| `backend/tests/test_issue_register.py` | 范围扩至 U-39；新增 U-36 关闭证据与无 Gold Standard 的测试 |

产物：`fyp/results/phase7/imp702/first-real-victory-review/`。原始运行目录 23 个文件的哈希复核为 PASS。

### 15.4 状态

IMP-701 保持 PARTIAL — Accepted for progression to IMP-801，本次证据来自新环境，不改写 IMP-701。DEC-U10 Open。按 RD-022：
- 停止以通关为目标的 Single-Agent 试错；
- 不强制多样的宝珠机制，不禁止一次生成多个区域；
- 本审查与文档同步完成并经研究人员最终审核后，才开始 IMP-801。

## 16. 开场失败诊断与 Prompt 1.3 草案（2026-12-05，零真实 API）

研究人员之后又在窗口中运行了 4 局真实冒险，每局都只看到空圣殿。离线诊断覆盖全部 10 次真实开场：
- 输入一致：开场世界、引擎能力、Prompt 1.2、模型、Validator 配置都相同，不是代码或环境回归。
- 开场 10 次中提交 3 次，其余 7 次：3 次违反契约结构，4 次任务所需宝珠没有可达来源（其中 1 次为 UNKNOWN），1 次在早期 2,048 上限下截断。
- 复核后没有发现错误拒绝。
- 开场被拒后，圣殿没有出口，也没有可提交的动作，不会再开启检查点，整局停滞。

处理：
- 登记 U-40（P1，Open）：开场失败即无可玩内容，处理方式待研究人员决定。
- 起草 Prompt 1.3 建议（RD-023，Proposed - Requires Review，未实施）：7 条契约与引擎事实补充，放在共享语义段，不指定剧情或机制。
- 新增只读工具 `fyp/tests/imp702/analyse_opening_failures.py`。

见 `fyp/results/phase7/imp702/opening-failure-diagnosis/opening_failure_diagnosis.md` 与 `IMP-702_Prompt_1.3_Proposal.md`。Prompt 文件、Validator、游戏代码均未修改；pytest 两版本各 744 passed。

## 17. 研究者状态面板与开场失败第二轮分析（2026-12-06，零真实 API）

**研究者状态面板（左上角）。**
- 新增 `Scripts/UI/agent_status_hud.gd`，由 `CheckpointPolicy` 在 `FYP_AGENT_HUD=1` 或 `--fyp-agent-hud=1` 时创建。
- 面板只读显示：生成状态、模型意图、提议或提交的操作、通过或拒绝及 Validator 原因、最近几次生成的历史。
- 后端任务响应新增 `proposal_summary`（`backend/app/api/world_update.py`），只用于显示；接受与提交仍只依据 envelope。
- 启动脚本默认开启面板，可用 `--no-agent-hud` 关闭，`session.txt` 记录 `agent_status_hud`。
- 验证：探针 `agent_status_hud`（Gate C 回放，4/4 PASS），新增后端测试一项。

**开场失败第二轮分析。**
- 研究人员又运行了 5 局，开场全部被拒。15 次开场的分析见 `IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`。
- 主因：11 个失败提案中有 9 个在开场就创建“集齐四宝珠”的必做任务，却没有在同一提案中放齐可达来源。
- 次要缺陷彼此独立、常常叠加：`npc_id` 4 个，出口 2 个，写冲突 1 个，事件 UNKNOWN 3 个，旗标条件 1 个。
- 零 API 反事实（只删除 `npc_id`）中，4 个提案有 3 个仍被下一项缺陷拒绝。没有发现错误拒绝。
- 登记：U-40 追加证据；新增 U-41（功能模型不模拟世界事件效果，P2）；RD-023 追加 P8（仍为 Proposed，未实施）。

## 18. G1 可玩开场与后续推进（2026-12-06）

### 正常入口与提交

研究者启动器打开主菜单「新冒险」。Godot 在遮罩下用正式圣殿场景和实际出生点建立 S0，封锁角色输入。玩家阅读并推进固定对白后，原 `opening_completed` 操作提交 S1。调用沿用该观察、世界版本和状态哈希。Shared Validator 接受 B0 后，后端再给出出口、区域、遭遇、NPC 或对话选择的路径凭据。Godot 在暂存候选中核验节点、实际碰撞、目标落点和交互语义。若固定圣殿的门遮挡候选出口，核验可达的实体开关及其实际门连线，记录为路径中的固定前置动作。

候选通过路径核验、CAS、S2 哈希与节点挂载后，原子应用器发布更新。开场界面随后撤下遮罩并记录 `player_control_released`。失败或超时保持原 S1。耗尽时可返回主菜单发起新局，受配置的会话上限约束。首轮验证使用两次尝试配置，正式实验可用 `--opening-attempts 1`。每次是单独一次 G1 生成，沿用调用、费用和墙钟预算。重生成沿用原 S1，失败输出和错误留在审计侧。

游玩时首访、任务、对话变化和拾取等既有合规事件请求后续内容。U-37 的导出按 S1 版本、哈希和实际增量挑选观察，失败动作可以留在观察日志。游玩中的普通位移可与请求并行，提交仍比较已提交版本和所有其他实时状态。后续失败时在游戏内显示受阻与「重试生成」。恢复引用最新有效 S1，沿用本局预算和已有进度。

### 版本与溯源

Prompt 1.3 使用 `G1ProposalV1_3`，将 P1、P3、P8 及单次写入规则放入共享语义。类型化区域、定向连接和 NPC 状态编译为标准 B0。转换只下沉已给出的字段，缺失目标和重复写会报错。通用操作继续承载其余内容。旧版回放显式使用 1.2 及原输出契约。U-41 另行登记。

核查内容来源时，从 Godot `opening_attempt_finished`、`player_control_released` 或 `generation_finished` 取 `request_id` 和 `bundle_id`，找到同局后端审计。检查 real 审计的 `model_call.mode=REAL_MODEL_CALL`、`generation_source.label=REAL_MODEL_OUTPUT`、原始 `raw_text`、`call_id` 和 Prompt 版本。1.3 的 `conversion` 把原始操作索引定位到 B0 操作、调整和路径，Validator 的 `resolved_bundle` 与 `temp_id_map` 解释临时 ID。游戏更新记录保存 B0、验证报告和 S2 哈希的关联。拒绝或取消的请求没有对应的 S2。测试回放另标 `ARCHIVED_MODEL_OUTPUT`，受控的类型化测试输出与故障注入均作为测试证据记录。运行日志和会话账本分别记录已发调用、耗时、token、费用及未知用量。

路径证明目前覆盖显式出口链、可交互 NPC 的任务或可选对话效果，以及可达遭遇。对无法证明的机制组合采取拒绝策略。真实模型对新契约的遵从率、长局上下文成本和 Pilot 预算留待独立在线评估。此次实施和验收的真实调用数为 0。

### 本轮文件

| 用途 | 文件 |
|---|---|
| 正常入口与展示 | `Scripts/main_menu.gd`、`Scripts/Helpers/player_spawn.gd`、`Scripts/sanctuary_opening.gd`、`Scripts/UI/adventure_start.gd` |
| Godot 候选核验和提交 | `Scripts/Runtime/opening_path.gd`、`Scripts/Runtime/content_runtime.gd`、`Scripts/Runtime/region_builder.gd`、`Scripts/World/atomic_patch_applier.gd` |
| 观察、请求、恢复和遥测 | `Scripts/World/world_registry.gd`、`Scripts/World/generated_checkpoint.gd`、`Scripts/World/checkpoint_policy.gd`、`Scripts/World/session_telemetry.gd` |
| 后端契约、Prompt、验证入口 | `backend/app/contracts/baseline.py`、`backend/app/llm/prompts.py`、`backend/app/services/single_agent.py`、`backend/app/services/opening_progression.py`、`backend/app/api/world_update.py` |
| 启动和验证 | `fyp/tests/imp702/start_single_agent_adventure.zsh`、`start_playtest.zsh`、`run_imp702.py`、`probes/g1_opening_probe.gd`、`fixtures/g1_opening/`、`backend/tests/test_g1_opening.py`、`g1_delayed_reply.py`、`test_issue_register.py` |
| 研究文档 | 本报告、`IMP-702_Manual_Playtest_Guide.md`、`IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`、`IMP-702_Prompt_1.3_Proposal.md`、`implementation_roadmap_current.md`、问题和研究决策登记 JSON 与 Markdown、`backend/README.md` |

本轮证据目录为 `fyp/results/phase7/imp702/g1-opening-progression/verification.rpwGSq/`。

| 验收 | 本轮结果与相对证据路径 |
|---|---|
| 后端 Python 3.13 / 3.14 | 各 751 项通过，见 `pytest-313-final.log`、`pytest-314-final.log` |
| Godot 正常入口、失败路径、后续提交 | 新增 48 项全部通过，见 `imp702-final/runtime-tests/summary.json` |
| 历史真输出回放 | `g1-opening-rejected` 重放 Validator 拒绝。 `g1-opening-exhausted` 两次重放 Validator 接受但无推进的开场。 `g1-opening-retry` 首次拒绝后使用仅含风之宝珠来源的第一章，步行触发后续检查点。 `g1-opening-e2e` 通过实际输入，从主菜单、固定开场、验证与 S2、开关与移动、NPC 任务到后续 S2。跨端关联见 `end-to-end-trace.json` |
| 失败注入与预算 | `g1-opening-cancel` 延迟向客户端返回已处理请求，取消重开后只提交新局。 `g1-opening-timeout` 注入本地传输超时。 `g1-opening-unavailable`、`g1-opening-budget` 使用禁用上游调用的真实客户端。 `g1-opening-recovery` 在真实任务选择后注入无增量失败观察，并重放拒绝和有效后续响应，验证 U-37 与当前 S1 恢复 |
| 历史回归 | IMP-702 旧探针 104 项通过，含 1.2 的 R5 和 B1。IMP-501 132 项及 33 个能力准入通过。IMP-701 8 个单检查点场景和任务里程碑均通过。两种启动器的 `--check` 通过。原游戏 57 PASS、3 个既有 FAIL。IMP-401 的 `capabilities_truthful` 与 `registry_mirrors_reloaded_scene` 为既有失败。legacy isolation 检查通过，日志仍记录既有 PCamAddon 索引异常 |
| 归档完整性 | 对实施前的 1,308 个证据文件逐字节核对 SHA-256，缺失 0、变化 0。见 `historical-integrity.json` |

### 试玩重试策略调整（2026-12-06）

真实冒险启动器默认使用本局调用次数与费用预算，在每次失败后继续尝试，首个可玩 S2 提交即结束开场重试。玩家可随时取消。`--opening-attempts N` 可另设更小的开场次数限制，设为 1 即关闭重生成。开场用量计入本局预算，后续章节使用剩余预算。

追加验证使用两个历史失败输出和一个历史可玩输出，第三次才发布候选并开放操作。Godot 定向回归共 24 项通过，后端全量 755 项通过，真实 API 调用 0。证据位于 `fyp/results/phase7/imp702/g1-opening-progression/repeat.8qVQfY/`。

### 试运行状态提示修正（2026-12-06）

研究者截图对应的会话以 `real_calls_enabled=0` 启动。两次尝试的后端审计均为 `REAL_CALLS_DISABLED`，`calls_sent=0`。开场现在单独显示「真实模型调用已禁用（试运行）」并引导离线试玩，请求被配置拦截时不再继续重试。真正的网络超时仍显示服务暂不可用。证据见 `fyp/results/phase7/imp702/g1-opening-progression/dry-run-message.qSdKng/`。

### 真实试玩开场取消累计预算帽（2026-12-06）

正常真实试玩启动器默认设置 `FYP_G1_UNCAPPED_OPENING=1`。首个可玩候选原子提交后结束开场，玩家也可取消。开场的累计调用数和费用不参加后续预算的准入计算，仍逐次记录并计入会话总量。单次模型请求上限与超时继续生效。真实调用被禁用、模型账号或权限出错，以及单次请求本身超限时，界面会报告原因。使用 `--opening-attempts N` 可恢复原有的会话预算和开场次数限制。

Godot 定向回归 36 项通过，覆盖无次数上限模式的第三次成功、两次请求之间取消、单次实验模式、试运行与传输超时。后端全量 758 项通过，核验了开场费用记账及后续预算隔离。本轮真实 API 调用为 0。证据位于 `fyp/results/phase7/imp702/g1-opening-progression/uncapped.9isQno/`。

### 全流程试玩改为只记账（2026-12-06）

真实局 `real-20261205T181022Z` 在 `v26` 完成回廊任务后触发第 11 次续章请求，后端因 10 次调用帽拒绝，之后客户端锁住生成。此局此前只有一颗土之宝珠进入背包。真实试玩启动器现默认开启 `FYP_G1_UNCAPPED_ADVENTURE=1`，开场和续章都记录调用、费用和 token，用量不再作为本地准入条件。单次请求超时、模型服务的上下文和响应长度配置、候选校验以及过期版本检查继续生效。即使收到旧的预算拒绝，试玩的恢复按钮仍可重试当前 S1。

需复现研究预算时，使用 `--bounded --max-calls N --max-cost-usd X`。仍传入旧的次数或金额参数但未选择有界模式时，启动日志显示 `session_limits=accounting-only`。真实调用继续要求显式授权。

后端的第 11 次续章回归使用上轮归档输入，验证旧次数、金额及输入 token 配置不会拦截试玩请求，并验证可开启新局。Godot 注入一次旧预算拒绝后，通过正常任务交互和恢复按钮提交续章。后端 759 项及 Godot 定向回归 46 项通过。证据在 `fyp/results/phase7/imp702/g1-opening-progression/uncapped-continuation.VnHnUU/`，本轮真实 API 调用 0。

### 后续章节被拒后自动重新生成（2026-12-06）

真实运行 `real-20261205T182355Z` 的后续请求在 `v10` 尝试修改历史任务 `quest_wind_verge`，在 `v13` 提交的新任务则因依赖未建模的世界事件而被拒。后一次拒绝发生时已无已知可推进动作。旧策略结束了该检查点，后续需要玩家主动重试或产生新的合规动作。

无累计预算的真实试玩现在对候选格式、引用、功能校验和运行时拒绝间隔一秒逐次重生成。过期请求可在最新有效 S1 上延续检查点。按候选结果和真实玩家观察重新请求，已有提交、背包和任务进度继续有效。正常玩法可继续，玩家可以取消自动重试。若模型在已有可玩路径时返回无需更新，本次检查点正常结束。候选与审计的原有校验继续生效。

离线回放连续两次拒绝同一续章检查点，第三次通过后只提交一次 S2。另一个探针在重试间隔取消，未发起下一次请求。IMP-702 全量 188 项通过，最终定向回归 12 项通过，后端 759 项通过，真实 API 调用 0。证据在 `fyp/results/phase7/imp702/g1-opening-progression/followup-retry.0X40XE/` 和 `followup-retry-verify.EN7u8X/`。

### 动态门名与生成输入锁（2026-12-06）

真实运行 `real-20261206T064106Z` 在「风语荒原」「荒原石洼」之间数次往返，首次进入「高塔遗迹·风之层」发生在 v41。共有 7 次请求因回包前世界版本变化作废，12 次续章提交。最后一个候选世界仍无实际宝珠来源。与高塔关联的任务在该次输出里的实际奖励是金币或钥匙，窗口关闭时宝珠为 0/4。

动态门由同一候选世界的目标区域名字生成「前往 …」门牌。目标改名或连接变化时，提交会同步刷新门牌。续章请求发出前锁住角色的移动、互动与战斗输入，自动重试间隔仍保持锁定。请求成功、终止或取消时恢复角色原有的操作状态。开场的遮罩和路径核验继续使用原入口。

本轮关联的 Godot 回归 52 项、最后的锁定与取消定向回归 16 项、后端 759 项通过。探针验证圣殿与生成区域的门牌、在途请求中输入不改变位置或打开对白、重试间隔保持锁定及取消后解锁。证据位于 `fyp/results/phase7/imp702/g1-opening-progression/door-freeze.1CoXU5/` 和 `door-freeze-final.9oURlZ/`。本轮真实 API 调用为 0。
