# Arcane Quest 源码分析

范围是当前工作区里 `upstream-original`（`b829118`）的 Godot 工程。运行结论来自 `fyp/results/phase1/`，见 [测试报告](../phase1/original_game_test_report.md)。证据级别写在每节末尾或句中。架构图在 [as_is_architecture.md](as_is_architecture.md)。

## 2.1 项目结构

| 路径 | 职责 | 与其他部分的关系 | 研究上可直接利用的部分 |
|---|---|---|---|
| `project.godot` | 主场景、五个 Autoload、输入动作、物理层、Dialogue Manager 气球路径 | 所有运行时入口 | 实验必须使用同一套输入动作和物理层 |
| `Scenes/main_menu.tscn`、`Scenes/credits.tscn` | 菜单和演职员表 | `Scripts/main_menu.gd`、`Scripts/credits.gd` 通过 `SceneManager` 切换 | 实验的开始和结束画面，本身不含世界规则 |
| `Scenes/Levels/prologue_start.tscn` | 序章：出生点、一扇门、两个开关、秘密硬币、出口、对话区 | 出口的 `target_scene` 指向火之关 | 最短的依赖样本：开关、门、延迟生成、对话 |
| `Scenes/Levels/Level1-Fireorb.tscn` | 火之关：尖刺、钥匙门、弓箱、火之宝珠、硬币 | 尖刺死亡信号连接左侧开关 | 物品、战斗和场景连线同时存在 |
| `Scenes/Levels/Level2-Waterorb.tscn` | 水之关：Boss、炸弹箱、可破坏墙、硬币箱、水之宝珠 | Boss 的 `died` 同时连接门、箱子、四枚硬币和对话 | 目前最密的跨系统依赖 |
| `Scenes/Levels/LevelFinal.tscn` | 最终关：剑箱、激光、三面镜子、最终 Boss、风与土宝珠 | `BossFightController` 连接区域、Boss 和激光 | 战斗规则与剧情规则交叉 |
| `Scenes/Levels/epilogue.tscn` | 尾声 | `Scripts/epilogue_controller.gd` 读四颗宝珠标志 | 唯一按世界状态选择对话标题的地方 |
| `Scenes/Levels/playtest.tscn`、`Scenes/test.tscn` | 组件试验场景 | 不在菜单出口链上 | 不能把它里面的史莱姆当成主线任务 |
| `Scenes/Entities/`、`Scripts/Entities/` | 玩家、史莱姆、武器、危险物、可交互物 | 关卡用 PackedScene 实例化 | 可单独实例化，测试已经这样做了 |
| `Resources/Entities/` | 玩家移动和生命、基础剑的数值 | 玩家和剑在 `_ready` 时复制或缓存 | 改资源文件不等于改已经在场上的实例 |
| `Dialogues/*.dialogue` | 五份预写对话 | 关卡或控制器选择资源和标题 | 文本与脚本分离，但触发点仍写在场景里 |
| `Scripts/Helpers/Globals.gd` | 当前玩家引用和固定字段的持有物 | 几乎所有收集和 HUD 都走这里 | 现有的跨场景状态，不是通用世界模型 |
| `addons/` | 相机、对话、切场、脚本编辑器 | 前三个参与运行，Script-IDE 只在编辑器 | 对话插件已有运行时解析接口 |

**SOURCE VERIFIED。** 没有独立的任务、背包或存档目录。

## 2.2 生命周期与 Autoload

主场景是菜单，见 `project.godot` 第 19 行。Autoload 顺序是 `procam`、`Globals`、`DialogueManager`、`SceneManager`、`MusicPlayer`。

| 顺序 | 路径 | 实际保存的状态 | 信号 | 是否是全局进度 |
|---|---|---|---|---|
| 1 | `addons/ProCam2D/scripts/autoload.gd` | 当前相机和附加效果 | 该文件未声明游戏信号 | 否，只做表现 |
| 2 | `Scripts/Helpers/Globals.gd` | `player`、`inventory`、未使用的 `last_scene` | `player_changed`、`inventory_changed` | 是，但是固定字段 |
| 3 | `addons/dialogue_manager/dialogue_manager.gd` | 插件缓存、当前对话调用 | `passed_title`、`got_dialogue`、`mutated`、`dialogue_ended` | 否。游戏没有把进度交给它 |
| 4 | `addons/scene_manager/SceneManager.gd` | 当前场景、过渡选项 | `scene_loaded`、`scene_unloaded`、`fade_complete`、`transition_finished` | 否。它更换场景，不解释剧情 |
| 5 | `Scenes/music_player.tscn`、`Scripts/music_player.gd` | 两路播放器 | 无自定义信号 | 否 |

菜单 `start_game` 调用 `SceneManager.change_scene(prologue_scene)`。每个玩法场景的 `player_spawn.gd` 在 `_ready` 实例化玩家、对齐 Marker，并 `Globals.set_player`。玩家 `_ready` 读取 `PlayerData`、初始化状态机，把 `health.died` 连到 `game_over`。`game_over` 切回菜单并 `queue_free`。尾声对话资源结束时，`epilogue_controller.gd` 的 `load_credits` 进入演职员表。演职员表的 Back 回到菜单。

`SceneManager._ready` 会调用 `_set_singleton_entities`。本次 headless 启动没有因此崩溃。`_process` 在当前场景变化时再次扫描。**RUNTIME VERIFIED：** 五个 Autoload 均 ready，菜单能进入序章。

`Globals.inventory` 的 setter 是空的，见 `Globals.gd` 第 16–20 行。外部不能换掉这个对象。`last_scene` 和 `GameScene` 的 `LEVEL3`、`LEVEL4` 没有被赋值或读取。出口脚本只使用 `target_scene`。

## 2.3 玩家

场景 `Scenes/Entities/Characters/player.tscn` 组合 `CharacterBody2D`、状态机、`CombatManager`、`InteractionFinder`、`BombDrop`、`Health` 和 `HurtBox`。数值来自 `Resources/Entities/Characters/player_data_default.tres`：速度 250、减速系数 2、加速度 900、减速度 1000、转向 8。生命资源 `player_health_data.tres` 的 `max_health` 为 20。`Health._ready` 会 `duplicate` 后再 `init`，所以场上生命是私有副本。

`player.gd` 的 `_physics_process` 在 `controls_enabled` 时用 `Input.get_vector` 读四向动作，击退会覆盖速度，然后 `move_and_slide`。`lock_controls` 清掉方向和速度。**RUNTIME VERIFIED：** 12 帧右移进入 `State_Walk`；锁定期间位置不变；初始生命 20。

状态机 `player_state_machine.gd` 把输入交给当前状态。`State.player` 是 `static`。新玩家 `init` 时会覆盖它。同一进程里如果残留另一个玩家，状态脚本会指向最后初始化的那个。主线每次只生成一个玩家，测试里换关后是新实例。

`state_idle.gd` 只有在 `controls_enabled` 且已经持有对应武器时才接受 `attack` 或 `aim`。`InteractionFinder` 和 `BombDrop` 的 `_unhandled_input` 不检查这把锁。对话气球会拿走未处理输入，但玩家移动是物理帧轮询，对话框不是全局暂停。

有研究价值的玩家行为是：第一次获得剑、弓或炸弹，获得某一颗宝珠，打开一扇有条件的门，击败水之关 Boss 或最终 Boss，进入下一关，在尾声做出选项，以及死亡。每一帧位移和每一次普通挥剑不适合作为 LLM 的触发事件。

## 2.4 战斗与敌人

剑的数据在 `weapon_basic_sword_data.tres`：伤害 5、击退 250、`attack_speed` 10。`melee_weapon.gd` 在 `_ready` 把这些值写入 HitBox，并先 `disable`。真正的攻击窗口是 `player.tscn` 动画方法轨在 0.3 秒和 0.475 秒调用 `enable_sword` / `disable_sword`，动画以 2 倍速播放。`attack_speed` 没有变成挥击间隔。**RUNTIME VERIFIED：** 最终关开箱后剑伤害为 5，攻击过程中 `monitoring` 先真后假。

弓在 `bow_weapon.gd`。蓄力时间是 `100 / attack_speed`。过早松开会 `queue_free` 箭。成功时把箭移到场景树根并 `fire`。**RUNTIME VERIFIED：** 未蓄力箭被销毁；蓄力后速度 500、伤害 2。第二次准备箭时，日志出现断开不存在的 timer 连接，但射击断言仍通过。

炸弹由 `bomb_drop.gd` 生成，引信和冷却都是 `player.tscn` 上的 5 秒，爆炸伤害在 `bomb.tscn` 中为 100。输入路径检查 `can_drop`，直接调用 `drop_bomb` 不检查冷却。没有弹药数量。**RUNTIME VERIFIED：** 同帧两次输入只留下一枚炸弹，墙从 100 HP 变为 0。

`hitbox.gd` 碰到 `HurtBox` 时，如果两者的直接父节点相同就跳过。`hurtbox.gd` 在 `invincible` 时直接返回。`health.gd` 先发 `health_changed`，降到 0 再发 `died`。普通命中路径没有自动调用 `make_invincible`。`HurtBox.took_damage` 声明两个参数，玩家和敌人的回调使用三个参数。本次调用没有因此中断，但信号签名是不一致的。

主线敌人不是波次生成的。`spike_spin.tscn` 使用 `Enemy` 脚本。火之关尖刺、水之关 Boss 和最终 Boss 都是这个场景的不同覆盖：水之关 Boss 30 HP、接触伤害 6；最终 Boss 500 HP、速度 0、接触伤害 18，并由 `boss_fight_controller.gd` 把 HurtBox 设为无敌。史莱姆场景存在，主线出口链没有放置它。敌人状态只有 Idle 和 Wander，方向随机，没有追击。`enemy.gd` 的 `update_animation` 播放裸名，史莱姆动画库里的名字是 `Slime/idle` 和 `Slime/walk`。**RUNTIME VERIFIED：** 裸名不存在，带前缀的名字存在，引擎报 `Animation not found`，但 Wander 位移和死亡信号仍然发生。

最终 Boss 的规则在 `boss_fight_controller.gd`：激光命中且 `node.name == "FinalBoss"` 时解除无敌并造成 490 点伤害，然后对话 `laser_done`。剩下的 10 点要另外打掉，死亡后对话 `enemy_done`。**RUNTIME VERIFIED** 了这条信号路径。镜子是否能在正常游玩中打出这个信号，仍是人工项 M3。

静态配置包括武器资源、场景里覆盖的生命和接触伤害、炸弹引信、激光反弹次数。运行时状态包括当前生命、无敌标志、`enemy_hit`、冷却和已经生成的箭。碰撞过滤、扣血、动画窗口和节点释放应由引擎执行。如果将来允许改最终 Boss 的 500 和 490，这两个数的差决定了激光之后是否还需要补刀，不能只改其中一个而不看另一个。

## 2.5 NPC 与对话

**NPC 实体：NOT IMPLEMENTED。** `Scenes/Entities/Characters/` 只有玩家和史莱姆。说话者 “Voice of the Sanctum” 和 “Player” 是对话文本里的名字，没有对应的角色节点、稳定 NPC ID 或关系数据。

对话文件是 Dialogue Manager 的 `.dialogue`。项目里有 `prologue.dialogue`、`level1.dialogue`、`level2.dialogue`、`level_final.dialogue`、`epilogue.dialogue`。格式是标题、说话人、可选的 `[next=auto]`、以 `-` 开头的选项和 `=> END`。导入后的资源带有 titles 和 lines。关卡通过 `prologue_start.gd` 一类脚本调用 `DialogueManager.show_dialogue_balloon(resource, title)`。

分类，依据源码，可以同时成立：

- 静态预写：五份文件的句子是作者写死的。
- 状态驱动：只有尾声。`epilogue_controller.gd` 第 15–22 行在四颗宝珠都为真时用标题 `intro`，否则用 `intro_no_orb`。
- 条件驱动：选项本身没有条件表达式。水之关和火之关的标题由场景信号或区域决定，不由对话文件里的条件决定。
- 运行时修改：插件的 `create_resource_from_text` 能生成新的内存资源。**RUNTIME VERIFIED。** 关卡导出的资源引用不会因此被替换，五份源文件也没有被写回。

`level1.dialogue` 有标题 `got_orb`，全仓库没有场景或脚本引用它。火之宝珠被收集时不会自动播放这段文字。

尾声 `intro_no_orb` 有两个选项，随后汇合到同一句玩家台词。选项不修改 `Globals`。**RUNTIME VERIFIED：** 缺少风和土时进入 `intro_no_orb` 并收到第一句 “Yet, something remains undone”；选择第一项后文本与文件一致；补齐四珠后进入 united 文本。

正在显示的气球缓存当前 `DialogueLine`。替换这句话需要结束当前气球或让气球重新 `start`。现有游戏没有这种补丁接口。插件具备 `mutate` 和条件检查，当前五份文件没有使用。

## 2.6 物品与持有状态

`Globals.Inventory` 是固定字段，不是物品目录。

| 字段 | 写入 | 读取 | 上限或消耗 |
|---|---|---|---|
| `keys` | `inventory_add_key`、钥匙物体、KEY 宝箱 | 钥匙门 `check_key`、HUD | 0–8。门成功时减 1。不区分是哪一把钥匙 |
| `coins` | 硬币重叠、COINS 宝箱 | HUD、`got_coins` 文案 | 0–99。没有找到消耗或通关判断 |
| `sword` `bow` `bomb` | 对应宝箱 | `CombatManager`、`BombDrop`、HUD | 布尔值。重复获得直接返回 |
| `fire_orb` `water_orb` `wind_orb` `earth_orb` | `inventory_set_orb` 把红、蓝、黄、绿映射到四个字段 | HUD、尾声 | 只能变成 true，没有移除接口 |
| `boss_key` | `inventory_add_boss_key` | `inventory_use_boss_key` | 主线场景没有 BOSS_KEY 宝箱，也没有门读取它 |

**RUNTIME VERIFIED：** 冷启动全空；钥匙门会拒绝并在成功后减到 0；弓、剑、炸弹和火、水宝珠按场景设定写入；钥匙上限 8、硬币上限 99。

因此现有实现是一组进度标志和两个计数器。通用 Inventory、物品实例 ID 和物品注册表都 **NOT IMPLEMENTED**。如果实验只改现有奖励，可以给这些字段做一张小的 ID 表。只有实验需要新的物品种类时，才需要新的库存结构。

## 2.7 目标与进度

1. 玩家可见的目标来自 `project.godot` 的描述和 `README.md`：收集四颗宝珠，阻止它们落入敌对力量，并可选地寻找 99 枚硬币。代码里没有一个对象表示“当前目标文本”。
2. 实际控制进度的是 `Globals.inventory` 的布尔值和各关卡 `.tscn` 的信号连接、`PackedScene` 出口。
3. 没有 Quest Manager。搜索 `Scripts/` 没有任务类型、任务列表或存档调用。
4. 没有 Quest 数据结构。
5. 状态表示就是那些布尔值、钥匙数、门自己的 `is_open`，以及节点是否还在场景树里。
6. 没有统一的“目标完成”函数。尾声只区分四珠是否齐全。两条文本都会结束并进入演职员表。硬币到 99 不改变结局。
7. 依赖是真实存在的，但是散落的：尖刺死亡打开火之关开关，钥匙数量打开钥匙门，水之关 Boss 死亡同时改变门、箱子、硬币和对话，最终 Boss 的激光命中改变无敌和对话，四珠标志选择尾声标题。
8. 这些依赖是隐式的。它们写在场景连接、导出的 `NodePath` 和少量 `if` 里，没有依赖表。
9. 不支持在运行时创建或改写目标。`inventory_set_orb` 能把宝珠标志设为真，这是进度写入，不是任务编辑。
10. 可以复用的是：`Globals` 的信号、出口用的 `PackedScene`、对话标题、`Health.died` 和宝箱枚举。不能复用一个不存在的任务系统。

`GameScene` 枚举把最终关场景上的 `this_scene_type = 5` 解释成 `LEVEL4`，而 `FINAL` 会是 6。`level_exit.gd` 根本不读这个字段。进度图不能画成这个枚举的状态机。

主线场景链是：

`main_menu.tscn` → `prologue_start.tscn` → `Level1-Fireorb.tscn` → `Level2-Waterorb.tscn` → `LevelFinal.tscn` → `epilogue.tscn` → `credits.tscn` → 菜单。

这条链由各出口的 `target_scene` 和菜单、尾声脚本决定。**RUNTIME VERIFIED** 了从 Play 到两条尾声、死亡回菜单、再次 Play 的切换。人工项 M1 仍需确认不传送时走得通。

重新开始不会新建 `Inventory`。**RUNTIME VERIFIED：** 死亡并再次 Play 后，剑、弓、炸弹和四珠标志仍为真，新玩家生命为 20。
