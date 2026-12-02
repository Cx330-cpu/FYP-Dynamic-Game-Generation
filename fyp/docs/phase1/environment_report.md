# 环境与项目完整性报告

证据级别：命令输出为 **RUNTIME VERIFIED**；与 `upstream-original` 的文件对比为 **SOURCE VERIFIED**。检查时间：2026-12-01。工作目录即本仓库根目录。

## 环境

| 项目 | 记录 |
|---|---|
| 工作目录 | `FYP-Dynamic-Game-Generation`（Desktop 下的 COMP3050 课程目录） |
| 系统 | macOS 27.2.1 (build 26B131)，Darwin 27.2.0，`arm64` |
| 机器 | MacBook Pro，Model Identifier `Mac17,9`，Apple M5 Pro，48 GB |
| Godot | `/Users/tongbingwen/Downloads/Godot.app/Contents/MacOS/Godot` |
| Godot 版本 | `4.3.stable.official.77dcf97d8`（universal binary，实际运行为 arm64） |
| Python | 3.15.1 |
| Git | 2.56.0 |
| 当前分支 | `development`，跟踪 `origin/development` |
| HEAD | `c3f7cabf326efc32ee13f02e4cb84eee86487c1e` |
| 提交说明 | `docs: initialise FYP documentation and upstream attribution` |
| `upstream-original` | `b829118e44e770cd7772a2ff0e9a1d835a53c4d9` |
| `origin` | `https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation.git` |
| `upstream` | `https://github.com/HarshNarayanJha/arcane-quest.git` |

`PATH` 中没有 `godot` 或 `godot4`。测试使用上面的绝对路径。

## Git 完整性

测试开始前的 `git status --porcelain` 只有未跟踪目录 `fyp/`。`git diff` 与 `git diff --cached` 为空。

`git diff --name-status upstream-original HEAD` 只有：

- `A FYP_README.md`
- `A THIRD_PARTY_NOTICES.md`

游戏脚本、场景、对话、资源和 `project.godot` 与 `b829118` 一致。本次任务随后改写了上述两个说明文件，并继续在未跟踪的 `fyp/` 中写入测试与报告。没有 `git commit`、`git push` 或分支切换。

`git submodule status` 无输出。`.gitattributes` 只有 `* text=auto eol=lf`，没有 Git LFS 跟踪规则。`git lfs ls-files` 为空。仓库不是通过 submodule 或 LFS 拉取资源。

## 项目配置

`project.godot`：

- `config/name` = `Arcane Quest`
- `config/version` = `v1.0.1`
- `config/features` = `4.3`、`Forward Plus`
- `run/main_scene` = `res://Scenes/main_menu.tscn`
- `run/disable_stdout` = `true`（因此探针只在临时副本里把这一项改为 `false`）

Autoload，按文件中的顺序：

1. `procam` → `addons/ProCam2D/scripts/autoload.gd`
2. `Globals` → `Scripts/Helpers/Globals.gd`
3. `DialogueManager` → `addons/dialogue_manager/dialogue_manager.gd`
4. `SceneManager` → `addons/scene_manager/SceneManager.tscn`
5. `MusicPlayer` → `Scenes/music_player.tscn`

启用的编辑器插件：ProCam2D 1.0、Dialogue Manager 2.44.0、Scene Manager 1.1.1、Script-IDE 1.4.6。

已安装 Godot 4.3.stable 与 `config/features` 中的 4.3 一致。本次没有升级引擎。

## 目录

游戏内容在 `Art/`、`Audio/`、`Dialogues/`、`Resources/`、`Scenes/`、`Scripts/`、`addons/`、`Screenshots/`。研究文件只在 `fyp/`，且 `fyp/.gdignore` 让 Godot 扫描主工程时跳过该目录。`.godot/` 是本机编辑器缓存，不在 Git 跟踪范围内。

`upstream-original` 的跟踪文件数为 440。仓库中已有 `.import` 文件 116 个，说明资源曾经在编辑器中导入过。测试在不含 `.godot` 的临时副本上重新导入，不依赖这份本机缓存。

## 缺失资源

三份已跟踪的 `.import` 没有对应源文件，场景也没有引用它们的 UID：

- `Audio/Music/Level1.wav`
- `Audio/SFX/Minimalist5.wav`
- `Audio/SFX/bow-release-bow-and-arrow-4-101936.mp3`

这是仓库完整性问题，不是本次测试删掉的文件。见测试 `orphan_imports`。

## 启动

在隔离副本中：

- 第一次 `--import` 退出码 0。日志里有 99 条首次导入缓存缺失信息。这是空 `.godot` 目录的首次导入现象。
- 第二次 `--import` 退出码 0，功能性诊断为 0。113 个有源文件的导入目标都生成了缓存。
- 默认主场景 `--quit-after 120` 退出码 0，没有脚本解析错误或加载失败。
- 五个 Autoload 都进入 ready。121 个 GDScript、70 个场景/资源/对话、108 个其他已导入资源全部 `ResourceLoader.load` 成功。
- 主菜单实例化后 Help 面板初始隐藏，按下 Help 后显示，Play 连接到 `start_game`。

历史的 ProCam2D 加载失败在本次 headless 运行中没有复现。退出时 Godot 仍报告 1 个资源仍在使用（`shutdown_leak`）。这是进程退出清理问题，不是启动失败。

测试前后，`git status` 没有出现任何原始游戏文件的修改。
