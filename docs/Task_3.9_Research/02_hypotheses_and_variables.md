# File 02 — Research Hypotheses and Experimental Variables (Task 3.9.2)

> **正式 Proposal 对齐声明**：当前工作区未发现正式 Project Proposal 原文文件。本文件采用研究人员提供的 RQ1 与 RQ2 定义作为基准；若正式 Proposal 措辞存在差异，须由研究人员核对后同步更新，本阶段不新增任何独立研究问题。

## 1. RQ 与实验变量总映射表

| 正式 RQ | 核心假设 ID | 自变量 (IV) | 主要因变量 (Primary DV) | 控制变量 (CV) | 实验组 | 评价方法 | 潜在混淆变量 |
|---|---|---|---|---|---|---|---|
| **RQ1**（依赖感知多智能体协调） | `H1.1`, `H1.2`, `H1.3` | 协调与依赖机制（`G1` vs `G4`；条件消融 `G2`, `G3`） | Impact F1 (Inspection Set)、First-pass Validation Rate、Bounded Functional Playability | 相同 $S_0/S_1$、$O_p$、引擎白名单、模型版本、温度、输出契约、禁用 RQ2 修复 | Pilot: `G1, G4`；Post-Pilot: `G2, G3` | 配对受控实验（E1）+ 独立 Layer C Oracle | 总 Token/调用次数差异、Prompt 工程质量、世界规模 |
| **RQ2**（依赖感知冲突识别与修复） | `H2.1`, `H2.2`, `H2.3` | 修复机制与依赖范围辅助（`R1` vs `R2` vs `R3`；条件消融 `R3_NO_DEP`） | `RSR`、`CVOPR`、`EVCPR`（三项并列） | 相同冻结冲突候选包、相同 $S_1$、相同冲突报告、统一安全约束、统一禁用全局回退 | Pilot: `R1, R2, R3`；Post-Pilot: `R3_NO_DEP` | 检测评估（E2-A）+ 冻结候选配对修复（E2-B）+ Layer C Oracle | 权限锁与依赖提示耦合、修复轮次调用差异、注入冲突代表性 |

## 2. 收敛后的核心研究假设（全部标记为待验证假设 `H`）

### RQ1 核心假设（3 项）
1. **`H1.1`（间接影响识别假设）**：在包含跨领域或 2 跳及以上依赖的场景中，显式依赖辅助与语义推理结合的架构（`G4`）在必须检查实体集合（`must_inspect`）上的召回率与 F1 高于单智能体基线（`G1`）。
   - *支持条件*：`G4` 在多跳场景（如 `pilot_rq1_004/005/006`）上场景级配对 Impact F1 均值差 $>0$ 且 95% Bootstrap CI 不含负向退化，同时无更新场景（`pilot_rq1_001`）不显著增加误报。
   - *否定条件*：`G1` 在全量 JSON 上下文下达到与 `G4` 相当或更高的 F1，或 `G4` 因显式图噪声引入大量 FP 导致 Precision 显著下降。
   - *无显著差异解释*：在中小型世界规模下，前沿 LLM 上下文注意力已足以覆盖 2 跳结构，显式依赖图收益可能仅在更大世界规模显现。
2. **`H1.2`（跨领域一致性与可玩性假设）**：在禁用 RQ2 修复时，`G4` 产出的初始候选补丁在公共确定性验证首次通过率与有界功能可玩性通过率上高于 `G1`。
   - *控制与混淆*：`G4` 天然调用更多次 LLM，因此必须通过补充 Compute-matched 对照（给予 `G1` 等量 Token 预算）检验收益是否仅来自算力增加。
3. **`H1.3`（协调开销权衡假设）**：`G4` 的多阶段协调会带来高于 `G1` 的总输入 Token 消耗与调用次数，在简单或单域场景中端到端延迟可能高于 `G1`。
   - *检验意义*：诚实量化多智能体“协调税”（依据 `EV-05`），为系统部署提供成本–质量帕累托依据。

### RQ2 核心假设（3 项）
1. **`H2.1`（候选有效内容保留假设 — `R3` vs `R1`）**：在相同冻结冲突候选包上，依赖感知局部修复（`R3`）相比全局重生成（`R1`）能显著提高 `CVOPR`，同时保持不明显劣于 `R1` 的 `RSR`。
   - *否定条件*：`R3` 因范围约束过紧导致 `RSR` 显著低于 `R1`，出现“保得住但修不好”的退化。
2. **`H2.2`（既有内容保护与少引新冲突假设 — `R3` vs `R2`）**：在多跳或耦合冲突场景中，`R3` 相比常规局部修复（`R2`）能降低修复后新增冲突率并维持更高或相当的 `EVCPR`/`CVOPR`。
   - *混淆变量隔离*：`R3` 相对 `R2` 同时引入了“显式依赖提示”与“多智能体权限锁”。若 Pilot 显示 `R3 > R2`，须通过可选消融 `R3_NO_DEP` 进一步隔离显式依赖信息的独立贡献。
3. **`H2.3`（局部修复成本边界假设）**：在中等规模世界或多操作候选包中，`R3` 相比 `R1` 可减少输出 Token，但在单一局部冲突中，Manager 范围规划的额外调用可能使 `R3` 总 Token 高于 `R2`。

## 3. 终点指标分层与多重比较风险控制

为避免选择性报告（Cherry-picking）和过度多重比较（Multiple Testing Inflation），在实验运行前冻结以下四层指标分类：

| 层次 | RQ1 (E1) | RQ2 (E2-B) | 报告与检验策略 |
|---|---|---|---|
| **Primary Outcomes（主要终点）** | 1. Impact Identification F1 (`must_inspect`)<br>2. First-pass Validation Rate<br>3. Bounded Functional Playability Rate | 1. `RSR`（全合格样本）<br>2. `CVOPR`（全样本与成功样本并列）<br>3. `EVCPR`（锚定 $S_1$） | 全部主终点必须完整报告（无论正负）；正式实验仅对主终点实施 Holm–Bonferroni 校正后的假设检验 |
| **Secondary Outcomes（次要终点）** | Impact Precision/Recall、No-update Exact Match、Unnecessary Modification Count、Cross-domain Conflict Count、Latency、Tokens、LLM Calls | Remaining Conflict Count、New Conflict Rate、Candidate/Existing Unnecessary Mod Rate、Intended Update Fulfilment、Latency、Tokens、LLM Calls、Iterations、Scope Expansions | 报告描述统计、效应量与 Bootstrap 区间，用于解释机制权衡，不单独作为否定/确认主假设的唯一依据 |
| **Exploratory Outcomes（探索性终点）** | Task Graph Validity（仅 MAS 内部指标，不与 G1 跨组比较）、Replanning Trigger Rate | E2-A Detection Precision/Recall/FPR、E3-A 连续一致性衰减、E3-B 玩家体验问卷 | 明确标注为探索性分析，不作因果推断 |
| **Engineering Acceptance（E0 工程指标）** | Schema 合规、哈希匹配、GT 隔离检查、PoC 单元测试 | 确定性冲突复现、指标单元测试、配置一致性校验 | 仅用于确认实验基础设施就绪，不计入研究结论 |
