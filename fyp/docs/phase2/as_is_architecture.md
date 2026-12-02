# Arcane Quest AS-IS 架构

图中的节点和边都能在当前源码里找到。虚线框表示源码里写了但没有被主线使用的数据。测试依据见 [测试报告](../phase1/original_game_test_report.md)。

## 1. 系统组件

```mermaid
flowchart LR
    subgraph boot [Godot 启动]
        Project["project.godot"]
        Menu["main_menu.tscn"]
    end
    subgraph autoload [Autoload]
        ProCam["procam"]
        Globals["Globals.inventory / player"]
        Dialogue["DialogueManager"]
        Scenes["SceneManager"]
        Music["MusicPlayer"]
    end
    subgraph level [当前关卡场景]
        Spawn["player_spawn.gd"]
        Player["player.tscn"]
        Objects["门 开关 宝箱 宝珠 敌人"]
        Balloon["balloon.tscn"]
    end
    Project --> Menu
    Project --> autoload
    Menu -->|change_scene| Scenes
    Scenes --> level
    Spawn --> Player
    Spawn --> Globals
    Player --> Globals
    Objects --> Globals
    Objects -->|show_dialogue_balloon| Dialogue
    Dialogue --> Balloon
    Player --> ProCam
    level --> Music
```

依据：`project.godot` 的 `[autoload]` 与 `run/main_scene`；`Scripts/main_menu.gd` 的 `start_game`；`Scripts/Helpers/player_spawn.gd`；各关卡里的物体脚本。

## 2. 启动流程

```mermaid
flowchart TD
    A["Godot 加载 project.godot"] --> B["按顺序初始化五个 Autoload"]
    B --> C["加载 main_menu.tscn"]
    C --> D["绑定按钮并隐藏 Help"]
    D --> E{"玩家选择"}
    E -->|Play| F["SceneManager 淡出并替换为序章"]
    E -->|Credits| G["演职员表"]
    E -->|Exit| H["get_tree.quit"]
    F --> I["player_spawn 生成玩家"]
    I --> J["Globals.set_player"]
    J --> K["玩家读取 PlayerData 并进入 State_Idle"]
    K --> L["关卡区域或物体开始响应"]
```

**RUNTIME VERIFIED：** 冷导入之后，默认场景能运行 120 帧；Autoload 就绪；Help 初始隐藏；Play 进入序章；出生位置与 Marker 相同。

## 3. 状态数据流

```mermaid
flowchart LR
    Chest["TreasureChest.open_chest"] --> API["Globals.inventory_add_*"]
    Key["key.gd / coin.gd / orb.gd"] --> API
    API --> Inv["Inventory 固定字段"]
    Inv --> Signal["inventory_changed"]
    Signal --> HUD["player_hud.gd"]
    Signal --> Combat["CombatManager.inventory_changed"]
    Signal --> Bomb["BombDrop 查询 has_bomb"]
    Inv --> Ending["epilogue_controller.start_dialogue"]
    Hurt["HurtBox.take_damage"] --> Health["Health 私有副本"]
    Health --> Hearts["HUD 心形"]
    Health -->|died| Death["玩家回菜单或敌人 queue_free"]
```

`Inventory` 是进程内唯一的跨场景进度对象。生命、门的开关和场景节点是否存在都不在里面。HUD 只是投影。

## 4. 玩家交互

```mermaid
flowchart TD
    Input["InputMap 动作"] --> Physics["Player._physics_process"]
    Input --> State["当前 State.HandleInput"]
    Input --> Finder["InteractionFinder._unhandled_input"]
    Input --> Bomb["BombDrop._unhandled_input"]
    Physics --> Move["move_and_slide"]
    State -->|持有剑且 attack| Attack["State_Attack 与动画窗口"]
    State -->|持有弓且 aim| Bow["State_Bow"]
    Finder -->|primary 且最近交互有效| Interact["InteractionArea.interact"]
    Interact --> World["门 箱 开关 钥匙 宝珠"]
    Move --> Area["身体进入区域或出口"]
    Area --> Talk["prologue_start 或关卡对话"]
    Area --> Exit["level_exit 切换 PackedScene"]
```

对话气球和移动锁不是同一个开关。`lock_controls` 只影响玩家方向。交互和炸弹输入仍由各自的 `_unhandled_input` 处理。

## 5. 进度流程

```mermaid
flowchart TD
    Menu["主菜单"] --> Prologue["序章对话和开关"]
    Prologue --> Fire["火之关"]
    Fire --> Spike["尖刺死亡启用左侧开关"]
    Fire --> BowKey["钥匙 弓 火之宝珠"]
    BowKey --> Water["水之关"]
    Water --> Boss["进入 Boss 区关门并藏箱"]
    Boss --> Dead["Boss 死亡"]
    Dead --> Reward["开门 显示炸弹箱 删除四枚硬币 播放 got_bomb"]
    Reward --> WaterOrb["水之宝珠"]
    WaterOrb --> Final["最终关"]
    Final --> Sword["剑"]
    Final --> Laser["激光命中 FinalBoss 造成 490"]
    Laser --> LastHit["剩余 10 HP"]
    LastHit --> Orbs["可选的风与土宝珠"]
    Orbs --> Check{"四珠都为真?"}
    Check -->|是| Full["尾声 intro"]
    Check -->|否| Partial["尾声 intro_no_orb"]
    Full --> Credits["演职员表"]
    Partial --> Credits
    Credits --> Menu
    Any["任意关卡生命归零"] --> Menu
```

尾声两条路都会进入演职员表。四珠不是离开最终关的代码条件，出口不读背包。不拿风和土也能触发不完整尾声。这一点已被 headless 探针走到。

## 6. 内容依赖

完整的边和证据在 [content_dependency_analysis.md](content_dependency_analysis.md)。这里只保留主链：

```mermaid
flowchart LR
    Spike["火之关尖刺死亡"] --> Switch["左侧开关"]
    Switch --> Door["左侧门"]
    KeyItem["钥匙计数"] --> KeyDoor["钥匙门"]
    BowChest["弓箱"] --> BowFlag["inventory.bow"]
    BowFlag --> BowUse["可以拉弓"]
    FireOrb["火之宝珠"] --> FireFlag["fire_orb"]
    WaterBoss["水之关 Boss 死亡"] --> BombChest["炸弹箱"]
    WaterBoss --> Coins["Coin10 到 Coin13"]
    WaterBoss --> BombLine["对话 got_bomb"]
    BombFlag["inventory.bomb"] --> Blast["可以放炸弹"]
    LaserHit["Laser.hit 且名字为 FinalBoss"] --> BossHP["Boss 失去无敌并受伤"]
    Flags["四颗宝珠标志"] --> Epilogue["尾声标题"]
    Epilogue --> CreditsNode["演职员表"]
```

没有发现循环依赖。对话几乎不写进度；进度选择对话。这是跨叙事和战斗的依赖，但是方向主要从战斗或物品指向对话，而不是反过来。
