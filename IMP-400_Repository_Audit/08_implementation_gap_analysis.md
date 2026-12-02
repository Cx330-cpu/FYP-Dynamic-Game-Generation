# 08 实现缺口分析

缺口按“当前仓库里实际缺什么”列出。参考引擎里已经有、但尚未进入正式后端的能力，记为移植缺口，不记为从零研究。

## 1. 阻断端到端闭环的缺口

| ID | 缺口 | 相关要求 | 风险 | 任务 | 与 U 项的关系 |
|---|---|---|---|---|---|
| G-01 | Godot 不能导出 S1 `WorldContext` | REQ-RT-001，MI-016 | 后端没有真实世界可处理 | IMP-401 | 无对应 U 项。这是游戏侧缺失 |
| G-02 | 没有正式 Python 包和 HTTP 服务 | MOD-L2-01 | 参考测试通过也不产生服务 | IMP-601 | U-08 在移植脚本时处理 |
| G-03 | 没有原子补丁应用和版本比较 | AT-GOD-001 | 即使有 JSON 也无法安全改场景 | IMP-501 | 依赖 G-01 与 G-02 |
| G-04 | 没有模型客户端 | DEC-U10 | 无法得到真实 `ContentUpdateBundle` | IMP-602、IMP-701 | 真实 LLM 仍是 NOT VERIFIED |
| G-05 | 玩家不能与生成内容交互 | Thin slice | 研究环境停在静态关卡 | IMP-701 | 不要求七领域先全部完成 |

## 2. 参考引擎中必须保留的修订

这些缺陷存在于 `contracts/engine/`，不存在于一条已经跑起来的生产链路里。它们不阻止开始移植，但阻止把参考引擎标成已关闭。

| ID | 优先级 | 在当前代码中的位置 | 观察 | 任务 |
|---|---|---|---|---|
| U-01 | P0 | `patch_processor.apply_bundle_to_candidate` 返回 `dict`。`contracts/engine` 中没有 `WorldSnapshot.model_validate` | 非法领域字段可以留在候选字典里，验证器只用手写检查 | IMP-602 |
| U-02 | P0 | `scheduler.execute_task_plan_waves` 在状态不是 `failed` 时收下 `AgentOutput` | 不检查 `produced_outputs` 是否真正出现在结果里 | IMP-801 |
| U-03 | P0 | 同函数只比较 `op.domain` 与 `task.allowed_domains` | 不比较 `out.task_id`、`out.agent_id` 和 `write_set` | IMP-801 |
| U-04 | P0 | `repair_engine.apply_repair_patch_to_bundle` 对 `ADD_OPERATION` 执行 `ops_by_id[op_id] = new_op` | 相同 `op_id` 会覆盖已有操作，包括受保护操作 | IMP-901 |
| U-05 | P1 | `check_intent_preservation_gate` 只在修复后的目标 ID 消失时报告必要任务被删 | 把 `optional: false` 改成 true 并保留操作，检查不会触发 | IMP-901 |
| U-06 | P1 | 十份 `migrated_datasets/**/rq2/*.json` 的 `original_task_plan` | 10/10 不能通过 `TaskPlan`。世界和补丁包本身已通过迁移脚本 | IMP-1001 |
| U-07 | P2 | `execute_task_plan_waves` 的波次循环是顺序 `for` | 波次只表示一组就绪 ID，没有并发执行 | IMP-801 |
| U-08 | P2 | `migration/migrate_experiment_datasets.py` 的 `TASK39_ROOT`；`scripts/verify_issue_traceability.py` 的 `AUDIT_ISSUES_PATH`；`migration_report.json` 中的绝对 `source_path` | 本机路径存在所以追溯脚本通过。脚本不可移植 | IMP-601 |

U-01 至 U-08 均保留，本次不修复。

## 3. 游戏基础缺口

| 缺口 | 影响 | 处置 |
|---|---|---|
| 无存档、无世界版本 | 实验不能比较 S0/S1/S2 | IMP-401 新增投影，不把整个场景树序列化给模型 |
| 死亡不重置背包 | 重复试验串状态 | 后续实验运行器要逐字段重置 `Inventory` |
| 史莱姆动画名不一致 | 敌人动画 FAIL | 不阻塞内容生成。若保留史莱姆再决定是否改库名 |
| 退出资源泄漏 | 历史 FAIL，本次完整冒烟仍出现 | 不阻塞 IMP-601。集成测试要注意退出码被泄漏 ERROR 污染 |
| 官方测试器文件清单停在上游标签 | 对 HEAD 重跑产生 50 个假 ERROR | 在下一次游戏回归前修正测试器，使它拷贝当前树或显式列出新增资源 |
| `FYP_README.md` 仍声明源码未改、HEAD 为 `c3f7cab` | 后续读者会误判仓库 | 文档债务。不属于 IMP-601 的代码范围 |

## 4. Master Issue Register

`master_issue_register.json` 含 MI-001 至 MI-028，共 28 项。本次 `verify_issue_traceability.py` 确认 23 条 Task 3.8 审核问题都有映射。登记册里的实现状态描述的是设计与参考测试，例如多项为 `Unit-tested`。那些状态不能解读成 FYP 游戏已经集成。

与本仓库特别相关的是 MI-016：不完整的世界上下文、版本和跨语言哈希。它的实现任务仍是 IMP-401，游戏侧证据表明它尚未开始。

## 5. 不构成缺口的部分

以下内容已经存在，后续任务应调用它们，而不是重写：

- Arcane Quest 的移动、碰撞、武器、场景切换和静态对话播放。
- v1.2.0 模型、Schema、规范化哈希、补丁纯函数、夹具重放和指标函数。
- 三个基础世界和 18 个场景中已经通过校验的世界快照与内容包。

RQ1 的依赖抽取、动态任务规划和三个专业智能体仍然没有实现。RQ2 的真实语义评审、有界修复循环和候选拒绝后的 Godot 状态保护也没有实现。参考引擎里的确定性子集不能代替这些研究模块。
