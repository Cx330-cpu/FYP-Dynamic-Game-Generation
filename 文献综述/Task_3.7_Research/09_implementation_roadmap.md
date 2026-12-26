# File 09 — Minimal Implementation Roadmap（最小可实施开发路线图）

**编制日期**：2026-12-02  
**核心原则**：遵守 Principle 2（Reuse Before Reinvention）与 Principle 6（Minimal Necessary Complexity）。优先支持**早期开展无 Godot 图形阻塞的 Python 端 RQ1 受控实验**，不要求 7 大游戏领域全部美术/关卡开发完毕后才启动科研评估。

---

## 1. 现有基础设施与 Task 3.6 必要修订前置依赖

在启动 Task 3.7 代码实现前，必须先完成 Task 3.6 审核登记的 5 项公共基础设施修订（作为 **Phase 0**）：
1. **内联展开 `world_context.json`**：移除 `content_definitions_ref`，确保 `WorldStateExporter` 输出完整 `content_definitions`（DD-01）。
2. **版本与哈希锚定后动作状态**：确认 `base_world_version` 与 `base_state_hash` 基于 Godot 已提交玩家真实行为后的快照计算。
3. **补丁合并语义规范化**：在 Python `PatchApplier` 与 Godot 端同步实现嵌套字典递归合并、数组整替换、`null` 显式保留及重复写入冲突报错。
4. **两阶段引用加载器**：支持先注册所有实体 ID（含解析后的 `$tmp_*`），再解析跨实体外键引用，原生兼容合法对象循环引用（EV-28）。
5. **PoC 测试隔离**：将玩家行为提交、合法补丁提交、非法内容拦截与过期补丁拦截拆分为独立可复现单元测试。

---

## 2. 模块分类总览（Reuse / Adapt / Engineer / Research）

| 分类 | 模块清单 | 参考来源 |
| :--- | :--- | :--- |
| **Direct Reuse** | `graphlib.TopologicalSorter`、`NetworkX`、`asyncio`、`Pydantic v2`、`jsonschema`、`FastAPI`、`pytest` | Python 标准库 / PyPI 官方库（EV-27） |
| **Adaptation Required** | 异步任务图分发器（`$task_id.outputs` 替换与有界重规划）；AOV 并行度/依赖复杂度指标脚本；DRILS 风格显式三元组序列化器 | LLMCompiler (EV-01), Flow (EV-11), DRILS (EV-06) |
| **New Engineering Required** | `ExplicitDependencyExtractor`、`SharedWorkspace`、`OutputAggregator`（带溯源与写冲突检测）、`ExperimentHarness`（统一记录 Token/延迟/日志与 Ground Truth 隔离） | 本阶段规范 File 02–06 |
| **Research Required** | `ManagerAgent`（Hybrid 影响识别 + 动态 DAG 规划 Prompt/Schema）、3 专业内容 Agent（`agent_world_combat`, `agent_npc_narrative`, `agent_quest_event`）及 4 组对照架构（G1–G4） | RQ1 核心研究组件 |

---

## 3. 分阶段最小实施顺序（优先支撑早期 RQ1 实验）

| 阶段 | 任务名称 | 前置依赖 | 输入 → 输出 | 预期交付物 | 测试方式与完成标准 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Phase 0**（3–4 天） | Task 3.6 公共底座修订 | Task 3.6 规范 | 既有 JSON 契约 → 修订后 Pydantic v2 模型 + 5 层 Validator + 两阶段 PatchApplier | `backend/contracts/`, `backend/validator.py`, `backend/patch_applier.py` | `pytest` 100% 通过合法补丁、非法 5 层拦截、合法对象循环与版本过期测试 |
| **Phase 1**（4–5 天） | 确定性依赖提取器、Rule-based Scheduler 与聚合器（无 LLM 原型） | Phase 0 | `WorldContext` + `TaskPlan` → `ContentDependencyGraph` + `TaskExecutionTrace` + `ContentUpdateBundle` | `backend/dep_extractor.py`, `backend/scheduler.py`, `backend/aggregator.py` | 使用 Mock Agent 100% 通过 File 06 全部 **T1–T14** 技术验证用例（已在 `scripts/verify_scheduler_poc.py` 验证逻辑原型） |
| **Phase 2**（5–7 天） | **最小可行研究原型（MVP）**：接入真实 LLM（G1 Single-Agent 与 G4 Proposed MAS） | Phase 1 | 真实 `WorldContext` + `PlayerObservation` → 真实 LLM 生成 `ContentUpdateBundle` | `backend/agents/manager.py`, `backend/agents/specialists.py`, `backend/baselines/single_agent.py` | 在 3 个 Dev Set 场景（`SC-01`, `SC-05`, `SC-07`）端到端跑通并输出完整 JSON 日志与 Token 统计 |
| **Phase 3**（3–4 天） | 实现最小消融组（G2 Fixed-MAS, G3 NoDep-MAS, G1-Matched）与自动化评测流水线 | Phase 2 | `evaluation_scenarios.json` → 自动化指标报表（Recall/Precision/F1/Pass Rate/Preservation/Latency/Tokens） | `eval/runner.py`, `eval/metrics.py` | 确认 4 组架构共享 100% 相同输入、校验器与日志格式，且 Ground Truth 零泄露 |
| **Phase 4**（5–7 天） | **Pilot Study（6 场景 × 3 重复）与 RQ1 正式受控实验（24 场景 × 3 重复）** | Phase 3 + 用户确认 DD-07/DD-14/DD-15 | 冻结测试集快照 → 统计分析报表与盲评数据集 | `results/pilot_report.md`, `results/rq1_main_results.csv`, 盲评包 | 完成 McNemar/Wilcoxon 统计检验与 MAST 失败归因分析 |
| **Phase 5**（并行或延后） | Godot 4.3 客户端联调 + Task 3.8（RQ2 局部冲突修复）接入 | Phase 2 + 获取 `Cx330-cpu` 仓库权限 | FastAPI `/api/v1/world/update` ↔ Godot `AgentBridge` + `PatchApplier` | 可游玩 2D RPG 演示原型 + 5 轮连续演化实验 | 玩家在 Godot 中实际触发和平谈判/探索新神殿检查点，验证无报错渲染与状态回滚保护 |

---

## 4. 主要技术风险与缓解策略

| 风险项 | 影响 | 缓解策略 |
| :--- | :--- | :--- |
| LLM Manager 输出非法 DAG（环、缺失 ID 或写集冲突） | 调度失败 | 入口确定性校验 + 附精确错误信息触发最多 1 次重规划（EV-04 证明入口拦截可防下游崩溃） |
| 多智能体 Token 预算超支（本科 FYP 费用限制） | 实验样本不足 | 先跑 6 场景 Pilot 核算单次成本；在 4 组间使用性价比高且结构化输出稳定的模型（如 `gemini-2.5-flash` / `gpt-4o-mini`）主测，核心子集用旗舰模型交叉验证 |
| 专业 Agent 忽略上游注入的 `$tmp_*` 或字段契约（MAST FM-2.5） | 引用断裂或语义不一致 | 采用 Pydantic v2 结构化输出强制字段约束 + 聚合器即时检测并记录 `provenance` 留待 Task 3.8 修复 |
| 外部仓库 `Cx330-cpu/FYP-Dynamic-Game-Generation` 尚未对齐 | Godot 端集成返工 | Phase 0–4 全部基于标准 JSON REST 契约在 Python 端解耦推进，待仓库可访问后仅需编写 Godot 适配层 |
