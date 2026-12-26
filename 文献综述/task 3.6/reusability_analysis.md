# File 02 — Reusability Analysis（Task 3.6.2）

**核查日期**：2026-12-02  
**核查范围**：与本项目直接相关的开源游戏项目、学术研究开源实现、Godot 4.3 原生能力及 Python 基础设施库。  
**原则声明**：仅记录实际核实到的仓库结构、许可证、版本与提交哈希；未运行的外部项目绝不宣称已通过运行测试；不修改本项目任何源代码。

---

## 1. 目标游戏基础仓库核查

### 1.1 `HarshNarayanJha/arcane-quest`（底层游戏基础）
- **Repository URL**：[https://github.com/HarshNarayanJha/arcane-quest](https://github.com/HarshNarayanJha/arcane-quest)
- **License**：**GPL-3.0**（强著佐权开源协议，衍生项目若公开发布需兼容 GPL-3.0）
- **Release Version / Commit Hash**：`v1.0.1`（Latest），Latest Commit `b829118`（43 commits，2024 年 GitHub GameOff 2024 提交，后续处于归档/低频维护状态）
- **Programming Language & Engine**：GDScript 96.2%、C# 3.8%；Godot 4.x
- **核实到的仓库目录结构**：
  - `Art/`（像素美术资源，含 Kenney "Scribble Dungeons" CC0、Pixel Art key CC0 等）
  - `Audio/`（BGM 与 SFX）
  - `Dialogues/`（基于 Dialogue Manager 的对话脚本文件）
  - `Resources/Entities/`（Godot `.tres` 实体资源定义）
  - `Scenes/`（游戏场景、地图与角色预制场景）
  - `Scripts/`（角色移动、战斗、武器、交互逻辑）
  - `addons/`（已集成插件：`ProCam2D`、`Dialogue Manager` by Nathan Hoad、`Scene Manager` by GlassBrick、`ScriptIDE`）
  - `project.godot`、`default_bus_layout.tres`、`export_presets.cfg`
- **当前能力 vs. 未来需开发能力区分**：
  - **已有功能（Existing Functionality）**：2D 俯视角移动与碰撞、剑/弓/炸弹基础战斗、TileSet 与美术资源、摄像机（ProCam2D）、静态对话播放（Dialogue Manager）、静态场景切换（Scene Manager）、基础实体资源组织（`Resources/Entities/`）。
  - **需新增开发（New Engineering Required）**：动态世界注册表（`WorldRegistry`）、运行时世界快照导出器（`WorldStateExporter`）、数据驱动地图构建器（基于 `TileMapLayer.set_cell()`）、动态 NPC/敌人/物品工厂（`EntityFactory`）、可执行任务引擎（条件求值器 + 效果执行器）、原子补丁应用与双缓冲回滚控制器（`PatchApplier`）、HTTP 客户端（`AgentBridge`）。
- **关于 `Cx330-cpu/FYP-Dynamic-Game-Generation`**：在 2026-12-02 核查时**无法访问**（私有仓库或 404），因此无法提取该仓库的当前提交哈希与增量改动。

---

## 2. 重点开源学术项目代码核查

### 2.1 PAYADOR（`pln-fing-udelar/payador`）
- **Repository URL**：[https://github.com/pln-fing-udelar/payador](https://github.com/pln-fing-udelar/payador)
- **License**：**GPL-3.0**（与 Arcane Quest 的 GPL-3.0 完全兼容）
- **Release Version / Commit Hash**：`v1.2.0 - Refactor`，Latest Commit `62b75b0`（31 commits，近 3 个月内仍有维护更新）
- **Programming Language & Engine**：Python 63.8%、HTML 36.2%；Gradio Web UI + 可选 Flask 管理端（无图形游戏引擎）
- **核实到的核心文件结构与职责**：
  - `world.py`：核心世界模型（`Item`, `Character`, `Location`, `World`），负责世界状态渲染、转换应用及失败回滚（commit message 核实：`Add negative narration and rollback if transformations cannot be ran`）。
  - `utils/world_serializer.py`：世界状态的 JSON 序列化与反序列化。
  - `models.py`、`prompts.py`：LLM 推理与叙事双模型调用及 Prompt 模板。
  - `admin/world_manager.py`：独立 Flask CRUD API（`http://localhost:5001`）。
  - `data/premade_worlds/`、`data/playthroughs/raw/`：预置 JSON 世界与 JSON 游玩日志样例。
- **完整执行调用链追踪**：
  `app.py / ui.py (Player text)` → `world.py (render symbolic state)` → `models.py / prompts.py (LLM predicts MI-t/UL-t/PM-t)` → `world.py (consistency check + apply / rollback)` → `models.py (narrate updated state)` → `utils/world_serializer.py (persist JSON)`
- **运行状态与增量能力评估**：属于**文本交互小说回合制状态更新**（仅支持预置实体间的物品移动、解锁、玩家移动三类转换，**不支持运行时动态创建新区域/NPC/任务/敌人**）。
- **复用分类**：**Design Reference / Adaptation**（可借鉴其 JSON 序列化规范与转换失败回滚逻辑，但世界模型需按本项目 7 大领域重新建模）。

### 2.2 IVIE（`micaelavaucher/IVIE`）
- **Repository URL**：[https://github.com/micaelavaucher/IVIE](https://github.com/micaelavaucher/IVIE)
- **License**：**GPL-3.0**（与 Arcane Quest 兼容）
- **Release Version / Commit Hash**：`main` 分支（3 commits，2026 年 ICCC 论文随附发布，本科毕设成果）
- **Programming Language & Engine**：Python + Streamlit（`streamlit_app.py`、`main.py`、`src/`、`scripts/`、`testers_playthroughs/`、`requirements.txt`、`Dockerfile`）
- **核实到的核心技术与调用链**：
  `main.py / streamlit_app.py` → 4 阶段 Pydantic 模型生成（Stage 1 `WorldConcept` → Stage 2 `GeneratedWorld` 抽象实体 → Stage 3 物化位置与连接 → Stage 4 `Puzzle` & `BlockedPassage`）→ **Pydantic v2 Schema 校验 + DFS 连通性检查 + 目标可完成性检查 + Correction/Rejection 分级重试** → Turn 0 全量快照 + 后续回合增量日志 → PAYADOR 运行时循环 + ChromaDB RAG 记忆。
- **运行状态与增量能力评估**：支持**离线分阶段增量构建完整文本世界**，但**不支持游戏运行期间由玩家行为驱动的动态新内容生成与局部补丁更新**，且包含本项目明确排除的 ChromaDB RAG 模块。
- **复用分类**：**Adaptation（验证层与 Pydantic 模式可改造复用；不复用其 Streamlit UI 与 RAG 记忆）**。

### 2.3 Word2World（`umair-nasir14/Word2World`）
- **Repository URL**：[https://github.com/umair-nasir14/Word2World](https://github.com/umair-nasir14/Word2World)
- **License**：**Apache-2.0**
- **Release Version / Commit Hash**：`main` 分支（57 commits，无正式 Release Tag，标注 OS supported: Windows）
- **Programming Language & Engine**：Python + Pygame（`main.py`, `word2world/play_game.py`）
- **完整执行调用链**：
  `main.py (OpenAI GPT-4 Turbo 故事/角色/瓦片放置循环)` → 输出离线 `outputs/game_data.json` → `word2world/play_game.py` 读取 JSON 启动静态 2D Pygame 关卡。
- **局限性**：仅支持一次性离线关卡生成，无运行时增量修改、无跨任务依赖管理、强耦合 Pygame 与 OpenAI 旧接口。
- **复用分类**：**Design Reference（仅参考瓦片布局 JSON 表达与可达性检查思路，不建议复用代码）**。

### 2.4 G-KMS、RPGAgent、Orchestrated Reality 源码可用性核查
- **G-KMS（MDPI 2026）**：Data Availability Statement 明确声明**闭源** → 仅可作为 **Design Reference**（迁移其 Schema 规范、白名单与确定性 Normalization 规则）。
- **RPGAgent（CHI '26）**：未发现公开仓库 → **Design Reference**。
- **Orchestrated Reality（arXiv:2606.16014v1）**：论文提及 *WorldLines* artifact，但未提供公开可访问 URL → **Design Reference**（迁移 PDVA 管道、内容哈希与单写入者提交机制）。

---

## 3. Godot 4.3 生态插件与 Python 基础设施库核查

### 3.1 Godot 4.3 原生能力与已集成插件
1. **Nathan Hoad `godot_dialogue_manager`**（已集成在 Arcane Quest `addons/` 中）：
   - **Repository / Commit / License**：[nathanhoad/godot_dialogue_manager](https://github.com/nathanhoad/godot_dialogue_manager)，核实 `docs/Using_Dialogue.md`（commit `40f7ce4`），**MIT License**（完全兼容 GPL-3.0）。
   - **关键运行时能力（E3）**：官方 API 提供 `DialogueManager.create_resource_from_text(string: String) -> Resource`，可在运行时将动态生成的对话文本实时编译为可执行 `DialogueResource` 并通过 `show_dialogue_balloon()` 播放！
   - **核实到的重要限制（`docs/API.md`）**：`create_resource_from_text()` 生成的是临时内存资源，不支持 DialogueManager 自带序列化；因此**必须以本项目的规范 JSON 对话模型作为持久化唯一真相源**，加载或更新时由 GDScript 确定性转译为 Dialogue Manager 文本并调用 `create_resource_from_text()` 编译。
   - **版本注意**：Dialogue Manager v4 要求 Godot 4.6+，本项目使用 Godot 4.3，应**保持 Arcane Quest 内置的 Godot 4.3 兼容版本（v2.x/v3.x）**，不要盲目升级至 v4。
2. **Godot 4.3 原生 `TileMapLayer`、`HTTPRequest` 与 `JSON`（MIT License）**：
   - `TileMapLayer`（Godot 4.3 新引入，替代已弃用的 `TileMap`）：提供 `set_cell(coords, source_id, atlas_coords)`，可直接根据 LLM 生成的瓦片网格或语义房间蓝图在运行时动态绘制新区域并自动生效物理碰撞层（E3，[Godot 4.3 Docs](https://docs.godotengine.org/en/4.3/classes/class_tilemaplayer.html)）。
   - `HTTPRequest` + `JSON.parse_string()` / `JSON.stringify()`：Godot 4.3 内置异步 HTTP 客户端与 JSON 编解码，零第三方插件依赖即可与本地 Python FastAPI 后端通信（E3，[Godot 4.3 HTTP Docs](https://docs.godotengine.org/zh-cn/4.3/tutorials/networking/http_request_class.html)）。
3. **GlassBrick `Scene Manager`**（已集成在 Arcane Quest 中）：
   - 核实历史版本为 AGPLv3/开源插件，适合用于已注册场景间的平滑转场；但动态生成区域无法提前写入静态场景树路径表，因此需在其外层封装 `DynamicRegionLoader` 直接管理运行时 `Node2D` 区域容器的挂载与卸载。

### 3.2 Python Agent Backend 成熟基础设施（Direct Reuse）
| 库/工具 | 仓库 / 官方来源 | 许可证 | 兼容性 | 在本项目中的具体用途 |
| :--- | :--- | :--- | :--- | :--- |
| **Pydantic v2** | [pydantic/pydantic](https://pypi.org/project/pydantic/) | MIT | 极佳 | 定义全部内容模型与 `ContentUpdateBundle`，自动导出 JSON Schema 并执行强类型校验（同 IVIE） |
| **jsonschema** | [python-jsonschema/jsonschema](https://github.com/python-jsonschema/jsonschema) | MIT | 极佳 | 执行 Draft 2020-12 / Draft-7 严格结构验证（同 G-KMS） |
| **FastAPI + Uvicorn** | [fastapi.tiangolo.com](https://fastapi.tiangolo.com/) | MIT | 极佳 | 提供本地 `127.0.0.1:8000` REST API（同 PANGeA 解耦模式），自动生成 OpenAPI 文档 |
| **NetworkX** | PyPI `networkx` | BSD-3-Clause | 极佳 | 将 JSON 实体引用投影为内存有向图，用于 DFS 连通性、循环依赖检测与后续 RQ1/RQ2 依赖分析（同 DepPrompt-RPG） |
| **python-json-patch** | [stefankoegl/python-json-patch](https://github.com/stefankoegl/python-json-patch) | BSD-3-Clause | 良好 | 仅作离线审计 Diff 对比辅助工具；**不作为 LLM 直接输出格式**（原因见 File 03） |

---

## 4. 许可证兼容性检查与技术风险

- **GPL-3.0 传染性提示**：由于底层基础游戏 `HarshNarayanJha/arcane-quest` 采用 **GPL-3.0**，若本项目作为单一耦合仓库发布，整体需兼容 GPL-3.0。MIT（Godot、Pydantic、FastAPI、jsonschema、Dialogue Manager）和 BSD-3-Clause（NetworkX）均与 GPL-3.0 单向兼容；PAYADOR 与 IVIE 同为 GPL-3.0，亦兼容。此外，Godot 客户端与 Python 后端通过本地 HTTP REST 进程间通信天然解耦，也有利于保持清晰的模块边界。
- **验证边界说明**：本次调查已通过 Python 本地脚本验证了本报告附带的 6 个 JSON 样例的语法、SHA-256 哈希与跨对象引用一致性（见 `examples/`）；但尚未在本地 Godot 4.3 编辑器中拉取运行 Arcane Quest 或外部开源项目，故不宣称任何外部代码已通过实时引擎运行测试。

---

## 5. 最终 Reuse / Adapt / Implement 决策矩阵

| 模块 / 组件 | 候选来源 | 复用分类 | 分类理由 |
| :--- | :--- | :--- | :--- |
| 像素美术、TileSet、移动、基础战斗、摄像机 | `HarshNarayanJha/arcane-quest` | **Direct Reuse** | 已在 Godot 4 中实现完整动作 RPG 基础循环 |
| 运行时动态对话编译与弹窗播放 | `nathanhoad/godot_dialogue_manager`（已内置） | **Direct Reuse** | 原生支持 `create_resource_from_text()`，MIT 许可 |
| Schema 校验、数据模型与本地 REST 服务 | Python `Pydantic v2` + `jsonschema` + `FastAPI` + `NetworkX` | **Direct Reuse** | 工业级成熟库，MIT/BSD 许可，零自研必要 |
| 确定性 Normalization 层 + 5 层验证器设计 | `G-KMS` (Design) + `IVIE` (Pydantic/DFS 验证思路) | **Adaptation** | G-KMS 闭源且面向 Unity；IVIE 面向文本 IF；需迁移并适配至本项目 7 领域 JSON 模型 |
| PDVA 增量更新、SHA-256 哈希与失败回滚 | `Orchestrated Reality` (Design) + `PAYADOR` (`world.py`) | **Adaptation** | 原系统面向文本回合制，需改造以支持 2D 动作 RPG 检查点更新与跨对象临时 ID 解析 |
| 动态地图加载、NPC/敌人/物品实例化与任务执行引擎 | Godot 4.3 原生 API (`TileMapLayer`, `PackedScene`) | **Reimplementation Required** | Arcane Quest 为静态关卡架构，必须在 Godot 4.3 中实现数据驱动的 `WorldRegistry`、`PatchApplier`、`EntityFactory` 与 `QuestEngine` |
| 独立图数据库（Neo4j/RDF）、RAG 向量库（ChromaDB/FAISS） | `Ashby-KG` / `IVIE` / `AutoWorldBuilder` | **Not Recommended** | 违反 Section 3.1（Full World State Context）与 Principle 7（Minimal Necessary Complexity） |
| 运行时 LLM 生成/编译引擎代码 | `GROMIT` / `Story2Game` | **Not Recommended** | 违反 *Fixed Mechanics, Generative Content*，安全与可玩性失效率高（20%–40%） |
