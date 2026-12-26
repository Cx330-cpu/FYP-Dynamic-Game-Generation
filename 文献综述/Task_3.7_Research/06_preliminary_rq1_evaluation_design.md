# File 06 — Preliminary RQ1 Evaluation & Technical Verification Design（Task 3.7.6）

**设计依据**：基于 DRILS（EV-06, EV-07）、Flow（EV-11）、Scaling Agent Systems（EV-15）、MAST（EV-16）、CodeR（EV-19）、G-KMS（EV-21）与 RPGBench（EV-24）。关联决策：`DD-14`、`DD-15`、`DD-16`。  
**核心立场（Principle 7 & Principle 9）**：**绝不预设多智能体一定优于单智能体**。本评估方案旨在提供公平、可复现、能够同时检验优势与反例（包括成本抵消收益情形）的科学实验框架。

---

## 1. 候选研究假设（Research Hypotheses，状态均为 `H`）

| 假设 ID | 假设陈述 | 文献依据 | 自变量 (IV) | 因变量 (DV) | 可检验条件 | 可能被否定的情况（反证） | 潜在混淆变量 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **H1（影响识别）** | 在多跳跨领域玩家行为场景下，Hybrid 依赖感知影响识别（显式依赖三元组 + 敏感度标注）相比纯 LLM 上下文识别，能显著提高间接影响召回率（Indirect Recall）而不显著降低精确率（Precision）。 | DRILS (EV-06, EV-07), Ripple (EV-18) | 影响识别方法（Hybrid vs LLM-only） | Direct/Indirect Recall, Precision, F1, Over-update Rate | 跨多跳场景 Indirect Recall 提升且 Fisher/Wilcoxon $p<0.05$，Precision 下降 $<5\text{pp}$ | 强基座模型在中小世界全量 JSON 上已能自行推导 2 跳关系，显式图无显著增益或反增噪音 | 基座 LLM 推理能力、Prompt 措辞、世界实体规模 |
| **H2（跨领域一致性与可玩性）** | 在涉及 $\ge 3$ 个关联领域的复杂更新场景下，Proposed Dependency-aware MAS 相比 Single-Agent Baseline 与 No-Dep-Graph MAS，能降低跨领域一致性错误率并提高公共 5 层验证首次通过率。 | CodeR (EV-19), MAST (EV-16), Flow (EV-11) | 协调架构（4 组） | 5 层验证首次通过率、跨领域一致性分、功能可玩性通过率 | 复杂多跳场景下 Proposed 首次通过率与一致性显著高于 No-Dep-Graph 及 Single-Agent | 依据 EV-15，若 Single-Agent 基线已 >45%–70% 或规划任务偏强串行，MAS 协调税可能导致持平或退化 | 额外总 Token 消耗、调用次数差异（需通过匹配算力变体隔离） |
| **H3（并行效率与成本权衡）** | 相比 Fixed-Order Multi-Agent Pipeline，动态任务图协调可通过跳过无关 Agent 与并行执行独立任务，显著降低端到端更新延迟与无效 Token 消耗；但相比 Single-Agent，其总 Token 成本仍更高。 | LLMCompiler (EV-01), Flow (EV-11), Scaling (EV-15) | 调度拓扑（Dynamic DAG vs Fixed Pipeline vs SAS） | 端到端延迟 (s)、总 Token、LLM 调用次数、质量/千 Token 效率 | Dynamic DAG 在单域/独立多域场景延迟与 Token 显著低于 Fixed Pipeline | 若大多数测试场景均为深度串行链，动态规划的额外 Manager 调用耗时可能抵消并行收益 | API 网络抖动、并发限流、模型首字延迟（TTFT） |
| **H4（未受影响内容保留）** | 显式区分 `inspect_only` / `recommended_updates` / `preserved` 并配合写域隔离，能比无依赖约束架构保持更高的未受影响实体保留率（Content Preservation Rate）。 | DRILS Precision (EV-07), JSON Whisperer (EV-23) | 分桶影响契约 + 写域隔离（有 vs 无） | Content Preservation Rate、False Positive Update Rate | 未受影响实体逐字段零误改率显著更高 | Manager 过度保守导致高保留率伴随高漏更新率（FN），需与 Recall 联合评估 | 场景中未受影响实体占比 |

---

## 2. 实验对照组与最小必要消融设计（DD-14）

**关键方法论回答**：仅比较 `Single-Agent Baseline` 与 `Proposed Dependency-aware MAS` **不足以**证明改进来自“依赖感知协调”，因为二者同时改变了 (1) 调用次数/Token 预算、(2) 专业角色分工、(3) 显式依赖感知与动态任务图调度三个因素（EV-15）。因此设立 **2 主对照 + 2 最小必要消融组**：

| 实验组 | 定位 | 核心配置 | 用于隔离的变量 |
| :--- | :--- | :--- | :--- |
| **G1: Single-Agent Baseline (SAS)** | **正式主对照组** | 单 LLM 接收完整 `world_context` + `player_observation`，一次输出 `ContentUpdateBundle`；另设 **G1-Matched**（2 轮 Self-Refine 匹配 Token 预算，DD-15） | 基准性能与“单纯增加算力”效应 |
| **G2: Fixed Multi-Agent Pipeline (Fixed-MAS)** | **最小消融组 1** | 3 专业 Agent 按固定顺序（`world_combat → npc_narrative → quest_event`）依次运行，无动态影响裁剪 | 隔离“专业分工”与“动态按需跳过/并行调度” |
| **G3: No-Dep-Graph Parallel MAS (NoDep-MAS)** | **最小消融组 2** | Manager 仅看完整快照（无显式依赖三元组），并行派发任务给 3 专业 Agent（无任务间依赖边） | 隔离“显式依赖图与任务依赖协调”的独立贡献（仿 CodeR 消融 EV-19） |
| **G4: Proposed Dependency-aware MAS (Prop-MAS)** | **正式研究架构** | 完整执行 File 05 流程（显式依赖三元组 + Hybrid 分桶影响识别 + 动态 TaskDAG + 写集控制 + 溯源聚合） | 完整 RQ1 机制 |

---

## 3. 实验公平性与控制变量协议（DD-15）

### 3.1 共享不可变基底
四组架构严格共享：相同冻结初始世界快照、相同 `player_observation`、相同内联 `world_context`（**严禁泄露 Ground Truth**）、相同 `engine_capabilities` 白名单、相同 `ContentUpdateBundle` 输出契约、相同 5 层 `Common Content Validator`、相同基座 LLM（如锁定精确快照版本，如 `gpt-4o-2024-11-20` 或 `gemini-2.5-flash`）与相同本地测试环境。

### 3.2 资源预算双轨对比方案（DD-15）
- **主轨（自然运行预算 + 帕累托前沿评价）**：各架构按其自然设计运行（记录精确 `input_tokens`, `output_tokens`, `llm_calls`, `wall_clock_sec`, 估算 API 美元成本），绘制“一致性/可玩性得分 vs 总 Token & 延迟”帕累托曲线，计算单位千 Token 有效通过率（借鉴 EV-15 `Success/1K tokens`）。
- **辅轨（匹配算力对照 `G1-Matched`）**：允许 Single-Agent 执行同量级 Token 的迭代自省/Best-of-2，检验 Proposed MAS 的收益是否仅源于更多推理 Token。
- **统一运行控制**：规划/分析类调用 `temperature = 0.2`、叙事类 `0.7`（或全组统一 `0.2` 做敏感性检查）；统一工程重试上限 `max_retries = 2`；统一单调用超时 `60s`、最大并发数 `concurrency_limit = 3`；所有 API 限流/网络异常重跑不计入质量失败但单独记日志。

---

## 4. 评价指标体系（全面覆盖客观、图结构与成本维度）

| 指标名称 | 对应 RQ | 测量内容 | 不测量内容 | 计算方式 / 数据来源 | 需人工标注？ | 潜在偏差与缓解 |
| :--- | :---: | :--- | :--- | :--- | :---: | :--- |
| **Impact Recall / Precision / F1**（分 Direct & Indirect） | RQ1 | 受影响实体识别完整性与精确性 | 剧情文笔优劣 | 基于场景 `must_consider` 与 `must_preserve` 集合计算 TP/FP/FN（EV-06） | 是（仅测试集真值构建） | 多合法解偏差：将“允许可选更新”实体设为中性区不计 FP/FN（DD-16） |
| **Over-update / Content Preservation Rate** | RQ1 | 未受影响实体是否保持逐字段零改动 | 新创建内容质量 | `未变动 preserved 实体数 / 应保留实体总数`（Python 自动精确比对） | 仅真值列表 | 与 Recall 存在权衡，必须成对报告 |
| **Task Graph Structural Validity & Execution Soundness** | RQ1 | DAG 无环率、无悬空引用率、无写集冲突率、上游输出满足率 | 唯一“标准任务图”匹配度 | Scheduler 确定性校验 + 并行度 $P_{\text{avg}}$ 与依赖复杂度 $C_{\text{dep}}$（EV-11） | 否（全自动） | 避免强求唯一分解，只评约束满足度与执行结果 |
| **5-Layer Common Validation Pass Rate** | RQ1/RQ2 | 结构、引用、白名单、DFS/BFS 功能可达性、不可变历史保护 | 深层文学美感 | Task 3.6 公共 5 层验证器首次通过率（关闭 RQ2 修复） | 否（全自动） | 可能漏检合法 Schema 下的隐式剧情矛盾，需配人工一致性评分 |
| **Functional Playability Rate** | RQ1 | 生成后世界所有活跃区域可达、活跃任务目标条件在引擎规则下有解 | 玩家主观乐趣 | 确定性图可达性（DFS/BFS，EV-24）+ 谓词供给闭环检查 | 否（全自动） | 仅测机制可解性，不测数值平衡 |
| **Cross-Domain Narrative Coherence** | RQ1 | 跨 NPC 对话、任务、区域与事件的剧情逻辑自洽性 | 引擎执行性能 | 1–5 分制盲评 Rubric（隐藏架构来源，2 名独立评审者，报告 Cohen's $\kappa \ge 0.75$） | 是 | 主观偏差：盲评 + 校准锚点 + IAA 检验 |
| **Latency, Token Cost & LLM Calls** | RQ1 | 端到端耗时、总输入/输出 Token、调用次数与质量/成本比 | 质量本身 | 服务端精确计时与 API Usage 日志 | 否（全自动） | 网络抖动：记录纯推理耗时并重复多次取均值±标准差 |

---

## 5. 多合法解 Ground Truth 构建与 12 类实验场景（DD-16）

游戏内容更新不存在唯一标准剧情，因此严格将每个测试场景的 `evaluation_ground_truth`（**物理隔离，绝不发送给待测 Agent**）划分为五类集合（样例见 `examples/evaluation_scenarios.json`）：
1. `must_satisfy_constraints`：必须成立的客观硬约束（如“玩家金币保持 15”“不可修改 `world_history`”“`enc_ruins_bandits` 停用或转为非敌对”）；
2. `must_update_entities`：已明确失效、必须更新或停用的既有实体；
3. `must_inspect_entities`：必须被检查（可更新亦可合理保留）的关联实体；
4. `must_preserve_entities`：明确未受影响、必须逐字段保持不变的实体；
5. `allowed_free_creations`：允许自由创建的合理新内容方向（如新支线、新区域、新事件，不规定唯一剧情名称）。

### 12 类代表性场景覆盖（完整机器可读定义见 `examples/evaluation_scenarios.json`）
`SC-01` 普通行为无需更新、`SC-02` 单一内容领域更新、`SC-03` 多领域独立并行更新、`SC-04` 跨领域直接依赖、`SC-05` 多跳间接依赖（主端到端场景）、`SC-06` 显式引用但无需更新、`SC-07` 隐式语义依赖（`npc_scout_maren`）、`SC-08` 玩家行为导致原有任务条件失效、`SC-09` 非预期方式绕过战斗完成目标、`SC-10` 改变关键物品所有权（交易/丢弃）、`SC-11` 玩家拒绝或放弃任务、`SC-12` 多轮连续演化检查点。

---

## 6. 受控单次实验 vs. 连续多轮实验与统计计划

### 6.1 受控单次事件实验（Controlled Event Evaluation — 主实验）
- **划分与隔离**：12 类场景按 **开发集（Dev Set，用于 Prompt 调试与 Pilot，3–4 场景）** 与 **正式测试集（Held-out Eval Set，12 场景 × 2 变体 = 24 独立检查点快照）** 严格隔离，防 Prompt 过拟合。
- **Pilot Study 与样本量考量**：因本领域缺乏先验效应量，先在 6 个代表性场景 × 3 次重复（72 次运行）上实施 **Pilot Study** 估算实际方差与单次 API 成本，再结合本科 FYP 预算确定正式实验规模（建议 24 场景 × 3 次独立重复 × 4 架构 = 288 次受控运行，每组 $N=72$ 轨迹）。
- **统计分析方法**：对二元通过率/Precision/Recall 差异采用 **McNemar 检验**（配对场景）或 **Fisher 精确检验**（EV-06）；对连续指标（延迟、Token、保留率、Likert 评分）采用配对 **Wilcoxon 符号秩检验** + **Holm–Bonferroni 多重比较校正**（EV-15），同时报告效应量与 95% Bootstrap 置信区间。

### 6.2 连续多轮游戏演化实验（Continuous Gameplay Evaluation — 补充验证）
- **核心难题**：不同架构在第 $t$ 轮生成的世界实体 ID 与内容不同，无法直接原样重放第 $t+1$ 轮的底层动作 ID。
- **解决方案**：采用 **“高层策略驱动的合法动作选择器 + 独立连续轨迹（5 轮/局 × 3 局/架构）”**：预先规定高层玩家行为策略（如“先和平谈判→再探索新区域→再拒绝某支线→再交易关键物品”），每轮由确定性或受控代理从当前世界**实际合法动作集合**中选择最匹配该策略的动作执行；不强行跨架构移植特有 ID，而是对比各架构在 5 轮长程演化后的**累积一致性衰减率、历史完整率、功能可玩维持率与累计 Token 成本**。

---

## 7. 无 LLM 技术验证用例（Mock Agent PoC，T1–T14）

以下 14 项确定性测试用例已编写为可执行 Python 验证脚本 `scripts/verify_scheduler_poc.py` 并在本地实际运行验证（完整运行日志见 `sample_validation_report.md`）。**注意：通过以下技术验证仅证明调度、契约与并发保护机制代码正确，不代表 RQ1 研究假设已获验证。**

| ID | 验证目标 | 输入与测试步骤 | 预期输出与通过标准 |
| :--- | :--- | :--- | :--- |
| **T1** | 识别无更新需求 | 输入 `no_update_needed: true, tasks: []` | 0 次 Agent 调用，返回空 `ContentUpdateBundle(no_update_needed=true)` |
| **T2** | 创建单一生成任务 | 单节点 `task_single`（`agent_npc_narrative`） | 执行 1 个 Wave，生成 1 条合法操作 |
| **T3** | 创建多个独立任务 | 2 个写集互斥、无依赖边任务 | 同一 Wave 内全部进入 `ready` 并完成 |
| **T4** | 串行任务依赖顺序 | `task_01 → task_03` | `task_03` 严格在 `task_01` 完成后启动（Wave 2 > Wave 1） |
| **T5** | 并行任务并发执行 | `task_01` ∥ `task_02`（异步延迟 0.05s） | 实测并发执行（总耗时 < 串行和）且记录同一 Wave |
| **T6** | 上游生成结果准确传递 | `task_03` 引用 `$task_01.outputs.created_entities` | 下游收到的上游注入字典与上游实际产出完全一致 |
| **T7** | 拒绝非法任务图 | 输入 `examples/invalid_task_graph.json` 全部 4 类反例 | 4/4 反例均被入口校验器拒绝并返回精确错误码（环、悬空引用、自依赖、缺失契约） |
| **T8** | 识别重复或互斥写入 | 2 个并发任务同时修改 `npc_bandit_kestrel.role` 为不同值 | 调度期写集校验或聚合器捕获 `WRITE_WRITE_CONFLICT`，禁止静默覆盖 |
| **T9** | 合法对象循环不被误判为任务循环 | 加载含 3 处合法对象循环的 `content_dependency_graph.json` + 对应 `task_plan.json` | 内容图循环合法存在，任务图通过无环校验并正常拓扑执行 |
| **T10** | 上游失败阻断依赖下游 | Mock `task_01` 抛出执行失败 | `task_01` 标为 `failed`；`task_03`/`task_04` 标为 `blocked_by_upstream` 且 **0 次调用**；独立 `task_02` 正常完成 |
| **T11** | 内容补丁精确溯源至 Agent 与 Task | 检查聚合后的 `ContentUpdateBundle.provenance` | 每条 `op_id` 均可唯一映射回 `(task_id, agent_id)` |
| **T12** | 统一 `ContentUpdateBundle` 契约 | 校验聚合输出字段 | 包含 `schema_version`, `bundle_id`, `base_world_version`, `base_state_hash`, `operations`, `runtime_adjustments`, `provenance` |
| **T13** | 公共 Validator 正常接收候选补丁 | 将聚合输出送入 Mock 公共 5 层验证接口 | 校验所有 `$tmp_*` 可解析、版本哈希一致、未触碰 `immutable_paths`，返回 `valid: true` |
| **T14** | 未提交生成内容不污染真实世界状态 | 执行完整调度与候选应用后对比原始 `world_context` 深拷贝 | 原始 `world_context` 哈希前后逐字节 100% 一致 |

---

## 8. 效度威胁（Threats to Validity）
- **内部效度**：Prompt 工程偏心风险（缓解：为 Single-Agent 与 Multi-Agent 使用同等质量的结构化 Schema 与 Few-Shot 指导，并公开全部 Prompt 模板供审计）；LLM 随机性（缓解：低温 + 3 次独立重复 + 报告均值与标准差）。
- **外部效度**：仅在单一 2D 动作 RPG（Oakwatch Frontier）与有限基座模型上测试，结论不可直接外推至大型 3D 开放世界或全部 LLM 家族（需在论文局限中诚实声明）。
- **构念效度**：人工标注多合法解存在主观性（缓解：双盲独立标注 + 详细 Rubric + 报告 Cohen's $\kappa$，并将客观自动化指标作为核心依据）。
- **结论效度**：本科 FYP 预算下样本量有限（缓解：使用适合小样本的 Fisher 精确检验与 Wilcoxon 检验 + Holm–Bonferroni 校正，不夸大边际显著结果）。
