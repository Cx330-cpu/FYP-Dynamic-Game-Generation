# IMP-702 游戏环境规范（Game Environment Specification）

- 版本：goal_world_v1（2026-12-05，IMP-702）
- 决策依据：`fyp/docs/research_decision_register.json` RD-001..RD-018
- 适用范围：Human Control、G1、未来 G4 与修复机制的共同实验游戏环境
- 不变：契约 v1.2.1、Shared Validator、`unknown_policy=reject`、历史保护、AtomicPatchApplier、Task 3.10 v1.2.0 五层架构

## 1. 环境 profile

| Profile | 用途 | 区域表 | 起始场景 | 目标 / 胜利 | 检查点 |
|---|---|---|---|---|---|
| `goal_world_v1`（正式默认） | IMP-702 起全部正式运行与试玩 | 仅 `reg_sanctuary` | `res://Scenes/Levels/sanctuary_start.tscn` | 四宝珠，引擎判胜 | CheckpointPolicy（§7） |
| `legacy_arcane_v1` | 历史复现（IMP-401/501/701、R1–R5、A1/A2） | 原五区域（不变） | `res://Scenes/Levels/prologue_start.tscn` | 原游戏（epilogue） | 无自动检查点（调试场景自带逻辑） |

选择顺序：命令行用户参数 `--fyp-world=<id>` > 环境变量 `FYP_WORLD_PROFILE` > 项目设置 `fyp/world/profile` > `goal_world_v1`。历史 runner 固定 `FYP_WORLD_PROFILE=legacy_arcane_v1`；IMP-501/701 调试场景显式选择 legacy。profile 只决定区域表、配置文本、起始装备和目标规则；两个 profile 共用同一 WorldRegistry、ContentRuntime、Executor、Applier 与 Validator。

## 2. 固定初始世界（S0）

- 唯一区域：`reg_sanctuary`「序章圣殿」（`hub`），地图、出生点、门/开关/秘密金币与原序章一致；没有任何出口。
- 开场：`Dialogues/sanctuary_opening.dialogue`。只说明世界危机与四宝珠目标；不说明位置、持有者、获取方式或顺序。开场结束记录动作 `opening_completed`（引擎保留 flag `__goal__opening_done`）。
- 玩家：原始 HP；0 金币；背包仅 `item_sword`（RD-017）。
- `meta.macro_goal`：说明目标是集齐 `item_orb_fire`、`item_orb_water`、`item_orb_wind`、`item_orb_earth`，位置与获取方式尚未确定，由引擎依据权威背包判定胜利。该文本作为 WorldContext 的公共客观信息，对所有架构相同；不新增 Prompt 版本，PROMPT v1/v1.1/v1.2 及渲染哈希不变。
- 可复现：同一 profile 下新游戏的 S0 `content_definitions` 与 `runtime_state` 逐字节一致（测试 `initial_world_probe`）。

## 3. 终点目标

四颗宝珠为固定物品 ID（Catalog 静态物品，`item_type=relic`、`archetype_prefab=orb`、`stackable=false`）。进度 = 权威已提交 `runtime_state.player_state.inventory` 中出现的不同宝珠数（0..4）。HUD 显示四个独立槽位（未获得者暗显）与「宝珠 n/4」；不显示顺序或章节。

## 4. 宝珠获取与完整性（RD-015）

1. 获取渠道不设封闭清单：凡当前 EngineCapabilities 实际支持并由真实运行时执行的机制均可（遭遇战掉落拾取、任务奖励、NPC 对话选择效果、NPC 出售、合法世界事件效果……）。生成独立宝箱/拾取物目前不是已实现能力（U-28）。
2. 每次获得由真实运行时执行，并在同一事务中写入引擎保留记录 `world_flags.__goal__orb__<item_id> = "v<版本>:<观测>:<动作类型>:<目标>"`，可追溯到具体玩家动作。
3. 生成候选不能写背包、宝珠记录、目标或胜利状态：既有规则 `PROTECTED_PATH_WRITE`、`ENGINE_RESERVED_FLAG_WRITE`、`ENGINE_RESERVED_FLAG_EFFECT`、`COMMITTED_WORLD_FLAG_OVERRIDE` 已覆盖（审计 `orb_integrity_audit.json`）。
4. 已获宝珠不可移除（`EffectExecutor.NON_REMOVABLE_ITEMS`），重复获得被拒绝（`INVENTORY_LIMIT`），布尔背包不可能重复计数。
5. 世界事件触发条件非空不是合法性的充分条件；获取是否“过于容易”属于语义/质量/体验评价，不硬编码限制。
6. 宝珠定义完整性的验证层规则见 `IMP-702_Objective_Integrity_Rule_Proposal.md`（待审核，未实施）。

## 5. 胜利（RD-006）

每次提交后检查权威已提交背包；四颗齐全且 `__goal__victory` 不存在时，引擎记录一次 `goal_completed` 动作（写 `__goal__victory`，防止重复），关闭自动生成，待对话结束后切换到 `Scenes/UI/victory_screen.tscn`（显示收集顺序、游玩时长、生成次数）。不需要 LLM；文本无法宣告胜利；未集齐不能触发。

## 6. 死亡（RD-018）

正式环境中死亡后在圣殿复活并恢复 HP；世界状态与宝珠保留；伤害事务记录 HP 归零，复活记录为 `player_respawned` 动作。legacy profile 保持原行为（返回主菜单）。

## 7. 生成检查点（RD-016）

- **何时生成**由统一确定性规则决定；**生成什么**完全由架构根据 Full WorldContext + 最新 PlayerObservation 决定。检查点不路由内容、领域或 Agent。
- 可触发（来自已提交观测的 `committed_state_deltas` 与动作）：开场完成；任务接受、目标进展、完成或失败；改变状态的对话选择（游戏 flag 变化）；NPC 关系或存活变化；敌人被击败；获得物品（背包新增或数量增加，含宝珠）；首次进入某区域；世界事件触发；其他具有真实游戏语义、导致上述状态变化的运行时动作。
- 默认不触发：移动、普通攻击与受伤、仅金币变化、静态机关切换、菜单/UI、无状态变化的重复操作、`checkpoint_sync`、`goal_completed`、`player_respawned`（复活回到已访问的圣殿）。
- 去重：每个已提交 world_version 至多服务一次；同一时刻至多一个请求。
- 排队：生成进行中出现的可触发提交合并到一个待服务槽（记录 `COALESCED`）；对话进行中或场景切换中延后（`DEFERRED_DIALOGUE`、`DEFERRED_TRANSITION`）。新动作不会被丢弃：旧请求因世界前进而失效（`STALE_WORLD_REJECTED`），其原因与新原因一起在最新 S1 上服务。旧候选永不强制提交（CAS）。
- 请求期间按冻结协议软锁玩家控制（`05_godot_backend_protocol.md`），等待时长计入遥测；需要时先执行 `checkpoint_sync` 记录当前位置。
- 失败与 `no_update`：不加隐藏剧情、不自动重试、不发放宝珠；记录结果与推进状态（`PROGRESSION_AVAILABLE` / `NO_KNOWN_PROGRESSION`）。`NO_KNOWN_PROGRESSION` 是启发式记录：没有可接受/可提交的任务、没有未访问的出口、没有未击败的遭遇、没有可购买物品，且未集齐宝珠。
- 胜利后不再生成。
- 手动热键（F9，`manual_debug`）仅在 `--fyp-dev-hotkey=1` 时启用：用于开发、Human Control、调试和 Supervisor 演示；正式参与者运行默认关闭。
- 无未经批准的冷却或固定频率。所有架构使用同一规则；配置差异写入遥测 `session_start`。

## 8. 内容来源

| 标签 | 来源 | 入口 |
|---|---|---|
| `REAL_MODEL_OUTPUT` | 真实模型（G1/G4） | `FYP_G1_MODE=real`（本任务未授权） |
| `ARCHIVED_MODEL_OUTPUT` | 历史真实输出原文回放 | `FYP_G1_MODE=replay` |
| `HUMAN_CORRECTED_MODEL_OUTPUT` | 人工修正的历史输出 | `FYP_G1_MODE=replay` |
| `HUMAN_AUTHORED_CONTROL` | 人工编写的正向对照 | `FYP_G1_MODE=replay` |
| `MOCK_PLAYTEST_OUTPUT` | 既有 mock 书记员 | `FYP_G1_MODE=mock` |

replay 与 mock 的模型调用记账标签均为 `MOCK_MODEL_CALL`（不是真实调用）；来源标签记录在后端审计 `generation_source` 与会话遥测中。所有来源走同一链路：原文 → 严格 JSON → BaselineProposal → B0 → Shared Validator → HTTP → CAS → staging → 原子提交 → S2。

## 9. 会话遥测

`Scripts/World/session_telemetry.gd` 写 JSONL（`user://imp702_sessions/<run_id>.jsonl`，或 `--fyp-telemetry-dir=`）：`session_start`（profile、run_id、后端、检查点配置、热键状态）、`checkpoint_eligible`、`checkpoint_deferred`、`generation_started`、`generation_finished`（结果码、S2 版本/哈希、来源标签、延迟、等待时长）、`region_visit`、`quest_state`、`orb_acquired`（顺序、动作、版本）、`player_death`、`progression_status`、`goal_completed`、`session_end`（原因、时长、宝珠数、生成次数）。

## 10. 预算

Full WorldContext 不截断。正式初始世界远小于 legacy（R5 legacy 39,060/40,000 估算 tokens）。全流程输入增长在 Gate D 离线测量（U-27）。实模式单次调用守卫保留用于诊断，全流程真实预算待研究者决定（U-29）。

## 11. 不固定的内容

宝珠位置、持有者、获取方式、前置条件、收集顺序、后续地图、区域连接、NPC、对话、任务、物品、遭遇、世界事件与剧情。

## 12. 实施状态（Gate G，2026-12-05）

本规范 §1–§10 已按上述描述实现，并由 Godot 探针验证（检查编号见 `IMP-702_Acceptance_Matrix.md`）。实测补充：

- §2：S0 版本 1、无观测；新游戏 S0 逐字节一致（IW15）。
- §4：在宝珠已被历史或对话引用的状态下，改 stackable 被拒为 `IMMUTABLE_ENTITY_MODIFIED`，停用被拒为 `REFERENCE_TO_UNAVAILABLE_ENTITY`（Shared Validator 既有规则）；未被引用时的保护缺口仍见 U-25。
- §7：遥测默认目录为 `user://imp702_sessions/`；试玩入口与探针用环境变量 `FYP_TELEMETRY_DIR`（等价于 `--fyp-telemetry-dir=`）写入运行证据目录。
- §8：回放脚本按引擎会话从第 1 步开始；`when` 不匹配时返回合法 no_update 且不前进，`require` 不满足时记录 `REPLAY_PRECONDITION_MISMATCH`。
- §10：B1 完整冒险（4 次有效更新）估算输入 25,954 → 36,573 tokens，达到 40k 真实上限的 0.914（`fyp/results/phase7/imp702/continuous-generation/budget_measurement.json`，U-27）。
- 人工试玩尚未执行（U-32）。
