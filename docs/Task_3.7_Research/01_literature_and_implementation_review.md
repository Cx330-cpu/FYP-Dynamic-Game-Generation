# File 01 — Literature & Existing Implementation Review（Task 3.7.1）

**检索与核查日期**：2026-12-02  
**研究范围**：Task 3.7 — World State & Dependency-aware Coordination（面向 RQ1：玩家行为驱动的依赖感知多智能体动态游戏内容协调机制）  
**证据等级定义**：`E1`（方法明确且经实证/运行验证）、`E2`（设计或架构明确但尚未充分验证/仅摘要可访问）、`E3`（开源代码或官方文档实际实现但缺正式学术评估）、`E4`（基于文献的迁移建议或工程推断）、`H`（尚待实验验证的研究假设）。

---

## 1. 检索策略、纳入/排除标准与访问限制声明

### 1.1 扩展检索策略
本次调查以 8 篇初始线索文献（Seed Literature）为起点，围绕三大核心研究域展开系统检索（覆盖 2018–2026 年）：
1. **领域 A（Game Content Dependency & Dynamic Generation）**：检索 ACM CHI、AAAI AIIDE、IEEE CoG、ACM FDG、ICCC、MDPI *Systems*、*Entertainment Computing* 与 arXiv（cs.AI / cs.CL / cs.HC），关键词包括 `dependency-aware game content generation`、`dynamic game content generation player actions`、`multi-agent dynamic RPG generation`、`narrative planning causal dependencies`、`partially ordered event graph`。
2. **领域 B（Multi-Agent Coordination & Dynamic Task Graph）**：检索 ICML、ICLR、NeurIPS、ACL、ICAPS、VLDB、AAMAS 与 arXiv（cs.MA / cs.DC / cs.AI），关键词包括 `LLM multi-agent dependency-aware coordination`、`dynamic task graph LLM agents`、`multi-agent shared-state coordination`、`concurrency control multi-agent LLM`、`scaling agent systems`。
3. **领域 C（Change Impact Analysis & Dependency Discovery）**：检索 ICSE、FSE、ASE、RE、IST 与 arXiv（cs.SE），关键词包括 `LLM change impact analysis`、`dependency-based requirement change impact analysis`、`seed to scope change impact set`。

### 1.2 纳入与排除标准
- **纳入标准**：(1) 明确涉及内容/任务/需求依赖图表示、变更影响识别、动态任务图调度或共享状态多智能体并发协调；(2) 提供可核实的算法、实验指标或开源实现；(3) 对本项目动态 RPG 增量更新与 RQ1 具有直接迁移价值或重要反证/警示价值。
- **排除标准**：纯离线单提示词故事/对话生成（无跨实体依赖）；像素/视频扩散世界模型；无依赖建模的纯角色扮演闲聊框架；无方法细节或无实证的综述博客。

### 1.3 访问限制与透明核查声明（遵守 Principle 10 & EV-30）
1. **项目自身代码仓库**（`https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation`）：截至 2026-12-02 不可公开访问（私有/404），故不推测其内部实现状态。
2. **Paper 3 — RPGAgent**（ACM CHI 2026, DOI: `10.1145/3772318.3790326`）：ACM DL 全文受付费墙限制，未发现公开预印本或代码仓库；本报告严格基于 CHI '26 官方议程与 Scilit 索引中的完整摘要与元数据（N=18），**未猜测其内部 Agent 数量、JSON Schema 或验证算法**。
3. **Paper 7 — Ashby et al.**（ACM CHI 2023, DOI: `10.1145/3544548.3581441`）：ACM DL 全文受付费墙限制，依据官方摘要、Semantic Scholar 索引及 Task 3.6 已核实的 CHI '23 演讲实录记录。
4. **代码不可访问的论文**：DynTaskMAS（arXiv:2503.07675v2）、AutoWorldBuilder（arXiv:2607.09403v1）、DRILS（arXiv:2610.33920v1，声明录用后公开）截至 2026-12-02 均无公开下载链接；对于已定位公开仓库（`SqueezeAILab/LLMCompiler`、`tmllab/2025_ICLR_FLOW`、`genglongling/SagaLLM`、`cnsdqd-dyb/VillagerAgent-Minecraft-multiagent-framework`），受本地网络沙箱限制，标注为 **Static Inspection Only / Not Runtime-tested**。

---

## 2. 筛选核心文献总览（16 项高相关研究，10 项深度剖析）

| 编号 | 简称 | 完整标题与发表年份 | 渠道 / ID | 代码公开 | 核实程度 | 证据等级 |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: |
| **S1** | **LLMCompiler** | *An LLM Compiler for Parallel Function Calling* (2024-07) | ICML 2024, PMLR 235:24370–24391 (`arXiv:2312.04511`) | [GitHub](https://github.com/SqueezeAILab/LLMCompiler) (MIT) | 摘要/核心数据+仓库结构 | **E1/E3** |
| **S2** | **DynTaskMAS** | *DynTaskMAS: A Dynamic Task Graph-driven Framework for Asynchronous and Parallel LLM-based Multi-Agent Systems* (2025-12 v2) | ICAPS 2025 Preprint (`arXiv:2503.07675v2`) | 无公开 URL | **全文 HTML** | **E1(效率)/E2** |
| **S3** | **RPGAgent** | *RPGAgent: Driving Coherent Story-to-Play Generation with an LLM-Based Multi-Agent System* (2026-04) | ACM CHI 2026, pp. 1–22 (`10.1145/3772318.3790326`) | 无公开 URL | 仅摘要/元数据 | **E2(部分)** |
| **S4** | **AutoWorldBuilder** | *Fictional Worldbuilding: Multi-Agent LLM Collaboration with Hierarchical Context Compression and Iterative Review* (2026-07) | arXiv:2607.09403v1 (JAIR 投稿) | 声明部分公开（无 URL） | **全文 HTML+附录** | **E1/E2** |
| **S5** | **DRILS** | *DRILS: Dependency-based Requirement Change Impact Analysis Using LLMs* (2026-10) | arXiv:2610.33920v1 [cs.SE] | 声明录用后公开 | **全文 HTML** | **E1** |
| **S6** | **DepPrompt-RPG** | *From World-Gen to Quest-Line: A Dependency-Driven Prompt Pipeline for Coherent RPG Generation* (2026-04) | arXiv:2604.25482v1 [cs.CL] | `borawskiD/PCG_in_RPG_Systems_Using_LLM` | **全文 HTML+附录** | **E1/E2** |
| **S7** | **Ashby-KG** | *Personalized Quest and Dialogue Generation in Role-Playing Games: A Knowledge Graph- and Language Model-based Approach* (2023-04) | ACM CHI 2023 (`10.1145/3544548.3581441`) | 未验证 | 仅摘要/元数据 | **E1(部分)** |
| **S8** | **CONAN** | *Let CONAN tell you a story: Procedural quest generation* (2018 arXiv / 2021 Journal) | *Entertainment Computing* 38 (`arXiv:1808.06217`) | 未验证 | 摘要/PDF 片段 | **E1** |
| **X1** | **Flow** | *Flow: Modularized Agentic Workflow Automation* (2025-02 v2) | ICLR 2025 (`arXiv:2501.07834v2`) | [GitHub](https://github.com/tmllab/2025_ICLR_FLOW) | **全文 HTML+附录** | **E1/E3** |
| **X2** | **CoAgent** | *CoAgent: Concurrency Control for Multi-Agent Systems* (2026-06) | arXiv:2606.15376v1 [cs.DC] | 未附 URL | **全文 HTML** | **E1** |
| **X3** | **Concurrency Position** | *Position: Multi-Agent Systems Should Prioritize Concurrency Control* (2026-06) | arXiv:2608.18092v1 [cs.AI] | N/A | **全文 HTML** | **E2(综述)** |
| **X4** | **SagaLLM** | *SagaLLM: Context Management, Validation, and Transaction Guarantees for Multi-Agent LLM Planning* (2025-07 v3) | PVLDB Vol. 18, pp. 4874–4886 (`arXiv:2503.11951v3`) | [GitHub](https://github.com/genglongling/SagaLLM) | **全文 HTML** | **E1/E3** |
| **X5** | **Scaling Agent Systems** | *Towards a Science of Scaling Agent Systems* (2026-04 v3) | arXiv:2512.08296v3 [cs.AI] | [GitHub](https://github.com/ybkim95/agent-scaling) | **全文 HTML+附录** | **E1** |
| **X6** | **MAST** | *Why Do Multi-Agent LLM Systems Fail?* (2025-10 v3) | NeurIPS 2025 D&B (`arXiv:2503.13657v3`) | [GitHub](https://github.com/multi-agent-systems-failure-taxonomy/MAST) | **全文 HTML+附录** | **E1** |
| **X7** | **VillagerAgent** | *VillagerAgent: A Graph-Based Multi-Agent Framework for Coordinating Complex Task Dependencies in Minecraft* (2024-08) | Findings of ACL 2024, pp. 16290–16314 (`arXiv:2406.05720v1`) | [GitHub](https://github.com/cnsdqd-dyb/VillagerAgent-Minecraft-multiagent-framework) | **全文 HTML+附录** | **E1/E3** |
| **X8** | **Ripple & NarrativeGenie** | *From Seed to Scope* (ICSE 2026) & *NarrativeGenie* (AIIDE 2024, `10.1609/aiide.v20i1.31868`) | ICSE '26 / AIIDE '24 | 未验证 | 公开 PDF 片段 | **E1** |

*(注：Task 3.6 已深度剖析的 G-KMS、Orchestrated Reality、JSON Whisperer、IVIE、PAYADOR、RPGBench 与 Collaborating Action by Action 作为公共基础设施背景证据 EV-21 至 EV-26 纳入关联引用，不在此重复占篇幅。)*

---

## 3. 重点文献深度技术分析（25 项标准档案）

### 3.1 [S1] LLMCompiler（EV-01）
1–8. **元数据**：*An LLM Compiler for Parallel Function Calling*；Sehoon Kim, Suhong Moon, Ryan Tabrizi, Nicholas Lee, Michael W. Mahoney, Kurt Keutzer, Amir Gholami；2024-07；ICML 2024 (PMLR 235:24370–24391)；`arXiv:2312.04511`；[PMLR](https://proceedings.mlr.press/v235/kim24y.html)；正式会议论文；开源代码：[SqueezeAILab/LLMCompiler](https://github.com/SqueezeAILab/LLMCompiler)（MIT, commit `a00c9d3`）。
9–11. **研究问题/环境/输入**：解决 ReAct 串行推理-调用工具的高延迟与高成本问题；环境为 HotpotQA、Movie Recommendation、ParallelQA、WebShop、Game of 24；输入为用户查询、工具声明及 Few-Shot 示例。
12–14. **依赖定义/来源/表示**：显式**数据流依赖**；由 LLM Function Calling Planner 一次性推理生成；表示为带编号任务列表与 `$id` 上游输出占位符（如 `2. multiply($1, 3)`）的 Task Dependency DAG。
15–19. **影响识别/任务分解/分工/并行/上下文**：影响识别 Not Applicable；单 Planner 一次性分解全部工具调用；无多专业生成 Agent（仅 Planner + 确定性 Task Fetching Unit + Executor + Joiner）；TFU 流式监听 Planner 输出，将所有前置 `$id` 已解析的任务异步并行分发；上下文通过 `$id` 精确替换传递。
20. **失败处理**：Joiner 汇总执行结果，若发现不足或需探索下一步（如 WebShop），触发动态重新规划（Replanning Loop）。
21–23. **实验/指标/结果（E1）**：对比 ReAct 与 OpenAI Parallel Function Calling；指标为准确率、延迟加速比与 Token 成本。在 GPT 模型上：HotpotQA 准确率 62.5→62.0（1.80× 加速、3.37× 降本）；Movie 72.5→77.1（3.74× 加速、6.73× 降本）；ParallelQA 89.1→89.4（2.15× 加速、4.65× 降本）；LLaMA-2 70B 准确率提升约 ~9%。
24. **局限性**：仅处理无副作用只读工具调用的**数据流依赖**，不处理多个生成 Agent 同时修改同一游戏世界状态导致的**语义依赖、写写冲突与世界不变量破坏**；且 GPT 模型下准确率几乎未升，收益主要在延迟与成本。
25. **对 RQ1 的适用性**：高（工程蓝图）。Planner + TFU + `$id` 占位符 + 有限 Replanning 可直接改造为本项目的 Manager + Rule-based Scheduler，但**不能将其当作本研究创新**。

### 3.2 [S2] DynTaskMAS（EV-02）
1–8. **元数据**：*DynTaskMAS: A Dynamic Task Graph-driven Framework for Asynchronous and Parallel LLM-based Multi-Agent Systems*；Junwei Yu, Yepeng Ding, Hiroyuki Sato；2025-12-02 (v2)；ICAPS 2025 Preprint；`arXiv:2503.07675v2`；[HTML](https://arxiv.org/html/2503.07675v2)；预印本（标注为 ICAPS 会议版预印本）；**无公开代码链接**。
9–11. **研究问题/环境/输入**：解决传统 LLM-MAS 串行执行与 GPU 利用率低的问题；环境为合成任务复杂度测试（5–10、20–30、50+ 子任务）与 7-Agent 旅行规划案例（4×RTX 3090, TensorRT-LLM, Llama-3.1-8B INT8）；输入为复杂任务描述。
12–14. **依赖定义/来源/表示**：带权任务依赖 DAG $G=(V,E,W)$，边权 $W(v_i,v_j)=\alpha C(v_j)+\beta I(v_i,v_j)$；由 DTGG 递归分解生成（Alg. 1）。
15–19. **影响识别/分解/分工/并行/上下文**：影响识别 Not Applicable；DTGG 递归分解（但 Alg. 1 第 5 行 `for j < k` 会产生全连接偏序链！）；APEE 根据优先级公式 $P(v_i)=C(v_i)/\max(W+P(v_j))$ 异步并行分发至 Agent Pool；SACMS 维护分层 Context Forest，通过 Jaccard 标签相似度与余弦检索分发上下文，并用 2PC Update Handler 同步索引；AWM 贪心优化工作流与资源分配。
20. **失败处理**：对反射循环设最大迭代上限 $N \le 3$ 及改进阈值 $\varepsilon$；未给出跨 Agent 内容冲突解决机制。
21–23. **实验/指标/结果（E1 仅效率）**：对比传统串行执行；执行时间缩短 21.3%（Simple 4.7s→3.7s）、27.6%（Medium 9.8s→7.1s）、33.0%（Complex 18.5s→12.4s）；资源利用率 65%→88%（+35.4%）；16 Agent 吞吐扩展 3.47×（42.7 tasks/s），32 Agent 出现 SACMS 竞争导致次线性衰减。
24. **局限性（关键批判）**：(1) **无开源实现**；(2) **实验零内容质量、正确性或一致性指标**，仅测 GPU/延迟；(3) Alg. 1 伪代码存在严重过度串行缺陷；(4) SACMS 分布式检索与本项目 Full World State 冲突。
25. **对 RQ1 的适用性**：低-中（仅参考其反射上限 $N\le 3$ 与异步就绪队列思想，**不推荐复用 SACMS 或 AWM**）。

### 3.3 [S3] RPGAgent（EV-03）
1–8. **元数据**：*RPGAgent: Driving Coherent Story-to-Play Generation with an LLM-Based Multi-Agent System*；Shunan Zhang, Yi Xiao, Ruoxuan Ma, Chi-Sing Leung；2026-04；ACM CHI 2026, pp. 1–22；DOI: `10.1145/3772318.3790326`；[Scilit](https://www.scilit.com/publications/f182d27036f5085753c370bb8cdf19ba)；正式会议论文（**ACM 付费墙，仅摘要与元数据可核实**）；无公开代码。
9–20. **技术核实范围**：面向新手设计者的创作期 Story-to-Play 快速原型制作；基于 Elemental Tetrad（故事、机制、美学、技术）分工，专业智能体交换结构化数据，结合 LLM 与 PCG 生成连贯可玩的 RPG 原型。具体依赖图形式、任务分解算法、并行策略与失败处理均标记为 **Not Reported / Paywall Restricted**。
21–23. **实验结果（E2 部分核实）**：N=18 被试内用户研究，在用户体验与创作满意度上优于 GPT 辅助基线（精确统计值受全文访问限制未核实）。
24–25. **局限与适用性**：定位为离线创作工具而非运行时玩家行为驱动增量更新；仅作为“结构化跨领域多智能体优于单 GPT 辅助”的背景参考。

### 3.4 [S4] AutoWorldBuilder（EV-04, EV-05）
1–8. **元数据**：*Fictional Worldbuilding: Multi-Agent LLM Collaboration with Hierarchical Context Compression and Iterative Review*；Jingbo Chen, He Wang, Wei Yuan, Yuqiao Lai, Zhenyan Lu（NUDT）；2026-07-10；arXiv:2607.09403v1（JAIR 投稿）；[HTML](https://arxiv.org/html/2607.09403v1)；预印本；附录 D 声明代码“部分公开”但未附 URL。
9–11. **研究问题/环境/输入**：解决长文本世界观构建中的上下文爆炸、多样性-一致性冲突与质量控制；环境为 5 类题材 × 4 用例 = 20 个从零构建世界观任务（GPT-OSS 120B 与 DeepSeek v3.2）；输入为 1–2 句自然语言世界设定。
12–14. **依赖定义/来源/表示**：两套设计：(a) **ConceptNetwork**（16 类语义关系 + 5 类冲突算法）；(b) **TaskDAG** $G=(T,D)$（由 TaskDecomposer 生成，用于批调度）。
15–19. **影响识别/分解/分工/并行/上下文**：影响识别 Not Applicable；TaskDecomposer 一次性分解为数十任务；21 个 Skill-driven 专业 Agent + 8 个独立 Auditor，按 6×6 兼容矩阵隔离信息并配置差异化温度（Geography 0.3 vs Fantasy 0.9）；HybridBatchPartition（Alg. 3）结合 Kahn 拓扑排序、依赖层级 $\ell(t)$ 与语义局部性分批（2–10 任务/批），强制并行约束 $D_t \subseteq \text{completed\_tasks}$；四层上下文压缩 + FAISS 实现 89.9%–90.7% Token 压缩。
20. **失败处理**：入口 DAG 环检测与字段校验直接安全终止（40 次运行中拦截 1 次环依赖 `urban_01` 与 1 次字段缺失 `historical_02`）；提案未过审进入最多 2 轮修订。
21–23. **实验结果（E1/E2）**：38/40 成功（95.0%）；每世界 56.2–103.4 概念，耗时 18–31 分钟；提案通过率从首轮 42% 升至 85.5%（GPT-OSS）/ 99.2%（DeepSeek）。
24. **关键局限（全文核实，防止误引）**：(1) **Section 6.4 Limitation 1 明确承认：16 类语义关系解析模块未激活，边覆盖率为 0%**——其 ConceptNetwork 实际退化为无边节点集（**E2**）；(2) **Limitation 2**：8 个 Auditor 在 121+855 次审查中通过率 100%（0 缺陷检出），说明审查阈值过宽；(3) **Section 5.4**：无真实消融实验，Table 17 仅为理论估计；(4) 离线 18–31 分钟文本生成，无法用于实时游戏更新。
25. **对 RQ1 的适用性**：高参考价值（Kahn 入口环检测、批级可见性约束 $D_t \subseteq \text{completed\_tasks}$、差异化温度），同时作为“自动语义关系图极易落地失败”的重要反面警示。

### 3.5 [S5] DRILS（EV-06, EV-07）
1–8. **元数据**：*DRILS: Dependency-based Requirement Change Impact Analysis Using LLMs*；Romina Etezadi, Ikram Darif, Lionel Briand, Ramesh S, Prakash Peranandam（University of Ottawa & General Motors）；2026-10-24；arXiv:2610.33920v1 [cs.SE]；[HTML](https://arxiv.org/html/2610.33920v1)；预印本；复现包声明录用后公开。
9–11. **研究问题/环境/输入**：软件需求变更影响分析（CIA）；环境为 3 个汽车安全关键 SRS 数据集（APA 67 需求/10 变更、TJA 31/9、ADB 40/12，平均影响密度 MID < 7%）；输入为需求列表、手工标注的需求依赖图（RDG）与变更请求。
12–14. **依赖定义/来源/表示**：RDG 由前序工作（Darif et al., 2026）标注，表示为三元组 `(req_1, type, req_2)`，聚焦 4 类变化相关依赖：`Requires`（有向）、`Implements`（有向）、`Conflicts`（无向）、`Details`（有向）。
15–19. **影响识别/分工/并行/上下文**：四步流水线：(1) RE-RAG 消歧并生成简洁要点领域上下文；(2) DBSCAN 语义聚类；(3) 2 个异构 Generator Agent（GPT-4o + Claude Sonnet）结合 RDG 独立输出 `{impacted_req, rationale, change_location, confidence_score(1-5)}`；(4) 跨家族 Judge Agent（Gemini Flash）综合两代理输出与辅助证据过滤假阳性。
20. **失败处理**：通过双 Generator 并集保召回 + Judge 过滤保精度缓解单模型遗漏与误报。
21–23. **实验结果（E1）**：均值 Recall 87.1%、Precision 76.3%、F1 80.9%，显著优于 ProReFiCIA（F1 55.0%, P 41.33%，Fisher 精确检验三数据集 Precision 均 $p<0.05$）。关键消融：(a) 移除 RDG 使 F1 从 81.0%→76.7%、Recall 87.1%→81.2%、标准差 0.026→0.05；(b) 移除全部辅助输出（R+CL+CS）使 Recall 87.1%→71.6%、F1 80.9%→70.2%；(c) **D2 小数据集（31 需求）上不聚类全量输入（`w/o-Cluster`）F1 达 88.6%，高于聚类（84.8%）**；(d) 单个 Generator Precision 仅 18%–46%，过滤步是高精度关键。
24. **局限性与跨领域差异**：软件 SRS 变更通常对应唯一人工共识真值且影响稀疏（<7%）；动态游戏更新存在多合法剧情分支，且不能依赖手工预标全部隐式依赖。
25. **对 RQ1 的适用性**：极高。直接验证了“显式依赖三元组 + 强制输出 Rationale 与拟改位置 + 候选集与更新集分离”的科学有效性，并支持小规模游戏世界直接用全量上下文而非聚类。

### 3.6 [S6] DepPrompt-RPG（EV-08）
1–8. **元数据**：*From World-Gen to Quest-Line: A Dependency-Driven Prompt Pipeline for Coherent RPG Generation*；Dominik Borawski, Marta Szulc, Robert Chudy, Małgorzata Giedrowicz, Piotr Mironowicz（Gdańsk Univ. of Technology）；2026-04-28；arXiv:2604.25482v1 [cs.CL]；[HTML](https://arxiv.org/html/2604.25482v1)；预印本；仓库声明 `github.com/borawskiD/PCG_in_RPG_Systems_Using_LLM`。
9–19. **技术细节**：5 阶段固定顺序（World → NPCs → Player → Campaign-Level Quests → Extended Quests），使用 GPT-5（T=1.0）与 Python `networkx` 3.5；每阶段以全部前置阶段的结构化 JSON 为条件输入；特别区分“战役级轻量任务骨架”与“单任务局部细化”两层结构（Section IV-D–E）。
20–24. **失败处理/结果/局限（E1/E2）**：基础阶段 JSON 解析失败则中止并保存 `.txt` 人工恢复；20 次完整运行由 4 名作者内部评审，5 分制均分 4.12–4.60（Table I）。**局限**：纯离线固定流水线、无引擎执行、无玩家行为增量更新、无基线对比、无跨评委一致性（IAA）统计。
25. **对 RQ1 的适用性**：中等。其“轻量骨架/契约先行 + 局部细化”与 `networkx` 内存图可借鉴，但其固定串行流水线正是本项目 RQ1 要超越的对照基线（Fixed-Order Pipeline）。

### 3.7 [X1] Flow（EV-11）
1–8. **元数据**：*Flow: Modularized Agentic Workflow Automation*；Boye Niu, Yiliao Song, Kai Lian, Yifan Shen, Yu Yao, Kun Zhang, Tongliang Liu；2025-02-23 (v2)；ICLR 2025；`arXiv:2501.07834v2`；[HTML](https://arxiv.org/html/2501.07834v2)；正式顶会论文；[tmllab/2025_ICLR_FLOW](https://github.com/tmllab/2025_ICLR_FLOW)。
9–20. **技术细节**：将工作流表示为 JSON 字典化的 AOV（Activity-on-Vertex）DAG：`{subtask_req, status, data, num_parents_not_completed, child, agent}`；**Theorem 3.1 数学证明冗余任务依赖边严格降低期望完成子任务数**；用并行度 $P_{\text{avg}} = \frac{1}{T}\sum |S_t|$ 与依赖复杂度 $C_{\text{dependency}} = \sigma_{\deg(v)}$ 从 $K$ 个候选图中选最优图；支持批末动态更新（Update After Task Completion，避免并发更新浪费 API 调用，Appendix D.4）。
21–24. **实验结果与局限（E1）**：在 Gobang、LaTeX Beamer、Website Design 三任务上，平均成功率 93%（MetaGPT 71%、AutoGen 66.7%、CAMEL 48.7%），人工评分 3.54/4；随机掩码故障注入下动态更新将 Gobang 成功率从 0% 提至 93%（Table 4）。局限：无持久化共享世界并发写保护；动态更新显著增加延迟（Table 9）。
25. **对 RQ1 的适用性**：极高。直接支撑最小必要任务依赖边原则、AOV 字典表示及任务图评估指标。

### 3.8 [X2] CoAgent 与 [X3] Concurrency Position（EV-12, EV-13）
- **CoAgent**（Lyu et al., SJTU, `arXiv:2606.15376v1`, 2026-06, **E1**）：深度剖析共享状态多智能体并发异常（如 K8s 金丝雀发布中的 Stale Read 导致最终状态不等价于任何串行顺序，Fig. 1），证明**静态写集划分无法阻止陈旧读违背跨对象不变量**；实测 2PL 死锁 0.81 次/试验（1.04×）、OCC 中止 0.95 次/试验（0.93×，Token 1.83×）；提出预序通知协议 MTPO，在 10 个高竞争负载上达近串行正确率（差 <5%）与 1.4× 加速。
- **Concurrency Position**（Yang et al., ETH Zurich 等, `arXiv:2608.18092v1`, 2026-06, **E2**）：将 Stale Read、Lost Update、Stale Correction、Action-Message Desynchronization 统一映射至 ACID 隔离与一致性问题，汇总 Silo-Bench（67.1% 失败源于同步屏障与状态冲突）与 CodeR（移除任务图解决率 22%→10%）证据。
- **对 RQ1 的关键启示**：本项目为单进程内存 JSON 世界，无需实现面向不可 Fork 外部系统的完整 MTPO 中间件，但**必须**采用“统一只读快照隔离（Snapshot Isolation）+ 显式 Read/Write Set 声明 + DAG 序列化 RW/WW 冲突 + 聚合期写冲突检测”，防止并行生成引发 Lost Update 与 Stale Read。

### 3.9 [X4] SagaLLM、[X5] Scaling Agent Systems 与 [X6] MAST（EV-14, EV-15, EV-16）
- **SagaLLM**（Chang & Geng, PVLDB Vol. 18, `arXiv:2503.11951v3`, **E1**）：提出三态分离（$S_A$ 应用态、$S_O$ 操作日志态、$S_D$ 依赖状态）与独立全局验证；实验揭示 Claude 3.7、DeepSeek R1、GPT-4o 在动态扰动重规划时会出现**注意力收窄**并**改写不可变历史事件**（Table 6–8）。*注*：外部复现论文 RAC（`arXiv:2605.03409v2` §5.1）报告原仓库代码不可直接运行且 LLM 生成补偿代码易幻觉，故仅借鉴其三态架构。
- **Scaling Agent Systems**（Kim et al., Google Research & MIT, `arXiv:2512.08296v3`, 2026-04, **E1**）：260 组受控配置揭示：(1) **MAS 不必然优于 SAS**（跨 6 基准均值 −0.3%，Finance +80.8% vs PlanCraft −70.0%）；(2) 轮数随 Agent 数超线性增长 $T=2.72(n+0.5)^{1.724}$，**超过 3–4 个 Agent 后固定预算下性能急剧稀释**；(3) 独立并行无中心验证的轨迹误差放大 **17.2×**，中心化协调压降至 **4.4×**；(4) 单智能体基线 >45% 时出现能力饱和效应（$p=0.004$）。
- **MAST**（Cemri et al., UC Berkeley, NeurIPS 2025, `arXiv:2503.13657v3`, **E1**）：分析 1,642 条轨迹建立 14 种失败模式分类（$\kappa=0.88$），表明结构化拓扑与验证干预（+15.6%）优于单纯改 Prompt。

### 3.10 [X7] VillagerAgent、[X8] Ripple / NarrativeGenie 与 [S7/S8] Ashby-KG / CONAN（EV-09, EV-10, EV-17, EV-18, EV-20）
- **VillagerAgent**（Dong et al., ACL 2024 Findings, `arXiv:2406.05720v1`, **E1**）：DAG Task Decomposer + Agent Controller + State Manager 在 Minecraft 中将烹饪完成率从 AgentVerse 的 29.75% 提至 85.26%；但 Table 2 与 Table 6 同时证实：**过多 Agent（8 个）与过度分散的异构能力会显著拉低完成率**。
- **Ripple**（Yadavally & Nguyen, ICSE 2026, **E1**）：两阶段变更影响分析（Seed-to-Scope 依赖扩展保高召回 + Plan-then-Predict 局部依赖簇推理保高精度），F1 提升 39.7%–380.8%。
- **NarrativeGenie**（Kumaran et al., AIIDE 2024, **E1**）：偏序事件图支持玩家驱动的动态叙事节拍调整，但局限于叙事对话域。
- **Ashby-KG**（CHI 2023, **E1 部分**）与 **CONAN**（*Entertainment Computing* 2021, **E1**）：前者证明实体关系图可约束 RPG 任务/对话生成；后者形式化了任务 Preconditions/Effects 因果链与目标可达性（Functional Dependency 理论根源）。

---

## 4. 开源实现调查与可复用性分析（Reuse / Adapt / Implement Matrix）

### 4.1 开源仓库核查清单（均为 Static Inspection Only / Not Runtime-tested）

| 开源项目 | Repo URL | License | 版本/Commit | 语言与核心依赖 | 任务图与调度机制 | 调用链追踪 | 复用判断 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **LLMCompiler** | `https://github.com/SqueezeAILab/LLMCompiler` | **MIT** | 无 Tag；`a00c9d3` | Python 3.10+, OpenAI/vLLM/LangChain | 编号任务列表 + `$id` 依赖解析 + 异步 TaskFetchingUnit | `run_llm_compiler.py` → `LLMCompiler` (`src/llm_compiler/llm_compiler.py`) → `Planner` → `TaskFetchingUnit` → Parallel Tool Exec → `Joiner` | **Design Reference / Adaptation**（原版硬绑定 LangChain QA 工具，改为本项目的轻量 asyncio + `graphlib` 调度器更洁净） |
| **Flow** | `https://github.com/tmllab/2025_ICLR_FLOW` | 未在正文标注（需仓库核实） | ICLR 2025 版 | Python, OpenAI API | JSON 字典 AOV 图（`num_parents_not_completed`, `child`） | Init AOV (`UpdateGraph` 选最大 $P_{\text{avg}}$ 最小 $C_{\text{dep}}$) → Topo Sort → Parallel Exec → Post-Batch Refine | **Design Reference**（借鉴 AOV 字典、$P_{\text{avg}}/C_{\text{dep}}$ 指标与批末更新） |
| **VillagerAgent** | `https://github.com/cnsdqd-dyb/VillagerAgent-Minecraft-multiagent-framework` | 未核实 | ACL 2024 版 | Python + Mineflayer (JS) | 列表转 DAG（Alg. 1）+ 就绪集扫描（Alg. 2） | `StateManager` → `TaskDecomposer` → `AgentController` → `BaseAgent` (ReAct) | **Design Reference**（强耦合 Minecraft Mineflayer API，不可直接复用） |
| **SagaLLM** | `https://github.com/genglongling/SagaLLM` | CC BY-NC-ND（论文）；代码未核实 | PVLDB 2025 版 | Python + LangGraph | `dependency.py` + `saga_coordinator.py` + `validators.py` | Phase 1 人工 → Phase 2 代码生成 → `GlobalValidationAgent` → `SagaCoordinator` | **Not Recommended (代码) / Design Reference (思想)**（外部论文 RAC 报告原代码存在版本兼容与幻觉问题） |
| **Python `graphlib` & `NetworkX`** | Python 3.9+ Stdlib / `networkx.org` | PSF / BSD-3-Clause | Python 3.9+ / NX 3.x | 纯 Python | 原生 `TopologicalSorter`（环检测 + `get_ready()`/`done()`）与 `MultiDiGraph` | 直接作为内存图与调度内核调用 | **Direct Reuse** |
| **Pydantic v2 & FastAPI & `asyncio`** | PyPI 官方库 | MIT / PSF | Pydantic 2.x, FastAPI | 纯 Python | 强类型契约校验与异步并发执行 | 作为统一后端底座与并发调度执行器 | **Direct Reuse** |

### 4.2 Reuse / Adapt / Implement 决策矩阵

| 系统模块 | 分类 | 依据与说明 |
| :--- | :--- | :--- |
| DAG 拓扑排序、环检测与就绪任务集计算 | **Direct Reuse** | 直接使用 Python 标准库 `graphlib.TopologicalSorter` 与 `NetworkX`（EV-27），严禁重新发明拓扑排序。 |
| 异步并发执行与结构化 JSON 契约校验 | **Direct Reuse** | 直接使用 Python `asyncio` + `Pydantic v2` + `jsonschema`（Task 3.6 既定底座）。 |
| 单次规划 + `$id` 上游输出引用 + 有界失败重规划 | **Adaptation** | 迁移 LLMCompiler（EV-01）与 Flow（EV-11）模式，适配游戏实体的 `$tmp_*` 预分配契约与 Read/Write Set 校验。 |
| 确定性显式内容依赖投影器（JSON → Memory Graph） | **New Engineering Required** | 借鉴 DepPrompt-RPG（EV-08）与 DRILS（EV-06），从 Task 3.6 规范 JSON 确定性提取带敏感度标签的显式有向边。 |
| 快照隔离 + 带溯源局部补丁聚合器 + 写冲突检测 | **New Engineering Required** | 借鉴 Orchestrated Reality（EV-22）与 CoAgent（EV-12），防范并行写导致的 Lost Update 与 Stale Read。 |
| **混合依赖感知玩家行为影响识别与动态任务图构建** | **Research Required** | **本项目 RQ1 核心研究组件**：在多合法解开放 RPG 环境下验证显式图 + LLM 语义推理对直接/间接影响识别与跨领域协调的净收益（EV-29）。 |
| 跨 Agent 冲突局部修复算法 | **Deferred to Task 3.8** | 本阶段仅输出结构化 `ConflictReport` 与 `provenance` 溯源证据，核心修复算法留待 RQ2（Principle 11）。 |
| 独立图数据库（Neo4j）、SACMS 分布式检索、2PL 锁、全量 MTPO、LLM 自动生成补偿代码 | **Not Recommended** | 在单人本地 Full World State 场景下属过度工程化或已被文献证实高风险（EV-02, EV-12, EV-14）。 |

---

## 5. 研究空缺分析（12 项核心能力对齐矩阵）

| 能力维度 | LLMCompiler | DynTaskMAS | RPGAgent | AutoWorldBuilder | DRILS | DepPrompt-RPG | Flow | CoAgent | VillagerAgent | **本项目目标 (RQ1+RQ2)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1. 运行时玩家行为驱动更新 | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | △(NPC行动) | **✓** |
| 2. 已有游戏内容增量修改 | ✗ | ✗ | ✗ | ✗ | △(仅识别) | ✗ | ✗ | ✓(通用态) | ✗ | **✓** |
| 3. 显式游戏内容依赖建模 | ✗ | ✗ | △ | ✗(0%激活) | ✓(SRS RDG) | ✓(离线) | ✗ | ✗ | ✗ | **✓** |
| 4. 隐式语义依赖识别（带证据） | ✗ | △ | △ | ✗(未实现) | ✓(LLM+RAG) | ✗ | ✗ | △ | ✗ | **✓** |
| 5. 直接与间接受影响内容识别 | ✗ | ✗ | ✗ | ✗ | ✓(SRS) | ✗ | ✗ | ✗ | ✗ | **✓** |
| 6. 按实际影响动态组织专业 Agent | △(工具) | ✓ | ✗(推测固定) | ✓(从零) | ✗(固定4步) | ✗(固定5步) | ✓ | ✗ | ✓ | **✓** |
| 7. 动态生成任务依赖 DAG | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ | ✓ | **✓** |
| 8. 并行与串行混合协调 | ✓ | ✓ | ✗ | ✓(批级) | △ | ✗ | ✓ | ✓ | ✓ | **✓** |
| 9. 持久化世界状态（不可变历史） | ✗ | ✗ | △ | △(静态) | ✗ | ✗ | ✗ | ✓ | △ | **✓** |
| 10. 引擎可执行功能可玩性 | ✗ | ✗ | ✓(创作期) | ✗ | ✗ | ✗ | △(代码) | ✓(K8s) | ✓(MC) | **✓** |
| 11. 未受影响内容严格保留 | ✗ | ✗ | ✗ | ✗ | ✓(精确率) | ✗ | ✗ | ✓ | ✗ | **✓** |
| 12. 跨 Agent 生成冲突识别与修复 | ✗ | ✗ | △ | △(0检出) | ✗ | ✗ | △ | ✓(通知) | ✗ | **✓ (Task 3.8)** |

### 关键批判性结论（遵守 Principle 5 & Principle 9）
1. **哪些能力已有成熟解法（不可包装为创新）**：通用 DAG 任务分解、Kahn 拓扑排序、异步并行执行、`$id` 上游占位符替换（LLMCompiler、Flow、AutoWorldBuilder 已成熟）。
2. **相邻领域已部分解决的抽象问题**：软件工程 CIA（DRILS、Ripple）已验证“显式依赖图 + LLM 语义推理”可提升变更影响识别；系统领域（CoAgent、SagaLLM）已揭示并发读写共享状态的 Stale Read / Lost Update 异常与三态管理必要性。
3. **本项目的真实研究聚焦与风险**：动态 RPG 运行时更新同时叠加了 **(a) 多合法解开放语义空间**（不同于软件 SRS 的单一正确影响集）、**(b) 强可执行功能约束与合法对象循环引用**（不同于纯文本世界观）以及 **(c) 跨领域增量修改下未受影响内容保留与并行写一致性**。同时，依据 *Scaling Agent Systems*（EV-15），多智能体并不保证必然优于单智能体，因此本项目的核心学术价值在于**实证检验依赖感知动态协调在多跳跨领域游戏更新中相比单智能体与固定流水线的真实收益边界与成本权衡**。
