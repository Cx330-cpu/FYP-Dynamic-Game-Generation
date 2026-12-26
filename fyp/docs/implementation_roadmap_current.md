# 当前实施路线图（Current Implementation Roadmap）

- 版本：2026-12-17（记录 IMP-801/802 离线开发验收；IMP-702 的人工审核状态保留）
- 冻结基线：`docs/Task_3.10_Unified_Architecture/13_implementation_roadmap.md`（v1.2.0，保持不变，作为历史设计路线）
- 本文件是当前有效路线；与冻结路线的唯一结构差异是新增 IMP-702（编号此前未被使用）。决策依据：`fyp/docs/research_decision_register.json` RD-011。

| 任务 | 名称 | 状态 | 证据 / 说明 |
|---|---|---|---|
| IMP-400 | 仓库审计 | 历史（完成） | `IMP-400_Repository_Audit/`、交接 A045–A049 |
| IMP-601 | Patch Processor / 保护路径 | PASS（历史） | `fyp/docs/phase6/IMP-601_Implementation_Report.md` |
| IMP-401 | Godot WorldContext 导出 | PASS（有受控边界，第 2 轮；历史） | `fyp/docs/phase4/IMP-401_Implementation_Report.md` |
| IMP-602 | Shared Validator | PASS（历史；U-01 Unit-tested 未关闭） | `fyp/docs/phase6/IMP-602_Implementation_Report.md` |
| IMP-501 | AtomicPatchApplier 与真实 S2 | PASS（有受控边界；历史；未关闭项保持） | `fyp/docs/phase5/IMP-501_Implementation_Report.md` |
| IMP-701 | Single-Agent Baseline（G1） | **PARTIAL — Accepted for progression to IMP-801**（不改写） | `fyp/docs/phase7/IMP-701_Implementation_Report.md`；NCC 索引 `fyp/results/phase7/imp701/natural_conflict_candidates_index.json` |
| **IMP-702** | Goal-oriented Dynamic Game Environment & Controlled Runtime Demonstration | **PARTIAL — 自动化验收完成，待研究者审核与其余人工检查**（Gate A–G 已实施；反馈轮：研究人员 B1 人工通关，MP 部分覆盖；实流程轮：真实 Single-Agent 冒险由研究人员亲自游玩通关并经证据审查接受为开发诊断成功案例，RD-022） | `fyp/docs/phase7/IMP-702_Implementation_Report.md`、`IMP-702_Acceptance_Matrix.md` |
| IMP-801 | Dependency-aware Multi-Agent 架构（G4） | 开发实现完成，AT-SCH-001 离线通过 | [实现与计划核对](phase8/IMP-801_802_Implementation_Report.md)。待研究者完成 G1 交接和正式运行前审核（RD-022） |
| IMP-802 | RQ1 集成 | 开发实现完成，共享校验和 Godot 离线通过 | [验证摘要](../results/phase8/imp801/verification_summary.json)。三类专家、G4 聚合及正常检查点已接通，真实模型与 Pilot 待验证 |
| IMP-901 | RQ2 局部修复 | 未开始 | |
| IMP-902 | RQ2 集成 | 未开始 | |
| IMP-1001 | 实验运行器 | 未开始（U-10 保持 Integration-tested 至此） | |
| IMP-1002 | Pilot 与正式实验 | 未开始（MI-025 伦理范围、U-30） | |
| 后续 | 论文、演示与交付 | 未开始 | |

## IMP-702 范围

固定初始世界（序章圣殿）+ 固定终点（四宝珠）+ 动态中间冒险；原关卡移出正式运行时（legacy profile 保留）；确定性胜利；统一检查点；Human Output Control（A1/A2/B1）；文档同步。不实现 IMP-801、RQ2、真人实验；不调用真实 API；不改契约 v1.2.1、Shared Validator 语义与 `unknown_policy=reject`。

## IMP-702 结果（Gate G，2026-12-05）

验收：AC-01..AC-42 中 PASS 37、PARTIAL 5（AC-04、AC-06、AC-25、AC-27、AC-34）、FAIL 0、NOT EXECUTED 0、NOT APPLICABLE 0；人工试玩 MP-01..MP-12 单列为 NOT EXECUTED（`IMP-702_Acceptance_Matrix.md`）。Godot 探针 7 个、检查 90/90；Python 3.13 / 3.14 各全量通过；原游戏、IMP-401/501/701 回归与基线一致（`fyp/results/phase7/imp702/regression/regression_summary.json`）。真实 API 调用 0。

## IMP-702 研究人员反馈轮（2026-12-05）

研究人员以键盘人工通关 B1（零真实 API）；r5-corrected 的 S2 v7 已提交，后续任务可完成但缺少引导（U-33）。验收改为 PASS 40、PARTIAL 2（AC-04、AC-27）；MP-01..MP-12 逐项为 PARTIAL 8、NOT EXECUTED 4。规则集 IMP-702.1（宝珠定义不可变，RD-015）与多轮 Adventure Session（RD-019，U-29）已实施并验证；正式四宝珠 Single-Agent 测试的配置、预算与启动方式已准备，等待授权（实施报告 §13.6）。重跑：pytest 740/740（两版本）、IMP-702 探针 96/96、历史回归与基线一致（`fyp/results/phase7/imp702/rerun-20261205-feedback-2/regression/regression_summary.json`）。真实 API 调用 0；IMP-801 未开始。

前置条件状态更新：第 2 项部分满足（B1 已人工通关，MP 尚有 PARTIAL / NOT EXECUTED 项）；第 3 项已决定并实施（规则集 IMP-702.1）；第 4 项已给出预算方案与 40k 上限选项，待研究人员决定。

## IMP-702 实流程轮与首次真实通关审查（2026-12-05）

实流程轮（RD-021）：研究人员授权真实调用以跑通流程。三次自动试运行未获得宝珠；随后研究人员亲自游玩真实会话 `real-20261205T120925Z` 并通关：
- 五个生成区域均来自开场一次真实响应；
- 7 次提交，未经人工修正；
- 四颗宝珠都是守护者掉落；
- v34 `goal_completed`。

首次真实通关审查（RD-022，零真实 API）完成了归档、来源核查、更新 / 失败 / 并发 / 计量分析和 B1 对照（`IMP-702_First_Real_Single_Agent_Victory_Report.md`）。处理结果：
- U-36 关闭；
- 新登记 U-37（P1，检查点观察导出，IMP-801 正式运行前修复）、U-38、U-39；
- 停止以通关为目标的 Single-Agent 试错；
- 验收状态数不变（PASS 40、PARTIAL 2：AC-04、AC-27）；
- IMP-701 保持 PARTIAL — Accepted for progression；DEC-U10 Open。

前置条件状态更新：
- 第 2 项：真实冒险也已由研究人员亲自游玩通关，MP 仍有 PARTIAL / NOT EXECUTED。
- 第 4 项：实测本地估算输入在第 24 版后超过 40k（U-27），冒险会话上限已按 RD-021 使用；正式上限仍待 DEC-U10 / Pilot。
- 新增第 7 项。

## 首次通关后的本地会话记录（2026-12-05 23:37，北京时间）

数据来自 `fyp/results/phase7/imp702/single-agent-adventure/` 下各会话的遥测。首次通关后的六个 real 会话均以 `window_closed` 结束，宝珠数均为 0。20:20 启动的会话（`real-20261205T122009Z`）提交了 1 次更新；20:21 的会话及 23:33–23:36 启动的四个会话均在开场收到 `REJECTED_KEEP_S1`，提交数为 0。这些记录补充了开发试玩情况，尚无对应的正式重复实验或验收状态变更。

## IMP-702 G1 开场与后续推进（2026-12-06）

正常「新冒险」入口已加入开场暂存、出生点可玩性核验、原子提交及持续重生成。真实试玩的开场与后续章节默认只记账，不以局数、次数或费用拒绝生成。正式实验可显式启用预算并设为单次开场。U-37 的观察匹配和 U-40 的开场停滞均有 Godot 离线证据。Prompt 1.3 与类型化输出用于 G1，G4 可复用共享语义。真实模型遵从率和 Pilot 配置待在线评估，U-41 继续作为独立的 Validator 精度问题。证据及启动命令见 IMP-702 实施报告第 18 节和试玩指南。

## IMP-801/802 正式运行与实验前待审事项

1. IMP-702 Gate G 验收矩阵经研究者审核。
2. 研究者人工试玩（U-32，MP-01..MP-12）或明确接受仅自动化证据。
3. U-25 宝珠完整性规则提案的审核结论（实施或不实施都需记录）。
4. U-27 预算：B1 四次更新后已达 40k 真实上限的 0.914；真实全流程运行前需要上下文/预算决定（U-29 同时决定逐会话调用预算）。
5. U-31：B1 人工对照内容由编码代理编写，引用前需研究者审核。
6. DEC-U10 仍 Open，不因 IMP-702 改变。
7. 首次真实通关审查（RD-022）仍需研究者最终审核。U-37 已离线复核。
8. 确认正式实验采用一次开场尝试，并为 RD-023 / RD-024 的在线评估确定样本、预算和指标。
9. 世界事件效果未建模导致 UNKNOWN（U-41）是否在 IMP-801 前处理（需要新的 RD 与回归），由研究者决定；见 `phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`。

2026-12-17 的离线验收复用了正式运行入口和 Godot 检查点，由脚本响应模拟模型。U-37 回归再次通过。MI-018 的调度保护已有运行代码和自动化证据。U-41 保持现行 UNKNOWN 拒绝行为，预算、模型和正式实验协议待研究者审核。
