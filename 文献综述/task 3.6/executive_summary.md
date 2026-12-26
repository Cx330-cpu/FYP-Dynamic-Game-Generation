# File 00 — Executive Summary（技术文献调查与架构选型总览）

**调查日期**：2026-12-02  
**项目主题**：基于大型语言模型的依赖感知多智能体动态游戏内容生成与更新机制（本科计算机科学毕业设计）  
**游戏基础与技术栈**：`HarshNarayanJha/arcane-quest`（Godot 4.3 + GDScript）+ Python LLM Agent Backend

---

## 1. 调查目标与四项任务完成情况

本次调查严格遵守 **Evidence First、Reuse Before Reinvention、Executable Rather Than Textual、Experimental Fairness、Minimal Necessary Complexity 与 No Fabrication** 等核心原则，面向本科毕设公共基础设施选型完整完成了全部四项任务：

1. **Task 3.6.1 — Literature Implementation Review（`literature_implementation_review.md`）**：核实全部 4 篇初始线索文献与 8 项扩展高相关研究（共 12 项，其中 8 项基于开放获取全文及附录深度剖析），覆盖输入表示、输出表示、运行时执行、增量更新与多智能体内容交换五大维度，并明确区分 E1–E4 证据等级与论文访问边界。
2. **Task 3.6.2 — Reusability Analysis（`reusability_analysis.md`）**：实地核查 `HarshNarayanJha/arcane-quest`、`pln-fing-udelar/payador`、`micaelavaucher/IVIE`、`umair-nasir14/Word2World`、`nathanhoad/godot_dialogue_manager`、Godot 4.3 官方文档与 Python 生态库的目录结构、许可证、版本/提交哈希及真实执行链，产出 Reuse / Adapt / Implement 矩阵。
3. **Task 3.6.3 — Content Representation Specification（`content_representation_specification.md`）**：完成多维候选技术选型，提出面向 7 大游戏领域的统一内容表示与增量更新协议，并附带 6 份经 Python 脚本校验格式、SHA-256 哈希与引用一致性的机器可读 JSON 样例（`examples/`）。
4. **Task 3.6.4 — Runtime Interface Specification（`runtime_interface_specification.md`）**：完成 Godot 4.3 ↔ Python FastAPI 最小运行时接口、双缓冲原子提交/回滚协议、五层公共验证接口及 10 步无 LLM 运行时 PoC 验证方案；同步输出统一证据追踪表（`evidence_matrix.md`）与最小实施路线图（`implementation_roadmap.md`）。

> **访问限制透明声明**：用户提供的项目仓库 `https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation` 在核查时不可访问（私有/404），故游戏侧评估基于原始 `HarshNarayanJha/arcane-quest`（GPL-3.0, `v1.0.1`, commit `b829118`）；Paper 2（*RPGAgent*, CHI '26）与 Paper 3（*Ashby et al.*, CHI '23）因 ACM DL 付费墙仅核实摘要、官方议程与演讲实录，未臆测未公开字段。

---

## 2. 最值得参考的论文与最重要的技术发现

### 最核心的 5 篇参考论文
1. **G-KMS**（Rahman et al., MDPI *Systems* 2026, `10.3390/systems14020175`, **E1**）：最强引擎可执行实证——揭示仅靠 Prompt + Schema 远远不够，**移除确定性 Normalization 层会使验证通过率从 85% 骤降至 0%**（Table 2）；其“白名单 + 有限条件/动作原语 + 确定性规范化 + 多层验证”直接构成我们的生成治理基线。
2. **Orchestrated Reality**（Huang et al., arXiv:2606.16014v1, 2026-06, **E2 WIP**）：提出规范化 JSON 实体树、**Plan–Diff–Validate–Apply (PDVA)** 管道、单例写入者、`SchemaOK ∧ PermOK ∧ RuleOK` 校验与 `SHA-256` 内容哈希原子提交，为增量持久化世界提供清晰的形式化蓝图。
3. **JSON Whisperer**（Duanis et al., arXiv:2510.04717v1, 2025-10, **E1**）：揭示 LLM 在生成原始 RFC 6902 JSON Patch 时极易算错数组索引偏移，并证明**将数组转为稳定键字典（EASE）可消除索引错位并减少 31% 输出 Token、降低 31.5%–42.3% 延迟**。
4. **IVIE & PAYADOR**（ICCC 2026, arXiv:2606.13348v1 & arXiv:2605.24719v1, **E1**）：提供可参考的 GPL-3.0 Python 开源实现，验证了 Pydantic v2 严格校验、DFS 空间连通性检查、失败回滚机制，并警示了自由文本越狱绕过规则与自然语言别名歧义问题。
5. **RPGBench**（Yu et al., arXiv:2502.00595v1, **E1**）与 **Collaborating Action by Action**（arXiv:2504.17950v1, **E1**）：前者证明顶级 LLM 自行维护游戏状态机的准确率上限仅 69%–77%（引擎必须独占权威状态）；后者证明多智能体用自然语言交流计划会使成功率下降 >15%（必须共享统一结构化 JSON 契约）。

---

## 3. 最终推荐技术方案与选型理由

### 3.1 推荐内容表示方案（File 03）
采用 **“四层规范化 JSON 实体注册表（ID 键控字典）+ 声明式可执行条件/动作原语 + 强类型领域操作补丁（`ContentUpdateBundle`）”**：
- **输入（`world_context.json`）**：正交划分为 `engine_capabilities`（资产与原语白名单）、`content_definitions`（7 大领域 ID 键控字典）、`post_action_runtime_state`（剔除底层渲染变量的客观运行事实）及 `latest_player_observation` + `world_history`（滚动压缩摘要 + 最近 $K$ 条不可变事件）。严禁提前注入影响分析或 Agent 路由。
- **输出（`content_update.json`）**：放弃易出数组错位的原始 RFC 6902 与语义模糊的 RFC 7396，采用含版本锚定（`base_world_version` + `base_state_hash`）与五大动词（`create` 含 `$tmp_*` 同批临时 ID、`update` 局部合并、`deactivate` 软停用保历史、`remove` 仅限无引用对象、`noop`）的 `ContentUpdateBundle`。
- **选型理由**：兼顾 LLM 结构化输出高可靠性、Godot/Python 双端零摩擦原生解析、跨对象同批引用、未修改内容 100% 保留、以及 Single-Agent Baseline 与 Proposed Multi-Agent 的严格实验公平性。

### 3.2 推荐运行时接口方案（File 04）
- **前后端通信**：**Local HTTP REST（`localhost:8000`）**，由 Godot 原生 `HTTPRequest` 对接 Python `FastAPI`（复现 *PANGeA* 解耦模式），并保留本地 JSON 文件导入/导出用于离线回放与 PoC 测试。
- **原子提交与玩家事实保护**：真实玩家行为先由 Godot 引擎确定性提交；LLM 返回的 `ContentUpdateBundle` 经后端 5 层公共验证器（Structural / Referential / Runtime Compatibility / Functional DFS / Semantic Immutability）与 Godot Copy-on-Write 双缓冲暂存区检验后原子提交；若验证或实例化失败，**丢弃补丁并完整保留真实玩家行为与原有世界状态**。

---

## 4. 复用、改造、自研与排除清单

- **直接复用（Direct Reuse）**：
  - `HarshNarayanJha/arcane-quest` 美术、TileSet、移动、基础战斗、ProCam2D、Scene Manager；
  - 已内置的 Nathan Hoad `DialogueManager`（运行时 `create_resource_from_text()`，MIT）；
  - Godot 4.3 原生 `TileMapLayer.set_cell()`、`HTTPRequest`、`JSON`、`PackedScene`；
  - Python `Pydantic v2`、`jsonschema`、`FastAPI`、`Uvicorn`、`NetworkX`（MIT/BSD）。
- **需要有限改造（Adaptation）**：
  - 迁移 G-KMS 的确定性 Normalization 层与白名单校验、IVIE 的 Pydantic + DFS 连通性检查、Orchestrated Reality 的 PDVA + SHA-256 提交、PAYADOR 的回滚逻辑至本项目 7 领域模型。
- **必须自行实现（New Engineering）**：
  - Godot 端数据驱动基础设施：`WorldRegistry`、`WorldStateExporter`、`CheckpointTracker`、`PatchApplier`、`DynamicRegionLoader`、`EntityFactory`、`DialogueAdapter`、`QuestEngine`、`AgentBridge`；
  - Python 端 `ContentUpdateBundle` 服务与统一实验评估接口。
- **不建议采用的技术（Not Recommended）**：
  - 独立知识图谱数据库（Neo4j/RDF）与向量 RAG 数据库（ChromaDB/FAISS）——在 Full World State Context 决策下属过度设计，Python `NetworkX` 内存投影已足够表达显式引用图；
  - 全量 ECS 重构——会破坏 Arcane Quest 现有 Godot 节点树复用价值；
  - 运行时 LLM 生成并编译 GDScript 代码（GROMIT / Story2Game 模式）——违反 *Fixed Mechanics* 原则且存在 20%–40% 语义/编译失效率；
  - 分布式消息队列或微服务集群——单人本地检查点架构完全不需要。

---

## 5. 尚未解决的问题与下一阶段具体工作

### 尚待在原型阶段确认的问题
1. **地图蓝图粒度**：新区域采用“参数化房间模板 + POI 锚点”还是“LLM 直接输出 2D 瓦片字符矩阵”（建议 PoC 优先采用参数化房间模板以保 100% 物理可通行性）。
2. **历史滑动窗口阈值 $K$**：默认保留最近 15 条详细事件 + 滚动摘要，需在真实长程对局中根据 Token 预算微调。
3. **本地仓库代码对齐**：待获取 `Cx330-cpu/FYP-Dynamic-Game-Generation` 访问权限后，核对其中已对 Arcane Quest 所做的自定义修改。
4. **许可证合规**：因 Arcane Quest 为 GPL-3.0，最终毕设代码若公开发布需保持 GPL-3.0 兼容。

### 下一阶段最小执行路径（详见 `implementation_roadmap.md`）
1. **Phase 1（Python 契约与验证底座）**：实现 Pydantic v2 模型、确定性 Normalization、5 层公共 `Content Validator` 及 FastAPI `/validate` 服务，并用 `examples/*.json` 跑通 Pytest。
2. **Phase 2（Godot 4.3 运行时基础设施与无 LLM PoC）**：实现 `WorldRegistry`、4 大动态加载器与 `PatchApplier`，完整通过 File 04 第 7 节 T1–T10 无 LLM 运行时验收测试。
3. **Phase 3（公平科研实验）**：在已验证的公共底座上依次接入 Single-Agent Baseline 与 Proposed Multi-Agent（RQ1 依赖感知调度 + RQ2 依赖感知冲突定位与局部修复），开展对照实验。
