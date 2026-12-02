# 13 — Independent Audit Handoff

本交接文档供未参与本轮调查的独立研究助手进行全面核查，如实披露所有文件索引、已验证与未验证项、潜在设计矛盾、不利证据及可复现测试命令。

---

## 1. 文件索引与推荐审核阅读顺序

1. `00_executive_summary.md` — 全局概览与完成状态标记（Completed / Partially Completed / Blocked / Not Verified）。
2. `01_literature_and_implementation_review.md` & `08_evidence_matrix.md` — 核实 18 篇文献元数据、实验数值与证据等级映射。
3. `09_research_gap_and_contribution_analysis.md` — 审核与 ALAS、CoAgent、模型修复的真实边界及“假设被否定”的批判性讨论。
4. `02_conflict_taxonomy_specification.md` & `03_validation_specification.md` — 核查冲突分类、非冲突反例及三层验证/Normalizer 红线。
5. `04_repair_scope_identification_specification.md` & `05_local_repair_mechanism_specification.md` — 核查五集合分离、Operation 级粒度、权限强制、振荡检测与 S1 原子保护。
6. `06_valid_content_preservation_specification.md` & `07_preliminary_rq2_evaluation_design.md` — 核查 EVCPR/CVOPR/JSPS 防作弊逻辑与 R1/R2/R3 公平对照设计。
7. `11_design_decision_register.md` & `10_implementation_roadmap.md` — 核查待用户批准项与 Task 3.9/3.10 输入。
8. `12_technical_verification_report.md` + `contracts/` (7 个 Schema) + `examples/` (20 个 JSON) + `scripts/` (6 个 Python 文件) — 复现运行验证。

---

## 2. 最值得独立核实的论文与代码

- **重点核实论文**：
  1. `ALAS` ([arXiv:2511.03094v1](https://arxiv.org/html/2511.03094v1))：重点核查 Table 3 中 `ALAS(GPT-4o) = 66.7%` vs `Single-Agent GPT-4o = 68.9%` 的细微差异（避免过度美化 ALAS），以及 Table 14 的成本节省。
  2. `CoAgent` ([arXiv:2606.15376v1](https://arxiv.org/html/2606.15376v1))：核查 5% 的 A3 自愈误判率与 MTPO 单向通知前提。
  3. `Who&When` ([PMLR v267/zhang25cq](https://proceedings.mlr.press/v267/zhang25cq.html))：核查 53.5% Agent 归因 / 14.2% Step 归因上限。
  4. `IVIE` ([arXiv:2606.13348v1](https://arxiv.org/html/2606.13348v1))：核查 Inspiration 模式 4/8 失败及验证盲区细节。
  5. `CRT` ([arXiv:2611.41382v1](https://arxiv.org/html/2611.41382v1))：核查排除自报置信度与弃权对覆盖率/错误覆盖率的权衡。
- **重点核实代码**：
  - `scripts/repair_engine_poc.py`（确定性验证、权限强制、振荡指纹、保留指标）；
  - `scripts/verify_boundary_cases.py`（对抗反例是否真正测试逻辑而非走形式）；
  - `micaelavaucher/IVIE` (`a6e35e7`, `GPL-3.0`) 与 `MAST` (`a70542e`) 的实际源码细节（本轮仅完成仓库元数据与目录静态核查）。

---

## 3. 未验证内容、访问受限项与不利证据透明披露

- **Blocked / Not Verified（明确未核实）**：
  - `https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation`：无法访问，未对现有项目代码进度作任何假设。
  - `https://github.com/mingyin1/Agents_Failure_Attribution`：本次检索访问受限（Blocked）。
  - `ALAS`、`CoAgent`、`CRT`、`G-KMS`、`KLPEG`、`LLMEGQT`：检索日均未发现可验证的公开代码仓库。
  - `LLMEGQT` (`arXiv:2611.41413v1`) 为 2026-11-30 刚发布预印本，未经同行评审。
- **对推荐方法 (`R3`) 不利的证据与潜在设计矛盾**：
  1. **小世界规模下 `R3` 可能并无净收益**：当 Oakwatch 仅含 ~20 实体时，完整上下文远未超出前沿 LLM 窗口，常规局部修复 `R2` 可能以更少的 LLM 调用次数达到相近的保留率与成功率。
  2. **Manager 范围决策本身存在误判风险**：CoAgent 在简单通知判断上仍有 ~5% 误判；若 Manager 在 `R3` 中遗漏了某个隐式语义依赖实体并将其排除出 `allowed_write_set`，硬性范围锁反而会阻断一次合法修复，迫使触发额外一轮范围扩大。
  3. **纯 Python Schema 校验局限**：沙盒未安装 `jsonschema`，已采用自研 Draft 2020-12 子集校验器通过测试，建议审核者在装有 `jsonschema>=4.20.0` 的环境中复跑 `validate_examples.py`（脚本会自动切换至官方 `jsonschema` 后端）。

---

## 4. 研究假设与工程假设清单

- **研究假设（`H`，待实验检验）**：`H1`（`R3` 相对 `R1` 提升 CVOPR 且维持 RSR）、`H2`（`R3` 相对 `R2` 在跨领域耦合冲突上降低新增冲突率与越界修改率）、`H3`（`R3` 额外范围规划成本在复杂冲突中被局部修复抵消，但在简单单点冲突中可能略高）。
- **工程假设**：(a) 所有专业 Agent 输出均能稳定解析为严格 JSON Schema 补丁并附带 `operation_id`/`task_id`/`agent_id`；(b) Godot 运行时在等待 Python 修复期间不会并发提交新的玩家行为，或若提交导致 `world_version` 递增，系统按预期直接拒绝过期修复包。

---

## 5. 可复现测试命令与待用户确认项

- **已运行测试（全部 PASS）**：
  ```bash
  cd Task_3.8_Research
  python3 scripts/validate_examples.py
  python3 scripts/verify_repair_poc.py
  python3 scripts/verify_preservation_metrics.py
  python3 scripts/verify_boundary_cases.py
  ```
- **未运行测试**：真实 LLM API 的 `R1/R2/R3` Pilot 实验、Layer B 真实语义 Critic 精度测试、Godot 4.3 真实实例化冒烟测试。
- **需用户确认的设计决策**：`DEC-04`、`DEC-07`、`DEC-10`（见 `11_design_decision_register.md`）。
- **Task 3.9 所需直接输入**：`07_preliminary_rq2_evaluation_design.md`、`examples/evaluation_scenarios.json`、`examples/evaluation_ground_truth.json` 及 `10_implementation_roadmap.md`（Phase 2–3）。
