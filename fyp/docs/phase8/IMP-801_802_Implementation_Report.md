# FYP 计划核对与 G4 离线实现

日期：2026-12-17。工作区：`development`，基线 `cf44360`（2026-12-07，「单智能体框架搭建完成」）。本轮按明确的实现请求推进离线开发验收。研究者对 G1 交接和 IMP-702 验收矩阵的审核仍待确认，正式实验状态沿用当前路线图。

## 计划与证据

| 阶段 | 截至 12 月 17 日的进展和依赖 | 依据 |
|---|---|---|
| 开题、设计 | 开题第 2–3 页确定 RQ1 增量协调、RQ2 局部修复，预计 2027 年 2 月底前完成主要开发、3 月起开展 Pilot。开题的 Unity 与技术讨论基线中的程序化 Coordinator 属早期方案，已落地的游戏是 Godot 4.3。现行 Task 3.10 采用 LLM Manager 加规则调度器。 | [开题原件](../../../../Project%20Proposal/Multi-Agent%20Coordination%20for%20Generative%20Game%20Content.pdf)、[技术讨论基线](../../../../Project%20Proposal/FYP_Direction_C_Technical_Baseline_v1.0.md)、[系统设计](../../../docs/Task_3.10_Unified_Architecture/18_system_design_specification.md) |
| IMP-400/401/501/601/602 | 仓库审计、Godot 导出、原子提交、补丁与共享校验已有实现。依次可追到 `720c252`、`81d185a`、`5279ad9`、`795204c`。IMP-401/501 为有受控边界的 PASS，U-01 仍是 Unit-tested。 | [当前路线](../implementation_roadmap_current.md)、[IMP-501](../phase5/IMP-501_Implementation_Report.md)、[IMP-602](../phase6/IMP-602_Implementation_Report.md) |
| IMP-701/702 | IMP-701 保留 PARTIAL — Accepted for progression。IMP-702 把实验载体改为固定圣殿起点、四宝珠终点和动态中间章节。真实首通是一次开发诊断（RD-022），IMP-702 维持 PASS 40 / PARTIAL 2，人工项目仍有待补。RD-023 批准 G1 Prompt 1.3，RD-024 批准开场可玩性门禁，正式开场按单次尝试统计，试玩重试按尝试分记。 | [IMP-701](../phase7/IMP-701_Implementation_Report.md)、[验收矩阵](../phase7/IMP-702_Acceptance_Matrix.md)、[研究决策](../research_decision_register.md) |
| 12 月后续 G1 诊断 | Bryan 双选择对照证实玩家选项改变对白、状态和后续请求。两条真实续章中一条契约拒绝，一条明确无更新。12 月 15 日出口配对的三组预算内提交分别为 0/4、1/4、3/4，属于专用 G1 诊断。12 月 17 日还有本地 HUD 和局部出口补丁试玩档。12 月 15 日任务笔记的 G1 交接和离线开工条件仍为 open，U-37 已实现并离线复核，本轮另复跑其 Godot 回归。 | [选择对照](../phase7/Bryan_Choice_Comparison.md)、[出口诊断](../../results/phase7/imp702/g1-exit-repair-experiment-20261215/README.md)、[试玩档目录](../../results/phase7/imp702/manual-playtest/)、[开工审核待办](../../../../../../TaskNotes/Tasks/FYP｜审核%20G1%20交接并确认%20IMP-801%20开工范围.md)、[问题登记](../development_issue_register.md) |
| IMP-801/802 | IMP-801 的依赖提取、影响识别、动态计划、验证和有界波次调度已在项目运行代码接通。IMP-802 的三个专家、冲突聚合、共享校验和客户端链路已达离线开发验收。冻结规范中 IMP-802 顺序依赖 IMP-801。 | [RQ1 规范](../../../docs/Task_3.10_Unified_Architecture/06_rq1_coordination_specification.md)、[架构增量 §6](../phase7/IMP-702_Architecture_Delta.md)、[离线证据](../../results/phase8/imp801/verification_summary.json) |
| 后续阶段 | IMP-901/902 局部修复、IMP-1001 实验运行器、IMP-1002 Pilot 仍待实施。正式模型、快照和思考模式 DEC-U10 待审，U-27/29 预算待选，U-39 会话证据缺口及 U-41 事件功能模型仍 Open。人工标注、伦理和试玩仍按原路线。Interim Report 课件列 12 月 22 日 15:00。 | [当前路线](../implementation_roadmap_current.md)、[实验口径](../../../docs/Task_3.10_Unified_Architecture/09_experiment_integration.md)、[开发问题登记](../development_issue_register.md) |

核对从知识库 AGENTS、课程导航和本地 TaskNotes 开始。工作区原有修改包括 G1 输出转换、研究者 HUD、IMP-702 探针及启动器，并含未跟踪 G1 诊断档和文献材料。这些作为现状证据保留。本次提交范围以新 G4 代码、共用入口、三个 Godot 接入点及对应测试为准，Git 索引未变。

## 实现

| 步骤 | 输入、输出与约束 |
|---|---|
| 依赖提取 | 复用引用目录，从 S1 七领域构建 `ContentDependencyGraph`，以域、ID、引用字段区分显式引用与功能前置，记录允许循环的强连通分量。历史、运行时和局部引用的事实继续由完整 WorldContext 提供。 |
| LLM Manager | 看完整 WorldContext 和确定性依赖图，按请求与观察 ID 返回 `ImpactAnalysis`。语义候选边只存在当前检查点的分析记录。无更新走同一个共享空包校验，仅用一次 Manager 调用。需要更新时，Manager 返回绑定 S1 的 `TaskPlan`。 |
| 计划与波次 | 强制检验任务 ID、Agent 领域、写集、上游输出声明、临时 ID 所有权和 DAG。并行就绪组写集不能重叠，读写重叠留痕。最多 8 个任务，同波按稳定顺序至多并发 3 个。专家读取各自任务、完整 S1、预分配的符号 ID 和直接上游的已验未提交 `AgentOutput`。输出标签映射到上游 `AgentOutput` 工件。 |
| 世界与战斗 | `agent_world_combat` 负责区域、遭遇和物品定义。 |
| NPC 与叙事 | `agent_npc_narrative` 负责 NPC、对话及范围内的 NPC runtime／阵营亲和度补丁。 |
| 任务与事件 | `agent_quest_event` 负责任务、事件及范围内的游戏 flag。 |
| 输出与合并 | 校验 Agent、任务与每个操作的来源、领域、写路径及临时 ID 归属。聚合保留 `agent_id`、`task_id`，相同叶写入去重并记录所有写入者，父子冲突、异值、删除冲突、重复创建显式拒绝。复用 PatchProcessor 两阶段 `$tmp_*` 解析，允许跨任务相互引用。 |
| 失败与预算 | 上游失败阻断后继。一整个失败计划的候选废弃，最多一次带失败证据的 RQ1 重规划。全程共享 ExecutionBudget、超时和取消令牌。取消和预算拒绝停止生成，失败不给 Godot envelope。内部重规划与新的玩家检查点、开场尝试、API 重试和 RQ2 分开计量。 |
| 状态与客户端 | 后端只持有本检查点的 S1 输入及候选。Godot 的 WorldRegistry 持有已提交世界。统一入口 `POST /v1/world/update`、轮询和取消工作流沿用原协议。G4 使用同一套 v1.2.1、Shared Validator（UNKNOWN 拒绝）、开场路径检查、Godot 出生点／物理验证、CAS、S2 哈希和胜利规则。 |
| 可观测性 | 后端记录图、影响分析、每版 DAG、波次、读写交叉、失败及去重、每次模型响应和用量、B0、Validator 报告及 ExecutionTrace。记录已报告 token，另记预算中的未知用量预留。后端的 `CANDIDATE_READY` 仅表示可交给 Godot，实际提交以客户端 S2 遥测为准。G4 mock、G4 real 和 G1 使用各自的证据目录。 |

[依赖提取](../../../backend/app/services/dependency_graph.py) · [计划校验和聚合](../../../backend/app/services/task_coordination.py) · [G4 生成器](../../../backend/app/services/multi_agent.py) · [入口](../../../backend/app/api/world_update.py) · [Godot 绑定](../../../Scripts/World/generated_checkpoint.gd)

## 复现

使用 Python 3.13/3.14、锁定依赖和 Godot 4.3。从仓库根目录执行，使用新的输出目录。

```sh
python3.13 -m venv /tmp/fyp-g4-venv
/tmp/fyp-g4-venv/bin/python -m pip install -r backend/requirements-lock.txt -e backend
fyp_python=/tmp/fyp-g4-venv/bin/python
"$fyp_python" -m pytest backend/tests -q
"$fyp_python" fyp/tests/imp801/run_g4_runtime.py --output "$(mktemp -d)"
"$fyp_python" fyp/tests/imp702/run_imp702.py \
  --only g1_opening_e2e g1_opening_recovery g1_opening_cancel \
  --backend-python "$fyp_python" --output "$(mktemp -d)"
```

若要用生成的 fixture 在窗口里复核，可将上一条 G4 runner 的输出目录设为 `fyp_g4_out`，以同一个架构值启动服务和客户端。将 `GODOT_BIN` 设为 Godot 4.3 可执行文件。

```sh
FYP_GENERATION_ARCHITECTURE=G4 FYP_G4_MODE=mock FYP_LLM_REAL_CALLS=0 \
FYP_G4_MOCK_SCRIPT="$fyp_g4_out/scripted_model_responses.json" \
FYP_G4_EVIDENCE_DIR="$fyp_g4_out/window-audit" \
"$fyp_python" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8797 --workers 1
```

```sh
FYP_GENERATION_ARCHITECTURE=G4 FYP_G4_MODE=mock FYP_WORLD_PROFILE=goal_world_v1 \
FYP_BACKEND_URL=http://127.0.0.1:8797 "$GODOT_BIN" --path "$PWD"
```

离线测试用手写调度／失败响应和由 G1 历史响应拆分的内容。G4 数据标为 `MOCK_MULTI_AGENT_OUTPUT`，Godot 物理、生产 HTTP 路由、严格解析、校验及 CAS 实际执行。冻结 `dev_rq1_002` 用同一 S1 和共享 Validator 跑 G1/G4 脚本输出，两个候选哈希一致。测试覆盖循环、依赖声明、并发波次、越权失败、重规划、预算拒绝、取消、临时 ID 及 G1 回归。原始 G1 存档未改动。

Python 3.13.0 和 3.14.11 的后端全量测试各有 787 项通过，其中 G4 23 项。Godot 4.3 的 G4 两个探针 6 项通过，Python 复核 5 项通过。G1 开场、恢复和取消三个探针共 18 项通过，Python 复核 6 项通过。G4 成功局从 S1 v2 提交至 S2 v3，进入新区域后由 Manager 选择无更新，随后接受任务触发第二次提交至 v6。持续越权的开场运行一次重规划后停在原 S1 v2，玩家控制未释放。完整运行产物路径、哈希及终止证据见 [验证摘要](../../results/phase8/imp801/verification_summary.json)。

当前仅验证实际 provider 配置的禁用路径，发送数为零。显式 G4 实时开发模式复用既有开发模型配置，要求 `FYP_G4_MAX_CHECKPOINT_COST_USD` 及既有 LLM 授权环境变量，默认每服务进程一个检查点。若配置 `FYP_G4_SESSION_MAX_CHECKPOINTS` 和 `FYP_G4_SESSION_MAX_COST_USD`，后端每个检查点按上限预留、按实际预算账本结算。默认 60 秒、最多 19 次模型请求、单次输出上限 2,048。这些是可复现的开发值，正式自然预算与计算匹配分别依实验协议在 DEC-U10/Pilot 确定。完整 S1 多次进入模型，较长会话的延迟和成本、实时模型的结构服从率、RQ1 效果与正式容量仍待验证。
