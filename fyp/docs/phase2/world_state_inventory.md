# World State Inventory

没有统一的世界状态对象。下面的表只收录源码里真实声明、并且和玩法有关的状态。行号指当前文件。生命周期用进程、场景或节点区分。

分类：

- Persistent：换场景后仍然保留。本游戏没有磁盘存档，所谓保留只到进程结束。
- Runtime：玩法进行中会变，通常随节点销毁。
- Derived：由别的状态计算出来。
- Static：资源或场景里的配置。
- Temporary：一次动作或计时器内有效。
- UI-only：只影响界面。

| State ID | Source File | Variable / Property | Data Type | Owner | Initial Value | Read Location | Write Location | Lifecycle | Reset Mechanism | Serialisable |
|---|---|---|---|---|---|---|---|---|---|---|
| player.ref | `Scripts/Helpers/Globals.gd:15` | `player` | `Player` | Globals | 空，直到第一次生成 | 敌人、炸弹、音效、尾声锁控制 | `set_player` | Persistent 引用，指向当前演员 | 新关卡覆盖引用。死亡只 `queue_free`，不设为 null | 否 |
| player.controls | `Scripts/Entities/Characters/Player/player.gd:21` | `controls_enabled` | bool | 玩家节点 | true | `_physics_process`、Idle/Walk | `lock_controls`、`unlock_controls` | Runtime | 新玩家重新为 true | 否 |
| player.direction | `player.gd:18` | `direction` | Vector2 | 玩家节点 | ZERO | Walk、炸弹落点 | 输入和锁定 | Temporary | 锁定时清零 | 否 |
| player.velocity | `player.gd:19` 及 CharacterBody2D | `velocity`、`knockback_velocity` | Vector2 | 玩家节点 | ZERO | 物理帧 | 状态和受伤 | Temporary | 新玩家 | 否 |
| player.move_config | `player.gd:12-16` | `speed` 等五个字段 | float | 玩家节点 | 来自 PlayerData | 移动状态 | `load_data` | 节点生命 | 新玩家重新读取资源 | 资源可序列化，实例缓存不是 |
| player.health | `Scripts/Entities/Hazards/health.gd:9` | `health_data` 副本 | HealthData | Health 节点 | `init` 后等于 max，玩家为 20 | HUD、死亡 | `apply_damage`、`heal_health` | Runtime | 新玩家。回菜单不恢复旧演员 | 副本未写回资源 |
| player.state | `player_state_machine.gd:5` | `current_state` | State | 状态机 | 第一个子状态 Idle | 动画和输入 | `change_state` | Runtime | 新玩家 | 否 |
| state.static_player | `State Machine/state.gd:4` | `static var player` | Player | 所有 State | 空 | 各状态脚本 | `init` 写 `states[0].player` | 进程 | 后一个玩家覆盖 | 否 |
| inv.keys | `Globals.gd:114` | `keys` | int | Inventory | 0 | 门、HUD | `set_keys` clamp 0–8 | Persistent | 无。死亡后仍在 | 内存对象，无存档函数 |
| inv.coins | `Globals.gd:127` | `coins` | int | Inventory | 0 | HUD | `set_coins` clamp 0–99 | Persistent | 无 | 同上 |
| inv.weapons | `Globals.gd:130-138` | `sword` `bow` `bomb` | bool | Inventory | false | CombatManager、BombDrop、HUD | 三个 add 函数 | Persistent | 无 | 同上 |
| inv.orbs | `Globals.gd:118-125` | 四颗宝珠 | bool | Inventory | false | 尾声、HUD | `set_orb` 只写 true | Persistent | 无 | 同上 |
| inv.boss_key | `Globals.gd:116` | `boss_key` | bool | Inventory | false | 仅 API | add / use | Persistent，主线未用 | 无 | 同上 |
| inv.object | `Globals.gd:16` | `inventory` | Inventory | Globals | `Inventory.new()` | 全局 | setter 为空，不能替换 | 进程 | 无 | 否 |
| last_scene | `Globals.gd:22` | `last_scene` | GameScene | Globals | 枚举默认 0 | 无读取 | 无写入 | 未使用 | 无 | 否 |
| enemy.health | 敌人场景里的 Health | `health_data` 副本 | HealthData | 敌人 | 场景覆盖，最终 Boss 为 500 | 控制器和场景信号 | `apply_damage` | Runtime | 重进关卡会重新实例化 | 否 |
| enemy.ai | `enemy_state_wander.gd` | `_timer`、`direction` | float、Vector2 | 敌人状态 | 进入状态时随机 | Process | Enter | Temporary | 状态切换 | 否 |
| boss.invincible | `boss_fight_controller.gd:16` | `boss.hurtbox.invincible` | bool | 最终 Boss HurtBox | `_ready` 设为 true | `take_damage` | 激光命中后 `revoke_invincible` | Runtime | 重进关卡 | 否 |
| boss.hit_once | `boss_fight_controller.gd:11` | `enemy_hit` | bool | BossFightController | false | `check_laser_enemy_hit` | 第一次命中后 true | 场景 | 重进关卡 | 否 |
| door.open | `door.gd:11` | `is_open` | bool | 门节点 | 场景导出，水之关 Boss 门初始 true | 碰撞和测试 | `open` / `close` | 场景 | 重进关卡。不写入 Globals | 否 |
| switch.state | `switch.gd:13` | `state` | bool | 开关 | false 或场景值 | 门的 BoolEvent | `toggle` | 场景 | 重进关卡 | 否 |
| chest.open | `treasure_chest.gd:18` | `is_open` | bool | 宝箱 | false | `open_chest` | 打开时 true，然后 `queue_free` | 节点 | 节点销毁 | 否 |
| secret.spawned | `secret_coins.gd:7` | `spawned` | bool | SecretCoins | false | `spawn_secret_coins` | 第一次有效触发 | 场景 | 重进关卡 | 否 |
| dialogue.line | `Scenes/UI/Dialogue/balloon.gd:25` | `dialogue_line` | DialogueLine | 当前气球 | 无 | UI | setter | Temporary | 气球 `queue_free` | 否 |
| dialogue.resource | 各触发器导出 | `DialogueResource` | Resource | 场景节点 | 绑定的 .dialogue | DialogueManager | 关卡不在运行时改文件 | Static | 重新导入资源 | 资源文件可序列化 |
| scene.current | `SceneManager.gd` | `_current_scene` | Node | SceneManager | 启动时的主场景 | 过渡 | `change_scene` | Runtime | 下一次切换 | 否 |
| scene.transition | `SceneManager.gd:7` | `is_transitioning` | bool | SceneManager | false | 探针等待 | 过渡期间 | Temporary | 过渡结束 | 否 |
| music.stream | `music_player.gd` | 播放器 stream | AudioStream | MusicPlayer | 空 | 播放器 | `play_music` | Persistent 音频 | 下次播放替换 | 否 |
| hud.hearts | `player_hud.gd:25` | `hearts` | Array | 当前 HUD | 按最大生命除以 4 生成 | 显示 | `player_instantiated` | UI-only | 新 HUD | 否 |

## 分类结论

Persistent 只有 `Globals` 里的玩家引用和 Inventory。门、敌人、宝箱、对话气球和当前场景都是 Runtime。HUD 是 Derived 和 UI-only。武器伤害、最大生命和关卡坐标是 Static，直到脚本在 `_ready` 把它们复制进实例。

同一事实不会被两个模块各写一份进度。剑的布尔值在 Inventory，剑节点在玩家手上，由 `inventory_changed` 单向生成。危险的重复是生命：资源上有一份，Health 节点里又有私有副本。改 `.tres` 不会更新已经生成的玩家。

适合放进未来 Shared World State 的是：四颗宝珠、三种武器、钥匙数、硬币数、当前场景身份、关键敌人是否已死亡、关键门是否打开。应继续留在 Godot 的是：速度、击退、动画帧、碰撞形状、相机和计时器。不应交给 LLM 的是：`static var player`、物理层掩码、HitBox 是否正在 monitoring，以及任何只为 UI 存在的心形数组。

**SOURCE VERIFIED** 于上表文件。冷启动、换关保留背包、死亡不重置背包为 **RUNTIME VERIFIED**。没有磁盘序列化函数，所以 Serialisable 一列不是“Godot 资源能不能保存”，而是“游戏有没有把这个状态写入存档”。答案都是否。
