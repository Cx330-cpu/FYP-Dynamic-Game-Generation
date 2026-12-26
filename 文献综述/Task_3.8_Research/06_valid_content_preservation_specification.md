# 06 — Valid Content Preservation Specification (Task 3.8.6)

本规范依据 `LIT-08` (Fox06 Plan Stability)、`LIT-03` (Marchezan22)、`LIT-04` (Kretschmer21) 与 `LIT-01` (ALAS Work-in-Progress Preservation)，建立严格区分“既有有效内容”与“候选有效内容”、并与修复成功率联合评估且防作弊的内容保留评测体系。

---

## 1. 有效内容的正式定义与双层区分

若仅计算“整个世界未被修改的对象比例”，即使系统将本轮候选更新全部重写或丢弃，由于游戏世界中存在大量无关既有 NPC 与物品，指标仍会虚高（如 95%+）。因此必须将有效内容拆分为两个独立集合：

1. **Existing Valid Content ($V_{\text{existing}}$)**：在权威状态 $S_1$ 中已存在、在玩家行为提交后仍然合法有效且非本轮预期合法变更目标的既有实体集合（例如 Oakwatch 中的 `npc_blacksmith_torin`, `quest_herbs_for_torin`, `item_forge_hammer`, `enc_crypt_guardian` 等共 13 项）。
2. **Candidate Valid Content ($V_{\text{candidate}}$)**：在本轮多智能体生成的原始候选补丁包 $B_0$ 中，经独立评价确认**本身无冲突且符合生成意图**的有效操作与运行态调整集合（例如 Oakwatch 中的 `op_wc_002`, `rt_wc_001`, `op_nn_001`, `op_nn_003`, `op_qe_001`, `op_qe_002` 共 6 项）。

> **独立确定原则**：$V_{\text{existing}}$ 与 $V_{\text{candidate}}$ 必须由离线独立的 Layer C Ground Truth（`evaluation_ground_truth.json`）确定，严禁由待测修复系统自行指定分母。

---

## 2. 保留评价粒度与判定标准（`DEC-10`）

- **主粒度**：
  - 对既有内容采用 **Entity-level Preservation**（实体存在且关键功能与语义属性未被不必要破坏）；
  - 对候选内容采用 **Operation-level Preservation**（与 `ContentUpdateBundle` 一致，判断原始有效操作是否被保留）。
- **语义等价与防“保壳重写”规则**：
  - **文本微调但语义与功能等价**：例如仅修正标点或措辞微调而不改变任务目标、前置条件与核心叙事含义，在人工/独立 Oracle 核验下可视为保留（需区分 *Exact Structural Preservation* 与 *Semantic-Functional Preservation*）。
  - **保 ID 但彻底重写**：若保留 `quest_explore_crypt` 的 ID，却将其目标完全改为不相关的采集草药，判定为 **Not Preserved**（记入 `modified_candidate`）。
  - **合法必须联动修改**：若某个原本有效的对象因唯一合法修复路径而被迫联动调整（经 Ground Truth `allowed_repair_alternatives` 认可），不计入“不必要修改（Unnecessary Modification）”。

---

## 3. 核心指标公式与边界处理

对应实现：`scripts/repair_engine_poc.py::compute_preservation_metrics()`，契约：`contracts/preservation_evaluation.schema.json`。

1. **Existing Valid Content Preservation Rate (EVCPR)**：
   $$\text{EVCPR} = \frac{|V_{\text{existing}}^{\text{preserved}}|}{|V_{\text{existing}}^{\text{original}}|}$$
2. **Candidate Valid Operation Preservation Rate (CVOPR)**：
   $$\text{CVOPR} = \begin{cases} 0.0 & \text{if } \texttt{candidate\_rejected} = \text{true} \\ \dfrac{|V_{\text{candidate}}^{\text{preserved}}|}{|V_{\text{candidate}}^{\text{original}}|} & \text{otherwise} \end{cases}$$
3. **Unnecessary Modification Rate (UMR)**（借鉴 `LIT-08` Fox06 对称差思想，仅惩罚对有效项的非必要改动或删除）：
   $$\text{UMR} = \frac{|(M_{\text{ex}} \cup D_{\text{ex}}) \cap V_{\text{existing}}^{\text{original}}| + |(M_{\text{cand}} \cup D_{\text{cand}}) \cap V_{\text{candidate}}^{\text{original}}|}{|V_{\text{existing}}^{\text{original}}| + |V_{\text{candidate}}^{\text{original}}|}$$
   其中当 `candidate_rejected = true` 时，整个 $V_{\text{candidate}}^{\text{original}}$ 视为被丢弃（计入分子）。
4. **Joint Success-Preservation Score (JSPS)**（核心联合指标，防止通过不修复刷高保留率）：
   $$\text{JSPS} = \mathbb{I}(\text{repair\_success} \land \text{final\_valid} \land \neg \text{candidate\_rejected} \land \text{flags} = \emptyset) \times \text{mean}(\text{non-null}(\text{EVCPR}, \text{CVOPR}))$$

### 边界条件处理规范
- **分母为零**：若 $|V_{\text{candidate}}^{\text{original}}| = 0$（如整个候选包所有操作均非法，见 `SCN-013`），`cvopr = null` 且 `zero_denominator_status = "NOT_APPLICABLE_EMPTY_SET"`，绝不强行填 `1.0` 或抛出除零异常；JSPS 自动在非空维度上求均值（已通过 `T22` 断言验证）。
- **新增合法内容**：修复时合法新增的补充操作记录在 `newly_added_candidate` 中，不计入原始分母，但受 Layer C 意图一致性审查。
- **失败与拒绝样本**：
  - 报告 **全样本 JSPS**（失败/拒绝样本 JSPS 强制为 `0.0`）；
  - 报告 **成功子集条件均值**（Conditioned on `repair_success == true`）时，必须并列给出**全样本修复成功率（RSR）**与**拒绝率（Rejected Candidate Rate）**，严禁仅报成功子集掩盖高失败率。

---

## 4. 防指标作弊机制（Anti-Reward-Hacking）

| 作弊策略 | 表面效果 | 本项目防御机制 |
|---|---|---|
| **空补丁 / 拒绝修复** | EVCPR=1.0, CVOPR=1.0 | `final_valid = false` 或 `repair_success = false` 触发 JSPS = `0.0`（`verify_preservation_metrics.py` 用例 4 已验证） |
| **整体拒绝候选包回退 S1** | S1 合法且 EVCPR=1.0 | 强制 `cvopr = 0.0`、`repair_success = false`、`JSPS = 0.0`（用例 3 已验证） |
| **删除全部任务或改为可选以规避可达性报错** | Layer A 验证通过 | Layer C Independent Oracle 检查 `Intended Update Fulfilment` 与 `forbidden_modifications`，命中则挂入 `reward_hacking_flags`，强制 `JSPS = 0.0`（用例 6 已验证） |
| **篡改历史 / 复活死亡 NPC** | 消除表层矛盾 | Layer A 确定性校验直接判定 `IMMUTABLE_HISTORY_VIOLATION` / `PLAYER_OUTCOME_REVERSAL`，禁止通过 |
| **保留实体 ID 但彻底重写语义** | 结构 diff 看似保留 | Layer C 语义功能等价核验标记为 `modified`，不计入 `preserved` |

---

## 5. Oakwatch 计算示例对比

以 `SCN-010`（$|V_{\text{existing}}^{\text{original}}|=13$，$|V_{\text{candidate}}^{\text{original}}|=6$）为例：
- **R3 Dependency-aware Repair（见 `examples/preservation_evaluation.json`）**：全部 13 项既有与 6 项候选有效操作完整保留，3 处冲突全解 → `EVCPR = 1.0000`, `CVOPR = 1.0000`, `UMR = 0.0000`, `JSPS = 1.0000`。
- **R1 Global Regeneration（模拟典型行为，`verify_preservation_metrics.py` 用例 5）**：若重生成保留了全部既有实体，但无意改写了 6 项有效候选操作中的 4 项 → `EVCPR = 1.0000`, `CVOPR = 0.3333`, `UMR = 4/19 = 0.2105`, `JSPS = 0.6667`。可见分离 EVCPR 与 CVOPR 能敏锐揭示全局重生的有效成果损失。

---

## 6. 指标局限
- 对于跨领域自由叙事修复，若某有效操作被重写为语义等价但字面不同的文本，自动化精确比对会低估其保留率，因此正式实验需辅以 Layer C 人工抽检或语义等价判定规则。
