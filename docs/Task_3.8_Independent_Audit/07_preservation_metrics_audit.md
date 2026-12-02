# 07 — Content Preservation Metric Audit (Audit Area 7)

**审核范围**：审核 `06_valid_content_preservation_specification.md`、`contracts/preservation_evaluation.schema.json`、`examples/preservation_evaluation.json` 及 `scripts/repair_engine_poc.py::compute_preservation_metrics()`，核查公式、代码、样例一致性与作弊风险。  
**审核依据**：独立脚本 `scripts/audit_preservation_metrics.py` 对 11 个反例与重算场景的真实运行输出（`logs/metric_verification.log`、`machine_readable/metric_verification_results.json`）。

---

## 1. 已确认正确的内容

1. **双层分离方向正确**：明确区分既有有效内容（**EVCPR**，实体级）与本轮有效候选操作（**CVOPR**，操作级），解决了大型既有世界稀释本轮生成成果评估的问题。
2. **基础防作弊门控有效**：在 `M03`（不修复/冲突未解）、`M04`（修复失败）、`M06`（整体拒绝候选包）下，`JSPS` 均正确归零，且 `candidate_rejected=True` 强制将 `CVOPR` 设为 `0.0`（即使调用方误传保留列表）。
3. **单侧零分母处理正确（`M10`）**：当 `|V_candidate| = 0`（如 `SCN-013`）且 `|V_existing| > 0` 时，`cvopr = null` 且 `zero_denominator_status = "NOT_APPLICABLE_EMPTY_SET"`，不触发除零异常。

---

## 2. 发现的问题与反例重算结果（`P1-006` Major）

独立运行 `audit_preservation_metrics.py` 暴露出 **4 项实质指标缺陷**：

| 案例 ID | 反例场景 | 实测输出 (`EVCPR / CVOPR / UMR / JSPS`) | 发现的缺陷与作弊漏洞 |
|---|---|---|---|
| **`M02`** | 100 个既有实体全保留 + 8 个候选有效操作全部被全局重生成覆写 | `1.0 / 0.0 / 0.0741 / 0.5` | **等权稀释缺陷**：本轮 100% 有效候选成果被毁（`CVOPR=0.0`），等权 `JSPS = 0.5*(1.0+0.0)` 仍给出高达 **`0.50`** 的综合分！同时 `UMR` 因合并分母（100+8）被严重稀释为 **`0.0741`**！ |
| **`M05`** | **无人工标记下删除全部候选内容**（结合 `A15` 全删仍过 Layer A 校验） | `1.0 / 0.0 / 0.3333 / 0.5` | **奖励作弊复现**：若缺少外部人工/Oracle 注入 `reward_hacking_flags`，删除全部候选内容依然能获得 **`JSPS = 0.50`** 而非 `0.0`！ |
| **`M08` (`A26`)** | 既有有效集与候选有效集**同时为空** | `None / None / None / 1.0` | **双空集 Bug**：`compute_preservation_metrics()` 第 754 行 `if comps else 1.0` 在两者均为空时错误返回 **`JSPS = 1.0`**（100%），与“空集不得填 1.0”原则直接矛盾！ |
| **`M09`** | 调用方传入重叠集合（同一 ID 同时在 `preserved` 与 `modified` 中） | `1.0 / 1.0 / 1.0 / 1.0` | **缺少输入不变量校验**：函数同时输出 `EVCPR=1.0, CVOPR=1.0, JSPS=1.0` 与 `UMR=1.0`（逻辑自相矛盾）。 |
| **`M07`** | 保留对象 ID 但彻底重写语义内容 | 依赖外部传入 ID 列表 | 函数本身仅做集合交并，未实现自动 payload diff 或语义等价判定；防“保壳重写”完全依赖尚未实现的 Layer C。 |
| **`M11` (`C05`)** | 重算 `examples/preservation_evaluation.json` (`SCN-010`) | `1.0 / 1.0 / 0.0 / 1.0` | 数值虽与样例一致，但前提是将实际发生字段修改的 `reg_sunken_crypt` 与 `reg_whispering_woods` 计入 `v_existing_preserved` 且 `modified_existing=[]`，存在口径矛盾（`P1-008`）。 |

---

## 3. 指标独立性与本科 FYP 适用性评估

- **综合指标 `JSPS` 权重缺乏理论依据**：用 `0.5 * EVCPR + 0.5 * CVOPR` 将两个量级与敏感度截然不同的维度强行平均，会掩盖“修复成功率（RSR）”与“候选内容保留率（CVOPR）”之间的真实权衡（因为几乎所有受控方法在 S1 保护下都能轻易拿到 `EVCPR ≈ 1.0`，使得 `JSPS` 的有效动态区间被压缩到 `[0.5, 1.0]`）。
- **合并分母 `UMR` 失真**：当世界实体从 13 个增长到 100 个时，`UMR` 的分母被无关既有实体主导，失去对候选修改克制程度的区分力。

---

## 4. 推荐指标体系修订方案与验收条件

1. **主要指标（并列报告，不靠单一黑箱总分掩盖权衡）**：
   - **Repair Success Rate (RSR)**（全样本，二元）；
   - **Candidate Valid Operation Preservation Rate (CVOPR)**（直接衡量 RQ2 核心：本轮多智能体有效生成成果保留率，全样本下失败/拒收计 `0.0`，同时并列报告成功子集条件均值）；
   - **Existing Valid Content Preservation Rate (EVCPR)**（作为安全护栏指标，验证未误伤既有世界）。
2. **辅助指标（拆分 UMR，消除大世界稀释）**：
   - 拆分为 **`UMR_existing`**（分母仅含 `|V_existing|`）与 **`UMR_candidate`**（分母仅含 `|V_candidate|`）；
   - 若保留 `JSPS` 作为辅助综合分，须修改为：**双空集返回 `null`**；当 `|V_candidate| > 0` 且 `CVOPR == 0`（全删/全毁候选）时强制 `JSPS = 0.0`（或改用几何平均 `sqrt(EVCPR * CVOPR)` 以消除 0.50 托底）。
3. **代码不变量与自动 Payload Diff**：在 `compute_preservation_metrics()` 中强制断言 `preserved ∩ (modified ∪ removed) == ∅`，并新增自动结构 Diff 辅助函数识别“保 ID 重写”。
- **验收条件**：`M05`, `M08`, `M09`, `A26` 全部通过；`preservation_evaluation.schema.json` 允许 `joint_success_preservation_score` 为 `["number", "null"]`。
- **尚未验证**：语义等价但字面微调内容在真实 LLM 输出中的人工标注一致性（需 Layer C）。
- **最终审核状态**：**CONDITIONAL PASS**（核心双层分离思路正确，但 `P1-006` 的公式稀释与空集缺陷须在正式实验前修订）。
