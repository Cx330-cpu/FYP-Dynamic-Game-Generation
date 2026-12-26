# File 04 — Runtime Interface Specification（Task 3.6.4）

**设计定位**：定义 Godot 4.3 游戏客户端（基于 `HarshNarayanJha/arcane-quest`）与 Python LLM Agent Backend 之间的**最小公共运行时接口**。本阶段仅定义接口契约、执行语义与技术验证方案，不实现完整游戏代码，也不提前硬编码 RQ1/RQ2 的多智能体协调与冲突修复算法。

---

## 1. Runtime Architecture（运行时总体架构）

采用 **“引擎权威状态 + 检查点异步同步 + 单写入者原子提交”** 架构（融合 *PANGeA* RESTful 解耦模式 E1、*Orchestrated Reality* 单写入者 PDVA 提交模型 E2 与 *RPGBench* 引擎权威判定教训 E1）：

- **Godot 4.3 Client (Arcane Quest Base)**：
  - `WorldRegistry`（维护规范 JSON 内容定义与运行时状态）
  - `CheckpointTracker`（采集玩家行为序列生成 `PlayerObservation`）
  - `WorldStateExporter`（导出 `WorldSnapshot` 并计算 `SHA-256`）
  - `AgentBridge`（通过 Godot 原生 `HTTPRequest` 与本地 Python 服务交互）
  - `PatchApplier`（Copy-on-Write 双缓冲暂存 → 本地检查 → 原子提交 / 回滚）
  - 数据驱动加载层：`DynamicRegionLoader`（`TileMapLayer.set_cell`）、`EntityFactory`（`PackedScene.instantiate`）、`DialogueAdapter`（`DialogueManager.create_resource_from_text`）、`QuestEngine`（确定性谓词求值与效果执行器）
- **Python Agent Backend (FastAPI + Pydantic v2 + NetworkX)**：
  - `POST /api/v1/world/update`（统一实验入口，支持 `baseline` / `proposed` 无缝切换）
  - `POST /api/v1/world/validate`（独立公共 5 层验证接口，供离线与 PoC 调用）
  - `Deterministic Normalizer`（借鉴 G-KMS，输出 `fixlog`）
  - `Common Content Validator`（5 层统一验证门控，返回结构化 `ValidationReport`）

---

## 2. World State Export（世界状态导出规范）

### 2.1 权威维护者与状态分离
- **唯一权威（Single Source of Truth）**：Godot 4.3 客户端中的 `WorldRegistry` 单例负责维护实时游戏事实（玩家位置、HP、金币、背包、击杀记录、已完成的任务目标、世界标志位）。Python 后端为无状态/日志审计服务端，每次请求均以 Godot 导出的规范状态快照为准（借鉴 *Orchestrated Reality* §4 JSON-forced memory injection）。
- **内容定义 vs. 运行时状态分离**：
  - `content_definitions`：记录 7 大领域的静态基础内容与此前已提交的动态生成内容（含 `managed_by: "developer_base" | "llm_generated"`）。
  - `runtime_state`：导出时仅从 Godot 场景树提取**客观游戏语义事实**（`player_state`, `world_flags`, `npc_runtime`, `quest_runtime`, `encounter_runtime`），严格剔除渲染帧、物理速度、粒子特效、动画状态机等无关底层数据。
- **检查点触发机制（Checkpoint Triggers）**：在单人 2D 动作 RPG 中，不在每帧调用 LLM，而是在离散语义检查点触发导出与更新请求：
  1. 玩家完成带有状态变更的 NPC 对话（如交易、结盟、拒绝任务）；
  2. 玩家进入/离开区域或完成某次战斗遭遇；
  3. 玩家接受、完成、放弃或通过非预期手段绕过任务目标；
  4. 玩家主动在中心据点休整/推进世界时间。
- **实验公平性保证（Section 3.4）**：`WorldStateExporter` 生成的 `world_context.json`（含 `base_world_version`、`base_state_hash`、`engine_capabilities`、`world_snapshot`、`latest_player_observation`、`world_history`）作为唯一输入对象，同时供 `SingleAgentBaseline` 与 `ProposedMultiAgent` 读取；严禁在导出阶段注入任何影响范围标注或 Agent 路由提示。

---

## 3. Content Import（内容导入与 Godot 4.3 运行时实例化）

当 Godot 收到经验证的 `ContentUpdateBundle` 后，按**拓扑依赖顺序**（`items → regions → dialogues → npcs → encounters → quests → world_events`）完成数据注册与引擎对象实例化：

1. **基本解析与版本门控**：使用 Godot 原生 `JSON.parse_string()` 解析响应；核对 `base_world_version` 与 `base_state_hash` 是否与当前 `WorldRegistry` 一致，防止过期异步响应污染状态。
2. **临时 ID 确定性分配**：将补丁中所有 `create` 操作的 `$tmp_*` 映射为全局唯一规范 ID（如 `reg_smuggler_shrine_v2`），并构建 `resolved_id_map`，在实例化前替换所有操作字段中的 `$tmp_*` 引用。
3. **动态地图加载（Region / Map）**：
   - 使用 Godot 4.3 原生 **`TileMapLayer.set_cell(coords, source_id, atlas_coords)`**（[Godot 4.3 Docs](https://docs.godotengine.org/en/4.3/classes/class_tilemaplayer.html)，E3），复用 Arcane Quest 现有的 `Scribble Dungeons` TileSet 与物理碰撞层，根据 `tile_theme`、`grid_size`、`spawn_point`、`exits` 与 `poi_anchors` 生成可通行区域节点容器（`Node2D`），并在各 `exits` 坐标实例化 `Area2D` 传送触发器。
   - **安全约束**：新区域若非当前玩家所在区域，则在 `WorldRegistry` 中注册蓝图并按需（Lazy Load）或后台实例化，避免阻塞当前渲染帧。
4. **NPC 实例化**：根据 `archetype_prefab` 从白名单映射表加载对应 `PackedScene`（复用 Arcane Quest 角色碰撞体与动画节点），调用 `.instantiate()` 绑定 `entity_id`、位置坐标及交互触发区，并注册进 `WorldRegistry.active_nodes`。
5. **动态对话加载（Dialogue）**：
   - 将 JSON 格式的 `dialogue.nodes` 确定性转译为 Nathan Hoad **Dialogue Manager** 语法文本，调用插件原生 **`DialogueManager.create_resource_from_text(script_text)`**（E3，[Using_Dialogue.md](https://github.com/nathanhoad/godot_dialogue_manager/blob/main/docs/Using_Dialogue.md)）即时编译为可执行对话资源。
   - 持久化时仅保存规范 JSON，存档重载时自动重新编译，规避 `create_resource_from_text()` 资源不可直接序列化的问题（核实自 `docs/API.md`）。
6. **可执行任务创建（Quest / Objective）**：
   - `QuestEngine` 注册任务定义，并为每个 `objective.completion_condition` 绑定**确定性谓词求值器**（支持 `has_item`, `in_region`, `flag_equals`, `encounter_defeated`, `player_gold_gte`, `npc_affinity_gte`, `all_of`, `any_of`）。每当引擎触发物品获取、区域切换、战斗结束或标志位变更信号时，`QuestEngine` 自动重算条件并更新 `quest_runtime.completed_objectives` 与发放 `rewards`（满足 Principle 5：真实可执行而非纯文本）。
7. **敌人遭遇与物品实例化**：`EntityFactory` 根据 `encounters.*.enemies[]` 与 `trigger_anchor` 在对应区域按白名单 `PackedScene` 生成敌人（覆盖 `hp`/`damage` 并绑定掉落表 `loot_table`）；物品按 `item_type` 注册至全局物品词典供背包、商店与掉落系统调用。

---

## 4. Content Update、Atomic Commit 与 Rollback Strategy

### 4.1 修改与停用语义
- **局部更新（`update`）**：仅对 `patch` 中显式出现的字段执行浅合并/按键合并；未提及的实体与未提及的字段**原样保留**。
- **软停用（`deactivate`）**：将实体标记为 `status = "inactive"`，若其对应场景节点当前已挂载（如敌对土匪营地 `enc_ruins_bandits`），则通过 `queue_free()` 移除敌对 AI/碰撞体，同时**完整保留其在 `content_definitions` 中的记录**，确保历史事件与既有任务引用不悬空。
- **条件删除（`remove`）**：仅允许删除无任何外部引用的临时生成对象。

### 4.2 双缓冲原子提交与玩家事实保护（Atomic Commit & Rollback）
1. **严格隔离玩家行为与生成内容**：玩家在检查点之前发生的真实行为（如支付 30 金币、获得 `item_ancient_seal`、击杀某敌人）**先由 Godot 引擎确定性提交并持久化**，生成阶段仅作为增量内容附加。
2. **Copy-on-Write 暂存区提交**：`PatchApplier` 在应用 `ContentUpdateBundle` 时，先对当前 `WorldRegistry` 数据字典执行深拷贝（`staging_state = current_state.duplicate(true)`），在 `staging_state` 上依次执行 `$tmp_*` 解析、全部 `operations` 与 `runtime_adjustments`，并再次执行本地运行时完整性检查与新区域/节点预实例化。
3. **原子切换或零副作用回滚**：
   - 若全部操作与实例化成功：`world_version += 1`，计算规范化 JSON 的 `SHA-256` 写入 `state_hash`，将 `staging_state` 原子替换 `current_state`，并向 `world_history.recent_events` 追加 `world_content_committed` 记录。
   - 若任意验证或实例化步骤失败：**直接丢弃 `staging_state` 与临时实例化节点**，保持 `current_state`（含已发生的真实玩家行为！）与 `world_version` 不变，向日志写入 `ValidationReport` 与失败原因（借鉴 *PAYADOR* 回滚与 *Orchestrated Reality* hash-first commit）。

---

## 5. Common Validation Interface（公共五层验证接口）

公共验证器同时服务于 Baseline 与 Proposed 架构（Section 3.4），严格区分以下五层检查，输出结构化 `ValidationReport`（完整样例见 `examples/validation_failure.json`）：

| 验证层级 | 核心检查内容 | 典型拦截示例 | 文献依据 |
| :--- | :--- | :--- | :--- |
| **1. Structural Validation** | JSON 语法、Pydantic v2 / JSON Schema 必填字段、字段类型、`additionalProperties: false`、枚举合法性 | 任务缺少 `description`/`rewards` 或操作动词非法 | G-KMS Table A3；IVIE Pydantic |
| **2. Referential Integrity** | 所有外键（`giver_npc_id`, `target_region_id`, `active_dialogue_id`, `item_id` 等）必须指向已存在实体或同批 `$tmp_*`；禁止 `remove` 仍被引用的实体；对话 `next_node` 无悬空指针 | `giver_npc_id: "npc_nonexistent_ghost"` 或试图硬删除 `npc_elder_rowan` | G-KMS Table A3；Story2Game ID 歧义教训 |
| **3. Runtime Compatibility** | 所有 `tile_theme`、`archetype_prefab`、条件 `predicate`、效果 `op` 必须在 `engine_capabilities` 白名单内 | 使用未注册的 `sci_fi_neon_station` 主题或不支持的 `cast_custom_fireball_spell` 谓词 | G-KMS Table A1/A3 |
| **4. Basic Functional Constraints** | 空间坐标在 `grid_size` 可行走边界内；使用 DFS 检查所有活跃区域从中心据点 `reg_hub_oakwatch` 双向可达；对话无死路节点；任务目标引用的物品/区域/遭遇可达 | `spawn_point (40,40)` 越界；孤立不可达区域 `$tmp_reg_floating_isle` | IVIE Stage 3 DFS；RPGBench Alg. 1 |
| **5. Semantic Consistency（基础不可变约束）** | 禁止修改 `world_history` 与 `player_state` 等引擎独占只读路径；禁止将已死亡 NPC（`alive == false`）设为活跃对话或新任务发布者；禁止同一实体在同批补丁内出现互斥写操作 | 试图清空 `world_history.recent_events` | Orchestrated Reality `PermOK`/`RuleOK` |

### 接口输入与输出契约
- **Input (`POST /api/v1/world/validate`)**：`{ "world_context": WorldContext, "bundle": ContentUpdateBundle }`
- **Output (`ValidationReport`)**：返回 `valid`、`bundle_id`、`base_world_version`、`commit_decision`（`COMMIT` 或 `REJECT_AND_PRESERVE_PLAYER_STATE`）以及逐条错误数组 `errors[]`（含 `error_id`, `layer`, `severity`, `op_id`, `entity_ref`, `constraint`, `message`）。
- **研究边界保留**：该接口仅负责**客观检测与精确定位**错误涉及的 `op_id`、`entity_ref`、`layer` 与 `constraint`，**不在此处硬编码冲突解决策略**，以便后续 RQ2 研究模块（Dependency-aware Conflict Identification and Repair）直接消费该报告计算最小修复范围。

---

## 6. Backend Communication Selection（前后端通信选型）

| 通信方式 | Godot 4.3 原生支持 | Python 生态支持 | 调试与实验复现 | 复杂度 | 选型结论 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Local HTTP REST** (`localhost:8000`) | **原生 `HTTPRequest` 节点，零插件** | **FastAPI + Pydantic v2 原生契合** | **极佳**（curl/OpenAPI/日志直接回放） | **极低** | **推荐主协议**（同 PANGeA 模式） |
| **WebSocket** | 原生 `WebSocketPeer` | FastAPI 支持 | 中（需维护连接状态与心跳） | 中 | 不必要（本项目为离散检查点请求-响应，非高频流式推送） |
| **Local IPC（Unix Socket / Stdio）** | GDScript 需手动封包/子进程管理 | 标准库支持 | 较差（跨平台调试不便） | 中高 | 不推荐 |
| **File-based Exchange** | 原生 `FileAccess` | 标准库支持 | 极佳（适合离线批测与 PoC） | 极低 | **推荐作为辅助离线/回放测试模式** |

**最终选型**：运行时主通道采用 **Local HTTP REST（`POST /api/v1/world/update`、`POST /api/v1/world/validate`、`GET /api/v1/health`）**，同时支持从本地 JSON 文件直接加载/导出世界快照与补丁（用于无 LLM 的 PoC 验证及自动化科研批测）。

---

## 7. Runtime Proof of Concept（无 LLM 最小运行时技术验证方案）

**目标**：在不调用任何 LLM 的前提下，验证 Godot 4.3 公共基础设施能否完整跑通“导出 → 导入 → 交互 → 增量更新 → 保留未修改内容 → 拒绝非法补丁”全链路。**注意：以下为验证方案设计，尚未在 Godot 4.3 中实际执行。**

| 步骤 | 测试操作与输入样例 | 预期结果 | 通过标准（Pass Criteria） |
| :--- | :--- | :--- | :--- |
| **T1** | 启动 Godot 4.3 加载初始世界，调用 `WorldStateExporter.export_snapshot()` | 输出与 `examples/initial_world.json` 结构一致的 JSON，`world_version == 1` | JSON 合法，包含全部初始实体与有效 `SHA-256` |
| **T2** | 将人工构造的合法补丁 `examples/content_update.json` 通过 `/validate` 校验并注入 `PatchApplier` | `ValidationReport.valid == true`；所有 `$tmp_*` 解析为规范 ID | 返回 `COMMITTED`，`world_version` 递增为 2 |
| **T3** | 检查引擎场景树与动态区域加载器 | `reg_smuggler_shrine_v2` 由 `TileMapLayer` 构建成功；`reg_whispering_ruins` 新增传送口 `exit_down_shrine`；`enc_shrine_warden_v2` 已注册 | 玩家可无报错穿过 `exit_down_shrine` 进入新区域且碰撞生效 |
| **T4** | 玩家在新区域击败 `enc_shrine_warden_v2` 并拾取 `item_sunstone_key_v2`，或与更新后对话的 `npc_elder_rowan` 交互 | Dialogue Manager 正常播放 `dlg_rowan_truce_v2`；`QuestEngine` 自动检测到 `obj_claim_key` 满足并完成任务 | 玩家 UI 显示任务完成与金币发放，无脚本异常 |
| **T5** | 检查玩家行为对运行时状态的持久化 | `player_state` 中的金币、背包物品与 `world_flags` 准确反映实际操作 | 内存状态与场景表现 100% 一致 |
| **T6** | 触发二次增量更新（仅修改 `npc_elder_rowan` 的对话） | `npc_elder_rowan` 更新生效 | 更新前后 `world_version` 递增 |
| **T7** | 校验未被修改的实体（`npc_smith_talia`、`item_iron_blade`） | 两个实体的定义与运行时状态完全未被改动 | 字典深度比对（`==`）逐字段完全相等 |
| **T8** | 重新调用 `WorldStateExporter.export_snapshot()` 导出完整世界 | 输出结构与 `examples/updated_world.json` 一致 | 通过 Pydantic Schema 校验与引用完整性检查 |
| **T9** | 提交 `examples/validation_failure.json` 中的非法补丁 `upd_invalid_test_01` | 公共验证器拦截并返回全部 7 条错误（覆盖全部 5 个验证层级），`PatchApplier` 拒绝提交 | `valid == false`，`commit_decision == "REJECT_AND_PRESERVE_PLAYER_STATE"` |
| **T10** | 在 T9 拒绝后再次导出世界快照 | `world_version` 与 `state_hash` 保持 T8 的值不变，且 T4/T5 的真实玩家行为、新区域与未修改内容全部完整保留 | `state_hash` 与 T8 导出结果完全一致，场景树无残留孤立节点 |
