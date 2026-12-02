# 原始游戏自动化测试报告

接受的一次运行写在 `fyp/results/phase1/`。Godot `4.3.stable.official.77dcf97d8`。时间 `2026-12-01T12:03:41Z`。对照的游戏树是 `upstream-original`（`b829118e44e770cd7772a2ff0e9a1d835a53c4d9`），共 440 个跟踪文件。临时副本导入后、探针改 `disable_stdout` 之前，`project.godot` 与仓库文件字节相同。

逐条输入、期望和实际值在 `fyp/results/phase1/test_report.md`、`test_results.json` 和 `test_results.csv`。下面只解释结论。没有使用覆盖率工具，因此不报告代码覆盖率百分比。

## 执行命令

```bash
python3 fyp/tests/original_game/run_tests.py \
  --godot "$HOME/Downloads/Godot.app/Contents/MacOS/Godot" \
  --output fyp/results/phase1
```

隔离副本中的 Godot 调用都带 `--headless`。玩法探针额外使用 `--fixed-fps 60`。`game_probe` 的进程超时为 240 秒，实际约 0.94 秒，因为固定帧可以比墙钟更快跑完。

## 汇总

| 状态 | 数量 |
|---|---|
| 总用例 | 70 |
| PASS | 56 |
| FAIL | 4 |
| ERROR | 0 |
| NOT IMPLEMENTED | 5 |
| MANUAL REQUIRED | 4 |
| NOT VERIFIED | 1 |
| SKIPPED | 0 |

PASS 都有对应进程输出。FAIL 也是实际执行后的结果。NOT IMPLEMENTED、MANUAL REQUIRED、NOT VERIFIED 不计入通过数。

## 四个 FAIL

### `orphan_imports`（SOURCE VERIFIED）

三份 `.import` 指向不存在的音频源，且没有场景引用其 UID。游戏主流程仍能跑完。影响是仓库不完整，以及任何仍想播放这三个文件的后续引用会失败。本次没有改这些文件。

### `shutdown_leak`（RUNTIME VERIFIED）

默认主场景运行 120 帧并正常退出后，Godot 打印 `ObjectDB instances leaked` 和 `1 resources still in use at exit`。日志：`fyp/results/phase1/logs/main_start.log`。启动和菜单逻辑本身通过了 `main_start`。泄漏会影响长时间批量实验的进程卫生，不是菜单功能错误。

### `enemy_animation`（RUNTIME VERIFIED）

`Scenes/Entities/Characters/slime.tscn` 把 `idle` 和 `walk` 放在名为 `Slime` 的 AnimationLibrary 中。探针读到 `Slime/idle` 与 `Slime/walk` 存在，裸名 `idle` 与 `walk` 不存在。`Scripts/Entities/Characters/Enemy/enemy.gd` 的 `update_animation` 播放的是裸名。日志在史莱姆生成后出现 `Animation not found: "idle"` 和 `"walk"`。位移和扣血仍然发生，所以 `enemy_wander` 与 `enemy_damage_death` 为 PASS。动画名不匹配是原始缺陷，本次不修复。

### `game_probe_log`（RUNTIME VERIFIED）

47 个玩法观察全部发出，进程退出码 0，但运行中有 5 条引擎错误：上述 4 条动画错误，以及第二次拉弓时 `bow_weapon.gd` 的 `_ready_to_fire` 试图断开一个已经不存在的 `SceneTreeTimer.timeout`。弓箭的提前松开和蓄力射击断言仍然 PASS。该用例表示“整段探针日志并不干净”，不是某一条玩法断言的替代。

## 已跑通的玩法

下列结论来自 `logs/game_probe.log` 中的 `FYP_CASE` 行，状态均为 PASS。

- 冷启动时 `Globals.inventory` 为 0 把钥匙、0 枚硬币、八个布尔值全为 false。
- 主菜单 Play 进入 `prologue_start.tscn`。玩家场景是 `player.tscn`，位置与 `PlayerSpawn/SpawnPoint` 一致。生命 20，速度 250，初始状态 `State_Idle`。
- 按住 `move_right` 12 帧产生正的水平位移并进入 `State_Walk`。`Globals.lock_controls()` 期间位置不变。
- 没有剑、弓、炸弹时，`attack`、`aim`、`bomb` 不改变状态，也不生成炸弹。
- 走进序章触发区会播放 `prologue` 标题，第一句是 “Ah, thou hast arrived. The world is in danger.” 推进到最后一句后气球消失，并发出 `dialogue_ended`。
- 序章开关打开对应的门。秘密开关在模拟 10 秒后生成 2 枚硬币。
- 序章出口进入火之关，火之关出口进入水之关，水之关出口进入最终关，最终关出口进入尾声。换关后是新的玩家实例，已获得的弓和火之宝珠仍在。
- 玩家 HurtBox 受到 3 点伤害后生命从 20 变为 17，`health_changed` 为 `[20, 17]`，击退速度向右。
- 单独实例化的史莱姆初始 20 HP、Idle，并引用当前玩家。它会进入 Wander 并移动。两次伤害后生命为 20→13→0，`died` 一次，节点被释放。
- 火之关尖刺死亡后，原本隐藏的左侧开关可以打开左侧门。钥匙必须在交互范围内用 `primary` 拾取。没有钥匙时钥匙门不开。有钥匙时消耗 1 把并打开。硬币重叠后数量加 1。
- 火之宝箱只发一次弓。未蓄力松开会销毁箭。蓄力约 1 秒后射出的箭速度 500、伤害 2，父节点为根。火之宝珠只设置 `fire_orb`。
- 水之关 Boss 触发区关闭 Boss 门并隐藏炸弹箱。Boss 死亡后再打开门、启用箱子、移除 Coin10–13，并开始 `got_bomb`。开箱设置 `bomb`。连续两次炸弹输入只生成 1 枚，冷却结束后可以再投。爆炸把 100 HP 的墙打到 0 并禁用碰撞。水之宝珠与火之宝珠可以同时为真。
- 最终关宝箱给出伤害为 5 的剑。攻击动画期间剑的 HitBox `monitoring` 为真，结束后回到 Idle 且为假。最终 Boss 初始无敌、500 HP，直接扣 50 无效。`Laser.hit` 传入名为 `FinalBoss` 的节点后无敌解除、生命变为 10，并出现 `laser_done`。再扣 10 点后 Boss 被释放，并出现 `enemy_done`。镜子反射的物理走位没有自动化。
- 只有火、水两颗宝珠时，尾声标题是 `intro_no_orb`，第一句是 “Peace... at last. Yet, something remains undone.” 选项 0 的文本是 “Why are the orbs so important?” 对话结束后进入 `credits.tscn`。
- 通过 `inventory_set_orb` 补上风与土之后再次进入尾声，出现 “The orbs are united” 那一句，四颗宝珠标志都为真。
- 新玩家受到等于当前生命的伤害后回到主菜单，该玩家节点被释放。再次 Play 得到另一个实例、生命 20，但剑、弓、炸弹和四颗宝珠标志都还在。原始游戏的“重新开始”不重置 `Globals.inventory`。
- 钥匙加 100 后为 8，再消耗 100 后为 0。硬币加 500 后为 99。
- `DialogueManager.create_resource_from_text` 生成的临时资源可以显示 “Runtime line.” 五份作者对话文件没有被改写。

## 源码确认后未实现

- `npc_actor`：没有 NPC 角色、NPC 注册表或 NPC 交互场景。序章声音来自区域触发。
- `quest_model`：没有任务实例、任务管理器或运行时任务编辑接口。
- `generic_inventory`：没有任意物品 ID、堆叠或装备槽。
- `dialogue_writeback`：尾声两个选项会汇合，五份 `.dialogue` 中没有把选项写进任务状态的语句。
- `snapshot_restore`：没有世界快照的保存与恢复路径。

## 不能自动得出的结论

`deterministic_replay` 为 NOT VERIFIED。单次 `--fixed-fps 60` 不能证明两次独立进程的物理轨迹相同。敌人 Wander 使用 `randi_range` / `randf_range`。人工项目见 `manual_test_checklist.md`。

## 测试没有做的事

没有把史莱姆放进主线关卡并宣称主线有史莱姆任务。`playtest.tscn` 里的史莱姆不在菜单到尾声的出口链上。没有用测试脚本修改原始工程。没有把静态阅读算作 PASS。
