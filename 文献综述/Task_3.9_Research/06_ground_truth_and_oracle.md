# File 06 — Ground Truth, Annotation Protocol and Independent Evaluation Oracle (Task 3.9.6a)

## 1. Ground Truth 物理隔离与访问边界
- **独立目录**：所有评价真值存放于 `ground_truth/rq1/` 与 `ground_truth/rq2/`，与 `datasets/` 物理分离。
- **白名单输入构建**：`scripts/verify_ground_truth_isolation.py` 中的 `build_agent_input()` 仅放行 `RQ1_ALLOWED_KEYS` / `RQ2_ALLOWED_KEYS` 白名单字段，并对构建结果递归扫描 17 个禁用 GT 键（含 `expected_impact_set`, `must_inspect_entities`, `confirmed_conflicts`, `allowed_repair_alternatives`, `reference_repair_patch` 等）。
- **对抗验证**：已通过 3 组人为注入 GT 泄露的反例测试（静态与构建层均被拦截）；**但运行态真实 LLM Prompt 装配层尚未实现**，须在 Task 3.10 编码后复测。

## 2. 标注来源声明与七步人工审核流程
当前 `ground_truth/` 下的 18 份标注文件均明确标记为：
`source: "LLM-assisted Draft Annotation — Requires Human Review"`，`reviewer_status: "UNREVIEWED"`。

正式实验前必须按 `ground_truth/annotation_protocol.md` 完成 7 步人工审核：
1. 核对 $S_0/S_1$ 世界事实与历史；
2. 核对玩家行为是否符合引擎能力与状态增量；
3. 核对 RQ1 影响六分集合或 RQ2 冲突证据；
4. 核对功能可玩性与反规避约束；
5. 核对多合法修复路径及各路径分母豁免集合（防止如原 `SCN-010` 那样误罚合法替代解）；
6. 标注 `uncertainty`（`low|medium|high`）与争议项；
7. 使用 `ground_truth/annotation_review_template.json` 记录审核并冻结版本。若本科 FYP 仅有 1 位人工审核者，必须如实报告单标注者局限，**严禁虚构第二标注者或 Cohen's $\kappa$**。

## 3. 多种合法答案的表达机制
动态 RPG 不存在唯一标准剧情或唯一修复补丁，因此：
- **RQ1**：评价核心聚焦于客观可判定的 `must_inspect_entities` 检查集、`protected_existing_entities` 未受影响保护集与 `required_functional_constraints` 硬约束，将 `optionally_modifiable_entities` 设为中性区（不计 FP/FN），开放 `allowed_new_content_types`。
- **RQ2**：为每个冲突场景提供 `allowed_repair_alternatives` 列表，每条替代路径显式声明 `exempt_candidate_ops` 与 `exempt_existing_entities`（例如 `pilot_rq2_006` 的 `ALT-A` 与 `ALT-B` 各自豁免其合理联动修改项），并允许人工审核接纳列表外但满足全部约束的新合理方案。

## 4. Independent Evaluation Oracle（Layer C）设计
必须严格区分系统运行期的 **Runtime Validator（Layer A+B）** 与离线研究评价的 **Independent Evaluation Oracle（Layer C）**：

| 维度 | Runtime Validator（在线） | Independent Evaluation Oracle（离线） |
|---|---|---|
| **用途** | 决定候选包是否允许提交给 Godot 引擎 | 产出用于论文统计的客观实验指标 |
| **输入权限** | 仅访问 $S_1$、候选包与引擎白名单（无 GT） | 访问冻结候选包、状态 Diff、独立规则集、GT 与人工评分 |
| **核心检查** | Schema、引用、写冲突、历史保护、锁钥 BFS、可选语义 Critic | 独立复检全部硬不变量 + 基于实际状态 Diff 的越界检查 + 反全删规避 + 多替代解匹配 + 人工意图/连贯性评分 |
| **共同错误风险** | 若 Layer A 与 Layer C 共享完全相同代码，共同 Bug 会双向漏检 | `scripts/verify_scenario_consistency.py` 作为独立于 Task 3.8 PoC 的第二套确定性实现，并结合人工抽检降低共因风险 |

## 5. LLM-as-a-Judge 可靠性与偏差控制（可选辅助）
依据 `EV-08`（Zheng et al., 2023），本项目默认将 LLM Judge 设为**关闭/可选辅助**（`configs/evaluation_oracle.json` 中 `enabled: false`），绝不充当无误差真值。若在正式实验因人工预算受限而启用辅助语义评分，必须满足：
1. 固定独立模型版本（尽可能与被测生成模型分属不同模型家族以缓解自增强偏差）；
2. 隐藏架构标识（Blind A/B/C）；
3. 随机化或对称交换呈现顺序（缓解位置偏差）；
4. 强制要求输出逐字世界证据与不确定标记（`UNCERTAIN` 转交人工）；
5. 抽取人工核验子集计算实测一致率（当前尚未执行，严禁虚构数值）。
