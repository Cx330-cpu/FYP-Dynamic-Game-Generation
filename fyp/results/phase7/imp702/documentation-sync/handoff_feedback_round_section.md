## 2026-12-05｜IMP-702 研究人员人工试玩反馈轮：B1 人工通关核实、R5-corrected 诊断、规则集 IMP-702.1、Adventure Session 与 Single-Agent 测试准备（零真实调用）

**状态。** IMP-702 = PARTIAL — 自动化验收完成，待研究者审核与其余人工检查。AC-01..AC-42：PASS 40、PARTIAL 2（AC-04 美术与手感仅有“体验粗糙”的总体反馈；AC-27 G4 尚不存在）、FAIL 0。AC-06（规则集 IMP-702.1）、AC-25（B1 人工通关）、AC-34（零 API 人工试玩）改为 PASS。人工试玩 MP-01..MP-12 逐项记录：PARTIAL 8（MP-03..MP-10）、NOT EXECUTED 4（MP-01、MP-02、MP-11、MP-12），没有因为通关而整体标为 PASS。IMP-701 仍为 PARTIAL — Accepted for progression to IMP-801；DEC-U10 仍 Open。真实 API 调用 0；IMP-801 未开始；未 commit、push 或暂存。

**B1 研究人员人工试玩（`fyp/results/phase7/imp702/manual-playtest/b1-20261205T063251Z/`；分析 `manual-playtest/analysis/manual_playtest_analysis.json`）。** 研究人员以键盘人工通关，确认存在真实生成的后续剧情，并反馈体验粗糙但动态冒险可运行。日志核实：
- profile 为 goal_world_v1，未进入任何原关卡；
- 11 次检查点符合条件，其中 7 次排队延后，共发起 9 次生成；
- 有效更新 4 次（v2、v7、v16、v21），另有 5 次合法 no_update；
- 生成区域三个（灰烬、潮汐、风语），玩家全部进入；
- 宝珠获取方式：火之宝珠为掉落拾取（v7），水之宝珠为任务奖励（v16），风之宝珠为对话选择（v21），土之宝珠为击败敌人触发的世界事件（v24）；
- goal_completed 4/4 记录于 v25，新游戏后 90.941 s；
- 胜利画面未单独记录，以研究人员的通关反馈为依据；
- 后端审计均为 MOCK_MODEL_CALL / HUMAN_AUTHORED_CONTROL，真实调用 0；
- 窗口时长上界约 2 分 42 秒，期间没有死亡或重置。

这一结果单列为研究人员人工试玩，不与自动探针混同。B1 内容由编码代理编写（U-31），仍需研究人员审核。

**R5-corrected 诊断（只读；`IMP-702_Implementation_Report.md` §13.2）。**
- 运行在 legacy_arcane_v1，这是 A1/A2 单检查点诊断的预期安排，原关卡在该 profile 中保留。
- S2 v6→v7 确为 COMMITTED（s2_hash_verified），更新 npc_gen_warden 与 dialogue_gen_warden_talk，并创建 quest_gen_fire_key_quest。
- 会话 1：接受火焰之匙任务后取得钥匙，目标 retrieve_key 完成，但未提交。
- 会话 2：选择了「以后再说。」。
- 钥匙来自艾琳的对话（「还有其他需要帮忙的事吗？」→「我去取钥匙。」），用键盘可以到达，任务可以完成。
- 未发现运行时缺陷；问题是引导缺口（U-33）：任务文字称钥匙在火焰之境，原序章东出口为单向，旧演示更新后也没有提示。
- 自动探针直接选择对话项，因此掩盖了这一人工可玩性问题。

人工步骤已写入 Manual Playtest Guide §4.1。最小修正范围（未实施）是在 `Scenes/Debug/imp701_quest_demo.gd` 中增加可选的通用 S2 后 HUD 提示。原始 R5 候选与历史证据未修改。

**解释（RD-020）。** B1 是新四宝珠正式环境的完整工程可行性验证，R5-corrected 是旧环境中对真实模型输出的人工修正对照，两者不是严格控制的同环境实验。B1 有真实的人工通关反馈；R5-corrected 已观察到 S2 提交，后续交互待完成。

**本轮实施（研究人员指示“完成之前已经要求的 Adventure Session、Objective Integrity Rule 及必要预算保护”）。**
- 规则集 IMP-702.1（RD-015 Automated-verified；U-25 Integration-tested）：BLOCKING `OBJECTIVE_ITEM_DEFINITION_IMMUTABLE`，作用于 S1 中 relic + orb 的物品，适用于所有生成来源。
  - 冒充物仍可创建。
  - `objective_item_integrity=False` 可复现 R5 指纹 `sha256:f01d75ad…`。
  - 67 份存档审计以新旧规则集各重放一次，判定变化 0。
  - 契约 v1.2.1 与 `unknown_policy=reject` 不变。
- Adventure Session（RD-019；U-29 Integration-tested）：`FYP_G1_SESSION_MODE=adventure` 显式开启，单次诊断模式保留。
  - 会话调用数与成本上限必须设置，无默认值；会话数默认为 1。
  - 每次准入预留 0.01446 USD；超出时返回 429 `SESSION_BUDGET_EXHAUSTED`，本会话停止生成，游戏继续。
  - 单次限额不变：1 次调用、0 重试、估算输入 40,000、输出 2,048、60 s。
  - Prompt 只由世界状态渲染，不含 B1 剧情（已测试）。
- 测试工具：
  - 无头 HTTP 超时按游戏时间计算，导致 B1 偶发失败（U-34），已在探针中加入请求进行时的帧节流；
  - runner 的 `--output` 改为解析为绝对路径。

**正式四宝珠 Single-Agent 测试：已准备，待授权（报告 §13.6；`single-agent-adventure/budget_plan.json`）。**
- 建议配置：Prompt v1.2、`deepseek_flash_dev`（开发试点 profile，不等于正式模型）、会话数 1、单次限额不变。
- 预算：单次最坏 0.0144576 USD；存档 flash 调用单次 ≤ 0.0042 USD，期望单次约 0.0046 USD。
- 会话选项（调用数 / 最坏 / 期望上界，USD）：8 / 0.11568 / 0.0366；12 / 0.17352 / 0.0548；16 / 0.23136 / 0.0731；20 / 0.28920 / 0.0914。
- 40k 输入上限在约 4 次大型更新后接近耗尽（U-27）。可选保持 40k、提高到 60k（单次 0.0204576 USD）或按校准估算预留，需研究人员决定，本轮未改。
- 启动器 `fyp/tests/imp702/start_single_agent_adventure.zsh`：`--check` 只做自检；不带 `--authorize` 时为干跑窗口；真实运行需同时提供 `--authorize`、`FYP_LLM_API_KEY`、显式 `--profile` 与 `--prompt`。本轮只执行了 `--check`、干跑与拒绝路径。

**验证。**
- pytest 3.13 / 3.14 各 740 passed；IMP-702 Godot 探针 8 个，检查 96/96。
- 历史回归与基线一致（`fyp/results/phase7/imp702/rerun-20261205-feedback-2/regression/regression_summary.json`）。原游戏 `shutdown_leak` 已在全新副本中复现为非确定性，基线亦为 FAIL。
- 受保护的历史证据 495 个文件未变。
- conflict search needs_review 为空；两份登记 render `--check` 通过。

**登记与文档。**
- 决策：RD-015 Automated-verified；RD-016、RD-003 增加备注；新增 RD-019、RD-020。
- 问题：U-25、U-29 为 Integration-tested；U-27、U-31、U-32 仍 Open 并追加进展；新增 U-33（Open，P2）与 U-34（Integration-tested，P3）。
- 已更新：Implementation Report §13、Acceptance Matrix、Human Output Control Report §7、Manual Playtest Guide、Supervisor Demonstration §7、Objective Integrity Rule Proposal §7、当前路线图。

**下一步（需研究人员）。**
1. 审核 B1 内容与验收矩阵。
2. 补完 MP-01、MP-02、MP-11、MP-12 及 PARTIAL 项。
3. 决定 U-33 引导提示是否实施。
4. 决定 Single-Agent 冒险的调用数与成本上限、profile 及 40k 输入上限，并书面授权后才运行真实调用。
5. 审核后再开始 IMP-801。

**本节追加校验。** 追加前 Handoff 为 {prefix_bytes} 字节，SHA-256 `{prefix_sha256}`，等于 Gate G 追加记录的 after_sha256。Gate A 与 Gate G 的前缀均已逐字节复核。追加记录：`fyp/results/phase7/imp702/documentation-sync/handoff_append_feedback_round.json`。
