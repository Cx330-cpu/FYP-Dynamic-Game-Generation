# File 14 — Coding Agent Implementation Instructions（Task 3.10.10）

本规范是交付给所有后续 Coding Agent 的强制执行准则。**严禁单个 Coding Agent 在单次会话中未经验证地试图一次性实现整个 FYP。** 每次只领取 `implementation_tasks/` 中的一个任务（按前置依赖顺序，首选从 `IMP-400` 开始）。

## 1. 强制 15 步开发纪律

1. **首先实地检查真实仓库**：运行 `git status`、`git log -n 5`、`project.godot` 与目录扫描，确认当前真实实现进度，绝不假设仓库仍停留在原始 Arcane Quest 状态。
2. **读取最终 SDS 主文档**：精读 `18_system_design_specification.md` 及当前任务对应的专题规范（如 `04_unified_data_contracts.md`、`06_rq1_*`、`07_rq2_*`），无需回溯阅读旧的 Task 3.6–3.9 历史草稿。
3. **核对 As-is 与 Target 差异**：对照 `10_repository_structure.md` 标明哪些已有代码可 `Reuse As-is` 或 `Adapt Existing`。
4. **严格锁定任务范围**：核对 `implementation_tasks/IMP-*.md` 中的 Objective、Constraints 与 Explicit Non-goals，不得越界改动无关模块。
5. **复用优先，杜绝重复实现**：直接复用 Task 3.10 已验证的 `contracts/models/*.py` 与 `contracts/engine/*.py` 核心逻辑，严禁在项目中维护多份 `WorldRegistry`、`PatchProcessor` 或 `Validator`。
6. **严守统一契约 `v1.2.0`**：Pydantic v2 模型为唯一权威源；若必须调整模型字段，须同步运行 `export_schemas.py` 并更新测试，严禁手改 JSON Schema。
7. **完成指定任务实现**：遵循五层依赖方向红线（见 `02_system_architecture.md`），绝不引入外部图数据库、向量数据库或运行时 GDScript 代码生成。
8. **编写并补充自动化测试**：为新增代码补充正例、反例及对应 `AT-*` 验收测试，严禁用读取静态 JSON 的伪测试冒充实时引擎测试（防 `P2-004` 复发）。
9. **真实执行测试**：在终端实际运行 `pytest` / `unittest` / Godot headless 测试并保留真实退出码与输出日志。
10. **提供修改文件清单**：明确列出本次新增、修改、删除的全部文件路径与职责。
11. **提供实测结果摘要**：如实报告通过/失败用例数、运行环境与复现命令。
12. **诚实列出尚未验证内容**：凡未在真实 Godot 4.3 或真实 LLM API 中执行的部分，一律标为 `NOT_VERIFIED` 或 `NOT_EXECUTED`。
13. **更新 Master Issue Register**：仅将本任务已实现并实测通过的 `MI-*` 状态从 `Unit-tested`/`Addressed in Design` 推进至 `Implemented` / `Integration-tested` / `Closed`。
14. **严禁擅自修改研究设计**：不得私自增减 Agent 数量、改变 E1 关闭 RQ2 的边界、启用 E2-B 全局回退、放宽 Ground Truth 隔离或恢复 JSPS 为主指标。
15. **严禁通过降低测试要求关闭缺陷**：任何 P0/P1 对抗测试（如 `P0-001`–`P0-005`）失败必须修复业务逻辑，绝不允许删改断言蒙混过关。

## 2. 推荐起步顺序

- **会话 1**：执行 `IMP-400`（仓库盘点，输出实际 As-is 报告）。
- **会话 2（可并行）**：执行 `IMP-601`（移植 Python `v1.2.0` 契约、PatchProcessor 与 FastAPI 骨架）与 `IMP-401`（Godot `WorldRegistry` 与跨语言哈希）。
- **会话 3**：执行 `IMP-602`（Layer A Validator + Budget/ModelClient）与 `IMP-501`（Godot 加载器与原子提交）。
- **会话 4**：执行 `IMP-701`（G1 Single-Agent 与 Thin Vertical Slice 实机联调）。
- **会话 5–7**：依次完成 `IMP-801/802`（RQ1）、`IMP-901/902`（RQ2）与 `IMP-1001`（Experiment Runner），随后在研究人员完成 `DEC-U10` 模型选型与 `MI-024` 人工真值审核后启动 `IMP-1002` Pilot 实验。
