# 06 当前实现到目标模块的映射

目标模块来自 `machine_readable/module_registry.json` 的 16 个模块。复用决定针对现有代码，不因为目录名不同就要求重写。

参考代码路径均相对于 `docs/Task_3.10_Unified_Architecture/`。

## 总表

| Target Module | Existing Files | 现有类型或函数 | 当前能力 | 缺失 | 契约 | 测试 | Reuse | 需要的改动 | Task | 证据 |
|---|---|---|---|---|---|---|---|---|---|---|
| MOD-L1-01 WorldRegistry & StateExporter | `Scripts/Helpers/Globals.gd`；关卡场景 | `Globals.Inventory` | 进程内背包与当前玩家引用 | 七领域注册表、S0/S1/S2、哈希 | Not Implemented | 背包探针 PASS；导出未测 | NEW_IMPLEMENTATION | 新增导出器，读取现有背包和场景，不替换玩家控制器 | IMP-401 | 源码无 `world_version` / `state_hash` |
| MOD-L1-02 Observation & Checkpoint | `inventory_changed`、`Health`、`level_exit.gd` | 局部信号 | 玩法会发信号 | 观察记录、HTTP、取消、版本比较 | Not Implemented | 信号被探针读过；无检查点 | NEW_IMPLEMENTATION | 订阅现有信号，单独组 `PlayerObservation` | IMP-401、IMP-501 | 游戏无 `HTTPRequest` |
| MOD-L1-03 ContentLoader & AtomicPatchApplier | `secret_coins.gd`；Dialogue Manager | `instantiate()`、`create_resource_from_text` | 预设硬币实例化；插件可建内存对话 | 通用加载器、暂存、原子提交、回滚 | Not Implemented | `runtime_dialogue` 仅在 `c3f7cab` | ADAPT_EXISTING | 保留场景切换和插件。新写补丁应用器 | IMP-501 | 关卡仍绑定旧资源 |
| MOD-L1-04 Domain Runtimes | `Scripts/Entities/**`、`boss_fight_controller.gd`、对话文件 | 玩家、敌人、门、箱、触发器 | 静态机制可玩 | 声明式 Condition/Effect 运行时；NPC、任务、事件实体 | Partially Compatible 的只有战斗和物品的玩法子集 | Phase 1 主链 PASS | ADAPT_EXISTING | 旧机制继续跑手写关卡。新领域运行时另建，通过 ID 调用旧预制体 | IMP-501、IMP-1101 | `npc_actor`、`quest_model` 为 NOT IMPLEMENTED |
| MOD-L2-01 FastAPI & Contract Validator | `contracts/models/*.py`、`contracts/schemas/` | `StrictModel` 与 22 个注册模型 | 类型与 Schema 已验证 | HTTP 服务、请求生命周期 | Fully Compatible 的是模型，不是服务 | 34 测试与 `validate_contracts.py` PASS | ADAPT_EXISTING | 移入 `backend/app/contracts`。服务壳是新代码 | IMP-601 | 仓库无 `FastAPI(` |
| MOD-L2-02 WorldContextBuilder & DependencyExtractor | 模型有 `ContentDependencyGraph`。无抽取器模块 | 图的数据类 | 夹具里有手写图 | 从世界自动抽取依赖 | Partially Compatible | `test_dependency_graph.py` 测的是给定图 | NEW_IMPLEMENTATION | 抽取器新写。图类型复用 | IMP-801 | `scheduler.py` 不抽取依赖 |
| MOD-L2-03 ModelClient, Budget, Provenance | `TaskExecutionRecord` 有 token 字段 | 记录类型 | 能表示成本 | 客户端、预算执行、重试、超时、真实溯源日志 | Not Implemented | 无 LLM 测试 | NEW_IMPLEMENTATION | 新客户端。记录类型复用 | IMP-602 | 无 SDK 与环境变量 |
| MOD-L2-04 PatchProcessor & Hasher | `patch_processor.py`、`common.compute_world_state_hash` | `apply_bundle_to_candidate`、`resolve_temp_ids_two_phase` | 夹具投影、临时 ID、哈希 | 投影后的完整领域模型校验 | Partially Compatible | `test_patch_semantics.py` PASS | ADAPT_EXISTING | 移植纯函数。U-01 不在本模块里宣告关闭 | IMP-601、IMP-602 | 引擎内无 `WorldSnapshot.model_validate` |
| MOD-L3-01 LLMManager | `AgentId.LLM_MANAGER` | 枚举 | 身份名已定 | 影响分析、任务规划、重规划调用 | Not Implemented | 无 | NEW_IMPLEMENTATION | 新管理器，输出必须是 `ImpactAnalysis` 与 `TaskPlan` | IMP-801 | 无提示词 |
| MOD-L3-02 TaskPlanValidator & Scheduler | `scheduler.py` | `validate_task_plan`、`execute_task_plan_waves` | 环、重复 ID、并行写冲突、上游失败阻断、领域白名单 | 真实输出合同、任务 ID、智能体 ID、写路径、真实并发 | Partially Compatible | `test_scheduler_contracts.py` 4 项 PASS | ADAPT_EXISTING | 保留入口校验。补 U-02、U-03、U-07 | IMP-801 | `scheduler.py` 111–134 行顺序执行且只查领域 |
| MOD-L3-03 Agents & Aggregator | 无 | 无 | 无 | 三个专业智能体和冲突聚合 | Not Implemented | 无 | NEW_IMPLEMENTATION | 新写。聚合结果必须是 `ContentUpdateBundle` | IMP-802 | 仅有枚举 |
| MOD-L4-01 SharedValidator | `validator.py` | `validate_candidate_bundle` | 版本、引用、预制体白名单、写冲突、可达性、死锁钥匙 | 候选世界的完整模型复验；真实语义评审 | Partially Compatible | 状态保护与依赖测试 PASS | ADAPT_EXISTING | 移植后由 IMP-602 补 U-01 和真实 Layer B | IMP-602 | 语义模式默认 mock，冲突可注入 |
| MOD-L4-02 RepairController, Scope, Intent | `repair_engine.py` | `validate_repair_plan`、`enforce_repair_scope_two_stage`、`check_intent_preservation_gate` | 修复 DAG、两阶段范围、禁止删光、禁止直接删掉 `optional: false` 的任务 | 有界修复循环、覆盖保护、`optional` 改写规避 | Partially Compatible | `test_scope_enforcement.py` PASS | ADAPT_EXISTING | 保留已通过的门。IMP-901 修 U-04、U-05 | IMP-901、IMP-902 | `apply_repair_patch_to_bundle` 99–101 行按 ID 赋值 |
| MOD-L5-01 Baseline Adapters | 设计文档中的 G1/G4/R1/R2/R3 | 无代码 | 无 | 全部适配器 | Not Implemented | 无 | NEW_IMPLEMENTATION | 在共享后端之上新写 | IMP-701、IMP-802、IMP-902 | `configs/` 只是 JSON 配置 |
| MOD-L5-02 ScenarioLoader & Runner | `migration/migrated_datasets/` | 3 世界、18 场景、18 GT | 夹具可读，世界和补丁包已校验 | 运行器、GT 物理隔离执行、RQ2 内部 TaskPlan | Partially Compatible | `verify_migration.py` PASS；TaskPlan 探针 10/10 失败 | ADAPT_EXISTING | 数据可移植。IMP-1001 补计划并写运行器 | IMP-1001 | `pilot_rq2_001.json` 的计划只有两个 ID 字段 |
| MOD-L5-03 Oracle & Metrics | `metrics_and_isolation.py` | `compute_impact_f1_fixed`、`compute_preservation_dual_track` | 离线指标函数 | 没有接到实验运行 | Fully Compatible 的是函数本身 | `test_metrics.py` PASS | ADAPT_EXISTING | 移植函数，不重写公式 | IMP-1001 | 测试覆盖 F1=0 与空预测 |

## 可以直接复用的稳定行为

- 玩家移动、碰撞、状态机、场景切换、相机插件、音乐播放器。
- 剑、弓、炸弹、门、宝箱、宝珠、史莱姆和 Boss 的现有规则。史莱姆动画名需要单独决定是否修正，主线尖刺不依赖该动画名。
- Dialogue Manager 与 Scene Manager。
- v1.2.0 模型、22 份 Schema、哈希函数、补丁纯函数、已通过的验证与指标测试。

## 需要新开发的部分

世界注册与导出、HTTP 检查点、原子补丁应用、依赖抽取、模型客户端、管理器、三个智能体、聚合器、真实语义评审、有界修复循环、实验运行器，以及 NPC、任务、通用物品和世界事件的运行时。
