# 02 — Game Content Conflict Taxonomy Specification (Task 3.8.2)

本规范基于 `LIT-03` (Marchezan22)、`LIT-04` (Kretschmer21)、`LIT-06` (MAST)、`LIT-10` (IVIE) 与 `LIT-13` (CRT)，建立适用于动态 RPG 多智能体增量内容更新的最小必要冲突分类体系。

---

## 1. 核心概念区分

为避免将所有运行异常或叙事分歧混为一谈（`LIT-06` MAST 警示通用系统故障与领域内容问题不同），明确定义七个术语：

| 术语 | 正式定义 | 与 RQ2 冲突的关系 |
|---|---|---|
| **Error** | 单个组件产生的语法、类型、格式或调用错误（如非法 JSON、超时）。 | 属于运行/格式错误，若在单 Agent 输出契约检查阶段即被拦截，不构成跨内容冲突。 |
| **Failure** | 任务或系统未能达到预期目标的结果（如 Agent 放弃生成、任务超时、或玩家在合法玩法中输掉可选任务）。 | Agent 执行失败属于运行故障（MAST FC1/FC3）；玩家合理任务失败属于合法游戏机制，**不是冲突**。 |
| **Constraint Violation** | 候选内容违反某条显式结构、引擎能力、历史不可变性或功能约束。 | 所有确定性冲突均表现为 Constraint Violation，但部分轻微格式违规可由 Normalizer 处理。 |
| **Inconsistency** | 候选世界内部或候选内容与 S1 事实之间存在逻辑矛盾。 | 包含客观数据不一致与跨领域语义不一致。 |
| **Conflict** | 在将多智能体候选更新（`ContentUpdateBundle`）投影到权威状态 S1 时，导致**世界状态不一致、写操作互斥、引擎不可执行、必要目标不可达或确定性/跨领域语义矛盾**的问题。 | **RQ2 的核心检测与修复对象**。 |
| **Invalid Content** | 未通过公共 Validator 校验的候选操作或实体定义。 | 包含结构无效与冲突引发的无效内容。 |
| **Functional Unplayability** | 玩家在遵循游戏引擎固定机制的前提下，无法完成必要（非可选）游戏目标，或触发引擎无法实例化的对象/动作。 | 属于最高严重度冲突（`FUNCTIONAL` / `BLOCKING`）。 |

---

## 2. 推荐冲突分类体系（5 大类）

经过对候选分类与 `LIT-02`/`LIT-06`/`LIT-09`/`LIT-10` 的交叉比对，保留 **5 个正交主类别**（不强行拆分无实证意义的细碎子类，通过 `sub_category` 记录具体模式）：

| 主类别 (`category`) | 定义 | 典型子类 (`sub_category`) | 主要检测方式 | 对应公共 Validator 层级 | 默认严重度 |
|---|---|---|---|---|---|
| **`STRUCTURAL`** | 数据结构、字段类型、操作契约或实体引用完整性的硬性违背 | `INVALID_OPERATION_SCHEMA`, `DANGLING_ENTITY_REFERENCE`, `POST_DELETE_DANGLING_REFERENCE` | 确定性 Schema 与两阶段引用检查 | Layer A (Deterministic) | `BLOCKING` |
| **`WRITE_CONFLICT`** | 多个操作或 `runtime_adjustments` 对同一实体的同一属性/生命周期/唯一归属产生互斥写入 | `CONTRADICTORY_FIELD_WRITE`, `DELETE_UPDATE_CONFLICT`, `UNIQUE_ITEM_DUPLICATE_OWNERSHIP` | 确定性字段级写集合比对（覆盖 `operations` 与 `runtime_adjustments`） | Layer A (Deterministic) | `BLOCKING` |
| **`WORLD_STATE`** | 候选内容与已提交权威状态 S1、不可变历史或玩家真实行为结果直接矛盾 | `STALE_WORLD_VERSION`, `IMMUTABLE_HISTORY_VIOLATION`, `PLAYER_OUTCOME_REVERSAL`, `PLAYER_STATE_MUTATION`, `DEAD_NPC_ACTIVE_DIALOGUE` | 确定性状态哈希/版本校验、S1 保护规则与实体不变量检查 | Layer A (Deterministic) | `BLOCKING` |
| **`FUNCTIONAL`** | 候选世界在引擎能力或空间/前置条件约束下导致必要目标不可达或不可执行 | `UNSUPPORTED_ENGINE_ACTION`, `UNREACHABLE_QUEST_TARGET_REGION`, `UNREACHABLE_REQUIRED_ITEM`, `KEY_BEHIND_LOCKED_DOOR` | 确定性引擎能力表比对 + 有界 BFS/条件可达性检查 | Layer A (Functional) | `BLOCKING`（主线）/ `MAJOR`（可选任务） |
| **`SEMANTIC`** | 结构合法且满足硬不变量，但跨领域文本/叙事/角色知识或前提假设存在真实逻辑矛盾 | `CROSS_AGENT_FACT_CONTRADICTION`, `STALE_READ_PREMISE_CONFLICT`, `EPISTEMIC_KNOWLEDGE_LEAK`, `NARRATIVE_HISTORY_CONTRADICTION` | 独立语义 Critic（结合 Read-Write 重叠证据与受控提示） | Layer B (Semantic) | `MAJOR` / `MINOR` / `ADVISORY` |

> **关键设计说明（`DEC-02`）**：Read-Write 重叠（一个 Agent 读取某实体，另一 Agent 修改该实体）**不单独列为主冲突类别**。依据 `LIT-02` (CoAgent Sec. 4.1)，大多数 Read-Write 重叠在语义上无害；因此系统将其记录在 `ValidationReport.read_write_overlaps` 中作为**候选依赖/语义检查证据**，仅当确实违反功能约束或语义前提时才升级为 `FUNCTIONAL` 或 `SEMANTIC` 冲突。

---

## 3. 各类冲突的正例与反例（防误判边界）

为防止将合法的动态 RPG 表现机械误判为冲突（见 `examples/false_conflict_examples.json`），必须严格区分**客观世界事实（Objective World Fact）**、**角色主观知识（Epistemic State）**、**角色观点（Opinion）**与**合法叙事后果（Valid Consequence）**：

| 类别 | 正例（真实冲突） | 反例（**非冲突**，严禁误报） |
|---|---|---|
| `STRUCTURAL` | `op_bad_ref` 创建遭遇 `enc_ghost` 引用不存在的区域 `reg_does_not_exist`。 | **合法循环引用**（`FC-004`）：`npc_elder_rowan.allies` 引用 `npc_scout_lyra`，同时 `npc_scout_lyra.reports_to` 引用 `npc_elder_rowan`（两阶段加载合法）。 |
| `WRITE_CONFLICT` | `rt_wc_001` 设 `reg_whispering_woods.threat_level="low"`，而 `rt_qe_001` 设 `threat_level="high"`（`CONF-001`）。 | **同实体互斥无关字段写入**（`FC-005`）：Agent A 更新 `threat_level="low"`，Agent B 更新 `ambient_description="Birds sing"`。 |
| `WORLD_STATE` | `op_nn_002` 为已在 S1 死亡的 `npc_bandit_leader_kane` 生成活体对话 `dlg_kane_taunt`（`CONF-002`）；或试图将 `kane.alive` 改回 `true`。 | 玩家合法放弃或输掉可选任务 `quest_herbs_for_torin`（`FC-003`）；或由游戏显式机制记录的合法遗书/回忆对话（`allow_posthumous: true`）。 |
| `FUNCTIONAL` | `op_wc_001` 停用 `reg_sunken_crypt`，而 `op_qe_001` 创建必要任务 `quest_explore_crypt` 要求进入该区域（`CONF-003`）；或任务要求引擎不支持的 `fly_spaceship` 动作。 | 游戏提供多条合法分支路线，其中一条因玩家选择而永久关闭，但另一条仍可完成主线；或某 NPC 因合理事件改变目标。 |
| `SEMANTIC` | Agent A 宣称桥已被彻底炸毁无法通行，Agent B 的新对话却描述商队正顺利通过该桥；或未获知情报的 NPC 凭空说出玩家在密室中的秘密行动。 | **NPC 信息不完整**（`FC-001`）：铁匠 Torin 尚不知道 Kane 已被击败，仍提醒玩家小心土匪；**观点分歧**（`FC-002`）：Rowan 主张封印地穴而 Lyra 主张探索；NPC 故意说谎（具备欺骗动机字段）。 |

---

## 4. 最小必要 `ConflictRecord` 契约与证据状态分级

对应契约文件：`contracts/conflict_record.schema.json`（已通过 Draft 2020-12 正反例校验）。仅保留影响定位、修复范围识别与评测的最小必要字段：
- **标识与分类**：`conflict_id`（`CONF-NNN`）、`category`、`sub_category`、`severity`、`world_version`。
- **可追溯归属**：`involved_entities`、`involved_operations`、`related_tasks`、`related_agents`。
- **约束与证据**：`violated_constraint`、`evidence`（`summary`, `facts`, `field_paths`, `uncertainty_note`）。
- **证据可靠性与可修复性**：
  - `evidence_status` 严格区分三态：
    1. `DETERMINISTICALLY_PROVEN`：由 Layer A 程序规则确定性证明（零幻觉）。
    2. `CANDIDATE_SEMANTIC`：由 Layer B 语义 Critic 基于明确文本证据提出，需结合修复阶段复核。
    3. `SUSPECTED_UNCERTAIN`：证据不足或存在解释歧义（参考 `LIT-13` CRT 弃权思想，不强制触发破坏性重写，可降级为 `ADVISORY` 或交由 Manager 二次核实）。
  - **禁止直接将 LLM 自报置信度（如 `confidence: 0.92`）作为仲裁依据**（`LIT-13` Sec. II-B/V 实证表明神经网络置信度未校准且易被操纵）。
  - `repair_eligibility` 区分：`REPAIRABLE`（允许进入局部修复）、`REQUIRES_ESCALATION`（需扩大范围或人工/全局策略）、`NON_REPAIRABLE_REJECT`（如 `STALE_WORLD_VERSION`，必须直接拒绝并保留 S1）。

---

## 5. 严重度分级与 RQ2 修复范围对应关系

| `severity` | 含义 | 是否阻断提交至 Godot | 进入 RQ2 修复范围策略 |
|---|---|---|---|
| `BLOCKING` | 破坏结构、写一致性、S1 不可变性或主线可玩性 | **是** | 必须进入修复范围；若 `NON_REPAIRABLE_REJECT` 则直接拒绝整包并保留 S1 |
| `MAJOR` | 破坏可选任务可达性或显著跨领域叙事/事实矛盾 | **是** | 优先纳入局部修复；若超出预算且仅影响独立可选内容，可记录失败而非静默提交 |
| `MINOR` | 轻微语气或次要细节不一致 | 可配置（默认建议修复） | 仅在预算充足且不扩大范围时局部修补 |
| `ADVISORY` | 不确定疑似冲突或潜在 Read-Write 提示 | **否** | 记录于审计报告，不强制触发修改以保护有效内容 |

> **与错误归因和修复范围的边界**：`ConflictRecord` 只记录**冲突表现位置与客观证据**，不直接等同于最终修复目标。具体区分见 `04_repair_scope_identification_specification.md`。
