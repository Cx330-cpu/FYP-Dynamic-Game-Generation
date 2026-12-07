# IMP-702 Gate A：审计、决策同步与实现计划

- 任务：IMP-702 Goal-oriented Dynamic Game Environment & Controlled Runtime Demonstration
- 日期：2026-12-05
- 阶段：Gate A（只读审计 + 文档）；本文件不修改任何运行时代码
- 真实 LLM API 调用：0
- 任务说明存档：`fyp/docs/phase7/IMP-702_Coding_Agent_Prompt.md`

## 1. 仓库状态（审计时）

| 项目 | 值 |
|---|---|
| 分支 | `development` |
| HEAD | `795204c2c0e01a279d96f1edf1fbfbd2f4809ad4` |
| 工作树 | 有研究人员未提交修改（IMP-701 工作）；本任务不 reset、不 clean、不暂存、不提交 |
| 已修改（IMP-701 遗留） | `Scripts/Runtime/content_runtime.gd`、`Scripts/World/checkpoint_client.gd`、`backend/app/api/validate.py`、`backend/app/llm/prompts.py`、`backend/app/main.py`、`backend/config/llm_profiles.json`、`backend/scripts/render_issue_register.py`、`backend/tests/test_api.py`、`backend/tests/test_issue_register.py`、`fyp/docs/FYP_Complete_Handoff.md`、`fyp/docs/development_issue_register.{json,md}` |
| 未跟踪（IMP-701 遗留） | `Scenes/Debug/imp701_*`、`Scripts/World/generated_checkpoint.gd`、`backend/app/api/world_update.py`、`backend/app/contracts/baseline.py`、`backend/app/services/{g1_mock,single_agent,validation_envelope}.py`、`backend/tests/test_imp701.py`、`fyp/docs/phase7/`、`fyp/results/phase7/`、`fyp/tests/imp701/` |
| Python | 3.13.18（`backend/.venv`）、3.14.9（`backend/.venv314`）；基线 `pytest` 687 passed |
| Godot | 4.3（`/Applications/Godot.app/Contents/MacOS/Godot`） |
| 契约 | v1.2.1（`backend/app/core/version.py`，未改） |

## 2. 文档清单（Documentation Inventory）

| 文档 | 当前角色 | 是否冻结 | 受本任务影响 | 允许操作 | 计划 | 冲突风险 |
|---|---|---|---|---|---|---|
| `docs/task 3.6/*` | 内容表示与运行时接口（含 Task 3.2–3.5 设计衔接） | 是 | 初始世界与检查点触发 | 只读；增补 Addendum | `fyp/docs/phase7/addenda/Task_3.2-3.6_Game_Design_Addendum.md` | 原文“完整原游戏世界”表述将被 Addendum 标注为历史 |
| `docs/Task_3.7_Research/*`（DD-01..16） | RQ1 协调设计 | 是 | 共同环境、检查点 | 只读；Addendum | `Task_3.7_Coordination_Environment_Addendum.md` | 无设计冲突（只改载体） |
| `docs/Task_3.8_Research/*`、`docs/Task_3.8_Independent_Audit/*` | RQ2 修复设计与审计 | 是 | 全流程冲突来源 | 只读；Addendum | `Task_3.8_Repair_Environment_Addendum.md` | 无 |
| `docs/Task_3.9_Research/*`（ED-01..13） | 实验设计 | 是 | 新增全流程评价层；问卷 | 只读；Addendum | `Task_3.9_Experiment_Addendum.md` | E3-B 15 分钟与 20–30 分钟目标（见 U-30） |
| `docs/Task_3.10_Unified_Architecture/*` v1.2.0 | 统一架构基线 | 是（冻结） | 环境层 delta | 只读；Architecture Delta | `fyp/docs/phase7/IMP-702_Architecture_Delta.md` | `13_implementation_roadmap.md` 无 IMP-702 → 由当前路线图覆盖 |
| `docs/Task_3.10_Unified_Architecture/machine_readable/master_issue_register.json` | 冻结 MI 基线 | 是 | 无 | 只读 | 不修改 | 无 |
| `fyp/docs/development_issue_register.{json,md}` | 当前问题清单（权威） | 否 | 新增 U-23 起 | JSON 追加 + 渲染 | 本 Gate | 无 |
| `fyp/docs/research_decision_register.{json,md}` | 研究决策登记（新建） | 否 | RD-001..018 | 新建 + 渲染 | 本 Gate | 编号不复用 DD/DEC/ED/DEC-U |
| `fyp/docs/FYP_Complete_Handoff.md` | 交接（追加式） | 前缀不可改 | Gate A、Gate G 两次追加 | 仅文件末尾追加 | 前后缀校验 | 无 |
| `fyp/docs/implementation_roadmap_current.md` | 当前路线图（新建） | 否 | 插入 IMP-702 | 新建 | 本 Gate | 冻结路线图保持历史 |
| `fyp/docs/phase7/IMP-701_*` | IMP-701 报告 | 视为历史 | 不修改 | 只读 | 引用 | 无 |
| `README.md`、`backend/README.md` | 使用说明 | 否 | 启动方式、profile | 更新 | Gate G | 无 |
| `fyp/docs/phase1..6/*` | 历史阶段报告 | 历史 | 不修改 | 只读 | 引用 | 无 |
| `fyp/results/**` | 历史证据 | 是 | 不修改 | 只读 | 哈希抽查 | 无 |

## 3. 当前游戏结构与固定初始世界候选

- 启动：`Scenes/main_menu.tscn` 的 Play → `main_menu.gd.start_game()` → `SceneManager.change_scene(prologue_scene)`；`prologue_scene` 是 `@export PackedScene`（ext_resource `2_yq7vg` = `prologue_start.tscn`）。
- 序章 `Scenes/Levels/prologue_start.tscn`：圣殿地图、出生点 (-29,-331)、`DialogueTrigger`（`Dialogues/prologue.dialogue` 标题 `prologue`，文本指向“火焰之境”）、门/开关门/秘密开关/秘密金币、`LevelExit` → `Level1-Fireorb.tscn`（ext_resource `11_g2cbp`）。
- Autoload 顺序：procam、Globals、WorldRegistry、ContentRuntime、DialogueManager、SceneManager、MusicPlayer。
- `WorldRegistry._ready()` 构建 `WorldCatalog`：`const REGIONS` 五个区域全部 `load()` + `instantiate()`，因此五个原关卡都进入 S0 的 `content_definitions` 并被导出到 WorldContext。
- 结论：固定初始世界 = 序章圣殿地图本体（不含 `LevelExit`、不含指向火焰之境的开场文本）。正式区域 id `reg_sanctuary`；场景 `Scenes/Levels/sanctuary_start.tscn` 由序章复制而来，仅删除 `LevelExit` 节点及其两个 ext_resource，并把开场对话换成不含地点/顺序的 `Dialogues/sanctuary_opening.dialogue`。

## 4. 原关卡清单与隔离方案

| 关卡 | 场景 | 宝珠 | 当前可达方式 | 正式环境 |
|---|---|---|---|---|
| 序章圣殿 | `prologue_start.tscn` | 无 | 主菜单 Play | 由 `sanctuary_start.tscn` 替代；原文件保留（legacy） |
| 火焰之境 | `Level1-Fireorb.tscn` | 火 | 序章 LevelExit（PackedScene） | 不加载、不注册、不导出 |
| 水流之境 | `Level2-Waterorb.tscn` | 水 | 火焰之境出口 | 同上 |
| 终焉之地 | `LevelFinal.tscn` | 风、土 + 剑宝箱 | 水流之境出口 | 同上 |
| 尾声 | `epilogue.tscn` | 结局判定 | 终焉之地出口 | 同上（由 victory_screen 替代） |

隔离证据要求：正式主菜单 `.tscn` 不再 ext_resource 引用序章（改为字符串路径）；`sanctuary_start.tscn` 不引用任何原关卡；正式 profile 的 Catalog 只 `load()` 圣殿；WorldContext 中只有 `reg_sanctuary`；不存在指向原关卡的 exit；Godot 测试检查 `ResourceLoader.has_cached()` 对四个原关卡均为 false。

历史复现：新增环境 profile `legacy_arcane_v1`（与原 `WorldCatalog.REGIONS`、原 `DEFAULT_CONFIG` 完全一致）。历史 runner（`run_imp401.run_godot`、`original_game/run_tests.py`）通过环境变量 `FYP_WORLD_PROFILE=legacy_arcane_v1` 固定；IMP-501/701 调试场景显式选择 legacy。原关卡文件、对象 ID、状态哈希全部不变。

## 5. 宝珠与胜利审计

| 项目 | 现状 |
|---|---|
| 宝珠定义 | `WorldCatalog.ITEMS`：`item_orb_fire/water/wind/earth`，`item_type=relic`、`archetype_prefab=orb`、`stackable=false` |
| 背包存储 | `Globals.Inventory` 布尔字段 `fire_orb/water_orb/wind_orb/earth_orb`；`WorldRegistry._write_inventory` 与 `_capture_player` 双向映射 |
| 获取 | 原关卡固定拾取物；生成内容可经 `give_item`（对话/任务奖励/世界事件）与遭遇战掉落（`DynamicPickup`，动作 `item_pickup`）获得 |
| 移除 | `EffectExecutor.NON_REMOVABLE_ITEMS` 含四颗宝珠 → `remove_item` 运行时拒绝 |
| 重复 | `EffectExecutor` 对非堆叠或宝珠重复 `give_item` 返回 `INVENTORY_LIMIT`；布尔背包本身无法重复 |
| 候选直接写背包 | Shared Validator `PROTECTED_PATH_WRITE`（`runtime_state.player_state.inventory`）阻断；审计已复现 |
| 写保留 flag | `ENGINE_RESERVED_FLAG_WRITE`/`ENGINE_RESERVED_FLAG_EFFECT` 阻断 `__` 前缀；审计已复现 |
| 宝珠定义完整性 | **Shared Validator 无静态内容保护**：对 `item_orb_fire` 的 deactivate、stackable=true、改名、remove，以及新建 `archetype_prefab=orb` 的冒充物品均 `overall_valid=true`（`fyp/results/phase7/imp702/audit/orb_integrity_audit.json`）。按代码推断（`content_runtime.gd::compat_errors`，未逐项运行），Godot staging 的 `STATIC_MUTABLE_FIELDS`/静态不可删除检查会拒绝 deactivate/stackable/remove（S1 保持，但表现为运行时阶段失败而非验证拒绝），改名与冒充物品可通过 |
| 胜利 | 只有 `epilogue.gd` 按背包四布尔播放结局；无基于提交状态的统一胜利判定 |
| HUD | `player_hud.gd` 按背包布尔显示四个宝珠图标；无 n/4 |

结论：宝珠获取与重复保护已由运行时提供；胜利需新增引擎判定（GoalObjective）。宝珠定义完整性存在验证层缺口（新问题 U-25），按研究者决定 RD-015 提交最小规则设计 `IMP-702_Objective_Integrity_Rule_Proposal.md`，审核前不改 Shared Validator。

## 6. 动态区域、连续生成与预算审计

| 能力 | 现状 | 证据 |
|---|---|---|
| 生成区域 | `RegionBuilder` 按 `spatial_layout`（grid、walkable、blocked、corridor、exit 单元）构建 `open_chamber`；`dynamic_region.tscn` 读取区域请求 | IMP-501 slice v2 Godot 证据 |
| 静态↔生成、生成↔生成出口 | 支持（`DynamicExit`、`use_exit`）；返回静态区域使用该场景出生点 | `content_runtime.gd:use_exit` |
| 多轮持久 | `WorldRegistry` 内存状态跨场景（autoload）；每次提交 `world_version+1`、`history` 追加 | IMP-501/701 |
| 连续生成 | `GeneratedCheckpoint.generate()` 可重复调用；IMP-701 仅以单次检查点运行（演示场景 + `one_shot` 实模式守卫） | `generated_checkpoint.gd`、`world_update.py` |
| 生成宝箱/独立拾取物 | **不支持**（`build_node` 仅 npc/exit/enemy/loot）；地图拾取通过遭遇战掉落实现 | U-28 |
| 遭遇战敌人 | 仅 `spike_spin` 可在生成区域实例化；legacy Catalog 扫描出的敌人 prefab 无法动态生成 | `ContentRuntime.ENEMY_SCENES` |
| 预算 | REAL profile `max_input_tokens=40000`；R5 输入 39,036 字符，估算 39,060 tokens（97.7%）——基于 legacy 五区域世界 | R5 审计 |

正式环境只导出圣殿 + 已生成内容，初始上下文显著缩小；但全流程中内容单调增长，接近 40k 是风险（U-27），Gate D 离线测量。实模式 `one_shot` 与 `max_calls=1` 为 IMP-701 诊断守卫，全流程需逐检查点预算（U-29，研究者决定前不改）。

## 7. 复用矩阵

| 组件 | 判定 | 说明 |
|---|---|---|
| WorldRegistry 事务/哈希/历史 | REUSE_WITH_MINIMAL_ADAPTATION | 增加 profile 选择；默认区域取 profile home |
| WorldCatalog | REUSE_WITH_MINIMAL_ADAPTATION | `build(region_specs)`；`const REGIONS` 保留为 legacy 表 |
| ContentRuntime / RegionBuilder / DynamicExit / DynamicPickup | REUSE_AS_IS（区域表引用改为实例变量） | |
| EffectExecutor / ConditionExecutor / AtomicPatchApplier | REUSE_AS_IS | |
| Shared Validator / 契约 v1.2.1 | REUSE_AS_IS | 宝珠规则仅提案 |
| GeneratedCheckpoint / CheckpointClient | REUSE_AS_IS | 由 CheckpointPolicy 调度 |
| 主菜单 | REUSE_WITH_MINIMAL_ADAPTATION | 字符串路径、profile 起始场景 |
| 序章场景 | ADAPT（复制为 sanctuary_start） | 原文件保留 |
| 胜利、目标 HUD、复活 | IMPLEMENT_NEW（小） | GoalObjective、victory_screen |
| 检查点调度 | IMPLEMENT_NEW | CheckpointPolicy + SessionTelemetry |
| Replay Provider | IMPLEMENT_NEW（测试专用） | 模型响应边界注入 |
| 原关卡 | DEPRECATE_FROM_RUNTIME | 保留文件与 legacy profile |
| IMP-701 演示/反事实 | REUSE_AS_IS（legacy） | 不修改证据 |

## 8. 人工输出注入计划

注入点：`ModelClient` 的 provider 边界。新增 `ReplayProvider`（`backend/app/llm/providers/replay.py`）与 `ReplayModelClient`；`FYP_G1_MODE=replay` + `FYP_G1_REPLAY_SCRIPT=<json>`。脚本逐步声明 `source_label`、匹配条件（检查点动作、目标、区域、S1 哈希/版本）与前置条件（背包、任务、遭遇、flag、实体），原文来自文件或历史审计文件 JSON 指针（只读，记录 sha256）。原文仍经 `SingleAgentBaseline`：严格 JSON → BaselineProposal → B0 → Shared Validator → `/v1/world/update` → Godot CAS → staging → 原子提交 → S2 哈希校验。审计记录增加 `generation_source`。不在 Godot 侧预载、不直接 apply envelope。

- A1：`raw_text_from` R5 审计 `model_call.raw_text`，绑定 S1 哈希 `sha256:c372a0f0…b730`，期望 `REJECTED_KEEP_S1`。
- A2：由 `functional-diagnosis/corrected_bundle.json` 的三项操作构造 BaselineProposal 原文（`HUMAN_CORRECTED_MODEL_OUTPUT`），同一 S1，期望 S2 + 新任务可完成。
- B1：正式 `goal_world_v1` 环境下 ≥4 步人工响应，≥3 个生成区域（线性、分支、回访），宝珠经遭遇掉落、任务奖励、对话选择、玩家行为触发的世界事件获得，第四颗由引擎判胜。

## 9. G1 与未来 G4 接入计划

G1 保持 v1.1 默认、v1.2 可选（`FYP_G1_PROMPT_VERSION`）；正式环境下 G1 与 Human Control 共用 CheckpointPolicy、WorldContext、Validator、Applier、胜利规则；`macro_goal` 文本进入公共上下文（`meta.macro_goal`）。G4 在 IMP-801 实现，只需替换 `jobs_for` 的 G1 工厂；环境、检查点和预算记录不变。

## 10. 文件级实现计划

| Gate | 文件 |
|---|---|
| B | `Scripts/World/world_profiles.gd`（新）、`world_catalog.gd`、`world_registry.gd`、`content_runtime.gd`（区域表引用）、`main_menu.gd/.tscn`、`Scenes/Levels/sanctuary_start.tscn`（新）、`Scripts/sanctuary_opening.gd`（新）、`Dialogues/sanctuary_opening.dialogue`（新）、`project.godot`（翻译 POT 列表）、`run_imp401.py`/`original_game/run_tests.py`（legacy 固定）、IMP-501/701 演示场景（显式 legacy） |
| C | `Scripts/World/goal_objective.gd`（新）、`Scenes/UI/victory_screen.tscn` + `Scripts/UI/victory_screen.gd`（新）、`player_hud.gd`、`player.gd`（复活） |
| D | `Scripts/World/checkpoint_policy.gd`（新）、`Scripts/World/session_telemetry.gd`（新） |
| E | `backend/app/llm/providers/replay.py`、`backend/app/services/g1_replay.py`（新）、`single_agent.py`/`world_update.py`（replay 模式）、`fyp/tests/imp702/**` |
| F/G | 测试、报告、README、Handoff |

## 11. 回归计划

Python 3.13/3.14 全量 pytest；新增 replay、决策登记、问题登记测试。Godot：原游戏测试（legacy）、IMP-401/501 runner（legacy 固定）、IMP-701 quest_milestone 与 counterfactual、IMP-702 初始世界/胜利/检查点/持久化/A1/A2/B1 探针。

## 12. 需要研究人员审核的事项

1. Objective Integrity Rule 提案（Shared Validator 是否增加宝珠定义保护）——审核前不实现。
2. 全流程逐检查点预算（`one_shot`、`max_calls=1` 在正式全流程中的含义，U-29）。
3. 20–30 分钟游玩目标与已批伦理范围（约 15 分钟，MI-025）的关系（U-30）。
4. 检查点触发参数的 pilot 校准（RD-016）。
