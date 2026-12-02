# 事件与通信清单

通信方式不是单一总线。

- Autoload：`Globals`、`DialogueManager`、`SceneManager`、`MusicPlayer`、`procam`。
- 信号：下表。场景 `.tscn` 里还有编辑器连接，不完全出现在 GDScript 的 `connect` 调用中。
- 直接调用：宝箱和宝珠直接调用 `Globals.inventory_*`。
- 场景树：`player_spawn` 把玩家加到关卡；炸弹和射出的箭加到根节点。
- 资源引用：出口、对话和武器场景保存 `PackedScene` 或 `Resource`。
- 组：玩法脚本里没有发现 `add_to_group`。Scene Manager 自己有 singleton group 常量。ProCam 按组找相机。
- 全局变量：`State.player` 是静态变量，不是 Autoload。

| Event / Signal | Source | Receiver | Trigger Condition | Payload | Related Game State | FYP Relevance |
|---|---|---|---|---|---|---|
| `player_changed` | `Globals.set_player` | HUD、每个 Enemy | 玩家生成 | Player | 当前演员 | 已有。适合标记“新演员绑定”，不适合当剧情事件 |
| `inventory_changed` | `Globals` 的每个修改函数，以及 `set_player` | HUD、CombatManager | 钥匙、硬币、武器、宝珠变化，或换玩家 | Inventory | 持有物 | 已有。需要在接收端比较旧值，否则换玩家也会触发 |
| `health_changed` | `Health` | HUD、测试探针 | 扣血或加血 | old, new | 生命副本 | 已有。普通受伤太频繁，只有降到 0 或关键敌人适合研究 |
| `died` | `Health` | 玩家 `game_over`、敌人 `queue_free`、场景连接 | 生命到 0 | 无 | 节点即将销毁 | 已有。水之关 Boss 和火之关尖刺是关键事件 |
| `took_damage` | `HurtBox` | 玩家和敌人 `_took_damage` | 非无敌 HurtBox 被命中 | 调用时传了三个值，信号声明两个 | 击退和相机震动 | 已有，但签名不一致。不适合直接当稳定契约 |
| `interact` | `InteractionArea` | 门、箱、开关、钥匙、宝珠 | `primary` 且是最近交互 | 无 | 由接收者决定 | 已有。缺少交互对象 ID，接收者只能靠节点本身 |
| `possible_interaction` | `InteractionFinder` | HUD | 最近可交互物变化 | InteractionArea 或空 | UI 提示 | UI 事件。靠近不等于已经交互 |
| `switch_toggle` | `SwitchObject` | 序章秘密硬币，以及 BoolEvent | 开关状态变化 | bool | 门或生成 | 已有，但是每关单独连接 |
| `chest_opened` / `chest_opened_type` | `TreasureChest` | 水之关硬币对话；类型信号目前主要可被外部观察 | 第一次打开 | 无，或 ChestType | 背包刚刚被修改 | 已有。`chest_opened_type` 是少数带类型的奖励事件 |
| `hit` | `Laser` | `BossFightController.check_laser_enemy_hit` | 射线碰到物体，每帧可能多次 | Node2D | `enemy_hit`、Boss 生命 | 已有。控制器自己用 `enemy_hit` 去重。名字必须是 `FinalBoss` |
| `passed_title` | DialogueManager | 探针；游戏脚本没有统一订阅 | 进入一个对话标题 | String | 无直接进度写入 | 已有插件事件。适合观察叙事位置 |
| `got_dialogue` | DialogueManager | 同上 | 得到一行 | DialogueLine | 当前句子 | 已有。可以读文本，不是进度 |
| `dialogue_ended` | DialogueManager | 尾声 `load_credits` | 资源走到尽头 | DialogueResource | 仅当资源对象等于尾声资源时切场 | 已有。身份比较的是资源对象 |
| `mutated` | DialogueManager | 无游戏订阅 | 对话文件执行 mutation | Dictionary | 当前文件没有 mutation | 插件事件。游戏内容未使用 |
| `scene_loaded` | SceneManager | 插件内部和潜在外部 | 场景替换后 | 无稳定玩法载荷 | 当前场景 | 已有切场事件，不说明为什么切场 |
| `body_entered` | 各 Area2D | 出口、对话、Boss 门、Boss 音乐 | 物理身体进入 | Node | 场景或对话 | 引擎信号。出口不区分“第一次到达” |
| Button `pressed` | 菜单和演职员表 | `start_game`、`go_to_main_menu` | 点击 | 无 | 场景 | UI 事件 |

## 研究场景对照

| 研究想观察的事 | 现在有没有 |
|---|---|
| 玩家与 NPC 交互 | 没有 NPC。最接近的是区域触发 `prologue_start.gd` 或关卡里的同类节点。未来接口 |
| 玩家做出对话选择 | 气球内部有 `response_selected`。没有游戏级信号把选项 ID 送到 `Globals`。未来接口 |
| 玩家获得关键物品 | 有 `inventory_changed` 和 `chest_opened_type`。宝珠没有单独的“哪一颗”事件，只能看 Inventory 前后差值 |
| 玩家击败关键敌人 | 有该敌人 Health 的 `died`。没有“关键敌人”注册表。水之关的四条场景连接是实例级的 |
| 玩家完成目标 | 没有目标完成信号。尾声开始只能从 `show_dialogue_balloon` 的标题间接看出 |
| 玩家进入或解锁区域 | 出口是 `body_entered` 后直接切场景。门打开是门自己的方法，没有区域解锁事件 |
| 世界发生关键状态变化 | `inventory_changed`、`died`、`scene_loaded` 可以覆盖一部分。门和节点销毁没有汇总 |

`inventory_changed` 在 `set_player` 时也会发出，所以换关会重复通知，即使背包没变。将来如果用它驱动 LLM，必须比较前后字段，否则每次出生点都会像一次内容事件。

激光信号本身会在反射过程中对每个碰撞体反复发出。最终 Boss 的去重在控制器里，不在 `Laser` 里。别的监听者会看到重复。

**SOURCE VERIFIED** 于信号声明和场景连接。探针实际收到了 `health_changed`、`died`、`passed_title`、`got_dialogue`、`dialogue_ended` 和 `chest_opened_type`，这些为 **RUNTIME VERIFIED**。
