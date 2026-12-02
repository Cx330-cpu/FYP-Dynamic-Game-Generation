# 07 测试与验证报告

本审核区分六类证据。没有执行的项目不填写通过数。

| 类别 | 本次是否执行 |
|---|---|
| Source Inspection | 是 |
| Static Verification | 是。Schema 与模型比较、RQ2 `TaskPlan` 探针、设计目录 diff |
| Executed Unit Test | 是。参考契约 34 项 |
| Executed Integration Test | 部分。迁移校验、样例校验、端到端夹具重放。没有 Godot 与 Python 的集成 |
| Executed Godot Runtime Test | 部分。完整工程冒烟，以及官方套件的一次无效隔离重跑 |
| Executed Real LLM Test | 否 |

环境：macOS，Python 3.14.9，Pydantic 2.14.1，Godot `4.3.stable.official.77dcf97d8`。未安装 fastapi、jsonschema、pytest。未升级任何依赖。

## 1. 参考契约单元测试

命令：

```bash
PYTHONDONTWRITEBYTECODE=1 python3.14 -m unittest discover \
  -s docs/Task_3.10_Unified_Architecture/tests -p 'test_*.py'
```

工作目录为仓库根。Exit code 0。`Ran 34 tests`，failures 0，errors 0，skipped 0。

覆盖文件：`test_contracts.py`、`test_dependency_graph.py`、`test_ground_truth_isolation.py`、`test_metrics.py`、`test_patch_semantics.py`、`test_scheduler_contracts.py`、`test_scope_enforcement.py`、`test_state_protection.py`。

这是参考引擎测试，不是游戏集成测试，也不是真实 LLM 测试。

## 2. 只读脚本

均使用 `python3.14`，未让脚本回写仓库。`run_all_checks.py`、`build_examples.py`、`generate_registers_and_tasks.py` 会写设计产物，本次没有运行。

| 命令 | Exit | 结果 |
|---|---|---|
| `scripts/validate_contracts.py` | 0 | 22/22 Schema 与 Pydantic 一致 |
| `scripts/validate_examples.py` | 0 | 27/27 样例通过 |
| `scripts/verify_migration.py` | 0 | 世界 3/3，场景 18/18，GT 18/18，无泄漏，哈希一致 |
| `scripts/replay_end_to_end_example.py` | 0 | 修复重放哈希一致；失败样例被拒绝且 S1 未被改写 |
| `scripts/verify_issue_traceability.py` | 0 | 28 个主问题，23/23 条 Task 3.8 审核问题有映射 |

`verify_issue_traceability.py` 能通过，是因为本机存在它写死的绝对路径 `/Users/tongbingwen/Desktop/文献综述/Task_3.8_Independent_Audit/...`。换一台机器会失败。这是 U-08 的运行证据。

## 3. RQ2 TaskPlan 静态探针

只读 Python：对 `migration/migrated_datasets/**/rq2/*.json` 的 `original_task_plan` 调用 `TaskPlan.model_validate`。

10 个文件，10 个 INVALID。`pilot_rq2_001` 的计划键只有 `tasks`。这是静态验证，不是新的修复。

## 4. 历史 Godot 功能测试

位置：`fyp/results/phase1/test_results.json`。  
执行时间：2026-12-01T12:03:41Z。  
记录中的 HEAD：`c3f7cabf326efc32ee13f02e4cb84eee86487c1e`。  
上游：`b829118e44e770cd7772a2ff0e9a1d835a53c4d9`。  
Godot：同上 4.3 stable。

| PASS | FAIL | ERROR | NOT IMPLEMENTED | MANUAL REQUIRED | NOT VERIFIED |
|---|---|---|---|---|---|
| 56 | 4 | 0 | 5 | 4 | 1 |

共 70 项。四项 FAIL：

- `orphan_imports`：三份上游音频源文件缺失。
- `shutdown_leak`：退出时 1 个资源仍在使用。
- `enemy_animation`：史莱姆动画名与脚本不一致。
- `game_probe_log`：进程退出诊断 5 条，与泄漏和动画问题同类。

五项 NOT IMPLEMENTED：`npc_actor`、`quest_model`、`generic_inventory`、`dialogue_writeback`、`snapshot_restore`。

这组数字证明的是本地化之前的游戏主链。它不覆盖 `6b4eb33` 的中文资源和当前 HEAD。

## 5. 本次对官方测试器的重跑

命令：

```bash
python3 fyp/tests/original_game/run_tests.py \
  --godot "$HOME/Downloads/Godot.app/Contents/MacOS/Godot" \
  --output /tmp/imp400-godot-rerun-20261202-234619
```

Exit code 1。输出在临时目录，仓库工作区保持干净。

| PASS | FAIL | ERROR | NOT IMPLEMENTED | MANUAL REQUIRED | NOT VERIFIED |
|---|---|---|---|---|---|
| 7 | 3 | 50 | 5 | 4 | 1 |

PASS 的 7 项：`cold_import`、`products`、`shutdown_leak`、`autoload`、`scripts`、`assets`、`initial_inventory`。

FAIL：`warm_import`（9 条诊断）、`orphan_imports`（与历史相同的三份音频）、`content`（`balloon.tscn`、`player_hud.tscn`、`credits.tscn`、`main_menu.tscn` 加载失败）。

50 个 ERROR 的直接原因是场景解析失败：`Cannot open file 'res://Art/Fonts/chinese_ui.tres'`，随后 `main_menu.tscn` 无法实例化，探针没有观察输出。`main_start` exit 1，用时 0.554 秒。`resource_probe` 在 90 秒超时，`game_probe` 在 240 秒超时。

原因是测试器用 `git ls-tree upstream-original` 决定拷贝哪些文件，再从当前工作区读取这些路径的字节。中文提交新增的字体不在上游文件清单中，所以临时工程引用了不存在的字体。`shutdown_leak` 这次为 PASS，是因为主场景没有跑满 120 帧，历史泄漏条件没有复现。

这组结果是测试夹具与 HEAD 不一致的证据。它不是当前完整游戏损坏的证据。

## 6. 当前 HEAD 的一次性冒烟

把工作区复制到 `/tmp/imp400-full-head`，排除 `.git` 和 `.godot`，在副本上执行：

```bash
Godot --headless --path /tmp/imp400-full-head --import --quit
Godot --headless --path /tmp/imp400-full-head --quit-after 120
```

Import exit 0。Boot exit 0。游戏进程日志里唯一的 ERROR 是退出时 `1 resources still in use`，与历史 `shutdown_leak` 相同。没有 `Failed loading scene`，也没有游戏脚本的 `SCRIPT ERROR`。

导入日志里有两类编辑器侧信息：首次解析时 `chinese_ui.tres` 尚不能解析字体，以及排除 `.godot` 缓存后 ProCam2D 编辑器插件的图标预加载报错。随后的游戏启动仍然成功。这是冒烟，没有重放 47 个玩法探针，因此中文对话文本与旧英文断言是否一致仍为 Not Verified。

## 7. 未验证

- 中文版本的完整 47 项玩法探针。官方测试器在修文件清单之前不能代表 HEAD。
- 人工路线、镜头、音效、镜子解法和 99 枚硬币。历史记录标为 MANUAL REQUIRED。
- 确定性重放。历史记录标为 NOT VERIFIED。
- Godot 与 Python 的任何联合运行。
- 真实 LLM。
- FastAPI 端点。
- 在没有那条绝对路径的机器上重跑问题追溯脚本。

## 8. 设计目录一致性

```bash
diff -rq --exclude __pycache__ --exclude .DS_Store \
  "/Users/tongbingwen/Desktop/文献综述/Task_3.10_Unified_Architecture" \
  docs/Task_3.10_Unified_Architecture
```

Exit code 0。仓库内副本与外部权威目录一致。
