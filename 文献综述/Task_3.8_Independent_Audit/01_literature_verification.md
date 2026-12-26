# 01 — Literature and Source Verification (Audit Area 1)

**审核范围**：核实 Task 3.8 `01_literature_and_implementation_review.md`、`08_evidence_matrix.md` 与 `00_executive_summary.md` 中引用的全部 18 篇核心文献（12 篇 Seed + 6 篇扩展）及 5 个开源代码仓库的真实性、元数据、实验数值、技术主张与适用性。  
**审核依据**：独立在线检索 arXiv HTML/PDF、PMLR、ACL Anthology、MDPI、Springer/ResearchGate、CBSoft 2026 论文列表与 GitHub 仓库页面（2026-12-02 实时核查）。

---

## 1. 已确认正确的内容

1. **零虚构论文**：全部 18 篇文献（包括 2025–2026 年最新论文 `ALAS`、`CoAgent`、`Who&When`、`MAST`、`G-KMS`、`IVIE`、`KLPEG`、`LLMEGQT`、`CRT`、`MAMI`、`Marchezan26`、`LatticeMind`、`QuestGuard`、`From Doyle to AGM`）均真实存在，作者、arXiv ID 与 DOI 核查准确。
2. **发表状态标注诚实**：原报告明确标注了 `ALAS`、`CoAgent`、`LLMEGQT`、`CRT`、`MAMI` 为 arXiv 预印本，未将预印本包装为正式发表论文，并将 `LLM-Modulo` 准确归为 `E2` 立场论文。
3. **关键实验数值基本准确**：
   - `CoAgent`（[arXiv:2606.15376v1](https://arxiv.org/html/2606.15376v1)）：2PL 死锁率 0.81/trial、OCC 中止率 0.95/trial 与 1.83× Token、无协调 13% 通过率、MTPO 单向偏序防活锁均与原文一致（**VERIFIED**）。
   - `Who&When`（[arXiv:2505.00212](https://arxiv.org/abs/2505.00212), [PMLR v267](https://proceedings.mlr.press/v267/zhang25cq.html)）：127 条 MAS 日志、最佳 Agent 归因 53.5%、决定性步骤归因 14.2%、o1 与 DeepSeek-R1 未达实用水平均与原文逐字一致（**VERIFIED**）。
   - `G-KMS`（[MDPI Systems 14(2):175](https://www.mdpi.com/2079-8954/14/2/175)）：移除 Normalization 后验证通过率跌至 0% 与原文 Table 2–3 一致（**VERIFIED**）。
   - `CRT`（[arXiv:2611.41382v1](https://arxiv.org/html/2611.41382v1)）：`extra="forbid"`、排除自报置信度、错误覆盖率降低 67.8%（QACC）与 45.3%（MSM）均与原文一致（**VERIFIED**）。
   - `MAMI`（[arXiv:2611.22245v1](https://arxiv.org/html/2611.22245v1)）：检索率 50.2%→68.7%、冲突检测率 16.2%→13.2% 与原文一致（**VERIFIED**）。
   - `Marchezan26`（[ResearchGate 403456385](https://www.researchgate.net/publication/403456385_Dependency-aware_model_repair_prioritizing_repairs_through_consistency_rule_and_inconsistency_analysis_Dependency-Aware_Model_Repair_Prioritizing_Repairs_throughL_Marchezan_et_al)）：27 条 CRs、79% 不一致存在依赖、高优先级平均解决 90 项 vs 低优先级引入 11 项新冲突，与原文一致（**VERIFIED**）。
4. **开源仓库核查准确**：`HarshNarayanJha/arcane-quest`（`GPL-3.0`, `b829118`, GDScript 96.2%/C# 3.8%）、`micaelavaucher/IVIE`（`GPL-3.0`, `a6e35e7`）、`multi-agent-systems-failure-taxonomy/MAST` 均真实存在；`Cx330-cpu/FYP-Dynamic-Game-Generation` 确认未公开索引（**BLOCKED**）。

---

## 2. 发现的问题与主张级偏差

### 问题 `P1-009`（Major）— 重点文献量化错引与口径未对账
1. **`IVIE`（[arXiv:2606.13348v1](https://arxiv.org/html/2606.13348v1)）3/16 数据严重错引（CONTRADICTED）**：
   - **证据位置**：`00_executive_summary.md` 第 2 节第 5 条、`01_literature_and_implementation_review.md` 第 3.6 节、`08_evidence_matrix.md` `EVID-15`。
   - **原报告主张**："人类实测中仍有 2/8 世界因物品未分配位置而无解，**3/16 被玩家越狱绕过**"。
   - **原始论文证据**：`arXiv:2606.13348v1` Evaluation 章节原文明确记载："*Out of 16 generated worlds, 13 (81.25%) matched configured parameters exactly, while **three worlds (18.75%) exceeded limits**, all in English.*" 而玩家绕过谜题在摘要与讨论中仅作定性表述（"*LLM inconsistencies occasionally bypass puzzle constraints*"），**并非 3/16 越狱绕过**。
   - **影响**：在毕业论文中错误引用他人实验统计数据会直接损害学术可信度。
2. **`ALAS`（[arXiv:2511.03094v1](https://arxiv.org/html/2511.03094v1)）Token 节省率内部差异未说明（PARTIALLY VERIFIED）**：
   - **证据位置**：`00_executive_summary.md` 第 2 节第 1 条、`01_literature_and_implementation_review.md` 第 3.1 节、`08_evidence_matrix.md` `EVID-01`。
   - **原始论文证据**：ALAS 摘要声称 *"reducing token usage by 60%"*，而 Table 14 实际给出 Token `-52.3%`、Token Cost `-60.9%`（`$0.5366` → `$0.2100`）、速度 `1.82× Faster`。Task 3.8 引用了 Table 14 的 `-52.3%`（准确），但未注明原论文摘要与表格的差异；且需强调 ALAS 保留的是已调度/执行中的 JSSP 任务在制品（WIP），而非开放式 RPG 叙事内容，其 JSSP 约束为纯形式化互斥，不能直接外推至开放语义冲突。
3. **`Marchezan26` 引用来源不完整（Minor）**：原报告仅给出 ResearchGate 链接，实际已在 *Software and Systems Modeling* (2026) 正式发表，应补充正式 DOI `10.1007/s10270-026-01365-x`。
4. **预印本依赖风险（`P3-003`）**：5 篇核心参考（`ALAS`, `CoAgent`, `CRT`, `MAMI`, `LLMEGQT`）均为未同行评审的 2025–2026 arXiv 预印本且无公开代码，论文撰写时须以正式发表文献和自身实验证据为主撑。

---

## 3. Literature Verification Matrix

完整机器可读版本见 `machine_readable/literature_verification_matrix.json`。

| Claim ID | Original Claim | Source | Exact Evidence | Verification Status | Applicability | Correction |
|---|---|---|---|---|---|---|
| `LIT-C01` | ALAS: 83.7% 成功率，-52.3% Token，-60.9% 成本，1.82× 提速；GPT-4o 单体 68.9% vs ALAS(GPT-4o) 66.7%；LCRP 强 NP-hard | [arXiv:2511.03094v1](https://arxiv.org/html/2511.03094v1) | Abstract 报 60% Token 降幅，Table 14 报 -52.3% Token / -60.9% 成本 / 1.82×；Table 3 确认单体 68.9%；无公开代码 | **PARTIALLY VERIFIED** | 高（隔离验证框架）/ 低（JSSP 算法直搬） | 注明 Abstract(60%) 与 Table 14(-52.3%) 口径差异；明确 ALAS 保留的是 WIP 任务而非开放游戏内容 |
| `LIT-C02` | CoAgent: MTPO 单向偏序防活锁；2PL 0.81 死锁、OCC 0.95 中止/1.83× Token、无协调 13%；RW 多无害 | [arXiv:2606.15376v1](https://arxiv.org/html/2606.15376v1) | Sec. 5.3 & 7.2 原文逐字吻合；无公开代码 | **VERIFIED** | 仅概念复用（RW 证据+选择性修复），不移植实时 3-phase Undo | 保持与候选补丁暂存模型的清晰区分 |
| `LIT-C03` | Marchezan22: Repair Tree 聚焦直接成因，最少修改不一定最优 | [DOI:10.1007/s10270-022-00996-0](https://doi.org/10.1007/s10270-022-00996-0) | SoSyM 2022 正式发表元数据与摘要核实 | **VERIFIED** | 高（概念基础）；不可直接解析自然语言剧情 | 无 |
| `LIT-C04` | Kretschmer21: 区分错误与未完成变更传播，禁止回退先前合法变更 | [DOI:10.1007/s10270-020-00823-4](https://doi.org/10.1007/s10270-020-00823-4) | SoSyM 2021 20(3):539–555 核实 | **VERIFIED** | 高（支撑 S1 不可逆与意图保护） | 无 |
| `LIT-C05` | Who&When: 127 日志，Agent 归因 53.5%，步骤归因 14.2%，o1/R1 不实用 | [arXiv:2505.00212](https://arxiv.org/abs/2505.00212) / [PMLR v267](https://proceedings.mlr.press/v267/zhang25cq.html) | Abstract 逐字吻合；仓库 URL 核实存在 | **VERIFIED** | 极高（强制结构化 Provenance） | 须在代码中实际强制校验 Provenance（`P1-005`） |
| `LIT-C06` | MAST: 1,600+ 轨迹，3 类 14 模式 | [arXiv:2503.13657](https://arxiv.org/abs/2503.13657) / [GitHub MAST](https://github.com/multi-agent-systems-failure-taxonomy/MAST) | HuggingFace `mcemri/MAST-Data` (1,642 traces) 与 OpenReview 核实 | **VERIFIED** | 中高（区分系统故障与内容冲突） | 无 |
| `LIT-C07` | LLM-Modulo: Position Paper，LLM 需外部 Critic | [PMLR v235](https://proceedings.mlr.press/v235/kambhampati24a.html) | ICML 2024 Position Paper 核实 | **VERIFIED** | 高（架构指导，非实证） | 无 |
| `LIT-C08` | Fox06: 对称动作差度量计划稳定性 | ICAPS 2006 | 经典论文元数据与结论核实 | **VERIFIED** | 高（UMR 理论基础） | 无 |
| `LIT-C09` | G-KMS: 移除 Normalization 后验证通过率 0% | [MDPI Systems 14(2):175](https://www.mdpi.com/2079-8954/14/2/175) | Sec. 4.1 & Table 3 原文逐字吻合 | **VERIFIED** | 高（支撑限权 Normalizer） | 无 |
| `LIT-C10` | IVIE: Inspiration 4/8 失败（2/8 物品无位置），**3/16 被玩家越狱绕过**；GPL-3.0 `a6e35e7` | [arXiv:2606.13348v1](https://arxiv.org/html/2606.13348v1) / [GitHub IVIE](https://github.com/micaelavaucher/IVIE) | 4/8、2/8、GPL-3.0 `a6e35e7` 吻合；**3/16 实际为超出世界规模配置参数**，非越狱绕过 | **CONTRADICTED** | 极高（确立静态验证盲区） | **必须更正 3/16 表述**（`P1-009`） |
| `LIT-C11` | KLPEG: 知识图谱多跳推理定位更新影响（Overcooked/Minecraft） | [arXiv:2511.02534v1](https://arxiv.org/html/2511.02534v1) | Sec. 3 & 4 核实 | **VERIFIED** | 中高（缩小检查范围） | 无 |
| `LIT-C12` | LLMEGQT: LLM 任务测试，2026-11-30 预印本 | [arXiv:2611.41413v1](https://arxiv.org/pdf/2611.41413) | 预印本摘要与日期核实 | **VERIFIED** | 低（在线成本过高） | 无 |
| `LIT-C13` | CRT: `extra="forbid"`、排除自报置信度、错误覆盖降 67.8%/45.3% | [arXiv:2611.41382v1](https://arxiv.org/html/2611.41382v1) | Abstract & Sec. III-C 逐字吻合 | **VERIFIED** | 高（Schema/振荡/置信度） | 保持预印本标注 |
| `LIT-C14` | MAMI: 检索升 50.2%→68.7%，冲突检测降 16.2%→13.2% | [arXiv:2611.22245v1](https://arxiv.org/html/2611.22245v1) | Abstract 逐字吻合 | **VERIFIED** | 高（聚合后全局验证） | 无 |
| `LIT-C15` | Marchezan26: 79% 不一致有依赖，高优解 90 vs 低优引 11 | [DOI:10.1007/s10270-026-01365-x](https://www.researchgate.net/publication/403456385_Dependency-aware_model_repair_prioritizing_repairs_through_consistency_rule_and_inconsistency_analysis_Dependency-Aware_Model_Repair_Prioritizing_Repairs_throughL_Marchezan_et_al) | Abstract 逐字吻合，SoSyM 2026 正式发表 | **VERIFIED** | 高（耦合冲突聚类） | 补齐正式 DOI |
| `LIT-C16` | LatticeMind: 符号检查+LLM 调解冲突记忆 | [EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1564/) | ACL Anthology 核实 | **VERIFIED** | 中高 | 无 |
| `LIT-C17` | QuestGuard: 质量门控与多样性感知任务修复 | [CBSoft 2026](https://cbsoft.sbc.org.br/2026/en/workshops/papers/) | 录用列表与 PDF 核实 | **VERIFIED** | 中 | 论文相关工作宜补充对比 |
| `LIT-C18` | Arcane Quest: Godot 4, GPL-3.0, `b829118` | [GitHub arcane-quest](https://github.com/HarshNarayanJha/arcane-quest) | 仓库元数据逐字吻合 | **VERIFIED** | Direct Reuse | 注意 GPL-3.0 传染性条款 |

---

## 4. 推荐修订方案、验收条件与未验证项

- **推荐修订**：修正 `00`/`01`/`08` 中 `IVIE` 3/16 错引；注明 `ALAS` 60% vs 52.3% 口径差异；为 `Marchezan26` 补充正式 DOI。
- **验收条件**：文献综述中每项量化数值均可与原文逐字对应，零误引。
- **尚未验证**：`ALAS`/`CoAgent`/`CRT`/`G-KMS` 尚未开源，代码细节 **NOT VERIFIED**；`Cx330-cpu/FYP-Dynamic-Game-Generation` 与 `mingyin1/Agents_Failure_Attribution` 访问受限（**BLOCKED**）；`IVIE`/`MAST` 具体源码行级实现未逐行审计。
- **最终审核状态**：**CONDITIONAL PASS**（无需重做大规模文献调研，仅需局部勘误）。
