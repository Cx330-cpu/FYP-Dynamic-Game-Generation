# 01 当前仓库清单

## 1. Git

| 项 | 值 |
|---|---|
| Root | 本工作区根目录，远程 `origin` 为 `Cx330-cpu/FYP-Dynamic-Game-Generation` |
| Branch | `development` |
| HEAD | `947a0161f121d3362499afbe68bcb4b26e0cd360` |
| `origin/development` | 同一哈希。审核开始时 `git branch -vv` 曾显示 ahead 1；随后 `git rev-parse` 确认本地与远程跟踪引用一致。审核结束时工作区仍干净 |
| `main` / `upstream/main` / `upstream-original` | `b829118e44e770cd7772a2ff0e9a1d835a53c4d9` |
| `v1.0.0` | `877da2b6366f595264cdcd15a2991b16d83f3d05` |
| 未提交修改 | 无 |
| 未跟踪文件 | 无。`.godot/` 被忽略 |
| 审核期间保护 | 测试输出写到 `/tmp`。`PYTHONDONTWRITEBYTECODE=1`。未运行会回写 `machine_readable/verification_results.json` 的 `run_all_checks.py` |

`development` 相对 `upstream-original` 的非文档差异共 26 个路径，主要是中文界面：

- 新增 `Art/Fonts/NotoSansSC-Subset.ttf`、`chinese_ui.tres`、`OFL-NotoSansSC.txt`
- 改写五份 `Dialogues/*.dialogue`
- 改 `project.godot`：游戏名「奥术征途」、版本 `v1.0.1`、`disable_stdout=true`、自定义字体、`locale/fallback=zh_CN`
- 场景与脚本中的界面字符串和 `Globals._ready()` 里的 `TranslationServer.set_locale("zh_CN")`
- 新增 `FYP_README.md`、`THIRD_PARTY_NOTICES.md`、`fyp/`、`docs/`

`docs/` 与 `fyp/` 是新增研究材料，不参与 Godot 主场景。`fyp/.gdignore` 让 Godot 忽略该目录。

## 2. 顶层结构

| 路径 | 来源判断 | 角色 |
|---|---|---|
| `Scenes/`、`Scripts/`、`Art/`、`Audio/`、`Resources/`、`Dialogues/`、`addons/` | 上游 Arcane Quest；其中字体、对话、部分 UI 与四份脚本在 `6b4eb33` 被本地化 | 可玩的游戏基础 |
| `project.godot` | 上游结构，本地化提交改过应用名、字体和语言 | Godot 4.3 工程 |
| `fyp/docs/phase1`、`fyp/docs/phase2`、`fyp/results/phase1`、`fyp/tests/original_game` | `c3f7cab` 新增 | 基线测试与源码分析。测试结果对应提交 `c3f7cab`，不是当前 HEAD |
| `docs/task 3.6` 至 `docs/Task_3.10_Unified_Architecture` | `c3f7cab` 与 `947a016` 纳入仓库 | 研究设计、参考引擎、迁移夹具。不是运行中的后端 |
| `Screenshots/`、`LICENSE`、`README.md` | 上游 | 原始说明与截图 |
| `FYP_README.md` | FYP 新增，内容相对 HEAD 过时 | 项目说明，需以后另行更新 |

仓库内没有独立的废弃源码目录。`Scenes/test.tscn` 与 `Scenes/Levels/playtest.tscn` 存在，主场景是 `res://Scenes/main_menu.tscn`，这两份场景未接入主线。

## 3. 技术栈与插件

| 组件 | 证据 |
|---|---|
| Godot | `project.godot` 的 `config/features` 含 `4.3`。本机二进制 `~/Downloads/Godot.app` 报告 `4.3.stable.official.77dcf97d8` |
| 语言 | 游戏为 GDScript。参考契约为 Python |
| Python | 本机 `python3` 为 3.15.1，`python3.14` 为 3.14.9。参考测试使用 3.14.9，因为其上有 Pydantic 2.14.1 |
| 已安装库 | Pydantic 2.14.1。`fastapi`、`jsonschema`、`pytest` 均未安装。`requirements.txt` 只强制 `pydantic>=2.10,<3`，FastAPI 等被注释为将来的后端依赖 |
| Autoload | `procam`、`Globals`、`DialogueManager`、`SceneManager`、`MusicPlayer` |
| 插件 | Dialogue Manager 2.44.0；Scene Manager 1.1.1；ProCam2D 1.0；Script-IDE 1.4.6（仅编辑器） |

Dialogue Manager 插件内部有用于插件更新检查的 `HTTPRequest`。游戏脚本中没有 `HTTPRequest`。

## 4. 游戏源码规模

主玩法脚本在 `Scripts/`，约 50 个 `.gd` 文件，覆盖玩家状态机、敌人状态机、武器、危险物、门、开关、宝箱、出口、HUD 和关卡控制器。`Scenes/` 含主菜单、序章、火之关、水之关、最终关、尾声、演职员表，以及玩家、史莱姆、武器和互动物体场景。

全库文件类型粗计（含文档与插件，不含 `.git`）：json 244、gd 123、md 122、tscn 55、py 55。Python 文件除 `fyp/tests/original_game/run_tests.py` 外都在 `docs/`。

## 5. 敏感配置

全库未发现 `.env`、`API_KEY`、`OPENAI` 或 `ANTHROPIC` 配置名。没有可输出的凭证。LLM 所需环境变量尚未在代码中定义。
