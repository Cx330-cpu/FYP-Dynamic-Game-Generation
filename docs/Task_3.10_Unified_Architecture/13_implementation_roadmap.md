# File 13 — Implementation Roadmap（Task 3.10.10）

本路线图严格保留项目既有的 **Phase 4–11** 结构，采用**薄垂直切片（Thin Vertical Slice）**尽早贯通 `Godot S1 -> FastAPI -> Single-Agent -> SharedValidator -> Godot S2`，避免一次性实现全部七领域或重复造轮子，同时绝不取消已确认的七领域最终目标。全部 13 个 Coding Agent 任务的独立 Markdown 说明位于 `implementation_tasks/`，机器可读依赖图见 `machine_readable/implementation_task_graph.json`。

## 1. 开发任务依赖关系图（Mermaid）

```mermaid
flowchart LR
    IMP400["IMP-400: Repo Inspection (Phase 4 Entry)"] --> IMP401["IMP-401: Godot WorldRegistry & Hash (Phase 4)"]
    IMP400 --> IMP601["IMP-601: Python v1.2 Contracts & PatchProcessor (Phase 6)"]
    IMP601 --> IMP602["IMP-602: Layer A Validator & Budget (Phase 6)"]
    IMP401 & IMP601 --> IMP501["IMP-501: Godot Loaders, AtomicApplier & HTTP (Phase 5)"]
    IMP501 & IMP602 --> IMP701["IMP-701: G1 Baseline & Vertical Slice E2E (Phase 7)"]
    IMP602 --> IMP801["IMP-801: RQ1 Manager, DAG & Scheduler (Phase 8)"]
    IMP801 --> IMP802["IMP-802: RQ1 3 Agents & Aggregator G4 (Phase 8)"]
    IMP602 & IMP802 --> IMP901["IMP-901: RQ2 Layer B Critic, ScopeEnforcer & IntentGate (Phase 9)"]
    IMP901 --> IMP902["IMP-902: RQ2 Repair Loop & R1/R2/R3 (Phase 9)"]
    IMP701 & IMP802 & IMP902 --> IMP1001["IMP-1001: Experiment Runner, GT Isolator & Metrics (Phase 10)"]
    IMP1001 --> IMP1002["IMP-1002: Pilot Study, Natural Conflicts & Formal Eval (Phase 10)"]
    IMP501 & IMP1002 --> IMP1101["IMP-1101: 7-Domain Polish, Thesis Fixes & Demo (Phase 11)"]
```

## 2. 分阶段任务清单与完成标准（Phase 4–11）

| 阶段 | 任务 ID | 核心目标与产出 | 前置依赖 | 可并行 | 阶段完成标准（Exit Gate） |
|---|---|---|---|---|---|
| **Phase 4** Reusable Game Framework | `IMP-400` | 实地盘点 `FYP-Dynamic-Game-Generation`（Commit、场景、Autoload、后端现状） | 无（首任务） | 否 | 产出真实 As-is → Target 映射表，不假设为原始 Arcane Quest |
| **Phase 4** | `IMP-401` | Godot `WorldRegistry`、`StateExporter` 与跨语言规范化哈希 | `IMP-400` | 是（与 `IMP-601`） | Godot 导出 S1 通过 `v1.2.0` 校验且跨语言哈希测试向量一致 |
| **Phase 5** Dynamic Content Runtime | `IMP-501` | 动态加载器、`AtomicPatchApplier`（Preflight/Staging/Commit/Rollback）与 HTTP 客户端 | `IMP-401`, `IMP-601` | 否 | `AT-GOD-001` 原子提交、失败回滚与过期补丁 CAS 拒绝通过 |
| **Phase 6** Agent Backend Infra | `IMP-601` | 移植 Task 3.10 `contracts/`、`PatchProcessor` 与 FastAPI 端点 | `IMP-400` | 是（与 `IMP-401`） | `AT-CON-001`/`002`、`AT-PAT-001` 在正式仓库 CI 全部 `PASS` |
| **Phase 6** | `IMP-602` | 移植 Layer A `SharedValidator`（关闭 `P0-001/002/005`, `P1-002/005`, `P2-002`）与 `ModelClient`/`Budget` | `IMP-601` | 是 | `AT-PAT-002`、`AT-DEP-001` 全部 `PASS` |
| **Phase 7** Single-Agent Baseline | `IMP-701` | 实现公平 `G1` 单智能体并跑通 **Thin Vertical Slice**（真实玩家行为 → Godot → FastAPI → G1 → Validator → Godot S2） | `IMP-501`, `IMP-602` | 否 | 实机完成至少 1 次完整端到端动态更新与交互 |
| **Phase 8** Dependency-aware Coord | `IMP-801` | 实现 `DependencyExtractor`、`LLMManager`、`TaskPlanValidator` 与波次 `RuleBasedScheduler`（含最多 1 次重规划） | `IMP-602` | 是（与 `IMP-501`/`701`） | `AT-SCH-001` 在正式仓库通过 |
| **Phase 8** | `IMP-802` | 实现 3 专业 Agent（World&Combat / NPC&Narrative / Quest&Event）与冲突检测 `OutputAggregator`（`G4`） | `IMP-801` | 否 | `G4` 在 E1 离线开发场景跑通并生成合法 `B0` |
| **Phase 9** Dependency-aware Repair | `IMP-901` | 实现真实 LLM Layer B Semantic Critic、两阶段 `ScopeEnforcer`（`P0-003`）与 `IntentGate`（`P0-004`/`P1-003`） | `IMP-602`, `IMP-802` | 否 | `AT-REP-001` 与 Layer B 误报反例测试通过 |
| **Phase 9** | `IMP-902` | 实现有界修复循环（$\le 3$ 轮、$\le 1$ 范围扩大）、`RepairPlan` 校验（`P1-001`）与 `R1/R2/R3` 适配器 | `IMP-901` | 否 | `AT-REP-002` 与 `R1/R2/R3` 冻结输入冒烟测试通过 |
| **Phase 10** Experimental Evaluation | `IMP-1001` | 集成迁移后 18 场景、`ExperimentRunner`、严格 GT 隔离、修正指标（`F1=0`, `RSR/CVOPR/EVCPR`）与成本分账 | `IMP-701`, `IMP-802`, `IMP-902` | 否 | `AT-MET-001`、`AT-ISO-001` 与干跑通过 |
| **Phase 10** | `IMP-1002` | 执行 Pilot（E1 36 + E2-A 24 + E2-B 63）、采集自然冲突、校准预算与正式实验（伦理确认后运行 E3-B） | `IMP-1001` + 用户审批 `DEC-U10` + 人工审核 `MI-024` | 否 | 真实实验数据落盘于 `results/real/`，无 Synthetic 混用 |
| **Phase 11** Final Demonstration | `IMP-1101` | 完善七领域空间布局渲染细节、修正论文文献错引（`MI-028`）与答辩可复现演示包 | `IMP-501`, `IMP-1002` | 否 | `AT-LIT-001` 通过，答辩演示稳定可复现 |

## 3. 阻塞边界说明（避免非核心工作阻塞科研实验）

- **不阻塞 Python 离线 Pilot（E1/E2-A/E2-B）**：七领域美术特效打磨、高级空间布局瓦片生成器与 E3-B 真人试玩均**不阻塞** Phase 8–10 的 Python 后端受控实验。
- **真正阻塞 Pilot 的前置项**：`IMP-601/602` → `IMP-801/802` → `IMP-901/902` → `IMP-1001` + 用户确认 `DEC-U10`（模型快照）+ 人工审核 18 份 GT（`MI-024`）。
