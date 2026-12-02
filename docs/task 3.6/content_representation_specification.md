# File 03 — Content Representation Specification（Task 3.6.3）

**设计原则**：严格基于 File 01 文献证据与 File 02 开源调研结果进行技术选型，避免过度工程化。每项核心决策均标注来源属性：
- `[Existing Method]`：直接采用已有成熟方法/标准。
- `[Adapted Method]`：迁移或有限改造已有研究方法。
- `[Engineering Decision]`：面向本项目 Godot 4.3 + Python 架构的必要工程选择。
- `[Research Component]`：留待后续 RQ1/RQ2 核心研究阶段设计的机制（本阶段仅预留接口）。

---

## 1. 候选技术层次划分与多维选型矩阵

不同候选技术解决的是不同抽象层次的问题，不应混为一谈：
- **序列化与契约层**：JSON + JSON Schema、DSL、Godot Resource (`.tres`)。
- **语义与对象组织层**：Entity-based Representation（ID 键控实体注册表）、Knowledge Graph（RDF/Neo4j）、ECS（Entity Component System）。
- **增量变更层**：Full Regeneration、RFC 6902 JSON Patch、RFC 7396 JSON Merge Patch、Typed Domain Operation Patch（`ContentUpdateBundle`）。

| 评估维度 | JSON + JSON Schema + ID 键控实体注册表（推荐核心） | 独立知识图谱（RDF/Neo4j） | 全量 ECS 重构 | 自定义 DSL | Godot 原生 `.tres` Resource | 原始 RFC 6902 JSON Patch |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **LLM 可理解性** | **高**（预训练语料最丰富，E1） | 中（需三元组/SPARQL 映射） | 低（组件表碎片化） | 中低（需大量 Few-Shot） | 低（引擎专有语法） | 中（路径与数组索引易错，E1） |
| **LLM 输出可靠性** | **高**（支持结构化解码 + Pydantic 校验，E1） | 中（关系解析易漏，见 AutoWorldBuilder 0% 边覆盖） | 低 | 中（语法易出错） | 极低 | 中（数组偏移错误率高，E1） |
| **引擎执行能力** | **高**（Godot 原生 `JSON.parse_string()` 映射工厂） | 低（需额外图转引擎对象层） | 高（但需重写 Arcane Quest） | 中（需自写编译器） | 高（但仅限静态资源） | 需先合并再转引擎对象 |
| **动态创建/修改能力** | **高**（配合 Typed Operation Patch） | 高 | 高 | 中 | 低（不利于局部增量补丁） | 中（缺乏 `deactivate` 语义） |
| **跨对象引用与依赖表达** | **高**（强类型 `entity_id` + 内存投影 NetworkX 图） | **极高**（原生图查询） | 中 | 中 | 仅静态路径引用 | 低（无同批临时 ID 解析） |
| **历史状态保留** | **高**（独立 `world_history` + SHA-256 哈希） | 中 | 低 | 低 | 低 | 中 |
| **Godot & Python 兼容** | **极高**（双端零摩擦原生支持） | 中（需外部 DB 服务） | 低（与 Arcane Quest 节点树冲突） | 中 | 仅 Godot，Python 难解析 | Python 成熟，Godot 无原生库 |
| **开发复杂度与实验可控性** | **低复杂度 / 极高可控性** | 高复杂度 / 双源同步风险 | 极高重构成本 | 中高维护成本 | 不利于 Python 离线实验 | 调试困难 |

---

## 2. 最终推荐表示方案（组合架构）

本项目最终采用 **“四层规范化 JSON 实体注册表（ID 键控字典）+ 声明式可执行条件/动作原语 + 强类型领域操作补丁（`ContentUpdateBundle`）”** 的组合方案：

1. **存储与通信格式**：**UTF-8 JSON + JSON Schema (Draft 2020-12) + Pydantic v2** `[Existing Method]`（实证依据：G-KMS E1、IVIE E1、RPGBench E1）。
2. **实体组织方式**：**ID 键控实体注册表（`Dict[entity_id, Entity]`）**，放弃位置数组 `[Adapted Method]`（实证依据：*JSON Whisperer* EASE 证明键控字典可消除 LLM 数组索引偏移错误并降低 31% Token 消耗，E1；*Story2Game* 与 *PAYADOR* 证明规范 ID 可消除自然语言名称歧义，E1）。显式外键（如 `giver_npc_id`, `target_region_id`, `prerequisite_quest_ids`）在 Python 端可直接投影为轻量内存有向图（`NetworkX`），无需部署独立图数据库 `[Engineering Decision]`。
3. **可执行逻辑表示**：**声明式条件谓词与原子效果原语（Condition/Effect Primitives）** `[Adapted Method]`（实证依据：G-KMS Appendix A Table A1、RPGBench Appendix A、Story2Game Section III-C，E1），严格遵守 *Fixed Mechanics, Generative Content*，杜绝运行时生成 GDScript 代码（GROMIT 警示，E1）。
4. **增量更新协议**：**强类型领域操作补丁（`ContentUpdateBundle`）** 配合 **PDVA + SHA-256 内容哈希原子提交** `[Adapted Method]`（实证依据：*Orchestrated Reality* PDVA E2 + *PAYADOR* 回滚 E1 + *JSON Whisperer* 增量补丁优势 E1）。

---

## 3. Input Representation Specification（输入表示规范）

对应样例文件：`examples/initial_world.json`、`examples/player_observation.json`、`examples/world_context.json`。

### 3.1 四层世界上下文结构（`world_context.json`）
为同时满足 **Full World State Context（Section 3.1）** 与 **禁止提前进行影响分析（Principle 4）**，每次向 LLM（无论 Single-Agent Baseline 还是 Proposed Multi-Agent）提供的输入严格划分为四个正交区块：

1. **`engine_capabilities`（游戏能力与固定机制白名单）** `[Adapted Method — G-KMS Table A1]`：
   - 声明当前 Godot 4.3 客户端合法的 `valid_tile_themes`、`valid_npc_prefabs`、`valid_enemy_prefabs`、`valid_item_prefabs`、`allowed_condition_predicates`、`allowed_effect_ops`、`allowed_patch_ops` 与不可变路径 `immutable_paths`。
   - 作用：约束 LLM 仅在引擎可执行能力范围内创造内容。
2. **`world_snapshot.content_definitions`（内容定义层）** `[Adapted Method — Orchestrated Reality §3.1]`：
   - 存储 7 大领域（`regions`, `npcs`, `items`, `dialogues`, `quests`, `encounters`, `world_events`）的规范定义，包含面向 LLM 理解的自然语言语义字段（`description`, `personality`, `title`）以及面向引擎与依赖分析的显式 ID 引用（`exits`, `relationships`, `giver_npc_id`, `affected_region_ids`）。
3. **`world_snapshot.post_action_runtime_state`（运行时状态层）** `[Engineering Decision]`：
   - 存储引擎权威维护的当前实时事实：`player_state`（当前区域、坐标、HP、金币、装备、背包）、`world_flags`、`npc_runtime`（位置、存活、对玩家态度与好感度）、`quest_runtime`（进行状态、已完成子目标）、`encounter_runtime`。
   - **过滤无关底层数据**：严禁导出逐帧动画帧号、物理速度向量、摄像机像素偏移、渲染节点路径等无研究意义的引擎内部变量，防止上下文膨胀。
4. **`latest_player_observation` 与 `world_history`（玩家行为与持久化历史）** `[Adapted Method — IVIE / Orchestrated Reality]`：
   - `latest_player_observation`：仅客观陈述玩家刚刚执行的动作序列及引擎已提交的硬结果（如移动区域、选择对话选项、金币扣除、获得物品、任务子目标完成）。**绝不包含**“应修改哪些对象”“应调用哪些 Agent”等预分析信息。
   - `world_history`：采用 **双层历史控制**（`compressed_summary` 滚动压缩旧回合摘要 + `recent_events` 保留最近 $K$ 条（默认 $K=15$）不可变事件明细），既保证长期历史不丢失，又防止多轮游戏后上下文无限增长 `[Engineering Decision]`。

---

## 4. Output Representation & Incremental Patch Specification（输出与增量更新规范）

对应样例文件：`examples/content_update.json`。

### 4.1 为何不直接采用原生 RFC 6902 或 RFC 7396？
- **不直接采用原生 RFC 6902（JSON Patch）**：(1) 对嵌套数组使用数字下标（如 `/quests/0/objectives/1`）极易触发 LLM 索引偏移错误（*JSON Whisperer* E1）；(2) `remove` 操作无法区分“业务逻辑软停用（保留历史引用）”与“物理删除”；(3) 缺乏对同一批次内**新建对象临时 ID 互相引用**（例如新任务引用本次同步新建的区域与物品）的原生解析协议；(4) 验证失败时难以直接将路径映射回领域实体与修复范围。
- **不直接采用原生 RFC 7396（JSON Merge Patch）**：(1) 使用 `null` 表示删除，与合法的空值字段（如 `unlock_condition: null`）语义冲突；(2) 对数组采用整数组替换而非增量合并；(3) 同样缺少同批临时 ID 解析与显式 `deactivate` 生命周期语义。

### 4.2 强类型领域操作补丁（`ContentUpdateBundle`）`[Adapted Method]`
统一输出为一个顶层 JSON 对象，Single-Agent Baseline 与 Proposed Multi-Agent（各专业智能体合并后）输出**完全一致的格式**：
- **版本锚定**：`base_world_version` + `base_state_hash`（防并发/过期写入）。
- **无须更新表达**：`no_update_needed: true` 且 `operations: []`（允许 LLM 合法判断某次玩家行为无须触发内容生成）。
- **五大原子操作动词（`operations[]`）**：
  1. `create`：携带 `domain`、`temp_id`（约定以 `$tmp_` 开头，如 `$tmp_reg_smuggler_shrine`）及完整 `payload`。提交阶段由系统统一分配全局唯一规范 ID（如 `reg_smuggler_shrine_v2`）并自动替换同批次所有操作中对该 `$tmp_` 的引用。
  2. `update`：携带 `domain`、`target_id`（已有规范 ID）及 `patch`（仅包含需变更的键值；未提及字段与未提及实体**100% 原样保留**）。
  3. `deactivate`：携带 `domain`、`target_id`、`reason`。将实体 `status` 置为 `"inactive"`（或 `"archived"`），停止引擎中该内容的活跃触发，但**保留定义与历史引用完整性**（避免破坏既有日志与任务回溯）。
  4. `remove`：仅允许删除**未被任何活跃任务、对话或历史事件引用**的临时实体；若存在引用，由公共验证器直接拦截并要求改用 `deactivate`。
  5. `noop`：显式空操作占位（可选，用于多智能体子任务显式回报无需修改）。
- **受控运行时微调（`runtime_adjustments`）**：仅允许修改白名单内的非玩家权威字段（如 NPC 对玩家的 `disposition_to_player` / `affinity_to_player`），**严禁覆写 `world_history` 或玩家已发生的物品/金币/击杀事实**。
- **修复范围接口预留** `[Research Component]`：每条操作自带 `op_id` 与目标 `entity_id`/`temp_id`，验证器报错时精确返回 `(error_id, layer, op_id, entity_ref, constraint)`，为后续 RQ2（依赖感知冲突定位与局部修复）提供标准化输入，本阶段不硬编码修复算法。

---

## 5. Minimal Content Models（最小必要内容模型）

所有 9 类核心对象的字段设计均受“支持引擎执行、LLM 语义理解、验证或显式引用”四项必要性约束，并明确**管理权归属**（引擎独占 / LLM 生成 / LLM 可增量修改）：

| 领域对象 | 必要属性（引擎/验证必需） | 可选属性 | 引擎独占管理字段 | LLM 可生成/修改字段 | 显式跨对象引用 | 文献/工程依据 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Region / Map** | `id`, `name`, `region_type`, `status`, `grid_size`, `tile_theme`, `spawn_point`, `exits` | `description`, `poi_anchors`, `managed_by` | 实际 TileMapLayer 碰撞网格与节点树实例 | 新区域创建；新增/解锁 `exits` 与 `poi_anchors`（不可删除 `developer_base` 中心据点） | `exits.*.target_region_id` → Region；`unlock_condition` → Flag/Item | G-KMS Fig. 9；IVIE Stage 3；Godot 4.3 `TileMapLayer` |
| **NPC** | `id`, `name`, `role`, `archetype_prefab`, `status`, `home_region_id`, `default_position`, `active_dialogue_id` | `faction`, `personality`, `inventory_stock`, `relationships` | `npc_runtime`（实时坐标、`alive`） | 角色定义、性格、关系、`active_dialogue_id`、非权威态度调整 | `home_region_id` → Region；`active_dialogue_id` → Dialogue；`relationships` → NPC | G-KMS Fig. 3/5；DepPrompt-RPG Listing 2 |
| **Narrative / Dialogue** | `id`, `speaker_npc_id`, `status`, `entry_node`, `nodes`（含 `text`, `choices[]`） | `choices.*.condition`, `choices.*.effects` | 当前播放行状态（无状态 DialogueManager） | 完整分支对话树、条件选项与原子效果 | `speaker_npc_id` → NPC；`effects` → Item/Encounter/Flag | G-KMS Fig. 7；Nathan Hoad Dialogue Manager |
| **Quest / Objective** | `id`, `title`, `giver_npc_id`, `status`, `description`, `objectives`（含可执行 `completion_condition`）, `rewards`, `prerequisite_quest_ids` | — | `quest_runtime`（`state`, `completed_objectives`） | 创建新任务、更新未完成目标、停用失效任务 | `giver_npc_id` → NPC；`completion_condition` → Item/Region/Encounter/Flag；`prerequisite_quest_ids` → Quest | G-KMS Table A1；RPGBench App. A；DepPrompt-RPG Listing 4–5 |
| **Enemy / Encounter** | `id`, `region_id`, `status`, `trigger_anchor`, `enemies[]`（`archetype_prefab`, `count`, `hp`, `damage`） | `leader_npc_id`, `loot_table` | `encounter_runtime`（`defeated`, `engaged`） | 创建新遭遇、调整未触发遭遇、和平解决后 `deactivate` | `region_id` → Region；`leader_npc_id` → NPC；`loot_table` → Item | Arcane Quest 战斗组件；G-KMS 白名单 |
| **Item / Reward** | `id`, `name`, `item_type`, `archetype_prefab`, `status`, `value_gold`, `stackable`, `effects` | `description` | 玩家背包数量、装备槽状态 | 创建新物品定义与受限效果原语 | 被 Quest `rewards`/Condition、NPC `inventory_stock`、Encounter `loot_table` 引用 | G-KMS Fig. 6；PAYADOR Table 1 |
| **World Event** | `id`, `title`, `status`, `description`, `affected_region_ids`, `affected_npc_ids` | `delay_turns` | 触发时间戳 | 创建世界事件及其声明的关联域 | `affected_region_ids` → Region；`affected_npc_ids` → NPC | Orchestrated Reality §4 宏观事件 |
| **Player State** | `current_region_id`, `position`, `hp`, `max_hp`, `gold`, `equipped_weapon_id`, `inventory` | — | **100% 引擎独占管理**（LLM 只读） | 禁止 LLM 直接覆写（仅可通过玩家交互触发的对话/任务效果改变） | `current_region_id` → Region；`inventory` → Item | Orchestrated Reality §3.1；RPGBench MEC 教训 |
| **World History** | `compressed_summary`, `recent_events[]`（`event_seq`, `world_version`, `type`, `actor`, `region_id`, `summary`） | `timestamp` | **100% 引擎追加写入（Append-only）** | 禁止 LLM 篡改历史事实 | `region_id` → Region；文本/元数据引用实体 ID | Orchestrated Reality 事件溯源；Principle 4 |

---

## 6. 完整内部一致示例演练（机器可读样例摘要）

完整 JSON 数据见 `examples/` 目录（已通过 Python 脚本验证语法、SHA-256 哈希与跨对象引用一致性；**注：属于人工构造的技术测试样例，非实际 LLM 模型实验结果**）：

1. **行为前初始世界**（`examples/initial_world.json`，`world_version: 1`，`state_hash: sha256:5779391d...`）：包含据点 `reg_hub_oakwatch`、探索区 `reg_whispering_ruins`、3 名 NPC（`npc_elder_rowan`, `npc_smith_talia`, `npc_bandit_kestrel`）、3 件物品、活跃任务 `quest_recover_seal` 及敌对遭遇 `enc_ruins_bandits`。
2. **预期外的玩家行为**（`examples/player_observation.json`）：玩家未按常规讨伐土匪，而是在 `reg_whispering_ruins` 与 `npc_bandit_kestrel` 谈判，支付 30 金币和平换取 `item_ancient_seal` 并触发 `kestrel_spared_and_paid = true`。
3. **LLM 输入上下文**（`examples/world_context.json`）：客观呈现行为后的运行时状态（金币 45→15、背包新增封印、无战斗发生）与引擎白名单，无任何预判受影响范围。
4. **增量内容更新补丁**（`examples/content_update.json`）：跨 **6 个领域**（Region、Item、Encounter、Dialogue、NPC、Quest、World Event）执行 11 条操作，包括同批临时 ID 交叉引用（`$tmp_quest_shrine_pact` 同时引用已有 `npc_bandit_kestrel` 与同批新建的 `$tmp_reg_smuggler_shrine`、`$tmp_enc_shrine_warden`、`$tmp_item_sunstone_key`）、软停用 `enc_ruins_bandits`、以及更新 Rowan 与 Kestrel 的对话指向。
5. **最终更新后世界**（`examples/updated_world.json`，`world_version: 2`，`state_hash: sha256:e138cc83...`）：所有 `$tmp_*` 均解析为规范 ID（如 `reg_smuggler_shrine_v2`），双向通道闭环，且未受影响的 `npc_smith_talia` 与 `item_iron_blade` **逐字节保持不变**。

---

## 7. 对实验公平性的保障与尚待确认决策

- **实验公平性保障（Section 3.4）**：Single-Agent Baseline 与 Proposed Multi-Agent 共享同一份 `world_context.json` 输入格式、同一套 `ContentUpdateBundle` 输出协议、同一份 `engine_capabilities` 白名单与同一个 5 层公共验证器，从而将实验变量严格隔离在“内部多智能体协调与冲突修复机制”本身。
- **尚待确认的技术决策**：(1) 地图蓝图粒度：新区域在 PoC 阶段是采用“参数化房间模板 + POI 锚点”还是“LLM 直接输出 2D 字符瓦片矩阵”（建议优先采用前者以保证 100% 物理可通行性，待 Godot 端原型实测确认）；(2) 历史压缩触发阈值 $K$ 的具体取值（默认 $K=15$ 条事件）。
