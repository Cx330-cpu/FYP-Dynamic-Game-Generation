## 2026-12-05｜IMP-702 Gate B–G：目标导向动态游戏环境实施、人工输出对照与最终验收（零真实调用）

**状态。** IMP-702 = PARTIAL — 自动化验收完成，待研究者审核与人工试玩。AC-01..AC-42：PASS 37、PARTIAL 5（AC-04 美术与手感未经人工观察；AC-06 宝珠定义保护依赖引用状态；AC-25 完整冒险未经人工试玩；AC-27 G4 尚不存在；AC-34 零 API 试玩未由研究者执行）、FAIL 0；人工试玩 MP-01..MP-12 NOT EXECUTED。报告：`fyp/docs/phase7/IMP-702_{Implementation_Report,Human_Output_Control_Report,Acceptance_Matrix,Supervisor_Demonstration,Documentation_Synchronisation_Report}.md`。

**1–5 IMP-701 收尾（不改写）。** 五轮真实单智能体结果、R4/R5 人工反事实、U-20（Unit-tested，PROMPT v1.2 公共删除语义）、U-21、U-22（Open）、U-23 非堆叠重复奖励（Open；本轮在正式环境确认运行时拒绝重复宝珠，功能模型仍未建模）均按 Gate A 记录保持；停止进一步单智能体真实测试；IMP-701 仍为 PARTIAL — Accepted for progression；DEC-U10 Open。

**6 人工输出对照。** 为区分“候选内容问题”与“运行时无法执行”，在模型响应边界注入回放原文（`backend/app/services/g1_replay.py`，`ReplayModelClient` + `MockProvider`，记账 `MOCK_MODEL_CALL`），经不变的严格 JSON → BaselineProposal → B0 → Shared Validator → HTTP → CAS → staging → 原子提交。A1（R5 原文，legacy）：重建 S1 与 R5 记录一致（`sha256:c372a0f0…b730`），得到 REJECTED_KEEP_S1 / QUEST_FEASIBILITY_UNMODELLED，与原审计相同。A2（R5 + 两处已记录人工修改）：形成 S2，内容等于 IMP-701 离线反事实 S2，新任务可接受并完成，原任务与奖励保留。B1（正式环境，编码代理编写的 HUMAN_AUTHORED_CONTROL）：10 个检查点中 4 次有效更新、6 次合法 no_update；3 个生成区域、6 个可返回出口；火（遭遇掉落拾取）、水（任务奖励）、风（条件对话选择）、土（遭遇击败触发的世界事件）；3/4 无胜利，4/4 一次 `goal_completed`（v28，`sha256:6cb94fc7…ed95`）。第一次 B1 编写因跨响应引用临时 ID 被同一链路以 UNRESOLVED_TEMP_ID 拒绝，原样保留于 `fyp/results/phase7/imp702/full-adventure-authoring-attempts/attempt-01/`。A1/A2/B1 均不计入 G1 或 RQ2 成功。

**7–11 新游戏设计（已实现）。** 正式 profile `goal_world_v1`（默认）只有序章圣殿（`sanctuary_start.tscn`，无出口；开场只说明四宝珠目标）；起始剑、0 金币；死亡圣殿复活并保留宝珠与世界。原后续关卡（火焰之境、水流之境、终焉之地、尾声）文件保留，正式环境不引用、不加载、不注册、不导出；`legacy_arcane_v1` 复现原世界，历史 runner 自动固定。四颗固定宝珠，进度由已提交背包派生，每次获得写引擎保留因果记录；收集顺序、位置、方式均不编码（探针以火风水土、B1 以火水风土两种顺序验证）。引擎在 4/4 时写一次 `goal_completed` 与 `__goal__victory` 并显示胜利界面；文字宣告、写背包、写保留 flag、事件效果写胜利 flag 均无效或被拒。

**12 公平对照环境。** Human Control、G1（mock/replay/real）与未来 G4 共用 profile、CheckpointPolicy（何时生成由规则决定，生成什么由架构决定，不路由；按版本去重、并发 1、合并、对话/切换延后、过期重排、失败不重试；F9 仅开发用且默认关闭）、WorldContext（`meta.macro_goal` 相同）、Shared Validator、Applier 与胜利规则。

**13 评价扩展。** 会话遥测（宝珠、生成、延后、推进状态、胜利、游戏时间）已实现；完整冒险评价层仍是冻结 S1 比较的补充（Task 3.9 增补），问卷与参与者研究未开展。

**14–15 路线。** IMP-400/601/401/602/501 历史状态不变；IMP-701 PARTIAL — Accepted；IMP-702 PARTIAL（本段）；IMP-801 未开始，待研究者审核 IMP-702；随后 IMP-802、IMP-901、IMP-902、IMP-1001、IMP-1002（`fyp/docs/implementation_roadmap_current.md`）。

**16 代码状态。** 新增 `Scripts/World/{world_profiles,goal_objective,checkpoint_policy,session_telemetry}.gd`、`Scenes/Levels/sanctuary_start.tscn`、`Scripts/sanctuary_opening.gd`、`Dialogues/sanctuary_opening.dialogue`、`Scenes/UI/victory_screen.tscn`、`Scripts/UI/victory_screen.gd`、`backend/app/services/g1_replay.py`、`fyp/tests/imp702/**`、`backend/tests/test_imp702_replay.py`；修改 WorldCatalog/WorldRegistry（profile）、ContentRuntime、RegionBuilder（地块参考场景）、DynamicPickup（宝珠贴图）、HUD、Player（复活）、主菜单、GeneratedCheckpoint 与 `/v1/world/update`（描述性 `generation_source`）、`single_agent.py`（replay 模式）、IMP-501/701 演示与 IMP-401/原游戏 runner（固定 legacy）。未修改：契约 v1.2.1、Shared Validator 与规则、`unknown_policy=reject`、Applier/Executors、Prompt 定义（默认 v1.1）、实模式守卫、原关卡文件、冻结 Task 3.x、历史证据。宝珠定义规则 `OBJECTIVE_ITEM_DEFINITION_IMMUTABLE` 仍只是提案。

**17 测试状态。** IMP-702 Godot 探针 7 个，检查 90/90，Python 复验 22/22，上游调用 0（`fyp/results/phase7/imp702/runtime-tests/summary.json`）。pytest：3.13.18 与 3.14.9 各 703 passed。原游戏 57 PASS / 3 FAIL（与基线逐项比较仅 `shutdown_leak` FAIL→PASS）；IMP-401 两项既有失败不变；IMP-501 132/132、能力准入 33/33；IMP-701 coin 8/8、quest_milestone PASS（`regression/regression_summary.json`）。495 个受保护历史文件哈希不变。冲突搜索：当前文档 0 处冲突。过程中的失败（GDScript 类型推断、键名、等待条件、静态对象 flag 双下划线、相同格移动无提交、`test_cancel_before_completion` 一次回归、回归 runner 默认 Godot 路径不存在）均已修正并记录于实施报告 §11 与回归日志。

**18 未关闭风险。** U-25 宝珠定义保护依赖引用状态；U-27 B1 四次更新后估算输入 36,573 / 40,000（0.914），每次有效更新约 +3,528，`recent_events` 无上限；U-28 无独立拾取物/宝箱；U-29 实模式单次守卫；U-30 时长与伦理范围；U-31 B1 内容由编码代理编写；U-32 完整冒险未经人工试玩；U-15..U-22、DEC-U10 不变。U-24、U-26 为 Integration-tested（未关闭）。

**19 需研究人员审核。** 验收矩阵；人工试玩（`fyp/tests/imp702/start_playtest.zsh {b1|r5-archived|r5-corrected}`，指南 `IMP-702_Manual_Playtest_Guide.md`）或明确接受自动化证据；B1 内容（U-31）；宝珠完整性规则提案（U-25）；完整冒险的上下文管理与逐会话真实预算（U-27、U-29）；时长与伦理范围（U-30）；检查点参数 pilot 校准（RD-016）。

**20 IMP-801 约束。** G4 只替换 `jobs_for` 的生成器工厂，共享 CheckpointPolicy、WorldContext（含相同 `meta.macro_goal`）、Validator、Applier、胜利规则与遥测；不得给 G4 额外目标说明；不把 B1 路线或 NCC 答案写入任何 Prompt；G4 内部调用计入同一检查点预算；DEC-U10 仍 Open。

未调用真实 API；未暂存、提交或推送。本节仅在文件末尾追加；追加前交接全文 {prefix_bytes} 字节，SHA-256 `{prefix_sha256}`。
