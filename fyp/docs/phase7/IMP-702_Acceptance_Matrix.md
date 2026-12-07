# IMP-702 验收矩阵（AC-01..AC-42）

- 日期：2026-12-05（Gate G；同日研究人员人工试玩反馈轮更新；同日首次真实 Single-Agent 通关证据审查更新）
- 本矩阵各轮更新中的真实 LLM API 调用：0。引用的真实会话证据来自实流程轮（RD-021）。
- 状态口径：PASS / PARTIAL / FAIL / NOT EXECUTED / NOT APPLICABLE。自动化 Godot 探针在真实引擎中运行，但由探针传送玩家并直接触发游戏节点（敌人受击盒、交互信号、对话选项、出口），不是键盘试玩。凡结论依赖人工试玩的项目只依据研究人员实际反馈与会话证据记 PASS。
- 机器可读版本：`fyp/results/phase7/imp702/acceptance/acceptance_matrix.json`
- 证据根目录：`fyp/results/phase7/imp702/`（下文简写为 `R/`）

汇总：PASS 40，PARTIAL 2（AC-04、AC-27），FAIL 0，NOT EXECUTED 0，NOT APPLICABLE 0。人工试玩 MP-01..MP-12 单列逐项记录（见文末）。

反馈轮变化（Gate G 时为 PASS 37 / PARTIAL 5）：AC-06 因规则集 IMP-702.1 实施改为 PASS；AC-25、AC-34 因研究人员 B1 键盘通关（零真实 API）改为 PASS；AC-12、AC-16、AC-31、AC-32、AC-39 依据更新。人工试玩分析：`R/manual-playtest/analysis/manual_playtest_analysis.json`；反馈轮全量重跑：`R/rerun-20261205-feedback-2/`（Gate G 结果保留不变）。

首次真实通关审查（RD-022）：研究人员亲自游玩真实会话 `real-20261205T120925Z` 并通关。状态数不变，AC-27 仍为 PARTIAL（G4 尚不存在），AC-04 仍为 PARTIAL（画面、手感、动画与音效未逐项评估）。AC-27 与 AC-41 的依据已更新。审查产物：`R/first-real-victory-review/`；报告：`fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`。

| AC | 验收项 | 状态 | 依据 | 证据 |
|---|---|---|---|---|
| AC-01 | 正式游戏仅保留当前初始关卡 | PASS | 默认 profile `goal_world_v1`；Play 进入 `sanctuary_start.tscn`；S0 只有 `reg_sanctuary`（IW00、IW02、IW04） | `R/initial-world/initial_world_results.json` |
| AC-02 | 原始后续固定关卡不再属于正式可玩世界 | PASS | 主菜单不引用原关卡；圣殿无 LevelExit；整个探针期间四个原关卡均未被缓存；WorldContext 不含原区域（IW01、IW03、IW05、IW12、IW17） | `R/initial-world/initial_world_results.json` |
| AC-03 | 历史游戏环境和原始研究证据得到保留 | PASS | `legacy_arcane_v1` 复现原五区域、原配置、原死亡行为（LI00–LI11）；IMP-401/501/701 回归与基线一致；495 个受保护历史文件未变 | `R/legacy-isolation/`、`R/regression/regression_summary.json`、`R/audit/historical_evidence_hashes_verify.json` |
| AC-04 | 通用美术资源和基础游戏机制继续正常使用 | PARTIAL | 原游戏测试 57 PASS / 3 FAIL（3 项为既有失败，`shutdown_leak` 由 FAIL 变 PASS）；正式环境中剑、战斗、对话、拾取、出口、HUD、复活由探针触发通过。画面、手感、动画与音效未经人工观察 | `R/regression/original_game/test_results.json`、`R/orb-objective/`、`R/human-control-full-adventure/` |
| AC-05 | 初始世界能够稳定复现 | PASS | 第二次新游戏的 S0 与第一次逐字节一致；开场每局重放（IW15、IW16） | `R/initial-world/initial_world_results.json` |
| AC-06 | 四颗宝珠具有固定唯一身份 | PASS | 固定 ID、胜利只按固定 ID 计数、重复不计（OC05）。规则集 IMP-702.1（研究人员指示实施，RD-015）：任何 S1 宝珠的改名、描述、价值、stackable、停用或删除均为 BLOCKING `OBJECTIVE_ITEM_DEFINITION_IMMUTABLE`，与引用状态无关，legacy R5 与目标世界上下文均已单元测试；冒充的新物品可创建但不计入胜利。Godot 重跑中改 stackable 与停用由该规则拒绝（OC07、OC09）。旧规则集指纹与 67 份历史审计判定可复现 | `backend/tests/test_imp702_objective_rule.py`、`R/objective-rule/historical_replay.json`、`R/objective-rule/orb_integrity_audit_rule_imp702_1.json`、`R/rerun-20261205-feedback-2/orb-objective/orb_objective_results.json` |
| AC-07 | 宝珠进度来自权威状态 | PASS | 进度由已提交背包派生；每次获得在同一事务中写入引擎保留的因果记录；HUD 宝珠 n/4（OC01、OC03、OC08） | `R/orb-objective/orb_objective_results.json` |
| AC-08 | 生成架构不能直接伪造宝珠收集结果 | PASS | 写背包（PROTECTED_PATH_WRITE）、写胜利 flag（ENGINE_RESERVED_FLAG_WRITE）、世界事件效果写胜利 flag（ENGINE_RESERVED_FLAG_EFFECT）均 REJECTED_KEEP_S1；对话宣告胜利只是普通 flag（OC02、OC04、OC06） | `R/orb-objective/orb_objective_results.json`、`R/orb-objective/backend-audit/` |
| AC-09 | 收集顺序不被硬编码 | PASS | 宝珠探针顺序为火、风、水、土；B1 为火、水、风、土；两者都由引擎判胜（OC13、B12） | `R/orb-objective/orb_objective_results.json`、`R/human-control-full-adventure/b1_full_adventure_results.json` |
| AC-10 | 宝珠获取位置和获取方式不被提前写死 | PASS | S0 中无宝珠放置（IW04、IW08）；B1 四颗宝珠分别来自遭遇掉落拾取、任务奖励、对话选择、遭遇击败触发的世界事件，位置由人工响应决定（B02、B05、B07、B11、B13） | `R/human-control-full-adventure/b1_full_adventure_results.json` |
| AC-11 | 后续地区通过正式动态更新机制创建 | PASS | 三个生成区域均由检查点响应经 Validator 与原子提交创建（B00、B03、B06；后端审计 VALIDATED_UPDATE） | `R/human-control-full-adventure/backend-audit/`、`R/runtime-tests/summary.json` |
| AC-12 | 玩家能够实际进入动态生成地区 | PASS | 通过生成出口节点完成真实场景切换并在生成区域中战斗、对话（B02、B05、B07）。研究人员 B1 键盘试玩中三个生成区域均被步行进入（region_visit：灰烬荒原、潮汐洞窟、风语高地） | `R/human-control-full-adventure/b1_full_adventure_results.json`、`R/manual-playtest/analysis/manual_playtest_analysis.json` |
| AC-13 | 区域连接及返回正常 | PASS | 圣殿↔灰烬荒原、圣殿↔潮汐洞窟、潮汐洞窟↔风语高地；从生成区域返回圣殿时两个生成出口与 NPC 仍在（B04、B15） | `R/human-control-full-adventure/b1_full_adventure_results.json`、`R/dynamic-regions/region_topology.json` |
| AC-14 | 世界历史具有持久性 | PASS | 回访潮汐洞窟：敌人保持击败、任务保持完成、NPC 保留（B09）；死亡后世界与宝珠保留（OC10） | `R/human-control-full-adventure/`、`R/orb-objective/` |
| AC-15 | 动态 NPC、对话、任务、物品、事件可以实际运行 | PASS | 生成 NPC 对话（B01）、必做任务接受与提交（B05）、条件对话选择（B07）、遭遇掉落（B02）、世界事件（B11）；能力使用统计见 `capability_usage` | `R/human-control-full-adventure/b1_full_adventure_results.json` |
| AC-16 | 连续多轮内容生成和提交正常 | PASS | B1 自动化一局 10 个检查点：4 次 VALIDATED_UPDATE、6 次合法 no_update；研究人员手动一局 9 个检查点：4 次 VALIDATED_UPDATE（v2、v7、v16、v21）、5 次合法 no_update；检查点合并、延后、过期重排（CP04–CP07） | `R/human-control-full-adventure/`、`R/continuous-generation/checkpoint_policy_results.json`、`R/manual-playtest/analysis/manual_playtest_analysis.json` |
| AC-17 | 非法候选不会污染世界 | PASS | 五类伪造候选均保持 S1（OC02、OC04、OC06、OC07、OC09）；A1 拒绝后 S1 版本与哈希不变（A1-2）；失败检查点无重试、无隐藏内容（CP08） | `R/orb-objective/`、`R/human-control-legacy/a1-archived/`、`R/continuous-generation/` |
| AC-18 | 重复宝珠不会增加唯一收集数量 | PASS | 重复火之宝珠被 EffectExecutor 拒绝，计数与因果记录不变（OC05） | `R/orb-objective/orb_objective_results.json` |
| AC-19 | 未集齐四颗宝珠不能通关 | PASS | 3/4 无胜利、无 goal_completed（OC08、B10） | `R/orb-objective/`、`R/human-control-full-adventure/` |
| AC-20 | 实际集齐四颗宝珠后由引擎触发胜利 | PASS | 4/4 时恰好一次 goal_completed 提交与胜利 flag；胜利界面显示收集顺序与最终状态哈希；胜利后不再生成（OC12–OC15、B12） | `R/orb-objective/`、`R/human-control-full-adventure/` |
| AC-21 | Human Control 使用正式生成响应处理链路 | PASS | 注入点为模型响应边界（`ReplayModelClient` + `MockProvider`）；原文经严格 JSON、BaselineProposal、B0、Shared Validator、HTTP、CAS、staging、原子提交；审计记录 `generation_source` | `backend/app/services/g1_replay.py`、`backend/tests/test_imp702_replay.py`、`R/human-control-legacy/a1-archived/backend-audit/`、`R/human-control-full-adventure/backend-audit/` |
| AC-22 | Human Control 不绕过 Validator | PASS | 人工对照的伪造候选被 Shared Validator 拒绝（OC02–OC09）；作者第一次 B1 尝试因 UNRESOLVED_TEMP_ID 被同一链路拒绝并原样保留 | `R/orb-objective/backend-audit/`、`R/full-adventure-authoring-attempts/attempt-01/` |
| AC-23 | 旧 R5 原始输出失败可以复现 | PASS | 重建的 S1 上下文与 R5 记录一致（哈希 `sha256:c372a0f0…b730`）；原文回放得到 REJECTED_KEEP_S1、QUEST_FEASIBILITY_UNMODELLED，与 R5 原审计相同（R02、A1-1–A1-3） | `R/human-control-legacy/a1-archived/` |
| AC-24 | 人工修正的 R5 能够形成实际 S2 及玩家交互 | PASS | 同一 S1 上 HUMAN_CORRECTED_MODEL_OUTPUT 形成 S2，内容与 IMP-701 离线反事实 S2 一致；钥匙经真实对话获得，火钥任务完成，药草任务与奖励保留（A2-1–A2-6） | `R/human-control-legacy/a2-corrected/` |
| AC-25 | 新环境人工完整冒险能够实际通关 | PASS | 自动化探针在真实引擎中完成四宝珠冒险并由引擎判胜（B00–B15）；研究人员 2026-12-05 以键盘正常游玩通关 B1（零真实 API）：四颗宝珠经拾取、任务、对话、战斗后事件获得，goal_completed 于 4/4（v25）记录，距会话开始 90.9 s。胜利界面内容未报告、MP 项目部分覆盖（见文末）；B1 内容由编码代理编写（U-31），本项只证明可通关 | `R/human-control-full-adventure/`、`R/manual-playtest/b1-20261205T063251Z/`、`R/manual-playtest/analysis/manual_playtest_analysis.json` |
| AC-26 | 人工完整冒险未使用预加载固定剧情 | PASS | S0 只有圣殿（IW04）；每段内容在对应检查点经验证提交；脚本步骤按 `when`/`require` 匹配实际状态，不匹配时只回 no_update、不前进（B14） | `R/human-control-full-adventure/b1_full_adventure_results.json`、`backend/app/services/g1_replay.py` |
| AC-27 | 所有生成架构共享统一游戏规则 | PARTIAL | Human Control 与 G1（mock 与真实模型）共用 profile、CheckpointPolicy、WorldContext、Validator（IMP-702.1）、Applier、胜利规则；G1 已在正式环境中以真实模型运行，研究人员亲自游玩并通关（`real-20261205T120925Z`，RD-021、RD-022）；G4 尚不存在（IMP-801），因此仍为 PARTIAL | `fyp/docs/phase7/IMP-702_Architecture_Delta.md`、`R/continuous-generation/`、`R/first-real-victory-review/archive_manifest.json` |
| AC-28 | 历史 Prompt 保持可复现 | PASS | `backend/app/llm/prompts.py` 与 G1 Prompt 定义未修改；默认仍为 PROMPT v1.1，v1.1/v1.2 渲染与哈希测试在全量 pytest 中通过；A1 重建的 R5 上下文与记录一致 | `backend/tests/test_imp701.py`、`R/regression/pytest_venv.txt`、`R/human-control-legacy/a1-archived/` |
| AC-29 | R1–R5 原始证据完整保留 | PASS | 受保护集合（含 `fyp/results/phase7/imp701/**`）495 个文件哈希不变 | `R/audit/historical_evidence_hashes_verify.json` |
| AC-30 | NCC 样本分类正确保留 | PASS | NCC 索引文件未变；未新增 Gold Standard 标记；A1/A2 标记 `counts_as_llm_success=false`、`counts_as_rq2=false` | `fyp/results/phase7/imp701/natural_conflict_candidates_index.json`、`R/human-control-legacy/*/` |
| AC-31 | 全部未关闭 U/MI 问题保留 | PASS | U-01..U-40 连续保留（反馈轮新增 U-33、U-34；实流程轮新增 U-35、U-36；首次真实通关审查新增 U-37–U-39，U-36 仅按其登记问题关闭并附证据；开场失败诊断新增 U-40；U-25、U-29 Integration-tested 未关闭）；U-15、U-16、U-18、U-19、U-21、U-22 Open，U-20 Unit-tested，DEC-U10 Open；冻结 MI 登记未修改 | `fyp/docs/development_issue_register.json`、`backend/tests/test_issue_register.py` |
| AC-32 | Python 和 Godot 回归测试完成 | PASS | Python 3.13 / 3.14 全量通过；原游戏、IMP-401、IMP-501、IMP-701（coin、quest_milestone）、IMP-702 全部运行；失败项均为已记录的既有失败。反馈轮重跑：pytest 740/740（两版本）、IMP-702 八个探针 96/96、IMP-401 与 Gate F 一致、IMP-501 132/132、IMP-701 全部通过；原游戏 `shutdown_leak` 再次 FAIL，经复现为非确定性退出泄漏（基线亦为 FAIL） | `R/regression/regression_summary.json`、`R/rerun-20261205-feedback-2/regression/regression_summary.json` |
| AC-33 | 实际人工试玩入口已经提供 | PASS | `fyp/tests/imp702/start_playtest.zsh` 三种模式（r5-archived、r5-corrected、b1）；`--check` 均通过（后端健康检查、导入、无头冒烟） | `fyp/tests/imp702/start_playtest.zsh`、`fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md` |
| AC-34 | 研究人员可以在零真实 API 条件下试玩 | PASS | 入口清除 `FYP_LLM_API_KEY`、设置 `FYP_LLM_REAL_CALLS=0` 与 replay 模式；研究人员 2026-12-05 实际窗口试玩 b1 一次、r5-corrected 两次，全部后端审计为 `MOCK_MODEL_CALL`，REAL_MODEL_CALL 0 | `R/manual-playtest/README.md`、`R/manual-playtest/analysis/manual_playtest_analysis.json` |
| AC-35 | 研究文档全面同步最新决策 | PASS | 文档同步矩阵与冲突搜索 | `fyp/docs/phase7/IMP-702_Documentation_Synchronisation_Report.md`、`R/documentation-sync/conflict_search.json` |
| AC-36 | 历史文档未被无记录覆盖 | PASS | 冻结 `docs/Task_3.*` 无改动；阶段报告与历史证据哈希不变；交接文档 EOF 追加并逐次校验前缀（Gate A、Gate G；之后反馈轮、实流程轮、首次真实通关审查各一次，五条记录逐字节连续） | `R/audit/historical_evidence_hashes_verify.json`、`R/documentation-sync/handoff_append_gate_a.json`、`R/documentation-sync/handoff_append_gate_g.json`、`R/documentation-sync/handoff_append_first_victory.json` |
| AC-37 | 实验设计明确区分冻结 S1 比较与完整冒险评价 | PASS | Task 3.9 增补与 RD-009 | `fyp/docs/phase7/addenda/Task_3.9_Experiment_Addendum.md`、`fyp/docs/research_decision_register.md` |
| AC-38 | Human Control 未被错误视为正式架构性能基线 | PASS | 来源标签与审计分离；报告与 Supervisor 材料明确其工程对照定位；冲突搜索无当前文档误述 | `fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md`、`R/documentation-sync/conflict_search.json` |
| AC-39 | 未进行未经批准的契约或验证政策变更 | PASS | 契约 v1.2.1、Prompt 文件未修改；`unknown_policy=reject`。唯一的 Validator 变更是研究人员指示实施的规则集 IMP-702.1（RD-015）：对所有生成来源相同，只增加阻断不放宽，`objective_item_integrity=False` 复现旧规则集与 R5 配置指纹 | `backend/app/core/version.py`、`backend/app/services/validator.py`、`R/objective-rule/historical_replay.json`、`fyp/docs/phase7/IMP-702_Implementation_Report.md` §13 |
| AC-40 | IMP-701 的历史 PARTIAL 结论未被错误改写 | PASS | RD-010、路线图、问题登记均保持 PARTIAL — Accepted for progression；IMP-701 报告未修改 | `fyp/docs/implementation_roadmap_current.md`、`backend/tests/test_decision_register.py` |
| AC-41 | 当前真实模型成功证据和人工成功证据得到明确区分 | PASS | `generation_source` 标签（ARCHIVED_MODEL_OUTPUT、HUMAN_CORRECTED_MODEL_OUTPUT、HUMAN_AUTHORED_CONTROL、MOCK_PLAYTEST_OUTPUT、REAL_MODEL_OUTPUT）。未经人工修正的真实成功提交已出现：`real-20261205T120925Z` 有 7 次 REAL_MODEL_OUTPUT 提交，五个区域可追溯到 provider response ID（外部对账 EXTERNAL_VERIFICATION_PENDING），与 B1（HUMAN_AUTHORED_CONTROL）分开记录 | `R/human-control-legacy/a2-corrected/backend-audit/`、`R/orb-objective/backend-audit/`、`R/first-real-victory-review/region_provenance.json`、`fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md` |
| AC-42 | IMP-801 准备状态得到实际评估 | PASS | 就绪评估与前置条件；首次真实通关后的研究启示与 readiness（U-37 修复时机、DEC-U10 / Pilot 待决定） | `fyp/docs/phase7/IMP-702_Implementation_Report.md` §9、`fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md` §12 |

## 人工试玩（单列）

研究人员人工试玩（2026-12-05，键盘正常游玩，零真实 API），与自动化传送探针分开记录。研究人员反馈：B1 可正常游玩完成、确有生成的后续内容、已通关、体验粗糙但动态冒险可运行；r5-corrected 在药草委托后看到 S2 v7 提交提示，但未能找到进入或完成后续任务的方法。只有研究人员反馈与会话证据共同支持的项目记 PASS；本轮没有任何项目满足该条件，因此没有 MP 项被记为 PASS。

| 项目 | 状态 | 依据 |
|---|---|---|
| MP-01 | NOT EXECUTED | 未试玩 r5-archived |
| MP-02 | NOT EXECUTED | 未试玩 r5-archived |
| MP-03 | PARTIAL | 两次 r5-corrected 会话均提交 S2 v7；第一次会话键盘接受「火焰之匙」并经对话「我去取钥匙。」获得钥匙（目标完成），未提交任务；第二次会话在新任务节点选「以后再说。」。研究人员报告找不到后续入口（U-33，引导缺口，非运行时缺陷） |
| MP-04 | PARTIAL | 会话记录中护符与药草仍在背包、药草委托已完成；研究人员未就此反馈，金币未核对 |
| MP-05 | PARTIAL | 会话 profile `goal_world_v1`，仅访问圣殿与三个生成区域，无旧关卡访问；研究人员未逐项报告初始物品与 HUD |
| MP-06 | PARTIAL | 开场完成为第一个检查点（v2 S2_COMMITTED，加入东门与守望者）；开场可读性未报告 |
| MP-07 | PARTIAL | 四种获取机制由会话记录确认（拾取 v7、任务 v16、对话 v21、战斗后事件 v24）；HUD 计数未报告 |
| MP-08 | PARTIAL | 圣殿↔灰烬荒原、圣殿↔潮汐洞窟双向往返均有记录；潮汐洞窟→风语高地有记录，风语高地→潮汐洞窟未发生；回访持久性未报告 |
| MP-09 | PARTIAL | goal_completed 只在 4/4 记录；研究人员确认通关（胜利界面出现），界面信息是否正确未报告 |
| MP-10 | PARTIAL | 研究人员评价“粗糙”，无具体卡顿或错位记录 |
| MP-11 | NOT EXECUTED | B1 会话无死亡 |
| MP-12 | NOT EXECUTED | 未在同一启动中开始新游戏重置 |

真实 Single-Agent 会话（2026-12-05，研究人员亲自游玩，`real-20261205T120925Z`）单独记录，不改写上表的 B1 / A1 / A2 状态：
- 进入全部五个生成区域，四颗宝珠均为守护者掉落拾取（风 v12、水 v19、火 v26、土 v33），v34 `goal_completed`（4/4），用时 179.7 s；
- 研究人员确认通关并接受该案例（RD-022）；
- 无死亡，未做新游戏重置。

见 `fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`。
