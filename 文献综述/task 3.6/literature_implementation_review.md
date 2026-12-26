# File 01 — Literature Implementation Review（Task 3.6.1）

**文献检索日期**：2026-12-02  
**研究主题**：基于大型语言模型的依赖感知多智能体动态游戏内容生成与更新机制（内容表示、运行时执行、增量更新与多智能体交换）  
**证据等级说明**：
- **E1**：论文正文/附录明确描述技术细节，且具有实际运行或实验验证。
- **E2**：论文明确描述方法或形式化设计，但对应能力尚未充分验证（如 Work-in-Progress 或未激活模块）。
- **E3**：开源代码或官方文档中存在真实实现，但缺少正式学术评估。
- **E4**：基于已有论文/工程实现提出的迁移建议或合理推断。

---

## 1. 文献检索策略、筛选标准与访问边界声明

### 1.1 检索策略
本次调查围绕初始线索文献（4 篇 Seed Papers + 3 篇 Supplementary References）与 2023–2026 年间的扩展文献展开，检索范围覆盖 ACM CHI、ACM UIST、AAAI AIIDE、IEEE CoG、ICCC、MDPI *Systems*、arXiv（cs.HC / cs.AI / cs.CL / cs.MA）及 GitHub 开源仓库。核心检索关键词组合包括：
- `LLM executable quest generation JSON schema RPG game engine`
- `multi-agent dynamic game content generation RPG runtime state patch`
- `LLM incremental game world state update JSON patch diff`
- `neuro-symbolic interactive fiction world-state transformations PAYADOR IVIE`
- `Godot LLM runtime dynamic content generation DialogueManager TileMapLayer`

### 1.2 纳入与排除标准
- **纳入标准**：(1) 明确涉及结构化游戏内容表示（JSON/Schema/实体模型/图结构/DSL）；(2) 涉及可执行游戏逻辑、运行时状态更新、增量补丁或多智能体结构化内容交换；(3) 具有可核实的论文正文、附录或公开代码。
- **被排除的重要文献及理由**：
  - **纯文本角色扮演与人格微调研究**（如 *Character-LLM*、*RoleLLM*）：仅关注单角色人设一致性，无结构化世界状态与可执行游戏机制，无法支撑引擎级动态内容更新。
  - **扩散模型像素级世界生成**（如 GameNGen 等 neural/diffusion game engines）：研究重点为视觉帧生成而非符号化、可验证的游戏内容与依赖管理，超出本研究边界（Section 1.3）。
  - **通用多智能体软件工程框架**（如 *AutoGen*、*MetaGPT*、*ChatDev*）：虽提供角色协作范式，但缺乏游戏专用的状态机、可玩性验证与实体引用约束（亦被 *Orchestrated Reality* Section 2 明确指出）。
  - **离线图像/3D 资产与纯自然语言 GDD 生成**：不涉及运行时可执行对象实例化与增量世界状态更新。

### 1.3 访问限制与信息核实声明
为严格遵守 Principle 9（禁止虚构），以下访问限制必须明示：
1. **本项目现有代码仓库**（`https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation`）：在 2026-12-02 检索时返回不可访问（私有仓库或 404），且搜索引擎无索引记录；因此本项目游戏侧分析严格基于原始 `HarshNarayanJha/arcane-quest` 公开仓库与 Prompt 提供的设计约束。
2. **Paper 2（RPGAgent, CHI '26, DOI: `10.1145/3772318.3790326`）**：ACM Digital Library 全文受付费墙限制，且未检索到公开 GitHub 仓库。本报告仅引用可核实的 CHI '26 官方议程与 Scilit 索引中的完整元数据、摘要及实验人数（N=18）；其内部 JSON Schema 具体字段与代码细节标记为**未核实（受付费墙限制）**。
3. **Paper 3（Ashby et al., CHI '23, DOI: `10.1145/3544548.3581441`）**：ACM DL 全文受付费墙限制；本报告依据可核实的官方摘要、Semantic Scholar 索引及作者 CHI '23 官方演讲实录（YouTube `-iMEEqZwXJg`）进行客观分析，不臆测未公开的底层图模式代码。
4. **Paper 1（G-KMS）、Paper 4（Orchestrated Reality）及 6 篇扩展核心论文**（*JSON Whisperer*、*IVIE*、*PAYADOR / World-State Transformations*、*RPGBench*、*From World-Gen to Quest-Line*、*AutoWorldBuilder*、*Story2Game*）均已通过开放获取 HTML/PDF 全文（含附录）直接核实。

---

## 2. 纳入文献总览（12 项核心研究，8 项深度剖析）

| 编号 | 简称 | 完整标题与年份 | 发表渠道 / ID | 公开代码 | 全文核实 | 证据等级 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| P1 | **G-KMS**（Seed 1） | *Game Knowledge Management System: Schema-Governed LLM Pipeline for Executable Narrative Generation in RPGs* (2026-02) | MDPI *Systems* 14(2), 175 (`10.3390/systems14020175`) | 闭源（明确声明） | 全文+附录 A–D | **E1** |
| P2 | **RPGAgent**（Seed 2） | *RPGAgent: Driving Coherent Story-to-Play Generation with an LLM-Based Multi-Agent System* (2026) | ACM CHI '26, pp. 1–22 (`10.1145/3772318.3790326`) | 未发现公开仓库 | 仅摘要/元数据 | **E2（部分核实）** |
| P3 | **Ashby-KG**（Seed 3） | *Personalized Quest and Dialogue Generation in Role-Playing Games: A Knowledge Graph- and Language Model-based Approach* (2023-04) | ACM CHI '23 (`10.1145/3544548.3581441`) | 未验证可访问代码 | 摘要+演讲实录 | **E1（部分核实）** |
| P4 | **Orchestrated Reality**（Seed 4） | *Orchestrated Reality: From Role-Play to Living, Playable Game Worlds — LLM-Driven World Simulation as a Parameterized-Action POMDP* (2026-06) | arXiv:2606.16014v1 / CHI PLAY Companion '26 | 论文提及 WorldLines，未附公开 URL | 全文 | **E2（WIP）** |
| P5 | **JSON Whisperer** | *JSON Whisperer: Efficient JSON Editing with LLMs* (2025-10) | arXiv:2510.04717v1 | [JSON-Whisperer 数据集](https://github.com/emnlp2025/JSON-Whisperer/) | 全文+附录 A | **E1** |
| P6 | **IVIE** | *IVIE: A Neuro-symbolic Approach to Incremental and Validated Generation of Interactive Fiction Worlds* (2026-06) | ICCC 2026 / arXiv:2606.13348v1 | [micaelavaucher/IVIE](https://github.com/micaelavaucher/IVIE) (GPL-3.0) | 全文+仓库 | **E1** |
| P7 | **PAYADOR / WST** | *World-State Transformations for Neuro-symbolic Interactive Storytelling* (2026-05, 延续 PAYADOR ICCC '24) | ICCC 2026 / arXiv:2605.24719v1 | [pln-fing-udelar/payador](https://github.com/pln-fing-udelar/payador) (GPL-3.0) | 全文+仓库 | **E1** |
| P8 | **RPGBench** | *RPGBench: Evaluating Large Language Models as Role-Playing Game Engines* (2025-02) | arXiv:2502.00595v1 | 未在正文附独立链接 | 全文+附录 A–D | **E1** |
| P9 | **DepPrompt-RPG** | *From World-Gen to Quest-Line: A Dependency-Driven Prompt Pipeline for Coherent RPG Generation* (2026-04) | arXiv:2604.25482v1 | `borawskiD/PCG_in_RPG_Systems_Using_LLM`（附录 A 声明） | 全文+附录 B | **E1/E2** |
| P10 | **AutoWorldBuilder** | *Fictional Worldbuilding: Multi-Agent LLM Collaboration with Hierarchical Context Compression and Iterative Review* (2026-07) | arXiv:2607.09403v1 (JAIR 投稿) | 声明部分公开（未附 URL） | 全文+附录 A–D | **E1/E2** |
| P11 | **Story2Game** | *Story2Game: Generating (Almost) Everything in an Interactive Fiction Game* (2025-05) | arXiv:2505.03547v1 | 未附公开 URL | 全文+附录 A | **E1** |
| P12 | **支撑参考组** | *PANGeA* (AIIDE '24, arXiv:2404.19721)、*Word2World* (arXiv:2405.06686)、*GROMIT* (UIST '24 Best Paper)、*mindcraft / Collaborating Action by Action* (arXiv:2504.17950v1) | 见各条目 | `humin-game-lab/pangea`, `umair-nasir14/Word2World` | 摘要/正文片段+仓库 | **E1/E3** |

---

## 3. 重点论文深度技术分析（20 项标准档案）

### 3.1 Paper 1 — G-KMS（Game Knowledge Management System）
1. **完整标题**：*Game Knowledge Management System: Schema-Governed LLM Pipeline for Executable Narrative Generation in RPGs*
2. **作者**：Aynigar Rahman, Aihe Yu, Kyungeun Cho（Dongguk University-Seoul）
3. **发表日期**：2026-02-05
4. **发表期刊**：*Systems* (MDPI), Vol. 14, Issue 2, Article 175（26 页）
5. **DOI**：`10.3390/systems14020175`
6. **原文链接**：[https://www.mdpi.com/2079-8954/14/2/175](https://www.mdpi.com/2079-8954/14/2/175)
7. **发表状态**：正式同行评审期刊论文（Open Access, CC BY）
8. **开源代码链接**：**未公开**（Data Availability Statement 明确声明因机构与商业限制不公开源码与检查点）
9. **实际研究问题**：解决自由文本 LLM 叙事生成无法被实时游戏引擎解析与执行的鸿沟，提出基于 Schema 治理的可执行游戏知识生命周期管道（Section 1, Section 3.1）。
10. **游戏类型与运行环境**：2D 俯视角 RPG 基准（Unity + WebGL，包含 Campsite/Forest/Stadium/Tent 四个瓦片子区域，Section 3.4, Figure 9）。
11. **输入数据表示**：四层复合 Prompt（Appendix A, Table A1）：(a) Constraint Layer（`task.schema.json`、Prefab 白名单、枚举条件与动作集）；(b) Context Layer（结构化 World Bible：地点、阵营、角色、性格）；(c) Few-Shot Layer（经验证的 golden-sample Quest JSON）；(d) Generation Request Layer。
12. **输出数据表示**：严格遵循 JSON Schema Draft-7（`additionalProperties = false`）的单一完整 Quest JSON，包含角色定义、物品触发器、条件分支对话图与状态机（`START → SEARCHING → RETURNING → COMPLETE`），支持 6 种条件谓词（`flagTrue`, `flagFalse`, `questStateIn`, `routeIn`, `routeUnset`, `proximity`）与 5 种动作原语（`setFlag`, `setObjective`, `setQuestState`, `log`, `lockRoute`）（Appendix A, Table A1; Appendix C, Figure A1）。
13. **游戏内容执行方式**：Unity C# Quest Loader 镜像 `task.schema.json` 结构，读取验证通过的 JSON 并实例化角色、任务图与分支对话流（Section 3.4, Figure 8）。
14. **增量更新能力**：**不支持**。每次独立生成单个静态任务 JSON，Section 5 明确指出“Task schemas and world knowledge remain largely static, constraining long-term narrative evolution and cross-task dependencies”。
15. **验证方式**：两阶段后处理（Appendix B, Table A2 & A3）：(1) 确定性规范化（Normalization：清除非法键、补全 `return_to_main` 防死路分支、曼哈顿距离吸附至最近可行走格、对齐 `metadata.title`、记录 `post_normalize.fixlog`）；(2) 语义-结构验证（Draft-7 Schema、Prefab/立绘命名白名单、可行走坐标容差、对话图 `option.next` 与 `endingId` 闭环检查）+ Unity Smoke Test。
16. **实验设置**：生成器 GPT-4o（T=0.3/0.7/1.0 各 100 任务），独立评估器 GPT-4o-mini（60 任务分层抽样），人类玩家研究 N=15（每人完成 ≥3 个 WebGL 任务，13 题 Likert 量表）（Section 4）。
17. **真实实验指标与结果**（**E1**，Table 2, Table 4, Table 5, Table 7, Table 8, Table 10）：
    - **消融实验（Table 2）**：移除确定性 Normalization 后，即使 Smoke Pass Rate 为 100%，**Validate Pass Rate 从 85%（T=0.7）骤降至 0%**！最终系统在 T=0.7 达 100% Smoke Pass、85% Validate Pass、0 死路（dead_ends=0）、平均 5.38 个可达结局。
    - **多样性与冗余（Table 4–5）**：T=0.7 时 Token 熵 2.45、路线熵 0.75、S-BERT 近重复率（>0.9）仅 2.3%。
    - **人类玩家评估（Table 10, N=15）**：可玩性与清晰度 4.17/5，叙事逻辑 4.23/5，世界一致性 4.40/5，对话自然度 4.60/5，总体满意度 4.57/5。
18. **已知局限**：世界知识库静态；不支持跨任务依赖、玩家行为驱动的持续世界演化或运行时增量补丁；源码闭源。
19. **对本项目的参考价值**：极高。为“可执行条件/动作原语集 + Prefab/Tile 白名单 + 确定性规范化层 + 多层验证门控”提供了最强的实证依据（E1）。
20. **复用建议**：**Design Reference（设计思想直接迁移，需在 Python + Godot 中重新实现）**。

---

### 3.2 Paper 2 — RPGAgent（Seed 2）
1. **完整标题**：*RPGAgent: Driving Coherent Story-to-Play Generation with an LLM-Based Multi-Agent System*
2. **作者**：Shunan Zhang, Yi Xiao, Ruoxuan Ma, Chi-Sing Leung
3. **发表日期**：2026（CHI '26）
4. **发表会议**：ACM CHI 2026, pp. 1–22
5. **DOI**：`10.1145/3772318.3790326`
6. **原文链接**：[CHI '26 Program](https://programs.sigchi.org/chi/2026/program/content/222237) / [Scilit Record](https://www.scilit.com/publications/f182d27036f5085753c370bb8cdf19ba)
7. **发表状态**：正式会议论文（ACM DL 付费墙，仅摘要与元数据可核实）
8. **开源代码链接**：未检索到公开仓库。
9. **实际研究问题**：面向新手游戏设计者的快速原型制作，将简短故事大纲转化为连贯的可玩 RPG 原型（Abstract）。
10. **游戏类型与运行环境**：RPG 原型（具体引擎因全文受限未核实）。
11. **输入数据表示**：简短故事大纲（short story outline），由 Elemental Tetrad 框架指导拆分（Abstract）。
12. **输出数据表示**：专业智能体之间交换结构化数据（structured data），联合生成叙事、场景与玩法机制（Abstract；具体 Schema 字段受付费墙限制未核实）。
13. **游戏内容执行方式**：结合 LLM 生成与程序化内容生成（PCG）产出可玩原型（Abstract）。
14. **增量更新能力**：**面向创作期（Story-to-Play）离线原型生成**，摘要未体现运行时玩家行为触发的增量世界状态更新能力。
15. **验证方式**：通过结构化数据交换保障故事与世界的结构正确性与一致性（具体验证器规则因全文受限未核实）。
16. **实验设置**：被试内用户研究（within-subjects study, N=18），对比 GPT 辅助基线（Abstract）。
17. **真实实验指标与结果**（**E2 / 部分核实**）：在 RPG 原型制作的用户体验与创作满意度上显著优于 GPT 辅助基线（具体数值受全文访问限制无法核实）。
18. **已知局限**：定位于创作期从零生成原型而非运行时持续演化；代码未公开。
19. **对本项目的参考价值**：中等（证明专业智能体通过统一结构化中间表示协作优于单 GPT 辅助，但不可作为运行时增量更新架构的直接模板）。
20. **复用建议**：**Design Reference（仅借鉴多智能体结构化数据交换理念）**。

---

### 3.3 Paper 3 — Ashby et al.（CHI '23, Seed 3）
1. **完整标题**：*Personalized Quest and Dialogue Generation in Role-Playing Games: A Knowledge Graph- and Language Model-based Approach*
2. **作者**：Trevor Ashby, Braden K. Webb, Gregory Knapp, Jackson Searle, Nancy Fulda（Brigham Young University）
3. **发表日期**：2023-04-19
4. **发表会议**：ACM CHI 2023
5. **DOI**：`10.1145/3544548.3581441`
6. **原文链接**：[Paper Guilds](https://pgl.jp/papers/646b58c97fb3e6002aabcf6f) / [Semantic Scholar](https://www.semanticscholar.org/paper/Personalized-Quest-and-Dialogue-Generation-in-A-and-Ashby-Webb/895efbee8fe665460c72c97737e34e0b822e39fb)
7. **发表状态**：正式会议论文（ACM DL 付费墙，已核实摘要与 CHI '23 官方演讲实录）
8. **开源代码链接**：未验证到可独立复用的公开仓库。
9. **实际研究问题**：如何结合手工构建的世界知识图谱与大语言模型，根据玩家自由文本输入生成个性化、与世界上下文对齐的 RPG 任务与对话。
10. **游戏类型与运行环境**：RPG 游戏原型（将玩家目标实例化为任务与 NPC 对话）。
11. **输入数据表示**：手工构建的世界知识图谱（World Knowledge Graph，表达角色、物品、地点之间的实体关系）+ 玩家自由文本输入。
12. **输出数据表示**：受知识图谱约束的任务结构与配套自然语言对话。
13. **游戏内容执行方式**：将生成的任务与对话绑定至已有世界实体（演讲实录指出新内容作为已有世界实体的关系扩展加入图谱）。
14. **增量更新能力**：支持围绕玩家目标动态生成新任务并扩展知识图谱，但对既有复杂多领域内容的冲突检测与回滚未见验证。
15. **验证方式**：知识图谱约束 + 自动化任务-对话相关性指标 + 人类评估。
16. **实验设置**：人类玩家/评估者对比生成任务与手工制作任务（流畅度、连贯性、新颖性、创造性）。
17. **真实实验指标与结果**（**E1 / 部分核实**）：人类评估表明生成任务在流畅度、连贯性、新颖性与创造性上接近手工制作任务，且动态性提升了玩家体验（精确表格数值因 ACM 付费墙受限）。
18. **已知局限**：依赖手工构建知识图谱；若引入专用图数据库（如 RDF/Neo4j）会带来额外的同步与查询维护成本。
19. **对本项目的参考价值**：高（反面/边界判别价值尤高）。**独立批判判断**：在本项目已确定“完整世界状态上下文（Section 3.1）”且世界规模紧凑的前提下，**不需要引入独立知识图谱数据库（RDF/SPARQL/Neo4j）**；采用 JSON 实体注册表 + 显式强类型 `entity_id` 外键引用即可在内存中无损投影为有向依赖图（如 Python `networkx`），既保留图关系表达力又避免双源同步开销。
20. **复用建议**：**Not Recommended（不采用独立知识图谱存储；仅保留实体-关系显式引用语义）**。

---

### 3.4 Paper 4 — Orchestrated Reality（Seed 4）
1. **完整标题**：*Orchestrated Reality: From Role-Play to Living, Playable Game Worlds — LLM-Driven World Simulation as a Parameterized-Action POMDP*
2. **作者**：Yuhang Huang, Chenmiao Li（共同一作，东京大学）, Chaowei Fang
3. **发表日期**：2026-06-14
4. **发表渠道**：arXiv:2606.16014v1 [cs.HC]（同期 CHI PLAY Companion '26 Work-in-Progress）
5. **arXiv ID / DOI**：`arXiv:2606.16014` / `10.48550/arXiv.2606.16014`
6. **原文链接**：[https://arxiv.org/html/2606.16014v1](https://arxiv.org/html/2606.16014v1)
7. **发表状态**：预印本 / Work in Progress（论文明确标注“Work in progress”，计划中的人类玩家实验尚未执行，Section 6.2）
8. **开源代码链接**：Section 6.1 提及伴随项目 *WorldLines* 的 artifact bundle，但在 arXiv v1 正文中未提供公开可访问的 GitHub URL。
9. **实际研究问题**：解决现有 LLM 角色扮演“无状态、无验证写入、单体代理职责混杂”三大缺陷，将世界本身建构为可审计、可分支、可回放的规范化状态对象（Section 1）。
10. **游戏类型与运行环境**：文本交互式 RPG 世界模拟（含 ASCII 地图与状态栏，Figure 2），非 2D 实时动作游戏引擎。
11. **输入数据表示**：磁盘上的规范化 JSON 实体树 $s \in \mathcal{S}$（城镇、NPC、任务、阵营、玩家档案、运行状态），每回合构建有界上下文包并**强制重新注入（JSON-forced memory injection）**，避免依赖聊天窗口上下文（Section 3.1, Section 4）。
12. **输出数据表示**：**Plan–Diff–Validate–Apply (PDVA)** 管道输出 `(narrative, Δ_t)`，其中结构化增量变更 $\Delta_t = \{(\text{path}_j, \text{op}_j, \text{value}_j, \text{actor})\}$（Section 3.2–3.3）。
13. **游戏内容执行方式**：单例 World-Agent 作为唯一写入者（single writer），校验通过的 $\delta_j$ 原子化提交至 JSON 状态树，计算 `SHA-256` 内容哈希并追加至事件溯源日志（Event Log）（Section 3.2–3.3, Section 4）。
14. **增量更新能力**：**强**。原生面向回合制增量状态更新、内容哈希版本控制、原子提交与基于事件日志的回放/分支。
15. **验证方式**：三元合取验证 $\text{Valid}(\delta_j) = \text{SchemaOK}(\delta_j) \land \text{PermOK}(\delta_j, c) \land \text{RuleOK}(\delta_j, \mathcal{R})$，结合 deny-first 智能体读写权限契约 $c = (\text{id}, \text{type}, R, W)$（Section 3.2, Section 4）。
16. **实验设置**：约 5 名测试者 3 个月非正式使用；从真实运行日志中挖掘 15 个可审计事件案例（P1 多智能体编排 9 例、P2 JSON 强制记忆注入 5 例、P3 JSON 状态流提交 1 例）。原计划的被试内实验（miniPXI + PAX 量表）尚未实施（Section 5, Section 6.2）。
17. **真实实验指标与结果**（**E2**）：无正式统计显著性指标（Section 6.1 Note on apparatus 明确说明小规模试测因评判方差过大不报告效应量）；同时诚实报告了 Schema 未覆盖细节产生叙事漂移的现象（例如 NPC 缺失手指在 24 回合内从左手漂移到右手，Section 6.1）。
18. **已知局限**：研究处于 WIP 阶段；缺乏图形游戏引擎实体实例化；未验证跨模型泛化；对 Schema 外自由文本细节缺乏一致性守卫。
19. **对本项目的参考价值**：极高。其 **PDVA 增量提交流程、单写入者原子提交、SHA-256 内容哈希、事件溯源日志与 `SchemaOK ∧ PermOK ∧ RuleOK` 验证模型** 与本项目高度契合。
20. **复用建议**：**Design Reference / Adapted Method（直接借鉴 PDVA 与哈希原子提交机制，改造以适配 Godot 2D 动作 RPG 检查点更新与跨对象临时 ID 引用）**。

---

### 3.5 Paper 5 — JSON Whisperer（扩展核心 1）
- **元数据**：Sarel Duanis, Asnat Greenstein-Messica, Eliya Habba (Lightricks & Hebrew Univ. of Jerusalem), arXiv:2510.04717v1 (2025-10-06), [原文](https://arxiv.org/html/2510.04717v1), [数据集](https://github.com/emnlp2025/JSON-Whisperer/). **证据等级：E1**。
- **核心发现与实验数据**：系统评估 LLM 生成 **RFC 6902 JSON Patch** 与整文档重新生成（Full Regeneration）的对比（400 个场景编辑任务，GPT-4o-mini 与 Claude 3.5 Sonnet）。发现两大核心失效模式：(1) LLM 局部补丁容易遗漏跨字段联动更新；(2) **LLM 极易在数组删除/插入时算错 0-based 索引偏移**（Section 1, Figure 1）。为此提出 **EASE（Explicitly Addressed Sequence Encoding）**：将位置数组转为稳定短键字典（`dict`）并外置 `display_order`。实验表明，Patch + EASE + 合成 Few-Shot 在编辑质量上保持在整文档重生成 5% 误差范围内，同时**减少 31% 输出 Token，在 Claude 上降低 42.3% 延迟与 42.5% 成本，在 GPT-4o-mini 上降低 31.5% 延迟与 31.7% 成本**（Section 5, Table 1）。
- **对本项目的决定性启示**：世界快照中的所有顶层实体集合（`regions`, `npcs`, `quests`, `dialogues`, `items`, `encounters`, `world_events`）及任务目标集合**必须采用以 `entity_id` 为键的字典映射（ID-keyed Map）而非位置数组**，从根源消灭数组索引错位并保证补丁操作顺序无关。

### 3.6 Paper 6 — IVIE（扩展核心 2）
- **元数据**：Micaela Vaucher, Santiago Silveira, Santiago Góngora, Luis Chiruzzo (Universidad de la República), ICCC 2026 / arXiv:2606.13348v1 (2026-06-11), [原文](https://arxiv.org/html/2606.13348v1), [开源代码](https://github.com/micaelavaucher/IVIE) (GPL-3.0)。**证据等级：E1**。
- **核心技术**：基于 PAYADOR 的神经-符号架构，构建四阶段增量验证管道（Adventure Core → World Structure → World Materialization → Challenges），使用 **Pydantic v2** 严格模型 + 结构化解码，区分 **Correction（自动修复可纠正问题，如补全双向通道或缺失奖励物品）** 与 **Rejection（结构性致命错误如 DFS 不可达地点或目标不可完成则带错误反馈重试，最多 3 次）**。持久化采用 Turn 0 全量快照 + 后续回合增量变更日志。
- **真实实验数据**（N=8 评估者，16 个生成世界）：Generate 模式目标完成率 100%（8/8），Inspiration 模式仅 50%（4/8）；暴露出两类关键失效：(1) 目标所需物品存在但未分配地点（验证漏洞）；(2) 玩家通过自由文本“宣称已解谜”绕过推理模型限制（3/16 世界出现类似 jailbreak 的规则绕过）。
- **对本项目的启示**：印证了“**引擎必须掌握硬性状态与条件判定权**（禁止仅靠 LLM 文本判定解谜/任务完成）”以及“**DFS 空间连通性 + 目标可达性验证**”的必要性。

### 3.7 Paper 7 — PAYADOR / World-State Transformations（扩展核心 3）
- **元数据**：Santiago Góngora, Luis Chiruzzo, Gonzalo Méndez, Pablo Gervás, ICCC 2026 / arXiv:2605.24719v1 (2026-05-23), [原文](https://arxiv.org/html/2605.24719v1), [开源代码](https://github.com/pln-fing-udelar/payador) (GPL-3.0, v1.2.0, commit `62b75b0`)。**证据等级：E1**。
- **核心技术**：将 LLM 锚定在极简面向对象世界模型（`Location`, `Character`, `Item`, `Puzzle`）上，LLM 不直接写状态而是提议预编程的**世界状态转换原语（Transformations：MI-t 移动物品、UL-t 解锁通道、PM-t 玩家移动）**，由符号引擎执行一致性检查并在失败时回滚（代码提交记录明确含 `Add negative narration and rollback if transformations cannot be ran`）。
- **真实实验数据**（N=8，英文/西班牙文，Gemini 1.5 Flash & Llama 3 70B，Table 2–3）：全部 8 名测试者完成两个场景；但日志审计揭示两类典型错误：(1) LLM 使用别名（如用 `Hojita` 而非规范 ID `Turtle`）导致实体匹配失败；(2) 固定转换执行顺序（`MI-t → UL-t → PM-t`）在玩家需要先移动再放物品时引发 Planning 错误。
- **对本项目的启示**：(1) 强制使用**规范 `entity_id`** 禁止自然语言别名引用；(2) 操作列表应显式有序且支持依赖拓扑执行。

### 3.8 Paper 8 — RPGBench（扩展核心 4）
- **元数据**：Pengfei Yu et al. (Boson AI & UIUC), arXiv:2502.00595v1 (2025-02-01), [原文](https://arxiv.org/html/2502.00595v1)。**证据等级：E1**。
- **核心技术**：给出完整的文本 RPG 事件-状态 JSON Schema（Appendix A, Figure 4–10：`scenes`, `state_variables`, `hidden_variables`, `events` 含 `entering_condition`/`succeed_condition`/`succeed_effect`/`fail_effect`, `pre_event_checks`），并提出基于 BFS 的自动可玩性验证器（Algorithm 1）与客观机制指标（`MEC`, `ECE`, `VUE`）。
- **真实实验数据**（Table 2–3, Table 5）：在 100 个角色游戏生成任务中，即使 **GPT-4o 的格式通过率（FCR）达 96%，有效机制通过率（VCR）仅 49%**（DeepSeek V3 38%，Gemini 1.5 Pro 4%）；在 10 回合游戏模拟中，最强模型 Gemini 2.0 Flash Exp 的机制准确率（MEC）仅 **76.5%**（GPT-4o 为 69.3%，且随回合数从 10 增至 25 回合持续下降至 66.8%）。
- **对本项目的启示**：强有力地证明 **LLM 不能直接充当状态机执行器**；游戏引擎（Godot）必须确定性地计算玩家属性、物品栏、任务条件与战斗结果，LLM 仅负责生成声明式内容定义与受校验的增量内容补丁。

### 3.9 其余扩展核心研究摘要（P9–P12）
- **P9 — From World-Gen to Quest-Line** (Borawski et al., arXiv:2604.25482v1, 2026-04, **E1/E2**)：五阶段顺序依赖 JSON 条件化（World → NPCs → Player → Campaign Quests → Extended Quests），使用 `networkx` 管理实体关系图，在 20 次 GPT-5 完整运行中保持跨层一致性（4.20–4.40/5，Table I），并保留原始文本与结构化 JSON 分离存储便于调试。局限：纯离线生成，无游戏引擎集成与运行时更新。
- **P10 — AutoWorldBuilder** (Chen et al., arXiv:2607.09403v1, 2026-07, **E1/E2**)：多智能体世界观构建系统，提出 DAG 混合批调度（Kahn 拓扑排序 + 依赖层级 + 并行约束 $D_t \subseteq \text{completed\_tasks}$）、独立专业 Auditor 审查（将通过率从 42% 提升至 85.5%/99.2%）、按角色差异化温度（事实类 0.3 vs 创意类 0.9）。诚实局限（Section 6.4）：16 类语义关系解析器尚未激活（边覆盖率 0%），且输出为静态 Markdown 文档而非可执行游戏对象。
- **P11 — Story2Game** (Zhou et al., Georgia Tech, arXiv:2505.03547v1, 2025-05, **E1**)：提出面向交互小说的动态动作代码生成与前置条件/效果机制（4 类通用效果：Move, Set attribute, Add node, Delete node），当动态动作引入新属性时反向更新既有动作前置条件（Section IV-D）。90 个动态动作实验显示编译成功率约 80%、语义成功率仅约 60%，且首要失败原因为**自然语言对象名歧义**（如 `Key` vs `Metallic Key`）。
- **P12 — 支撑参考组**：
  - **PANGeA** (Buongiorno et al., AIIDE 2024, arXiv:2404.19721, **E1**)：验证了“Python RESTful Server + 游戏引擎插件”的跨引擎解耦模式，适合移植至 Godot 4.3 `HTTPRequest` + FastAPI。
  - **GROMIT** (Jennings et al., UIST 2024 Best Paper, **E1**)：在 Unity 运行时直接编译 LLM 生成的 C# 代码；对 13 名游戏开发者的访谈指出运行时代码生成在质量、安全护栏与工作流契合度上存在高风险，直接支持本项目采用 **Fixed Mechanics, Generative Content** 原则（生成声明式 JSON 数据而非运行期改写 GDScript 代码）。
  - **Collaborating Action by Action / mindcraft** (arXiv:2504.17950v1, 2025-04, **E1**)：实验证明多智能体通过自然语言交流详细计划时成功率下降超过 15%，为本项目“所有专业智能体共享统一结构化 JSON 契约而非自然语言对话”提供了直接实证支持。
  - **Word2World** (Nasir et al., arXiv:2405.06686, 2024-05, **E1**)：通过 `game_data.json` 与瓦片一致性检查生成可玩 2D 世界，但仅支持一次性离线初始化，不支持运行时增量更新。

---

## 4. 按五大研究维度（A–E）综合对比与技术结论

### A. Input Representation（输入表示）
1. **世界与状态表示**：主流高可靠系统（G-KMS、Orchestrated Reality、RPGBench、IVIE）均放弃纯自由文本上下文，转向 **JSON 实体注册表 / 实体树**（E1/E2）。
2. **定义与运行时状态分离**：G-KMS 将静态 World Bible/Asset 白名单与任务状态分离；Orchestrated Reality 将 `town.json`（内容定义）与 `run_state.json`（运行时状态）分离；RPGBench 将 `scenes`/`events` 与 `state_variables` 分离（E1）。
3. **玩家行为与历史控制**：Orchestrated Reality 采用事件溯源日志 + 内容哈希，每回合强制重新注入规范 JSON 状态而非依赖聊天记录；IVIE 采用 Turn 0 全量快照 + 增量日志。针对本项目 Full World State Context 策略，采用 **近期客观事件明细（滑动窗口）+ 历史压缩摘要（Rolling Summary）** 即可在不引入 RAG 的前提下有效控制上下文线性膨胀（E4，借鉴 AutoWorldBuilder / IVIE 经验）。
4. **语义丰富性与客观性边界**：RPGBench Appendix A 明确指出 `description` / `background_description` 等自然语言字段不参与引擎硬逻辑判定，但为 LLM 提供了关键语义上下文；同时为遵守本研究边界，输入中仅包含客观事实与显式外键引用，**严禁注入影响分析、受影响列表或 Agent 调度提示**。

### B. Output Representation（输出表示）
1. **格式选型**：JSON + JSON Schema（配合 Pydantic v2 与结构化解码）是当前唯一在 LLM 可靠性、跨语言解析（Python/GDScript）与工具生态上全面领先的方案（G-KMS、IVIE、RPGBench、DepPrompt-RPG，E1）。运行期生成游戏代码（GROMIT、Story2Game）存在 20%–40% 语义/编译失效率与高安全风险，且违反 *Fixed Mechanics* 原则。
2. **增/改/停用/删除语义**：纯 RFC 6902 JSON Patch 存在数组索引偏移难题（*JSON Whisperer*，E1），而业务级增量更新需要显式区分 `create`（含同批临时 ID `$tmp_*`）、`update`（局部字段合并）、`deactivate`（软停用保留历史引用）、`remove`（仅允许无引用临时实体）和 `noop`（无须更新）（E4，综合 Orchestrated Reality PDVA 与 JSON Whisperer EASE）。
3. **可执行任务组合**：借鉴 G-KMS Table A1 与 RPGBench Appendix A，通过组合固定谓词（`has_item`, `in_region`, `flag_equals`, `encounter_defeated`, `npc_affinity_gte`, `all_of`, `any_of`）与原子效果（`set_flag`, `give_item`, `remove_item`, `modify_gold`, `trigger_encounter`, `unlock_exit`）即可在不编写新代码的前提下动态生成全新任务结构（E1）。

### C. Runtime Execution（运行时执行）
- **引擎侧数据驱动加载**：G-KMS 通过 Unity C# Loader 镜像 Schema 实例化角色、物品与对话图（E1）；Word2World 通过 `game_data.json` 放置瓦片与精灵（E1）；Godot 4.3 原生提供 `TileMapLayer.set_cell()`、`PackedScene.instantiate()`、`JSON.parse_string()`，且 Arcane Quest 已内置 Nathan Hoad `DialogueManager` 插件，支持通过 `DialogueManager.create_resource_from_text()` 在运行时动态编译对话资源（E3）。
- **状态保护**：依据 RPGBench（MEC 最高 76.5%）与 IVIE（谜题越狱）的教训，引擎必须作为玩家物理状态与任务条件判定的唯一权威（Single Source of Truth），LLM 输出必须经过校验并原子提交（E1/E2）。

### D. Incremental Content Update（增量内容更新）
- **主流范式**：Orchestrated Reality 的 **Plan–Diff–Validate–Apply (PDVA)** + 内容哈希（E2），配合 JSON Whisperer 的 **ID 键控字典（EASE 思想）**（E1）与 PAYADOR 的**失败回滚**（E1/E3）。
- **关键缺口与本项目填补**：现有文献中尚未见同时满足“2D 实时动作 RPG 引擎执行 + 多领域跨对象临时 ID 引用 + 原子提交与玩家事实保护 + 多智能体冲突定位修复”的完整开源实现；因此必须在公共基础设施层实现规范的 `ContentUpdateBundle` 与版本化双缓冲提交机制，为 RQ1/RQ2 实验提供公平基底。

### E. Multi-Agent Content Exchange（多智能体内容交换）
- **实证结论**：*Collaborating Action by Action*（E1）证明自然语言计划交流会导致多智能体性能下降 >15%；*RPGAgent*（E2）、*DepPrompt-RPG*（E1）与 *AutoWorldBuilder*（E1）均采用**统一结构化 JSON 契约 + 共享世界状态读写**进行跨智能体信息传递。
- **格式兼容保障**：所有专业智能体（以及单智能体 Baseline）均受同一套 Pydantic v2 / JSON Schema 约束，通过标准 `temp_id` 引用同批次其他智能体创建的实体，由共享的 `Content Validator` 在合并提交前统一做跨实体一致性与引用完整性检查。
