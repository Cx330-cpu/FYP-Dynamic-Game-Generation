# Reuse / Adapt / Implement

判断依据是 `upstream-original` 的源码和 `fyp/results/phase1/test_results.json`。REUSE 表示现有行为可以直接当实验环境的一部分。ADAPT 表示行为留下，但要加读状态、发事件或接受受控修改的适配层。IMPLEMENT 表示研究需要的能力现在没有。INVESTIGATE 表示还要一次专门验证。本表不授权现在就改游戏。

| Component | Existing Implementation | Test Evidence | Reuse / Adapt / Implement | Reason | Required Changes | Research Relevance | Complexity | Risk |
|---|---|---|---|---|---|---|---|---|
| Player Controller | `player.gd` 加四状态机，速度和碰撞可用 | `move_input`、`lock_controls`、`player_defaults` PASS | REUSE | 移动、锁定和出生已经稳定 | 不改手感。只在实验需要时从外部读状态 | 低。它是事件的载体 | 低 | `State.player` 是静态变量，多演员会串 |
| Combat System | 剑的动画窗口、弓的蓄力、炸弹冷却和 HitBox | `weapon_gate`、`melee_window`、`bow_early`、`bow_shot`、`bomb_cooldown` PASS | ADAPT | 规则能跑，但数值在 `_ready` 缓存，没有战斗命令接口 | 最小适配是读当前伤害和冷却，不让 LLM 直接改物理帧 | Combat Agent 的边界 | 中 | 弓的 timer 断开错误已经在日志里出现 |
| Enemy Behaviour | Idle 与随机 Wander，没有追击 | `enemy_wander` PASS；`enemy_animation` FAIL | ADAPT | 行为存在，动画名和脚本不一致 | 若保留史莱姆，先决定是否修正库名前缀。主线尖刺不依赖这个动画名 | 敌人不是主线任务系统 | 中 | 随机方向影响回放 |
| NPC System | 无角色、无 ID | `npc_actor` NOT IMPLEMENTED | IMPLEMENT | 不能把旁白区域叫成 NPC | 若研究需要 NPC，要新的身份和交互点 | 叙事实验的主体现在缺失 | 中 | 硬把区域改名会造成假数据 |
| Dialogue System | 五份静态文件、气球、插件运行时解析 | `prologue_dialogue`、`dialogue_choice`、`runtime_dialogue` PASS | ADAPT | 文本已经和关卡脚本分开，插件能创建内存资源 | 适配层选择资源和标题。不要在现有气球上直接改半句 | Narrative Agent 的入口 | 中 | 尾声用资源对象相等判断结束 |
| Quest System | 无管理器、无任务数据 | `quest_model` NOT IMPLEMENTED | IMPLEMENT | 标志位和场景线不是任务系统 | 新的任务记录、前置和完成条件 | 研究问题的核心对象 | 高 | 若只包一层名字，依赖仍然是隐式的 |
| Item System | 宝箱枚举、宝珠枚举、钥匙和硬币 | `bow_reward`、`fire_orb`、`key_gate` PASS | ADAPT | 种类固定但路径清楚 | 给现有枚举一张只读 ID 表 | 物品是进度条件 | 低 | 钥匙不区分身份 |
| Inventory System | `Globals.Inventory` 固定字段 | `initial_inventory`、`inventory_limits`、`restart_reset` PASS | ADAPT | 作为现有进度存储可以读 | 不要替换对象，setter 是空的。通用背包另计 | 当前唯一的跨场景进度 | 中 | 死亡不重置，实验会串状态 |
| Generic Inventory | 不存在 | `generic_inventory` NOT IMPLEMENTED | IMPLEMENT | 只有在研究要新物品时才需要 | 新的注册和数量模型 | 可能超出原始游戏 | 高 | 和现有布尔值双写会分裂 |
| Scene Management | Scene Manager 淡入淡出和 PackedScene 出口 | 四次出口和菜单切换 PASS | REUSE | 切场可靠 | 记录切场原因时另加事件，不改过渡 | 实验场景的容器 | 低 | 过渡期间读状态会看到半成品 |
| World State | 分散在 Globals、节点和私有 Health | 探针能读到这些字段 | IMPLEMENT | 没有一份可交给外部的结构 | 只读快照投影，不把 Godot 节点交给模型 | 两个架构的公共输入 | 高 | 漏掉门和敌人死亡就会和画面不一致 |
| Game Progression | 出口链加四珠判断 | 两条尾声 PASS | ADAPT | 主线结果可以观察 | 把四珠、Boss 死亡和场景名投影出来 | 进度是依赖的目标 | 中 | 出口不检查宝珠，叙事和规则不一致 |
| Event Interface | 多个局部信号，没有玩法级事件名 | 探针订阅了生命和对话信号 | IMPLEMENT | 研究要的是稳定事件，不是每个 Godot 信号 | 一层薄的事件转发和去重 | 触发内容更新 | 中 | `inventory_changed` 会在换玩家时重复 |
| Content Update Interface | 无补丁入口。对话插件可以新建内存资源 | `runtime_dialogue` PASS，只证明插件能力 | IMPLEMENT | 游戏关卡仍绑定旧资源 | 明确哪些字段允许改、何时生效 | Architecture A 和 B 的输出 | 高 | 改活着的 Health 副本和改资源不是一回事 |
| State Snapshot | 无 | `snapshot_restore` NOT IMPLEMENTED | IMPLEMENT | 实验需要前后对比 | 从投影收集，而不是序列化整个场景树 | 验证和修复的输入 | 高 | 动态箭、炸弹和延迟硬币容易漏 |
| State Reset | 死亡只换场景和演员 | `player_death` PASS，`restart_reset` 证明背包保留 | IMPLEMENT | 现有重启违反实验独立性 | 提供显式重置 Inventory、场景和随机种子 | 重复试验 | 中 | 只重载场景会留下旧背包 |
| Experimental Automation | Headless、固定帧和外部探针已经能跑通主链 | 70 项里 56 PASS，0 ERROR | ADAPT | 运行器可以留下 | 补日志、种子和重置。不要把探针写进游戏场景 | 评估两种架构 | 中 | 随机 Wander 和退出泄漏 |

最小改造范围，供下一阶段选择，本次不实施：

- 玩家、相机、动画和 Scene Manager 保持原样。
- 在游戏外或一个很薄的适配节点里读 `Globals`、当前场景路径和指定敌人的 `Health`。
- 新的任务和依赖表不要塞进 `door.gd` 或对话文件。
- 重置要针对 `Globals.Inventory` 的字段，因为对象本身换不掉。
