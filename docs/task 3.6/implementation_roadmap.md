# File 06 — Implementation Roadmap（下一阶段最小实施路线）

**路线原则**：严格遵守“先搭建最小公共基础设施、跑通无 LLM 的运行时 PoC，再接入 Single-Agent Baseline 与 Proposed Multi-Agent 开展 RQ1/RQ2 科研实验”的递进顺序。本路线图仅作工程规划，**未修改任何现有游戏源码，亦未宣称任何代码已实现或通过 Godot 实测**。

---

## 1. 模块属性总览

| 分类 | 包含模块 |
| :--- | :--- |
| **Existing Functionality** | Arcane Quest 原有 2D 俯视角移动、碰撞、剑/弓/炸弹战斗、像素美术、TileSet、ProCam2D、Scene Manager |
| **Direct Reuse** | Godot 4.3 原生（`TileMapLayer`, `HTTPRequest`, `JSON`, `PackedScene`）；Nathan Hoad `DialogueManager`（`create_resource_from_text`）；Python `Pydantic v2`、`jsonschema`、`FastAPI`、`Uvicorn`、`NetworkX` |
| **Adaptation Required** | G-KMS 确定性 Normalization 层与白名单规则；IVIE 的 Pydantic + DFS 连通性/可达性验证器；Orchestrated Reality 的 PDVA 原子提交与 SHA-256 哈希；PAYADOR 的失败回滚语义 |
| **New Engineering Required** | Godot 端 `WorldRegistry`、`WorldStateExporter`、`PatchApplier`、`DynamicRegionLoader`、`EntityFactory`、`DialogueAdapter`、`QuestEngine`、`AgentBridge`；Python 端 `ContentUpdateBundle` 契约服务与实验统一接口 |
| **Future Research Required** | RQ1（LLM Manager 影响识别 + Rule-based Dependency-aware Scheduler + 专业智能体职责划分）；RQ2（依赖感知跨智能体冲突识别、最小修复范围定位与局部修复保留机制） |

---

## 2. 分阶段最小实施任务清单

### Phase 1：统一数据契约与公共验证后端（Python Backend Foundation）

#### Task P1-1：规范化 JSON 模型与 Pydantic v2 Schema 定义
- **任务目标**：落地 File 03 定义的 9 类最小内容模型、`WorldContext` 与 `ContentUpdateBundle`。
- **类别**：`Direct Reuse`（Pydantic v2 / jsonschema）+ `New Engineering Required`
- **前置依赖**：无（以 `examples/*.json` 为基准契约）。
- **推荐参考实现**：`micaelavaucher/IVIE`（Pydantic 建模风格）、`RPGBench` Appendix A、`G-KMS` Table A1。
- **需要实现的功能**：Python 数据类定义、自动导出 JSON Schema（`additionalProperties = false`）、规范化 JSON 排序序列化与 `SHA-256` 哈希计算工具。
- **预期交付物**：`backend/schemas/` 模块与导出的 `world_context.schema.json`、`content_update.schema.json`。
- **测试方式**：Pytest 单元测试，分别加载 `examples/*.json` 正例与反例进行校验。
- **完成标准**：5 个正例 JSON 100% 通过校验，`validation_failure.json` 中结构缺失用例被精确捕获。
- **技术风险**：字段过早膨胀导致后续 Prompt 过长 → 严控最小必要字段，遵循 File 03 第 5 节字段清单。

#### Task P1-2：确定性 Normalization 层与 5 层公共 Content Validator
- **任务目标**：构建对 Baseline 与 Proposed 架构完全公平共享的规范化与五层验证管道。
- **类别**：`Adaptation Required`（G-KMS Table A2/A3 + IVIE DFS + NetworkX）
- **前置依赖**：Task P1-1。
- **推荐参考实现**：G-KMS Appendix B、`micaelavaucher/IVIE`、`pln-fing-udelar/payador`。
- **需要实现的功能**：(1) 确定性清理非法键、坐标容差吸附并生成 `fixlog`；(2) 基于 `NetworkX` 的实体引用图投影；(3) 5 层验证器（Structural / Referential / Runtime Compatibility / Functional DFS / Semantic Immutability）与结构化 `ValidationReport` 输出；(4) 内存暂存补丁应用器（支持 `$tmp_*` 临时 ID 解析与原子回滚）。
- **预期交付物**：`backend/validator/`、`backend/patch_engine.py` 及 FastAPI 服务（`POST /api/v1/world/validate`）。
- **测试方式**：构造覆盖 5 层错误与合法跨领域补丁的自动化测试集（含 `examples/content_update.json` 与 `examples/validation_failure.json`）。
- **完成标准**：全部 7 类典型错误精确命中对应层级与 `op_id`/`entity_ref`；非法补丁对内存世界状态零副作用。
- **技术风险**：DFS 连通性或目标可达性漏检（如 IVIE 出现的物品未分配位置漏洞）→ 在 Functional 层显式强制检查所有任务依赖物品/NPC/遭遇的所在区域均可达。

---

### Phase 2：Godot 4.3 数据驱动运行时与无 LLM PoC（Game Engine Infrastructure）

#### Task P2-1：Godot `WorldRegistry` 与 `WorldStateExporter`
- **任务目标**：在不破坏 Arcane Quest 既有核心玩法的基础上，建立统一世界数据注册表与客观状态导出器。
- **类别**：`New Engineering Required`（基于 `Existing Functionality`）
- **前置依赖**：Task P1-1（确认 JSON 契约）、本地可访问的 Arcane Quest / FYP 仓库。
- **推荐参考实现**：*Orchestrated Reality* §3.1 状态树结构、`PAYADOR` `utils/world_serializer.py`。
- **需要实现的功能**：Autoload 单例 `WorldRegistry`（分离 `content_definitions` 与 `runtime_state`）、`CheckpointTracker`（记录玩家行为生成 `PlayerObservation`）、`WorldStateExporter`（导出与后端一致的规范 JSON 与 `SHA-256`）。
- **预期交付物**：Godot GDScript 模块 `WorldRegistry.gd`、`WorldStateExporter.gd`、`CheckpointTracker.gd`。
- **测试方式**：在 Godot 4.3 中运行初始场景并导出 `initial_world.json`，交由 P1-1 Schema 验证。
- **完成标准**：导出的 JSON 100% 通过后端 Schema 校验，且不包含逐帧渲染/动画等无关底层变量。
- **技术风险**：Arcane Quest 原有脚本直接分散持有玩家/场景变量 → 通过轻量信号钩子同步至 `WorldRegistry`，避免大规模重构原有战斗与移动代码。

#### Task P2-2：数据驱动对象加载器（Map / NPC / Dialogue / Quest / Encounter）
- **任务目标**：使 JSON 内容定义在 Godot 4.3 中变为真实可交互、可执行的游戏对象。
- **类别**：`Direct Reuse`（DialogueManager / TileMapLayer）+ `New Engineering Required`
- **前置依赖**：Task P2-1。
- **推荐参考实现**：Godot 4.3 `TileMapLayer` 文档、Nathan Hoad `DialogueManager` `docs/Using_Dialogue.md`、G-KMS Section 3.4。
- **需要实现的功能**：(1) `DynamicRegionLoader.gd`（基于 `TileMapLayer.set_cell()` 构建新区域与双向 `Area2D` 出口）；(2) `EntityFactory.gd`（按白名单 `PackedScene` 实例化 NPC、敌人与物品）；(3) `DialogueAdapter.gd`（JSON 对话转译并调用 `DialogueManager.create_resource_from_text()`）；(4) `QuestEngine.gd`（确定性谓词求值与原子效果执行器）。
- **预期交付物**：四个 Godot 运行时加载与执行脚本 + 资产白名单映射表（`asset_registry.json`）。
- **测试方式**：逐模块单元测试场景（加载 `examples/content_update.json` 中的新区域、新对话、新遭遇与新任务）。
- **完成标准**：玩家可在 Godot 4.3 中实际走进新生成的 `Sunken Smuggler Shrine`、击败守卫、拾取 `Sunstone Key` 并触发任务自动完成。
- **技术风险**：Dialogue Manager 版本差异或动态脚本语法转义错误 → 保持 Arcane Quest 内置兼容版本，在 `DialogueAdapter` 中实现严格的特殊字符转义与编译失败捕获。

#### Task P2-3：`PatchApplier`、`AgentBridge` 与无 LLM 端到端 PoC（T1–T10）
- **任务目标**：打通 Godot `HTTPRequest` ↔ Python FastAPI 通信，实现双缓冲原子提交与失败回滚，跑通 File 04 第 7 节全部 10 项 PoC 测试。
- **类别**：`Adaptation Required`（PANGeA REST 模式 + PAYADOR 回滚）+ `New Engineering Required`
- **前置依赖**：Task P1-2、Task P2-2。
- **推荐参考实现**：File 04 第 4 节与第 7 节。
- **需要实现的功能**：`AgentBridge.gd`（异步调用 `127.0.0.1:8000` 并支持本地 JSON 文件回放模式）、`PatchApplier.gd`（Copy-on-Write 暂存、节点差量刷新/停用、异常回滚）。
- **预期交付物**：可重复执行的无 LLM PoC 演示工程与 10 项验收测试日志。
- **测试方式**：严格按 File 04 第 7 节 T1–T10 逐步执行并记录通过/失败状态。
- **完成标准**：T1–T10 全部通过；尤其 T9/T10 确认提交 `validation_failure.json` 后真实玩家行为与原有内容 100% 保留。
- **技术风险**：跨线程或节点释放时机引发 Godot 场景树报错 → 统一在主线程帧安全点使用 `call_deferred()` 与 `queue_free()` 执行场景切换与节点更新。

---

### Phase 3：科研基线与核心研究架构接入（Research Phase — 后续开展）

#### Task P3-1：统一实验框架与 Single-Agent Baseline 接入
- **任务目标**：在 FastAPI `POST /api/v1/world/update` 下实现可配置的求解器接口（`solver="baseline"`），完成单智能体基线与共享初始世界快照固化。
- **类别**：`New Engineering Required`（实验底座）
- **前置依赖**：Task P2-3（PoC 100% 通过）。
- **需要实现的功能**：结构化解码调用 LLM 生成 `ContentUpdateBundle`、全链路日志记录（输入上下文、原始输出、规范化 fixlog、验证报告、Token 与延迟指标）。
- **完成标准**：Single-Agent Baseline 能在相同初始世界快照上端到端驱动 Godot 4.3 运行多轮检查点动态更新。

#### Task P3-2：RQ1 — Dependency-aware Multi-Agent Coordination（核心研究 1）
- **任务目标**：在完全相同的输入输出契约下实现 `solver="proposed"`：LLM Manager + Rule-based Dependency-aware Scheduler + 专业智能体群。
- **类别**：`Future Research Required`
- **前置依赖**：Task P3-1。
- **推荐参考实现**：*AutoWorldBuilder*（DAG 混合调度思想）、*DepPrompt-RPG*（阶段依赖传递）、*Collaborating Action by Action*（结构化交换）。
- **完成标准**：在公平对比实验协议下与 Baseline 在受影响范围覆盖、跨领域一致性与执行成功率上完成定量评估。

#### Task P3-3：RQ2 — Dependency-aware Conflict Identification and Repair（核心研究 2）
- **任务目标**：利用公共验证器输出的 `ValidationReport` 与实体/任务依赖图，实现多智能体冲突识别、最小修复范围定位与局部修复（同时保留仍有效的既有及新生成内容）。
- **类别**：`Future Research Required`
- **前置依赖**：Task P3-2。
- **完成标准**：在注入或自然触发的多智能体冲突场景中，验证局部修复率、有效内容保留率及相比整包重生成的 Token/成功率优势。
