# 10 下一项任务建议

## Task ID

IMP-601 — Python Unified v1.2 Contracts, PatchProcessor and Canonical Hash Service。

本审核不执行该任务。

## 推荐理由

IMP-400 已经确认：游戏侧没有任何契约代码，文档侧有一套本机重新通过测试的 v1.2.0 参考实现。IMP-501 同时依赖 IMP-601 和 IMP-401。先把契约放进正式 `backend/`，Godot 导出才有一个不属于 `docs/` 的校验目标和哈希实现。若先写导出器再临时导入文档目录，游戏会依赖研究文档树。

IMP-401 同样可以开工，而且仍然必须完整做完。它不是下一项唯一任务的原因是：它的验收要求导出结果通过 v1.2.0 并与 Python 哈希一致，这个 Python 侧落点尚未从文档中分离出来。

## 实际相关源码

- `docs/Task_3.10_Unified_Architecture/contracts/models/`
- `docs/Task_3.10_Unified_Architecture/contracts/schemas/`
- `docs/Task_3.10_Unified_Architecture/contracts/engine/patch_processor.py`
- `docs/Task_3.10_Unified_Architecture/contracts/engine/__init__.py`
- `docs/Task_3.10_Unified_Architecture/contracts/contract_version.json`
- `docs/Task_3.10_Unified_Architecture/tests/test_contracts.py`
- `docs/Task_3.10_Unified_Architecture/tests/test_patch_semantics.py`
- `docs/Task_3.10_Unified_Architecture/migration/migrate_experiment_datasets.py`
- `docs/Task_3.10_Unified_Architecture/scripts/verify_issue_traceability.py`
- 目标布局见 `docs/Task_3.10_Unified_Architecture/10_repository_structure.md` 的 `backend/app/contracts`

## 可复用实现

- 五个模型模块、22 份 Schema、`CONTRACT_REGISTRY`。
- `canonical_json_bytes` 与 `compute_world_state_hash`。跨语言向量已由 `test_cross_language_numeric_hash_vector` 锁住：Python `int(10)` 与 Godot JSON `float(10.0)` 必须得到同一个 SHA-256。
- `resolve_temp_ids_two_phase`、`recursive_merge`、`apply_bundle_to_candidate` 的现有纯函数行为。
- 34 项测试应随包迁移，而不是重写断言。

## 必须修改的内容

- 在仓库中新建正式后端包，使游戏和实验不再 `import` 文档目录。
- 为契约包补上可安装的项目元数据。FastAPI 进程可以先只提供健康检查和契约版本端点；完整 `/v1/world/update` 仍属于后续任务，除非实现端点所必需的最小外壳。
- 去掉 U-08 的绝对路径。迁移脚本改为相对仓库或显式参数。`migration_report.json` 里的历史绝对路径作为报告可以保留，但新运行不得再写入本机用户目录。
- 保持 v1.2.0 字段不变。

## 不要在 IMP-601 中提前做的事

- 不修改 Godot 场景、玩家或 `project.godot`。那是 IMP-401 与 IMP-501。
- 不把 U-01 的领域模型复验塞进本任务并宣告 IMP-602 完成。移植后的投影函数可以保持当前返回字典的行为，并在包文档中标明该缺口。
- 不修改调度器和修复器的 U-02 至 U-07。若这些文件为了让包可导入而被一起搬迁，搬迁必须保持行为，并把缺陷留给 IMP-801 与 IMP-901。
- 不发起 LLM 请求，不新增智能体。

## 必须遵守的契约

- `contracts/contract_version.json` 的 `1.2.0`。
- `04_unified_data_contracts.md` 与 `18_system_design_specification.md`。
- Pydantic v2 为权威源，JSON Schema Draft 2020-12 必须继续与 `model_json_schema()` 一致。
- 哈希规范化规则保持现有测试向量。

## 关联缺陷

- 本任务处理 U-08。
- 继续记录但不关闭：U-01 至 U-07。
- 关联主问题中由 IMP-601 承担的契约与哈希项，包括登记册里指向 IMP-601 的 MI-010。MI-016 的 Godot 部分仍属于 IMP-401。

## 验收测试

- 迁入后端包后的 34 项单元测试通过。
- `validate_contracts.py` 对新包仍是 22/22。
- 现有端到端样例重放哈希不变。
- 在删除或不可见外部 `文献综述` 目录的环境中，追溯与迁移入口要么使用相对路径，要么明确失败并提示参数，而不是依赖 `/Users/tongbingwen/...`。
- 游戏工作区的场景和脚本 diff 为空。

## 预计交付物

- `backend/` 下的契约包、补丁处理器、哈希实现和迁入的测试。
- 一份说明：哪些参考文件被移动，哪些仍留在 `docs/` 作为冻结基线。
- U-08 的路径修正。
- 测试日志。日志需写明 Python 版本和 Pydantic 版本。
- 未关闭的 U-01 至 U-07 清单，避免移植被写成“参考引擎已验收”。
