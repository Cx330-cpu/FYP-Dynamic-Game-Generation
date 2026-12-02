# 11 审核交接

## 1. 文件索引

| 文件 | 内容 |
|---|---|
| `00_executive_summary.md` | 仓库身份、阶段、风险、下一项任务 |
| `01_current_repository_inventory.md` | 目录、Git、插件、技术栈 |
| `02_as_is_architecture.md` | 真实调用链 |
| `03_runtime_capability_audit.md` | 游戏基础与七个领域 |
| `04_backend_and_llm_audit.md` | 参考引擎与 LLM 进度 |
| `05_contract_compatibility_matrix.md` | 游戏与 v1.2.0、参考实现与夹具 |
| `06_current_to_target_mapping.md` | 16 个目标模块的复用决定 |
| `07_test_and_verification_report.md` | 命令、退出码和未验证项 |
| `08_implementation_gap_analysis.md` | 缺口、U-01 至 U-08、主问题登记 |
| `09_revised_implementation_roadmap.md` | 任务状态、依赖、薄切片 |
| `10_next_task_recommendation.md` | IMP-601 |
| `repository_inventory.json` 等七个 JSON | 与上述 Markdown 一致的机器可读摘要 |

## 2. 重要源码证据

| 结论 | 位置 |
|---|---|
| 游戏主场景与 Autoload | `project.godot` 第 19–30 行附近 |
| 唯一跨场景进度 | `Scripts/Helpers/Globals.gd` 的 `Inventory` |
| 语言切换是本地化提交加上的 | `Globals._ready` 调用 `TranslationServer.set_locale("zh_CN")` |
| 场景切换不读背包 | `Scripts/Entities/Interactables/level_exit.gd` |
| 奖励是固定枚举 | `Scripts/Entities/Interactables/treasure_chest.gd` `open_chest` |
| 预设实例化的上限 | `Scripts/Levels/secret_coins.gd` |
| 尾声只读四珠 | `Scripts/epilogue_controller.gd` |
| 对话现为中文 | `Dialogues/prologue.dialogue` |
| 候选世界不做模型复验 | `contracts/engine/patch_processor.py` `apply_bundle_to_candidate` |
| 调度器顺序执行且检查不完整 | `contracts/engine/scheduler.py` `execute_task_plan_waves` |
| 修复覆盖与 optional 规避 | `contracts/engine/repair_engine.py` |
| RQ2 计划不完整 | `migration/migrated_datasets/pilot/rq2/pilot_rq2_001.json` 的 `original_task_plan` |
| 绝对路径 | `migration/migrate_experiment_datasets.py`、`scripts/verify_issue_traceability.py` |
| 测试器按上游清单拷贝当前字节 | `fyp/tests/original_game/run_tests.py` 的 `git ls-tree` 与 `shutil.copyfile(ROOT / name)` |

## 3. 实际测试

- 参考单元测试：34/34，exit 0。Python 3.14.9，Pydantic 2.14.1。
- 五个只读脚本：全部 exit 0。
- RQ2 TaskPlan 探针：10/10 无效。
- 历史 Godot 套件：提交 `c3f7cab`，56 PASS，4 FAIL，0 ERROR。
- 官方套件对当前 HEAD 的重跑：exit 1，7 PASS，3 FAIL，50 ERROR。原因是临时工程缺少中文字体。日志在 `/tmp/imp400-godot-rerun-20261202-234619`。
- 完整 HEAD 副本冒烟：import exit 0，`--quit-after 120` exit 0。副本在 `/tmp/imp400-full-head`。退出时仍有 1 个资源泄漏。

## 4. 未验证内容

- 中文文本下的 47 项玩法断言。探针仍期望英文句子，例如 `Ah, thou hast arrived. The world is in danger.`
- 人工游玩、镜头、音效、镜子和 99 枚硬币。
- 任何真实 LLM 响应。
- FastAPI 进程。
- Godot 导出的哈希是否与 Python 一致。该代码尚不存在。
- 在其他机器上运行写死绝对路径的脚本。

## 5. 设计与实现的差异

Task 3.10 在沙箱里看不到本仓库，因此把实现状态写成 Not Verified，并把 IMP-400 设为第一项工程任务。实地结果是：仓库比“原始 Arcane Quest”多了研究文档和中文界面，比目标架构少了整个研究运行时。`FYP_README.md` 里“源码未修改、研究运行时不存在”的后半句仍然成立，前半句在 `6b4eb33` 之后不再成立。

参考引擎的 34 项测试通过，只说明文档内的确定性库在本机可运行。设计文档自己的 `verification_results.json` 也把 Godot 集成和真实 LLM 标为未验证。该判断与本次源码核对一致。

## 6. 需要用户确认的事项

1. 下一项是否采纳 IMP-601，并允许 IMP-401 在契约包落点确定后并行。
2. 正式后端目录是否采用设计中的 `backend/app/contracts`，而不是继续把 `docs/Task_3.10_Unified_Architecture/contracts` 当导入根。
3. 中文界面是否保持为实验环境的玩家可见版本。若保持，下一轮游戏回归要更新探针中的英文金句，并修正测试器的文件清单。
4. `DEC-U10` 模型快照仍未选定。IMP-601 不需要这个决定；第一次真实调用之前需要。
5. 18 份 Ground Truth 的人工审核（MI-024）和 E3-B 伦理材料（MI-025）仍未在本仓库中出现。它们不阻塞 IMP-601。

## 7. 审核约束复核

- 检查的是本机 FYP 仓库，远程为 `Cx330-cpu/FYP-Dynamic-Game-Generation`。
- 记录的提交是 `947a0161f121d3362499afbe68bcb4b26e0cd360`。
- 审核前后工作区均无未提交修改。测试写在 `/tmp`。
- 调用关系来自 Autoload、玩家输入、背包、场景出口和参考引擎函数，没有把目标五层图当成现状。
- 已核对现有游戏机制和 LLM 接入进度。LLM 接入尚未开始。
- 已对照 v1.2.0。U-01 至 U-08 和 MI-001 至 MI-028 均保留。
- 可复用代码已标出，路线图没有要求重写玩家、对话插件或已通过测试的契约模型。
- 下一项明确为 IMP-601。
- 未验证项已单独列出。
- 未修改游戏源码、后端源码、契约、项目设置、Git 分支或提交。
