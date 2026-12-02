# File 02 — Content Dependency Specification（Task 3.7.2）

**设计依据**：基于 File 01 文献调查（EV-05, EV-06, EV-08, EV-10, EV-11, EV-21, EV-23, EV-27, EV-28）与 Task 3.6 既定内容表示（ID 键控 JSON 实体注册表 + 声明式条件/动作原语）。  
**来源属性标记**：每条关键设计决策均标注 `[Existing Method]` / `[Adapted Method]` / `[Engineering Decision]` / `[Research Hypothesis]` 并关联 `DD-*` 与 `EV-*`。

---

## 1. 三类核心依赖概念的严格区分（DD-02）

文献调查揭示了多智能体游戏生成中最常见的架构误区：**将游戏对象之间的静态引用直接等同于多智能体生成任务的执行顺序**。例如，若区域 `reg_hub_oakwatch` 与 `reg_whispering_ruins` 双向互连，或 `npc_elder_rowan` 与 `dlg_rowan_intro` 相互引用，将其机械映射为任务依赖边必然引发虚假任务环死锁（违反 Flow Theorem 3.1，EV-11）。因此必须严格区分三类概念：

| 依赖概念 | 定义与语义范围 | 典型游戏示例 | 允许含环？ | 所属视图与消费方 | 文献依据 |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **A. Content Dependency（内容依赖）** | 游戏世界持久化实体之间的结构引用或语义关联，描述“实体 A 的定义或叙事意义与实体 B 相关”。 | `quest_recover_seal` 引用 `giver_npc_id: npc_elder_rowan`；`npc_elder_rowan` 与 `npc_bandit_kestrel` 敌对关系。 | **允许合法循环**（双向关系、双向地图出口、NPC↔对话互指） | `ContentDependencyGraph`（内存有向多重图）；供影响识别与 Task 3.8 冲突分析使用 | DRILS RDG (EV-06), DepPrompt-RPG (EV-08), Ashby-KG (EV-09) |
| **B. Functional Dependency（功能依赖）** | 游戏中某目标、通道或事件在引擎规则下能否**实际可达并完成**的前置条件与因果效果链。 | 完成 `obj_return_rowan` 需要 `flag_equals(seal_delivered_to_rowan, true)`，而该标志仅由 `dlg_rowan_truce` 效果设置；获取 `item_sunstone_key` 需要先可达 `reg_smuggler_shrine` 并击败 `enc_shrine_warden`。 | 原则上**进度前置链应无环**（否则软锁死），但空间可达图允许双向环 | 作为 `ContentDependencyGraph` 的强语义子层（`functional_prereq` / `causal_effect` 边），供功能可玩性验证（DFS/BFS）与影响传播使用 | CONAN (EV-10), G-KMS (EV-21), RPGBench Alg. 1 (EV-24) |
| **C. Generation Task Dependency（生成任务依赖）** | 单次玩家行为触发的增量更新中，不同生成任务之间的**数据流、写序或契约执行约束**。 | `task_03`（创建任务）必须等待 `task_01`（创建新区域与遭遇）完成，以获取新生成的 `$tmp_enc_shrine_warden` 与 `$tmp_item_sunstone_key` 详细定义。 | **严格禁止含环（必须为 DAG）** | `TaskPlan` / `TaskDAG`（单次更新临时生成）；供 Rule-based Scheduler 调度执行 | LLMCompiler (EV-01), Flow (EV-11), AutoWorldBuilder (EV-04) |

**架构结论（DD-02）** `[Engineering Decision]`：本项目不部署三套独立图数据库，而是以 Task 3.6 规范 JSON 世界快照为**唯一权威数据源**，在每次检查点更新时即时构建两张轻量内存图（Python `NetworkX` / `graphlib`，耗时 <1ms）：
1. **`ContentDependencyGraph`（含显式 Content 边、Functional 条件/效果边，以及 LLM 按需提出的临时候选 Semantic 边）**；
2. **`DynamicTaskGraph`（严格无环的 `TaskDAG`，详见 File 04）**。

---

## 2. 显式依赖（Explicit Dependencies）提取规范

### 2.1 可直接从 JSON 实体提取的显式依赖源 `[Existing Method + Engineering Decision]`
基于 Task 3.6 `content_definitions` 的 ID 键控字典结构，Python 确定性提取器（`ExplicitDependencyExtractor`）无需调用 LLM，即可在 $O(|V|+|E|)$ 时间内无损抽取全部显式关系（EV-08, EV-23, EV-27）：

| 源实体领域 | 源字段路径 | 边类型 (`relation_type`) | 目标领域 | 依赖方向 (`source → target`) | 默认变化敏感度 (`change_sensitivity`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `regions` | `exits.*.target_region_id` | `connects_to` | `regions` | 区域 → 目标区域 | `structural_ref`（目标停用/删改时出口失效） |
| `regions` | `exits.*.unlock_condition` | `requires_condition` | `items` / `world_flags` | 出口 → 解锁物品/标志 | `functional_prereq` |
| `npcs` | `home_region_id` | `located_in` | `regions` | NPC → 所属区域 | `structural_ref` |
| `npcs` | `active_dialogue_id` | `uses_dialogue` | `dialogues` | NPC → 活跃对话 | `structural_ref` |
| `npcs` | `inventory_stock[]` | `sells_item` | `items` | NPC → 商品物品 | `soft_association` |
| `npcs` | `relationships.<npc_id>` | `social_relation` | `npcs` | NPC → 关联 NPC | `narrative_context`（双向，允许环） |
| `dialogues` | `speaker_npc_id` | `spoken_by` | `npcs` | 对话 → 说话 NPC | `structural_ref`（NPC 死亡/变更时失效） |
| `dialogues` | `nodes.*.choices.*.condition` | `requires_condition` | `items` / `world_flags` / `npcs` | 对话选项 → 前置条件目标 | `functional_prereq` |
| `dialogues` | `nodes.*.choices.*.effects` | `produces_effect` | `items` / `encounters` / `world_flags` | 对话效果 → 目标实体/标志 | `functional_prereq`（因果供给边） |
| `quests` | `giver_npc_id` | `given_by` | `npcs` | 任务 → 发布 NPC | `narrative_context` / `structural_ref`（NPC 死亡或反目时受影响） |
| `quests` | `objectives.*.completion_condition` | `objective_requires` | `items` / `regions` / `encounters` / `world_flags` | 任务目标 → 所需实体/条件 | `functional_prereq`（强变化敏感） |
| `quests` | `rewards.items[]` | `grants_item` | `items` | 任务 → 奖励物品 | `structural_ref` |
| `quests` | `prerequisite_quest_ids[]` | `prerequisite_quest` | `quests` | 任务 → 前置任务 | `functional_prereq` |
| `encounters` | `region_id` | `located_in` | `regions` | 遭遇 → 所属区域 | `structural_ref` |
| `encounters` | `leader_npc_id` | `led_by` | `npcs` | 遭遇 → 首领 NPC | `functional_prereq`（首领和平谈判/死亡时遭遇需停用或改写） |
| `encounters` | `loot_table[]` | `drops_item` | `items` | 遭遇 → 掉落物品 | `functional_prereq`（若物品为任务目标则强敏感） |
| `world_events` | `affected_region_ids[]` / `affected_npc_ids[]` | `affects_entity` | `regions` / `npcs` | 世界事件 → 关联区域/NPC | `narrative_context` |

### 2.2 依赖方向、合法循环与动态维护
- **统一依赖方向约定**：有向边 `(u → v)` 语义统一定义为 **“$u$ 依赖或引用 $v$”**（即当 $v$ 发生状态变化、停用或删除时，沿反向边 $v \leftarrow u$ 追溯可能受影响的依赖方 $u$）。对于因果供给边 `produces_effect`（如对话 $d$ 设置标志 $f$），同时建立逻辑供给链接，便于逆向检查某任务条件 $f$ 是否仍有可达的触发源。
- **合法循环引用处理（DD-02, EV-28）**：`ContentDependencyGraph` 原生允许静态循环（如 `reg_hub_oakwatch ↔ reg_whispering_ruins`、`npc_elder_rowan ↔ npc_bandit_kestrel`、`npc_elder_rowan ↔ dlg_rowan_intro`）。图遍历器（k-hop 扩展）使用标准 `visited` 集合防死循环，**绝不将内容图循环报错为非法**。
- **非持久化轻量重建**：不维护独立磁盘图数据库。每次玩家检查点到来时，根据最新提交的 `world_snapshot` 在内存中即时重建显式图（<1ms），自动反映所有动态增、删、停用与修改，彻底消除双源同步错误。

---

## 3. 隐式语义依赖（Implicit Semantic Dependencies）治理规范（DD-03）

显式外键无法捕获所有叙事与动机级关联（例如：`npc_scout_maren` 的个人背景依赖 Oakwatch 与土匪的敌对状态，但 JSON 中未必有指向 `enc_ruins_bandits` 的显式外键；或 `dlg_rowan_intro` 台词中隐含“土匪仍占领遗迹且封印未夺回”的世界前提）。

然而，**AutoWorldBuilder（EV-05）** 的教训极其深刻：其设计的 16 类自动语义关系解析器在实际实验中边覆盖率为 0%；同时直接将 LLM 猜测的关系永久写入世界图会引发跨回合幻觉累积。因此本项目制定严格的 **候选语义边治理规范** `[Adapted Method + Research Hypothesis]`：

1. **严格区分事实状态（`evidence_status`）**：
   - `confirmed_explicit`：由确定性提取器从 JSON 字段解析，100% 客观事实。
   - `candidate_semantic`：由 LLM Manager 在分析当前玩家行为与完整世界上下文时**按需提出**的隐式语义关联。
2. **强制证据归因（借鉴 DRILS Rationale，EV-07）**：每条 `candidate_semantic` 边必须附带 `evidence_quote`（指向具体实体的 `description`/`personality`/`dialogue.text`/`world_history` 原文片段）与 `reasoning`（说明为何该关联对当前变化敏感）。缺乏具体实体字段依据的边在 Schema 校验层即被丢弃。
3. **默认不持久化（Session-scoped）**：`candidate_semantic` 边仅存活于当前检查点的分析与追踪记录中，用于辅助影响识别与 Task 3.8 审计，**不默认写回权威世界状态**；仅当某语义关联最终促使 Agent 实际生成了新的显式外键（如新增 `npc.relationships` 或 `world_event.affected_npc_ids`）时，才在下一回合自然升格为 `confirmed_explicit` 边。
4. **传播止损条件**：
   - 沿 `candidate_semantic` 边**禁止超过 1 跳自动级联传播**（防止幻觉边引爆全图更新）；
   - 当语义关联仅涉及背景风味（`soft_association`）而不违背当前世界客观事实时，仅标记为 `inspect_only` 或 `preserve`，不得触发强制改写。

---

## 4. 依赖语义与变化敏感度分级（DD-04）

核心洞察：**引用存在 ≠ 必须修改**。例如，`quest_recover_seal` 引用了 `npc_elder_rowan`，但玩家在据点给 Rowan 送了一瓶普通草药（微小好感变动），并不导致该任务失效；反之，若玩家和平收买 Kestrel 获得封印，则 `enc_ruins_bandits`（`led_by: npc_bandit_kestrel`）和 `dlg_rowan_intro`（隐含土匪仍敌对且未夺回封印）必须响应。

为此，本项目采用 **对象级有向类型边 + 四级 `change_sensitivity` 标注**（而非维护脆弱的全量属性级规则矩阵）：

| 变化敏感度等级 | 语义定义 | 典型边类型 | 变化传播策略 |
| :--- | :--- | :--- | :--- |
| **`functional_prereq`** | 强功能/因果约束：目标失效、状态翻转或缺失会直接破坏游戏可玩性或使条件/遭遇逻辑矛盾 | `objective_requires`, `requires_condition`, `produces_effect`, `led_by`, `drops_item`, `prerequisite_quest` | **高优先级进入候选影响集**，必须由 LLM 与验证器核查是否需要更新或停用 |
| **`structural_ref`** | 结构外键完整性：仅在目标实体被**停用（`deactivate`）、删除（`remove`）、死亡（`alive=false`）或迁移区域**时触发断裂 | `connects_to`, `located_in`, `uses_dialogue`, `spoken_by`, `grants_item` | 目标仅改描述/好感时不传播；目标生命周期/位置变化时必传播 |
| **`narrative_context`** | 叙事与社会语境：目标角色/阵营/事件发生重大剧情转折时，关联对话或事件可能需要呼应 | `social_relation`, `given_by`, `affects_entity`, `implicit_narrative_link` | 进入候选检查集，由 LLM 判断属于 `update` 还是 `inspect_only` |
| **`soft_association`** | 弱静态关联：一般不因常规事件传播变化 | `sells_item`, `thematic_mention` | 默认不传播，除非目标被移除或明确受玩家行为直接针对 |

---

## 5. 候选内容依赖表示方案对比

| 候选表示方案 | 表达能力 | 语义准确性 | 动态更新 | 循环处理 | 跨领域支持 | 影响传播 | LLM 可理解性 | 错误检测 | 开发成本 | 实验可控性 | 对 RQ2 支持 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 纯 ID 外键（无图投影） | 低 | 中 | 高 | 易 | 中 | 弱（缺反向索引） | 高 | 中 | 极低 | 高 | 弱 |
| 无类型有向图 | 中 | 低（过度传播） | 高 | 易 | 中 | 易爆炸 | 中 | 低 | 极低 | 中 | 弱 |
| 独立知识图谱 DB (Neo4j/RDF) | 极高 | 高 | 难（双源同步） | 易 | 高 | 高 | 中（需序列化） | 高 | 高 | 中 | 高 |
| 纯 Condition/Effect 规划模型 (CONAN) | 中（缺叙事） | 极高（功能） | 难（手工建模） | 易 | 低 | 高（仅因果） | 中 | 极高 | 极高 | 高 | 中 |
| 纯 LLM 生成语义依赖 | 高 | 低（易幻觉，EV-05） | 中 | 中 | 高 | 不可控 | 高 | 低 | 中 | 低 | 低 |
| **混合符号-语义内存投影图（推荐）** | **高** | **高** | **极高（即时重建）** | **原生支持** | **极高（7 域统一）** | **受控分级** | **极高（三元组序列化）** | **高** | **低（NetworkX）** | **极高** | **极高** |

---

## 6. 推荐 Content Dependency Model 形式化规范

模型定义为带属性有向多重图 $G_{\text{content}} = (V, E_{\text{exp}} \cup E_{\text{sem}})$，对应 JSON Schema 见 `contracts/content_dependency_graph.schema.json`，完整样例见 `examples/content_dependency_graph.json`：

- **节点 $v \in V$**：唯一对应游戏世界中的一个权威实体（或运行时标志位 `world_flag`），最小属性：
  - `node_id`（规范 `entity_id` 或 `flag:<key>`）、`domain`（`regions|npcs|items|dialogues|quests|encounters|world_events|world_flags`）、`status`（`active|inactive|archived`）、`managed_by`（`developer_base|llm_generated|engine_runtime`）。
- **边 $e \in E$**：最小属性：
  - `edge_id`、`source_id`、`target_id`、`relation_type`、`dependency_class`（`content|functional`）、`change_sensitivity`（4 级枚举）、`evidence_status`（`confirmed_explicit|candidate_semantic`）、`source_field`（显式边填 JSON 路径；隐式边填原文引用字段）、`rationale`（隐式边必填）。
- **面向 LLM 的序列化投影** `[Adapted Method — DRILS §2.3, EV-06]`：向 LLM Manager 注入上下文时，将显式图序列化为紧凑三元组列表 `(source_id, relation_type [change_sensitivity], target_id)`，兼顾高可读性与低 Token 开销。
- **对 Task 3.8（RQ2）的接口支持**：当公共 Validator 报告实体 $X$ 存在冲突或验证失败时，Task 3.8 可直接查询 $G_{\text{content}}$ 中指向 $X$ 的入边（反向依赖者）与 $X$ 的出边（前置依赖项），结合 `change_sensitivity` 界定最小局部修复闭包，而不必全量重生成。

### 尚待实验验证的部分 `[Research Hypothesis]`
1. 4 级 `change_sensitivity` 标注是否比无敏感度显式图显著降低 LLM 的过度更新率（False Positive / Over-update）？（纳入 RQ1 评估）
2. 允许 LLM 提出 `candidate_semantic` 边是否能在不显著拉低 Precision 的前提下，提高对隐式语义影响的 Recall？（纳入 RQ1 评估）
