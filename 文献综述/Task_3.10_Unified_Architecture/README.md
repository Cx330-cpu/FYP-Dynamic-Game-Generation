# Task 3.10 — Unified Technical Architecture (`v1.2.0`)

本交付包是计算机科学本科毕业设计（基于 LLM 的依赖感知多智能体动态游戏内容生成与更新机制）Phase 3 的最终统一技术规范（Unified SDS），整合了 Task 3.6–3.9 与 Task 3.8 独立审核（23 项问题）的全部成果。

## 快速入口
- **Coding Agent 主入口**：`18_system_design_specification.md` 与 `14_coding_agent_instructions.md`
- **审阅与交接总览**：`00_executive_summary.md` 与 `17_audit_handoff.md`
- **权威数据契约**：`contracts/models/*.py`（Pydantic v2 `v1.2.0`）与 `contracts/schemas/*.schema.json`（22 份）
- **迁移后实验数据集**：`migration/migrated_datasets/`（3 世界 + 18 场景）与物理隔离的 `migration/migrated_ground_truth/`（18 份真值）

## 复现全部自动化验证命令
在具备 Python 3.14+ 与 Pydantic v2（实测版本：`Python 3.14.9` + `pydantic 2.14.1`）的环境中运行：

```bash
# 1. 重新导出 22 份 JSON Schema
/opt/homebrew/bin/python3.14 contracts/export_schemas.py

# 2. 重新执行 18 场景迁移（不修改原始 Task 3.9 文件）
/opt/homebrew/bin/python3.14 migration/migrate_experiment_datasets.py

# 3. 运行全部 5 项校验脚本 + 34 项单元测试与对抗回归测试
/opt/homebrew/bin/python3.14 scripts/run_all_checks.py
```

## 验证边界声明
- **已实测通过**：Pydantic v2 契约校验、22 份 JSON Schema 同步、18 场景无损迁移、20 步端到端与 8 步失败拒收实时补丁重放、34 项确定性验证/范围控制/指标/GT 隔离单元测试。
- **未实测（Not Verified）**：Godot 4.3 运行时集成、真实 LLM API 调用、`Cx330-cpu/FYP-Dynamic-Game-Generation` 仓库源码现状、E3-B 真人试玩。
