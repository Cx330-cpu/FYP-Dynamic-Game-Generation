# 02 当前实际架构

本节只描述 `947a016` 里能够从调用关系证实的结构。Task 3.10 的五层目标架构是待建设目标，不是当前运行架构。

## 1. 运行时总图

```mermaid
flowchart TD
    subgraph boot [Godot 启动]
        Project["project.godot features 4.3"]
        Menu["Scenes/main_menu.tscn"]
    end
    subgraph autoload [五个 Autoload]
        ProCam["procam"]
        Globals["Globals: player + Inventory"]
        Dialogue["DialogueManager"]
        Scenes["SceneManager"]
        Music["MusicPlayer"]
    end
    subgraph level [当前关卡场景]
        Spawn["player_spawn.gd"]
        Player["player.gd 状态机"]
        Combat["combat_manager / bow / bomb / hitbox"]
        Objects["door switch chest key orb coin"]
        Enemy["enemy.gd 或 boss_fight_controller"]
        Balloon["Scenes/UI/Dialogue/balloon.tscn"]
    end
    subgraph offline [docs 参考引擎 游戏不调用]
        Models["contracts/models v1.2.0"]
        Eng["patch_processor validator scheduler repair_engine"]
        Fixtures["examples 与 migration JSON"]
    end

    Project --> Menu
    Project --> autoload
    Menu -->|"start_game"| Scenes
    Scenes --> level
    Spawn --> Player
    Spawn --> Globals
    Player --> Globals
    Objects --> Globals
    Objects -->|"show_dialogue_balloon"| Dialogue
    Dialogue --> Balloon
    Player --> ProCam
    Combat --> Player
    Enemy --> Player
    level --> Music
    Fixtures --> Models
    Models --> Eng
```

`docs/` 到游戏没有调用边。`fyp/tests` 在独立临时目录里启动 Godot，不驻留在游戏 Autoload 中。

## 2. 玩家动作的真实链路

```mermaid
flowchart TD
    Input["InputMap: move attack aim bomb primary"] --> Physics["Player._physics_process"]
    Input --> State["PlayerStateMachine 当前状态"]
    Input --> Finder["InteractionFinder"]
    Input --> Bomb["BombDrop"]
    Physics --> Slide["CharacterBody2D.move_and_slide"]
    State --> Weapons["State_Attack 或 State_Bow"]
    Finder --> Interact["InteractionArea.interact"]
    Interact --> World["门 箱 开关 钥匙 宝珠"]
    World --> Inv["Globals.inventory_add_* / inventory_use_key"]
    Inv --> Signal["inventory_changed"]
    Signal --> HUD["player_hud.gd"]
    Signal --> Equip["CombatManager.inventory_changed"]
    Slide --> Exit["level_exit.start_transition"]
    Exit --> Next["SceneManager.change_scene(PackedScene)"]
    Inv --> Stop["链路在进程内结束"]
```

这条链路没有世界导出、HTTP 请求、LLM 响应、契约校验或补丁提交。动态生成闭环在 `Globals` 与场景节点处中断。

## 3. 状态存放位置

| 状态 | 存放处 | 生命周期 |
|---|---|---|
| 钥匙、硬币、武器、四珠、Boss 钥匙 | `Globals.Inventory` 固定字段 | 进程内。死亡换场景后仍保留，`restart_reset` 在 `c3f7cab` 探针中证实 |
| 生命 | 每个 `Health` 节点自己的数值 | 随节点销毁。不在背包里 |
| 门、开关、平台、箱子是否可见 | 场景节点属性与信号连接 | 切场景后由新场景的 `_ready` 重建 |
| 对话进度 | Dialogue Manager 当前资源 | 气球结束后不写背包。尾声用资源对象相等判断是否进入演职员表 |
| 世界版本、状态哈希、历史 | 无 | 无 |

`Inventory` 的外层 setter 是空操作，调用方必须使用 `inventory_add_*`。实验代码不能靠替换 `Globals.inventory` 来重置。

## 4. 参考引擎的离线链路

`docs/Task_3.10_Unified_Architecture/contracts/engine/` 可以在测试进程中执行：

`WorldSnapshot` + `ContentUpdateBundle` → `apply_bundle_to_candidate()` 得到字典 → `validator.validate_candidate_bundle()` 做手写完整性检查 → `repair_engine` 在夹具上应用修复补丁。

`replay_end_to_end_example.py` 重放的是仓库里的 JSON 样例，输入不是 Godot 导出的世界。调度器 `execute_task_plan_waves()` 接收调用者传入的 `executor_fn`。仓库里没有把该函数接到模型 API 的实现。

## 5. 与目标架构的边界

目标架构要求 Godot 独占权威世界，Python 通过本机 HTTP 接收 `WorldContext` 并返回可提交的 `ContentUpdateBundle`。当前仓库把这两侧分成了互不调用的两块：可玩的静态游戏，以及文档目录中的确定性参考库。
