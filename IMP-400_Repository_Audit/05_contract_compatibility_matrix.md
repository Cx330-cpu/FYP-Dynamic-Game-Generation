# 05 契约兼容矩阵

统一契约基线为 v1.2.0，权威源是 `docs/Task_3.10_Unified_Architecture/contracts/models/*.py`。本审核不删除游戏里现有字段。

兼容性分两列：Godot 运行时，以及文档中的参考实现。参考模型通过了 Schema 同步和 34 项测试，这只说明文档内的 Python 类型与已提交 Schema 一致。

## 1. 对照表

| Contract | 游戏中的现有表示 | 参考实现 | Target v1.2.0 | 游戏兼容性 | 参考兼容性 | 需要保留的领域信息 | 迁移方式 |
|---|---|---|---|---|---|---|---|
| WorldSnapshot | 场景树 + `Globals.Inventory` + 各 `Health` | `world.py` `WorldSnapshot` | 七领域定义、运行时、历史、版本、哈希 | Not Implemented | Fully Compatible | 关卡路径、背包标志、节点生命、门和 Boss 状态 | 新增只读导出器，把现有字段投影进 `runtime_state` 与 `world_flags`。空领域用空字典，不伪造 NPC |
| WorldContext | 无请求对象 | `WorldContext`，禁止未知字段和 GT 键 | 内嵌 S1、观察、能力声明 | Not Implemented | Fully Compatible | 当前场景、刚刚发生的玩法结果 | Godot 组装请求。能力白名单只列游戏真实存在的预制体 |
| PlayerObservation | 分散的信号：`inventory_changed`、`Health.died`、对话结束 | `PlayerObservation` | 动作前后版本、目标 ID、已提交增量 | Not Implemented | Fully Compatible | 拾取、开门、受伤、切场景、对话结束 | 薄记录器订阅现有信号，不替换信号本身 |
| ContentOperation | 无 | `ContentOperation`：`op_id/op/domain/target_id/patch/agent_id/task_id/reason` | create、update、deactivate、remove、noop | Not Implemented | Fully Compatible | 宝箱枚举和场景节点名是今天的“操作” | 新操作指向稳定 ID。现有 `queue_free` 仍服务手写关卡 |
| RuntimeAdjustment | 直接改 `Inventory` 或节点属性 | `RuntimeAdjustment` 点路径 | `runtime_state` 下的路径写入 | Not Implemented | Fully Compatible | `keys`、`coins`、四珠、武器布尔值 | 映射到 `player_state.inventory` 与 `world_flags`，保留原 setter 语义和上限 |
| ContentUpdateBundle | 无 | `ContentUpdateBundle` | 版本、基线哈希、操作、调整、临时 ID | Not Implemented | Fully Compatible | 无现成补丁可保留 | 新类型。提交前必须对上 Godot 当前版本和哈希 |
| TaskPlan | 无 | 模型完整。RQ2 夹具里的 `original_task_plan` 只有 `tasks[].task_id/agent_id` | 计划 ID、基线哈希、依赖、读写集、领域 | Not Implemented | Partially Compatible | 夹具中的任务 ID 与智能体 ID 要留下 | IMP-1001 补全十份 RQ2 计划，使它们通过 `TaskPlan` 校验 |
| AgentOutput | 无 | `AgentOutput` | 任务、智能体、操作、调整、摘要 | Not Implemented | Fully Compatible（类型） | 无 | 将来的智能体必须返回该类型。调度器目前还不核对其内容是否齐全 |
| ValidationReport | 无 | `ValidationReport` 与 `ConflictRecord` | 分层检查和冲突 | Not Implemented | Partially Compatible | 无 | 类型可用。投影后的候选世界尚未强制重新做领域模型校验（U-01） |
| RepairPlan | 无 | `RepairPlan`、`RepairScope` | 有界迭代、范围、保护集 | Not Implemented | Fully Compatible（类型） | 无 | 运行时修复环不存在 |
| RepairPatch | 无 | `RepairPatch`、`RepairAction` | 按动作类型约束载荷 | Not Implemented | Partially Compatible | 无 | `ADD_OPERATION` 覆盖已有 `op_id`（U-04）。`optional: false` 改为 true 可以避开删除检查（U-05） |

## 2. 游戏字段到契约字段的保留映射

这些字段有玩法意义，导出时要保留，不能为了贴合契约而删掉：

| 现有字段 | 建议落入 v1.2.0 |
|---|---|
| `Inventory.keys`、`coins` | `runtime_state.player_state.inventory` 的计数，并保留 8 与 99 的上限 |
| `sword`、`bow`、`bomb`、`boss_key` | `player_state.equipped_weapon_id` 与 `world_flags` |
| `fire_orb`、`water_orb`、`wind_orb`、`earth_orb` | `world_flags` 或物品库存。尾声读取这四项 |
| 当前场景路径 | `player_state.current_region_id` 的过渡映射。在真正的区域 ID 出现之前，用稳定场景 ID |
| 玩家坐标与 HP | `player_state.position` 与 `hp`。坐标今天是像素，契约示例是格子，IMP-401 需要明确换算并写入能力说明 |
| 门的开闭、敌人是否存活 | 在有实体 ID 之前，作为区域或遭遇的运行时投影，不写进对话文件 |

`Inventory` 对象本身换不掉，重置必须逐字段写回。这是适配约束，不是删除理由。

## 3. 夹具迁移的实际缺口

`verify_migration.py` 对本机的结果是世界 3/3、场景 18/18、Ground Truth 18/18、哈希一致、无 GT 泄漏。该脚本校验的是世界和 `ContentUpdateBundle`。

另一次只读探针把十份 RQ2 文件的 `original_task_plan` 交给 `TaskPlan.model_validate`。十份全部失败，错误数为 8 或 10。`pilot_rq2_001` 的计划只有 `tasks`，每个任务只有 `task_id` 和 `agent_id`。缺 `plan_id`、`request_id`、`base_world_version`、`base_state_hash`、`objective`、`allowed_domains`。这就是 U-06，对应 IMP-1001。

世界与补丁包可以复用。RQ2 内部计划不能当作已经完成的 v1.2.0 迁移。
