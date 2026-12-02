# 01 — Literature & Existing Implementation Review (Task 3.8.1)

**检索日期**：2026-12-02  
**研究范围**：RQ2 — Dependency-aware Conflict Identification, Validation & Local Repair for Multi-Agent Dynamic Game Content Generation  
**证据分级标准**：`E1`（论文明确描述并经实验/运行验证）、`E2`（论文提出但未充分实验验证）、`E3`（开源代码或官方文档实现但缺少学术评估）、`E4`（本项目基于文献的迁移建议或工程决策）、`H`（待实验检验的研究假设）。

---

## 1. 文献检索策略与纳入排除标准

### 1.1 检索来源与关键词
检索覆盖 arXiv、ACM DL / PMLR / ICML / NeurIPS / EMNLP / ICAPS / Springer SoSyM / MDPI Systems / IEICE Trans. Inf. & Syst. 及 GitHub 开源仓库，围绕四个方向展开：
1. **LLM Multi-Agent Conflict & Failure**：`multi-agent LLM conflict detection`, `shared state conflict multi-agent`, `multi-agent failure attribution`, `MAST`, `CoAgent`, `deterministic conflict resolution shared memory`。
2. **Dependency-aware Repair & Plan Stability**：`localized cascading repair`, `model inconsistency repair`, `consistent change propagation`, `plan stability vs replanning`, `belief revision minimal change`, `truth maintenance system`。
3. **Game Content Validation & Testing**：`neuro-symbolic game world validation`, `schema-governed RPG generation`, `incremental game playtesting knowledge graph`, `automated game quest testing`, `LLM quest repair`。
4. **Software Engineering & Formal Consistency**：`dependency-aware model repair`, `repair trees`, `minimal correction sets`, `change impact analysis`。

### 1.2 纳入与排除标准
- **纳入标准**：(a) 直接涉及多智能体冲突检测/归因、依赖感知局部修复、计划稳定性/保留、或可执行游戏内容验证；(b) 具备可核实全文（HTML/PDF/DOI）或可核实官方摘要与实验数据；(c) 优先正式发表论文及高相关最新预印本（明确标注预印本状态）。
- **排除标准**：仅讨论单智能体开放式剧情润色而无结构/一致性约束的论文；缺乏具体方法与实验细节的泛泛综述；无法核实元数据的文献。
- **筛选结果**：共核实 **18 项**高相关研究（涵盖全部 12 篇 Seed Literature + 6 项扩展核心文献），其中深入剖析 **12 项**核心研究。

---

## 2. 核心文献清单与元数据核实

| ID | 简称 | 完整标题与作者 | 日期与发表状态 | DOI / arXiv ID | 公开代码状态 |
|---|---|---|---|---|---|
| `LIT-01` | **ALAS** | *ALAS: Transactional and Dynamic Multi-Agent LLM Planning* — Longling Geng, Edward Y. Chang (Stanford) | 2025-11-05，arXiv 预印本 | [arXiv:2511.03094v1](https://arxiv.org/abs/2511.03094) | 论文声称 "Code and seeds will be released"，检索日未发现公开仓库 URL（**Not Verified**） |
| `LIT-02` | **CoAgent** | *CoAgent: Concurrency Control for Multi-Agent Systems* — Hongtao Lyu, Dingyan Zhang, Mingyu Wu, Xingda Wei, Haibo Chen (SJTU) | 2026-06-13，arXiv 预印本 | [arXiv:2606.15376v1](https://arxiv.org/abs/2606.15376) | 论文正文未附公开仓库链接（**Not Verified**） |
| `LIT-03` | **Marchezan22** | *Generating repairs for inconsistent models* — Luciano Marchezan, Roland Kretschmer, Wesley K. G. Assunção, Alexander Reder, Alexander Egyed | 2022-04，*Software and Systems Modeling* (正式发表) | [DOI:10.1007/s10270-022-00996-0](https://doi.org/10.1007/s10270-022-00996-0) | JKU DesignSpace 平台（[isse.jku.at/designspace](https://isse.jku.at/designspace)） |
| `LIT-04` | **Kretschmer21** | *Consistent change propagation within models* — Roland Kretschmer, Djamel Eddine Khelladi, Roberto Erick Lopez-Herrejon, Alexander Egyed | 2021-04，*Software and Systems Modeling* 20(3):539–555 (正式发表) | [DOI:10.1007/s10270-020-00823-4](https://doi.org/10.1007/s10270-020-00823-4) | 集成于 JKU 模型一致性原型工具 |
| `LIT-05` | **Who&When** | *Which Agent Causes Task Failures and When? On Automated Failure Attribution of LLM Multi-Agent Systems* — Shaokun Zhang, Ming Yin et al. | 2025-07，ICML 2025, PMLR 267:76583–76599 (正式发表) | [PMLR v267/zhang25cq](https://proceedings.mlr.press/v267/zhang25cq.html) / [arXiv:2505.00212](https://arxiv.org/html/2505.00212v3) | `github.com/mingyin1/Agents_Failure_Attribution`（本次检索网络访问受限，标记 **Blocked**） |
| `LIT-06` | **MAST** | *Why Do Multi-Agent LLM Systems Fail?* — Mert Cemri, Melissa Z. Pan, Ion Stoica et al. (UC Berkeley) | 2025-03-17 (arXiv)，NeurIPS 2025 Datasets & Benchmarks (正式发表) | [arXiv:2503.13657](https://arxiv.org/abs/2503.13657) | [GitHub: MAST](https://github.com/multi-agent-systems-failure-taxonomy/MAST) (`a70542e`) |
| `LIT-07` | **LLM-Modulo** | *Position: LLMs Can't Plan, But Can Help Planning in LLM-Modulo Frameworks* — Subbarao Kambhampati et al. (ASU) | 2024-07，ICML 2024, PMLR 235:22895–22907 (Position Paper) | [PMLR v235/kambhampati24a](https://proceedings.mlr.press/v235/kambhampati24a.html) | N/A（立场与框架论文） |
| `LIT-08` | **Fox06** | *Plan Stability: Replanning versus Plan Repair* — Maria Fox, Alfonso Gerevini, Derek Long, Ivan Serina | 2006-06，ICAPS 2006 (正式发表) | [ICAPS06-022](https://cdn.aaai.org/ICAPS/2006/ICAPS06-022.pdf) | LPG-adapt 规划器实现 |
| `LIT-09` | **G-KMS** | *Game Knowledge Management System: Schema-Governed LLM Pipeline for Executable Narrative Generation in RPGs* — Aynigar Rahman, Aihe Yu, Kyungeun Cho | 2026-02-05，*Systems* 14(2):175 (正式发表) | [DOI:10.3390/systems14020175](https://doi.org/10.3390/systems14020175) | 未见公开独立仓库（**Not Verified**） |
| `LIT-10` | **IVIE** | *IVIE: A Neuro-symbolic Approach to Incremental and Validated Generation of Interactive Fiction Worlds* — Micaela Vaucher, Santiago Silveira, Santiago Góngora, Luis Chiruzzo | 2026-06-11，arXiv / To appear ICCC 2026 | [arXiv:2606.13348v1](https://arxiv.org/abs/2606.13348) | [GitHub: micaelavaucher/IVIE](https://github.com/micaelavaucher/IVIE) (`GPL-3.0`, `a6e35e7`) |
| `LIT-11` | **KLPEG** | *Knowledge Graph-enhanced Large Language Model for Incremental Game PlayTesting* — Enhong Mu, Jinyu Cai, Yijun Lu, Mingyue Zhang, Kenji Tei, Jialong Li | 2026-09，*IEICE Trans. Inf. & Syst.* E109.D(9):1389–1399 (正式发表；[arXiv:2511.02534v1](https://arxiv.org/html/2511.02534v1)) | [DOI:10.1587/transinf.2025KBP0004](https://www.jstage.jst.go.jp/article/transinf/E109.D/9/E109.D_2025KBP0004/_article/-char/en) | 未在摘要中公开仓库（**Not Verified**） |
| `LIT-12` | **LLMEGQT** | *A Large Language Model-Based Framework for Automated Game Quest Testing* — Enhong Mu, Nianyu Li, Jinyu Cai, Mingyue Zhang, Kenji Tei, Jialong Li | 2026-11-30，arXiv 预印本 | [arXiv:2611.41413v1](https://arxiv.org/pdf/2611.41413) | 预印本刚发布（检索日 2 天前），未见公开代码 |
| `LIT-13` | **CRT** | *Deterministic Conflict Resolution for Shared Memory in Multi-Agent LLM Systems* — Maryem Jlassi, Hadi Hasan, Ali Chehab | 2026-11-30，arXiv 预印本 | [arXiv:2611.41382v1](https://arxiv.org/html/2611.41382v1) | 声称发表时开源（**Not Verified**） |
| `LIT-14` | **MAMI** | *Multi-Agent Memory Inconsistency: Where Factual Conflicts Disappear in LLM Agents* — Hejia Zhang et al. (UCSD / Intel) | 2026-11-18，arXiv 预印本 | [arXiv:2611.22245v2](https://arxiv.org/html/2611.22245v2) | 未核实仓库 |
| `LIT-15` | **Marchezan26** | *Dependency-aware model repair: prioritizing repairs through consistency rule and inconsistency analysis* — L. Marchezan et al. | 2026-04，ResearchGate 论文 | [ResearchGate 403456385](https://www.researchgate.net/publication/403456385_Dependency-aware_model_repair_prioritizing_repairs_through_consistency_rule_and_inconsistency_analysis_Dependency-Aware_Model_Repair_Prioritizing_Repairs_throughL_Marchezan_et_al) | JKU 生态延续 |
| `LIT-16` | **LatticeMind** | *LatticeMind: A Conflict-Aware Memory Primitive for Multi-Agent Systems* — Heng Zhou, Lian Zhang et al. | 2026-10，EMNLP 2026:35653–35672 (正式发表) | [ACL Anthology 2026.emnlp-main.1564](https://aclanthology.org/2026.emnlp-main.1564.pdf) | 未核实仓库 |
| `LIT-17` | **QuestGuard** | *QuestGuard: Quality Gates and Diversity-Aware Repair for Reliable LLM-Generated Game Quests* — Lucas Vieira dos Santos Souza | 2026-09，CBSoft 2026 SE4Games Workshop (正式发表) | [CBSoft 2026 PDF](https://cbsoft.sbc.org.br/2026/data/papers/workshops/QuestGuard%20Quality%20Gates%20and%20Diversity-Aware%20Repair%20for%20Reliable%20LLM-Generated%20Game%20Quests.pdf) | 未核实仓库 |
| `LIT-18` | **AGM/TMS** | *From Doyle to AGM: A Survey and an Implementation Roadmap for Belief Change* + Doyle (1979) TMS + SEP Belief Revision | 1979 / 2026-05，经典理论与综述 | [arXiv:2608.14567v1](https://arxiv.org/html/2608.14567v1) / [SEP](https://plato.stanford.edu/entries/logic-belief-revision/) | N/A（理论基础） |

> **Seed Literature 核实说明**：全部 12 篇 Seed 论文均真实存在且元数据已核实（无虚构编号）。其中 `LIT-12` (`arXiv:2611.41413v1`) 为 2026 年 11 月 30 日提交的最新预印本，尚无同行评审记录，应以较低成熟度对待。项目自身仓库 `https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation` 在检索日无法访问（可能为私有或未索引），本报告严格记为 **Blocked / Not Verified**，不对现有项目实现进度作任何推测。

---

## 3. 重点论文深度剖析（按核心技术维度）

### 3.1 ALAS (`LIT-01`, `arXiv:2511.03094v1`) — 隔离验证与局部级联修复
- **研究问题与领域**：多智能体 LLM 规划在动态扰动下的可靠性问题，主要评估于 Job-Shop Scheduling (DMU, TA, ABZ, SWV, YN)、城市拼车 (URS) 及家庭聚会协调（Sec. 4, App. E–F）。
- **核心机制**：
  - **Validator Isolation**（Sec. 3.1, Alg. 1–3）：验证器 $V$ 与规划器严格分离，使用独立有界上下文 $\kappa$ 基于版本化日志切片检查结构与约束，杜绝循环自检。
  - **Localized Cascading Repair Protocol (LCRP)**（Sec. 3.3, Sec. 4.1.2, Alg. 4, App. A.11）：在显式策略集 $\Pi$（Retry, Backoff, Catch, Timeout, IdempotencyKey, Compensation, LoopGuards）下，仅在最小受影响邻域内进行局部补偿与队列重排，保留未受影响的在制品（WIP），最多 5 次迭代（Listing 6, App. B.6），超限后触发 Global Replanning Fallback。
- **真实实验结果（`E1`）**：在 5 个 JSSP 基准上，ALAS(aggregated，取各数据集最佳骨干变体) 达成 83.7% 成功率（vs GPT-4o 单体 68.9%、CrewAI 31.1%–37.8%、LangGraph 8.9%–11.1%、AutoGen 0.0%，Table 3）；但需批判性注意：**同一骨干下 ALAS(GPT-4o) 成功率为 66.7%，略低于单体 GPT-4o 的 68.9%**，其优势主要体现在最优率（Table 4: 96.7%）及成本效率（Table 14: Token 减少 52.3%、成本降 60.9%、提速 1.82×）。消融实验（Table 5）证实移除 Validation 或 Repair 会导致 GPT-4o 最优率由 98.1% 暴跌至 25.4% 和 45.4%。Theorem 1（App. D）证明 LCRP 决策问题是强 NP-hard。
- **迁移局限与适用性**：ALAS 的 JSSP 约束是完全形式化的时间/机器互斥（Alg. 3–4 可由纯确定性算法修复），而开放 RPG 内容包含大量非形式化语义约束与跨领域叙事关系，不能照搬其 ASL/Argo/Temporal 重型工作流引擎，但可直接复用其 **Validator Isolation、版本化日志、有界迭代与范围扩大/全局回退** 框架。

### 3.2 CoAgent (`LIT-02`, `arXiv:2606.15376v1`) — 通知驱动的选择性语义修复
- **研究问题与领域**：多智能体并发修改共享外部状态（Kubernetes 集群 AIOpsLab、办公自动化 WorkBench）时的并发异常（Sec. 1–2）。
- **核心机制**：
  - 区分 **wr (read-from)、ww (write-write)、rw (read-write antidependency)** 三类依赖（Sec. 3.2）。
  - 提出 **MTPO (Monotonic Trajectory Pre-Order)**（Sec. 5.3）：启动时预分配单调序 $\sigma$，通知仅从低 $\sigma$ 单向流向高 $\sigma$，从而**从结构上杜绝双向通知引发的活锁/振荡**（Fig. 2）。
  - **Advisory Notification + Selective Self-Healing**（Sec. 4.1）：指出大多数 Read-Write 重叠在语义上无害（如追加日志），由 LLM 自主判断是否破坏前提，仅重做受影响操作，而非如 OCC 全部回滚重启。
- **真实实验结果（`E1`）**：在 10 个高竞争场景上（Sec. 7.2, Fig. 5），CoAgent 达到接近串行的正确率（差距 $\approx 5\%$，源于 A3 自愈误判率约 5%）、1.4× 加速、1.15× Token 成本；2PL 平均每次 0.81 次死锁（1.04×），OCC 平均每次 0.95 次中止（0.93×、1.83× Token），无协调并发仅 13% 通过率。
- **迁移局限与适用性**：本项目**并非**多 Agent 并发直写实时 Godot 状态，而是基于冻结 S1 快照生成候选补丁，因此**不应移植** CoAgent 的三阶段实时 Undo 工具链（ToolSmith / Live Rollback）；但必须吸收其核心洞见：**Read-Write 重叠只是候选冲突证据而非必然语义错误**，且局部选择性修复能避免 OCC 式整包重做。

### 3.3 模型一致性与变更传播（`LIT-03` Marchezan22、`LIT-04` Kretschmer21、`LIT-15` Marchezan26）
- **核心机制与实证（`E1`）**：
  - `LIT-03`（SoSyM 2022）：提出基于一致性规则评估树的 **Repair Trees**（区分替代节点 `*` 与顺序节点 `+`），聚焦不一致的直接成因并结合元模型不可变元素过滤非法修复；平均每棵修复树仅需 0.3 秒，包含 5–9 个动作。明确指出**最少修改（minimal-cardinality）不一定最优**，因为修复 $a$ 可能产生副作用破坏 $b$。
  - `LIT-04`（SoSyM 2021）：区分“错误（error）”与“未完成的变更传播（incomplete change propagation）”；修复序列必须尊重原始变更意图，**不能通过回退先前合法变更来消除不一致**。在 18 个案例与 22 名开发者实验中验证了传播序列与人类选择高度一致。
  - `LIT-15`（2026-04）：在 27 条一致性规则与多规模模型上发现 **79% 的不一致存在相互依赖**；利用依赖分析优先选择具有正副作用（同时修复多个冲突）的方案，高优先级方案平均一次解决 90 个不一致，而低优先级方案平均引入 11 个新冲突。
- **对 RQ2 的启示**：(1) 禁止通过回退玩家行为（S1）或删除原始有效更新来“消除”冲突；(2) 修复范围分析必须考虑多冲突耦合与修复副作用。

### 3.4 多智能体失败归因与分类（`LIT-05` Who&When、`LIT-06` MAST、`LIT-14` MAMI、`LIT-13` CRT）
- **Who&When (`LIT-05`, ICML 2025, `E1`)**：127 个 MAS 失败日志，评估 All-at-once / Step-by-step / Binary-search 三种自动归因方法；最佳 Agent 归因准确率仅 **53.5%**，决定性步骤归因仅 **14.2%**（甚至 o1、DeepSeek-R1 仍未达实用水平），人类专家标注不确定率亦达 15%–30%。**关键结论**：不能依赖纯 LLM 事后读日志进行精准错误归因，必须结合结构化操作来源追踪（Provenance）与确定性验证器定位。
- **MAST (`LIT-06`, NeurIPS 2025, `E1`)**：标注 1,600+ 轨迹，提出 3 大类 14 种 MAS 失败模式：FC1 规范与系统设计（41.77%）、FC2 智能体间失配（36.94%）、FC3 任务验证与终止（21.3%）。**关键区分**：MAST 刻画的是通用 MAS 运行/通信故障，不能直接照搬为游戏内容冲突分类，需区分运行时故障、任务计划错误与内容冲突。
- **MAMI (`LIT-14`, `arXiv:2611.22245v2`, `E1`)**：证明多智能体分工虽使冲突事实检索率从 50.2% 升至 68.7%，但因事实分散在不同 Worker 上下文，最终冲突检测率反从 16.2% 降至 **13.2%**。这直接支持本项目在聚合后的完整 `ContentUpdateBundle` 上执行统一公共验证。
- **CRT (`LIT-13`, `arXiv:2611.41382v1`, `E1`)**：确定性零 LLM 冲突仲裁中间件，采用 `extra="forbid"` 严格 Schema、滑动窗口振荡冻结（Loop Frozen）、**彻底排除 LLM 自报置信度**（因其未校准且易被操纵），并在证据差距 $<\tau$ 时选择弃权（Abstention）。在 QACC 和 MSM 上将错误覆盖率分别降低 67.8% 和 45.3%。直接启发本项目的振荡检测与“禁止将 LLM 置信度视作校准概率”原则。

### 3.5 外部验证与计划稳定性（`LIT-07` LLM-Modulo、`LIT-08` Fox06、`LIT-18` AGM/TMS）
- **LLM-Modulo (`LIT-07`, ICML 2024, `E2` Position Paper)**：论证 LLM 无法可靠自我验证或独立规划，应作为近似知识源与外部确定性/符号 Critic 双向迭代。注意其为立场论文，不能作为本项目全部机制已获实验证明的依据。
- **Plan Stability (`LIT-08`, ICAPS 2006, `E1`)**：提出对称动作差距离 $D(\pi_0, \pi_1) = |\pi_1 \setminus \pi_0| + |\pi_0 \setminus \pi_1|$ 度量计划稳定性，实证表明基于 LPG 的局部修复比从头重规划更稳定且更快。为 Task 3.8.6 的内容保留率与不必要修改率提供理论基石。

### 3.6 游戏内容验证与增量测试（`LIT-09` G-KMS、`LIT-10` IVIE、`LIT-11` KLPEG、`LIT-12` LLMEGQT、`LIT-17` QuestGuard）
- **G-KMS (`LIT-09`, *Systems* 2026, `E1`)**：在 2D Unity RPG 上证明仅靠 Prompt 与 Schema 不足以保证引擎语义一致，消融移除确定性 Normalization 后验证通过率跌至 0%（Sec. 4.1, Table 2–3）。**重要边界**：G-KMS 的 Normalizer 负责格式与默认值修复，但绝不应越界解决跨 Agent 游戏语义冲突。
- **IVIE (`LIT-10`, ICCC'26 / `arXiv:2606.13348v1`, `E1`)**：神经符号四阶段增量世界生成，显式区分 **Correction（自动修复双向连接等局部格式错误）** 与 **Rejection（DFS 不可达或目标无解时附带错误反馈局部重生该阶段，最多 3 次）**。人类评估（N=8）揭示关键验证缺陷：Inspiration 模式 4/8 失败，其中 2 个世界通过了全部验证器却因关键物品未分配 Location 而实际不可解；3/16 世界被玩家用自然语言越狱绕过谜题。这证明了**静态/浅层符号检查不能等同于真实可玩性**。
- **KLPEG (`LIT-11`, IEICE 2026, `E1`)**：使用知识图谱多跳依赖分析定位游戏更新影响的玩法要素，在 Overcooked 与 Minecraft 上实现更精准、更少步数的增量测试。说明依赖图适合用于**缩小检查范围**。
- **LLMEGQT (`LIT-12`, `arXiv:2611.41413v1`, `E2` 预印本)**：通过 LLM 任务子目标分解与蒙特卡洛状态转移图搜索验证复杂任务可达性，但计算开销大、尚未正式发表，不适合直接嵌入实时本科 FYP 在线修复循环，仅可作为离线评测启发。

---

## 4. 开源实现调查与可复用性分析

| 开源项目 | 仓库链接 | 许可证 | 核实版本 / Commit | 核心目录与能力 | 实际执行链追踪 | 复用结论 |
|---|---|---|---|---|---|---|
| **Arcane Quest** | [HarshNarayanJha/arcane-quest](https://github.com/HarshNarayanJha/arcane-quest) | GPL-3.0 | `b829118` | Godot 4 2D 动作冒险基础（GDScript 96.2% / C# 3.8%） | Static Inspection Only（美术/移动/战斗/场景基础） | **Direct Reuse**（作为游戏底座，不改引擎机制） |
| **IVIE** | [micaelavaucher/IVIE](https://github.com/micaelavaucher/IVIE) | GPL-3.0 | `a6e35e7` | `src/`, `scripts/`, `testers_playthroughs/`, `streamlit_app.py` | 论文+目录静态核查：Stage 生成 → Pydantic 校验 → DFS 连通性 + 目标可达性 → Correction/Rejection（最多 3 次） | **Adapt Pattern**（复用 Pydantic+DFS+Correction/Rejection 分层思想；因 GPL-3.0 与 IF 文本模型差异，不直接拷代码） |
| **MAST** | [multi-agent-systems-failure-taxonomy/MAST](https://github.com/multi-agent-systems-failure-taxonomy/MAST) | 未在根目录显式声明 LICENSE | `a70542e` | `taxonomy_definitions_examples/`, `inter_annotator_agreement_annotations/`, `llm_judge_pipeline.ipynb` | Static Inspection Only（LLM-as-a-Judge 轨迹标注流水线） | **Reference Only**（借鉴人工一致性标注流程与 Judge 提示词结构） |
| **Who&When** | `github.com/mingyin1/Agents_Failure_Attribution` | Blocked | Blocked | 检索受限未访问 | Blocked | **Not Verified** |
| **FYP 项目仓库** | `github.com/Cx330-cpu/FYP-Dynamic-Game-Generation` | Blocked | Blocked | 检索受限未访问 | Blocked | **Not Verified**（不推测进度） |

---

## 5. Reuse / Adapt / Implement 矩阵

| 模块 | 策略 | 依据来源 | 具体方案 |
|---|---|---|---|
| JSON Schema / Pydantic v2 结构与引用校验 | **Direct Reuse** | `LIT-09`, `LIT-10`, Python 生态 | 直接使用 Pydantic v2 / JSON Schema Draft 2020-12，两阶段加载容忍合法循环引用 |
| 图遍历（BFS/DFS 连通性与 1–2 跳依赖邻域） | **Direct Reuse** | `LIT-10`, `LIT-11`, 标准图算法 | 使用标准 Python BFS/DFS，不发明新图遍历算法 |
| 隔离验证器与有界修复循环 | **Adapt** | `LIT-01` (ALAS), `LIT-07` (LLM-Modulo) | 复用非循环验证与有界迭代思想，剥离 ASL/Argo/Temporal，适配轻量 FastAPI + JSON 补丁 |
| 振荡检测与非自报置信度原则 | **Adapt** | `LIT-13` (CRT) | 复用规范化状态指纹去重与禁用 LLM 原始概率校准，适配候选补丁修复循环 |
| Read-Write 证据追踪与选择性局部修复 | **Adapt** | `LIT-02` (CoAgent), `LIT-04` (Kretschmer21) | 不移植实时 3-phase Undo，仅移植“RW 重叠作为检查证据 + 保护 S1/有效操作” |
| 有效内容保留率指标（EVCPR / CVOPR / UMR） | **Implement (RQ2 核心)** | `LIT-08` (Fox06), `LIT-03` (Marchezan22) | 区分既有内容与候选生成内容，并与修复成功率联合评估防作弊 |
| 跨领域依赖感知修复范围识别与权限强制 | **Implement (RQ2 核心)** | `LIT-01`, `LIT-03`, `LIT-11`, `LIT-15` | 结合显式实体依赖、任务依赖与 LLM 语义判断，严格区分检查范围与修改范围 |

---

## 6. Research Gap 摘要

现有文献已分别解决“静态调度约束局部修复”（ALAS）、“实时并发工具调用串行化”（CoAgent）、“形式化 UML 模型修复树”（Marchezan22/26, Kretschmer21）以及“单阶段游戏世界静态可达性验证”（IVIE, G-KMS），但针对**玩家行为已不可逆提交（S1）之后、多专业 Agent 在同一快照上并发提出跨领域增量补丁**的场景，仍缺乏统一、可实证检验的轻量机制以同时解决：(1) 客观世界事实、角色主观知识与真实冲突的边界区分；(2) 候选检查范围与实际修复范围分离，避免依赖邻域过度重生；(3) 区分保护既有有效世界内容与保护本轮有效候选生成内容，并防止删除任务/空补丁等指标作弊。详见 `09_research_gap_and_contribution_analysis.md`。
