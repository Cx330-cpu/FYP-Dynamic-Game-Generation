# Task 3.9 — Integrated Experimental Design

完整交付物目录结构：
- `00_executive_summary.md` – `16_audit_handoff.md`：17 份 UTF-8 Markdown 技术研究报告
- `datasets/`：3 个基础世界（含 42 实体中等规模世界）、18 个完整可执行场景（Development + Pilot RQ1/RQ2）、Held-out 封存协议、4 份连续游戏高层策略及 `manifest.json`
- `ground_truth/`：物理隔离的 18 份评价真值草案（均标记待人工审核）、标注协议、审核模板与 Oracle 约束
- `configs/`：13 份机器可读实验与预算配置文件
- `contracts/`：7 份实验相关 JSON Schema 及 `contract_integration_notes.md`（供 Task 3.10 对接）
- `scripts/`：8 份零外部依赖 Python 3.9+ 验证与指标计算脚本（运行 `python3 scripts/run_all_checks.py`）
- `synthetic_examples/`：显式标记为合成测试数据的运行记录与指标输出样例

快速复现验证：
```bash
python3 scripts/run_all_checks.py
python3 scripts/estimate_experiment_budget.py
```
