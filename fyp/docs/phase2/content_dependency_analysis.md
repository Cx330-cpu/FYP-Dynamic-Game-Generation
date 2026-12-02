# 内容依赖分析

这里只记录当前游戏里已经存在的依赖。计划中的多 Agent 内容不放进这张图。

依赖类型：`triggers` 表示源的完成会导致目标发生；`requires` 表示没有源就不能使用目标；`selects` 表示源的状态决定目标的变体；`destroys` 表示源会使目标消失。Explicit 表示有直接信号、调用或导出引用。Implicit 表示要靠空间位置、节点名字或数值巧合才能成立。

| Dependency ID | Source Content | Target Content | Dependency Type | Condition | Source Evidence | Explicit / Implicit |
|---|---|---|---|---|---|---|
| D01 | 菜单 Play | 序章场景 | triggers | 按钮 pressed | `Scripts/main_menu.gd` `start_game` | Explicit |
| D02 | 序章 DialogueArea | `prologue.dialogue` 标题 prologue | triggers | 玩家进入区域，区域随后删除 | `prologue_start.tscn` 与 `prologue_start.gd` | Explicit |
| D03 | SwitchDoor | 序章 Door | triggers | 开关的 BoolEvent 连接到门 | `prologue_start.tscn` 中 Door 的 `trigger` NodePath | Explicit |
| D04 | SwitchSecret | SecretCoins 两个 Marker | triggers | `switch_toggle` 为 true，等待 `time = 10` | 场景 connection 与 `secret_coins.gd` | Explicit |
| D05 | 序章 LevelExit | 火之关 | triggers | 玩家身体进入 | `level_exit.gd`，`this_scene_type = 1` 未被脚本读取 | Explicit 的是 PackedScene；枚举是死数据 |
| D06 | 火之关 SpikeSpin 死亡 | Switch-DoorLeft | triggers | Health 的 DeathEvent | `Level1-Fireorb.tscn` connection | Explicit |
| D07 | Switch-DoorLeft | Door-Left | triggers | 开关被启用后交互 | 场景 NodePath，与序章相同的门脚本 | Explicit |
| D08 | Key 或 KEY 箱 | `inventory.keys` | triggers | 交互或开箱 | `key.gd`、`treasure_chest.gd` | Explicit |
| D09 | `inventory.keys >= 1` | 火之关钥匙门 | requires | `door_type = KEY` | `door.gd` `check_key`。不检查具体钥匙身份 | Explicit |
| D10 | 火之关弓箱 | `inventory.bow` 和左手弓 | triggers | `chest_type = BOW` | 场景 `chest_type = 2`，`combat_manager.gd` | Explicit |
| D11 | `inventory.bow` | 拉弓状态 | requires | Idle/Walk 收到 aim | `state_idle.gd` | Explicit |
| D12 | 火之关 Orb | `fire_orb` | triggers | 默认宝珠枚举 0，即 RED | `orb.gd` `set_orb`。关卡未覆盖 `orb_type` | Explicit |
| D13 | 火之关出口 | 水之关 | triggers | 玩家进入出口。不要求已经拿弓或火珠 | `Level1` 的 `target_scene` | Explicit。物品不是出口条件 |
| D14 | 水之关 Boss-Trigger | Boss-Door 关闭，炸弹箱隐藏 | triggers | 玩家进入 | 两条 `body_entered` connection | Explicit |
| D15 | 水之关 Boss 死亡 | 门重新打开 | triggers | DeathEventBool 连接到 `door_type = TRIGGERED` 的门 | `Level2` 中 Boss-Door 的 trigger NodePath | Explicit |
| D16 | 同一死亡 | 炸弹箱启用 | triggers | `died` 连接到 `enable` | `Level2-Waterorb.tscn` connection | Explicit |
| D17 | 同一死亡 | Coin10–Coin13 | destroys | `died` 连接到 `queue_free` | 同文件四条 connection | Explicit |
| D18 | 同一死亡 | `level2.dialogue` 标题 got_bomb | triggers | `BombDialogueTrigger` | connection 与 `bomb_dialogue_trigger.gd` | Explicit |
| D19 | 炸弹箱 | `inventory.bomb` | triggers | `chest_type = BOMB` | `treasure_chest.gd` | Explicit |
| D20 | `inventory.bomb` | 生成炸弹 | requires | 输入 bomb 且 `can_drop` | `bomb_drop.gd` | Explicit |
| D21 | 炸弹爆炸 | 可破坏墙 | triggers | 墙的 HurtBox 受到足够伤害。伤害值 100 对 100 HP | `bomb.gd`、`destructable_wall.gd`。没有“必须是炸弹”的类型检查 | Implicit |
| D22 | 水之关 Orb `orb_type = 1` | `water_orb` | triggers | BLUE_ORB | 场景导出和 `set_orb` | Explicit |
| D23 | 水之关出口 | 最终关 | triggers | 不检查炸弹或水珠 | `this_scene_type = 3` 同样不被读取 | Explicit |
| D24 | 最终关剑箱 | `inventory.sword` | triggers | 宝箱场景默认 `chest_type = SWORD` | `treasure_chest.tscn` 与关卡未覆盖类型 | Explicit |
| D25 | `inventory.sword` | 攻击状态 | requires | attack 输入 | `state_idle.gd` | Explicit |
| D26 | BossBattleArea | 最终关对话 intro 和 Boss 音乐 | triggers | 玩家进入 | `LevelFinal.tscn` connection，`boss_fight_controller.gd` | Explicit |
| D27 | Laser 碰撞体 | 最终 Boss 受伤和 `laser_done` | requires | 碰撞体的 `name == "FinalBoss"`，且 `enemy_hit` 仍为 false | `boss_fight_controller.gd` 第 27–36 行 | 信号是 Explicit，名字比较是 Implicit |
| D28 | 最终 Boss 死亡 | `enemy_done` 对话 | triggers | `health.died` | `boss_fight_controller.gd` `enemy_died` | Explicit |
| D29 | 最终关 Orb `orb_type = 3` | `earth_orb` | triggers | GREEN_ORB | `LevelFinal.tscn` | Explicit |
| D30 | 最终关 Orb2 `orb_type = 2` | `wind_orb` | triggers | YELLOW_ORB | 同文件 | Explicit |
| D31 | 最终关出口 | 尾声 | triggers | 不要求 Boss 已死或宝珠齐全 | `target_scene` 指向 epilogue | Explicit |
| D32 | 四颗宝珠标志 | 尾声标题 | selects | 四个布尔与 | `epilogue_controller.gd` 第 15–22 行 | Explicit |
| D33 | 尾声对话资源结束 | 演职员表 | triggers | `dialogue_ended` 的资源等于该控制器持有的资源 | `epilogue_controller.gd` `load_credits` | Explicit |
| D34 | 演职员表 Back | 主菜单 | triggers | 按钮 | `credits.gd` | Explicit |
| D35 | 玩家 Health 归零 | 主菜单 | triggers | `died` | `player.gd` `game_over`。不清理 Inventory | Explicit |
| D36 | `level1.dialogue` 标题 got_orb | 无目标 | 缺失 | 没有任何引用 | 全仓库只有对话文件自己含 `got_orb` | 作者写了文本，没有接上 |
| D37 | `inventory.boss_key` | 无目标 | 缺失 | 主线没有 BOSS_KEY 箱或消费门 | `Globals.gd` API 存在，场景未用 | 未形成依赖 |
| D38 | 硬币总数 | 结局或奖励 | 缺失 | 放置数量在先收 Coin10–13 时为 99，Boss 先死时为 95。没有代码读取 99 | 火之关 9 个节点、水之关 13 个节点、序章延迟 2 个、硬币箱 50 和 25 | 文案依赖。达到 99 依赖收集顺序 |

## 源变化后的影响

- 改写序章或关卡对话文件，会改变下一次 `show_dialogue_balloon` 读到的句子。已经打开的气球不会自动刷新。
- 把某一颗宝珠的 `orb_type` 改错，会写错 `Globals` 里的布尔值，尾声标题跟着变。出口不会因此关闭。
- 去掉水之关 Boss 的 `died` 连接，炸弹箱、门、四枚硬币和 `got_bomb` 会一起失去联动。这是一个源、四个目标。
- 把最终 Boss 最大生命改到 490 或以下，激光这一下就会同时满足“受重伤”和“死亡”，`laser_done` 与 `enemy_done` 的顺序会挤在一起。
- 把可破坏墙的生命改到 100 以上，现在的炸弹单次伤害就打不破。代码没有第二个破坏条件。
- `got_orb` 没有目标，所以改这段文本现在不会影响任何场景。

## 哪些可以用确定性规则写下来

D01–D20、D22–D26、D28–D35 都可以写成“信号或布尔条件 → 结果”。D09 的规则必须写成“任意一把钥匙”，不能写成“此门的专用钥匙”。D21 和 D27 需要额外说明：墙不区分伤害来源，Boss 只认节点名字。

## 哪些需要语义判断

README 里的“收集四珠拯救世界”和代码里的“没有四珠也能看完尾声并进入演职员表”不是同一条规则。99 枚硬币是文案挑战。`got_orb` 看起来应该在拿到火珠后播放，但接线不存在。这些判断不能靠现有布尔值自动得出。

## 循环与跨模块

没有发现 A 依赖 B、B 又依赖 A 的代码循环。跨模块的实际边是：

- 战斗 → 场景：尖刺死亡开开关，Boss 死亡开门和开箱。
- 战斗 → 叙事：Boss 死亡播放 `got_bomb`，激光和最终 Boss 死亡播放最终关对话。
- 物品 → 战斗：弓、剑、炸弹标志决定输入是否有效。
- 物品 → 叙事：四珠只在尾声选择标题。
- 叙事 → 进度：当前文件没有把对话选项写回物品或敌人。

因此原始游戏的依赖方向主要是物品和战斗影响叙事，叙事不反向控制任务状态。这和“对话选择改变任务”的预期不一致，是源码事实，不是架构图漏画。
