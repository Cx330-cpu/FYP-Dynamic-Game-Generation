# 03 运行时能力审核

判断依据来自 `Scripts/`、`Scenes/`、`Dialogues/`、`project.godot` 的调用关系，以及 `fyp/results/phase1` 在提交 `c3f7cab` 上的 headless 探针。当前 HEAD 的完整工程冒烟启动见 `07_test_and_verification_report.md`。存在类或文件不算功能完成。

## 7.1 游戏基础

| 能力 | 实现 | 状态 | 证据 |
|---|---|---|---|
| 玩家控制器与移动 | `Player`、`PlayerStateMachine`、Idle/Walk/Attack/Bow | IMPLEMENTED_AND_VERIFIED | `player.gd` 的 `_physics_process` 调用 `move_and_slide`。`c3f7cab` 的 `move_input`、`lock_controls`、`player_defaults` 为 PASS |
| 碰撞 | `CharacterBody2D` 与物理层 1–14 | IMPLEMENTED_AND_VERIFIED | `project.godot` 的 `layer_names`。探针能完成推箱、门碰撞和出口重叠 |
| 相机 | Autoload `procam`，ProCam2D 1.0 | IMPLEMENTED_NOT_VERIFIED | 玩家受伤时 `player.gd` 调用 `procam.get_addons()[0].shake()`。手感未做人工验收 |
| 战斗与武器 | `CombatManager`、剑、弓、炸弹、HitBox/HurtBox | IMPLEMENTED_AND_VERIFIED | `weapon_gate`、`melee_window`、`bow_shot`、`bomb_cooldown`、`bomb_wall` 在 `c3f7cab` 为 PASS。数值在 `_ready` 从资源读入，没有外部战斗命令接口 |
| 敌人 AI | `Enemy` + Idle/Wander。无追击 | PARTIALLY_IMPLEMENTED | `enemy_wander`、`enemy_damage_death` PASS。`enemy_animation` FAIL：脚本播放 `idle`/`walk`，场景动画在 `Slime/` 库下 |
| Boss | `boss_fight_controller.gd` 管无敌、激光和死亡对话 | IMPLEMENTED_AND_VERIFIED | `boss_invincible`、`laser_boss`、`boss_death` PASS。探针直接发信号，未用手解镜子 |
| 动画 | `AnimationPlayer`，玩家前缀 `Player/%s` | PARTIALLY_IMPLEMENTED | 玩家动画路径与脚本一致。史莱姆命名不一致 |
| 场景切换 | `level_exit.gd` 把导出的 `PackedScene` 交给 `SceneManager.change_scene` | IMPLEMENTED_AND_VERIFIED | 序章→火→水→最终→尾声→演职员表在 `c3f7cab` 为 PASS |
| 存档 | 无 `user://`、无 `FileAccess` 存档 | NOT_IMPLEMENTED | `snapshot_restore` 在测试范围中标为 NOT IMPLEMENTED。死亡只 `change_scene` 到主菜单并 `queue_free` 玩家 |

## 7.2 世界管理

| 目标概念 | 当前对应 | 状态 |
|---|---|---|
| World Registry | 无。内容是场景树里预先摆放的节点 | NOT_IMPLEMENTED |
| Region Management | 一关一个场景：`prologue_start`、`Level1-Fireorb`、`Level2-Waterorb`、`LevelFinal`、`epilogue` | PARTIALLY_IMPLEMENTED。只能整场景替换，不能增量改区域 |
| Entity Registry | 无 ID 表。脚本用节点名、导出引用和 `is Player` 判断 | NOT_IMPLEMENTED |
| Persistent World State | 只有 `Globals.Inventory` | PARTIALLY_IMPLEMENTED |
| Runtime State | 生命、门、敌人存活都在节点上 | PARTIALLY_IMPLEMENTED。不能导出 |
| World History | 无事件日志 | NOT_IMPLEMENTED |
| World Version / State Hash | 无 | NOT_IMPLEMENTED |

## 7.3 七个动态内容领域

### 1. World & Map

- 数据：TileMap 场景与 `PackedScene` 出口。`Globals.GameScene` 枚举含 LEVEL3、LEVEL4，主线没有对应关卡。
- 运行：`SceneManager` 淡入淡出后换场景。`secret_coins.gd` 能按已摆放的 `Marker2D` 实例化硬币场景。
- 动态创建：仅限作者预先绑定的硬币场景。不能从数据生成地图。
- 增量修改、停用、删除：无通用接口。单个脚本可以 `queue_free` 或隐藏节点。
- 持久化：无。
- 跨领域引用：出口不读背包。四珠不影响能否离开最终关。
- 接入：主线关卡已接入。
- 结论：静态可玩关卡，外加一个局部实例化例子。状态 `PARTIALLY_IMPLEMENTED`。

### 2. NPC & Character

- 数据：玩家与史莱姆场景。序章对话由区域触发，说话者是对话文本里的「圣殿之声」，没有 NPC 节点、ID 或关系。
- 动态创建与修改：无。
- 结论：`NOT_IMPLEMENTED`。`c3f7cab` 的 `npc_actor` 已记录为 NOT IMPLEMENTED。不能把旁白区域记成 NPC 系统。

### 3. Narrative & Dialogue

- 数据：`prologue.dialogue`、`level1.dialogue`、`level2.dialogue`、`level_final.dialogue`、`epilogue.dialogue`。当前文本为中文。
- 运行：关卡脚本调用 `DialogueManager.show_dialogue_balloon`。气球场景为 `Scenes/UI/Dialogue/balloon.tscn`。
- 动态创建：插件可以 `create_resource_from_text`。`runtime_dialogue` 在 `c3f7cab` 为 PASS，且探针声明没有改五份作者文件。游戏关卡不调用该 API。
- 增量修改：无补丁入口。选择支不写任务状态，`dialogue_writeback` 为 NOT IMPLEMENTED。
- 持久化：无。
- 跨领域：尾声读取四珠标志选择 `intro` 或 `intro_no_orb`。对话几乎不反向写进度。
- 结论：静态对话已接入；动态对话只有插件能力。状态 `PARTIALLY_IMPLEMENTED`。

### 4. Quest & Objective

- 数据：无任务记录、前置或目标列表。进度是场景顺序、背包标志和尾声判断。
- 结论：`NOT_IMPLEMENTED`。`quest_model` 为 NOT IMPLEMENTED。

### 5. Combat & Enemy

- 数据：场景中的史莱姆、尖刺、箭发射器、激光和最终 Boss。伤害来自 `WeaponData` / `Health`。
- 运行：状态机、HitBox 时间窗、弓蓄力、炸弹冷却、Boss 无敌都已接入关卡。
- 动态创建：弓和箭发射器会实例化预先制作的箭场景。没有遭遇定义，也不能按补丁生成敌人。
- 停用：Boss 死亡 `queue_free`。这是玩法结果，不是内容版本操作。
- 结论：静态战斗可玩。作为动态遭遇领域为 `PARTIALLY_IMPLEMENTED`。

### 6. Item & Reward

- 数据：`TreasureChest` 的枚举 COINS、SWORD、BOW、BOMB、KEY、BOSS_KEY；宝珠枚举；钥匙和硬币计数。
- 运行：`open_chest()` 调用对应的 `Globals.inventory_add_*`，然后 `queue_free`。
- 动态创建：不能注册新物品 ID。`generic_inventory` 为 NOT IMPLEMENTED。
- 增量修改：计数器有上限，钥匙 8、硬币 99。
- 持久化：仅进程内。
- 跨领域：钥匙门读 `inventory_has_key()`。弓和炸弹标志打开对应状态。
- 结论：固定奖励已接入。通用物品领域 `PARTIALLY_IMPLEMENTED`。

### 7. World Event

- 数据：`event_trigger.gd`、`bool_event_trigger.gd`、`int_event_trigger.gd` 是场景信号适配器。
- 运行：开关、尖刺死亡和 Boss 区域通过这些信号开门、显箱或播对话。
- 动态创建：事件在编辑器里连线，没有事件实体或调度器。
- 结论：场景触发器已接入。契约中的 World Event 领域 `NOT_IMPLEMENTED`。

## 7.4 运行时内容加载

| 能力 | 结论 |
|---|---|
| JSON 内容加载 | 游戏运行时不加载内容 JSON |
| 动态地图实例化 | 只切换预先制作的关卡场景 |
| 动态 NPC | 无 |
| 动态对话 | 插件 API 曾被外部探针调用；未接入玩法循环 |
| 动态任务 | 无 |
| 动态战斗遭遇 | 无。箭是预制体实例 |
| 物品定义与库存 | 库存是布尔值和计数器，没有定义目录 |
| 动态事件 | 无数据驱动事件 |
| Runtime Patch Application | 无 Preflight、Staging、Commit 或 Rollback |

因此动态内容运行时只有局部、作者预设的实例化，没有研究设计里的补丁运行时。
