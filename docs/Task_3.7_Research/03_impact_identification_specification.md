# File 03 — Player Behaviour Impact Identification Specification（Task 3.7.3）

**设计依据**：基于 DRILS（EV-06, EV-07）、Ripple（EV-18）、SagaLLM（EV-14）与 Task 3.6 Full World State Context 约束（DD-01, DD-05, DD-06）。  
**硬性研究边界（Principle 4）**：公共基础设施仅提供客观世界快照、已提交引擎结果与确定性显式引用图，**严禁编写任何玩家行为到受影响领域/Agent 的硬编码映射规则**（如 `IF QUEST_REJECTED THEN CALL NARRATIVE_AGENT`）。

---

## 1. 问题形式化定义（Problem Formulation）

给定检查点 $t$（玩家真实行为已由 Godot 确定性提交至世界状态 $S_t$）：
- **输入 $\mathcal{I}_t$**：
  1. `world_context`：完整内联 `content_definitions`、行为提交后的 `post_action_runtime_state`、`world_history`、`engine_capabilities`、`base_world_version`、`base_state_hash`；
  2. `player_observation`：玩家动作序列 `player_actions[]` 与客观 `committed_engine_outcomes`（`player_state_delta`, `flags_changed`, `quest_progress_changed`, `combat_occurred`, `npcs_killed`）；
  3. `explicit_dependency_graph`：由确定性提取器从 $S_t$ 实时投影的显式 `ContentDependencyGraph`（不含隐式猜测，不含预设受影响答案）。
- **输出 $\mathcal{O}_t$（`ImpactAnalysisResult`）**：
  将世界实体划分为语义清晰、互不混淆的集合，而不是单一的“受影响/不受影响”二元标签：
  1. `no_update_needed`（Boolean）：若玩家行为属于常规无剧情/机制后续影响的操作，允许直接返回 `true` 并短路跳过内容生成（DD-06）；
  2. `direct_impacts[]`：因玩家行为与已提交状态变化**直接改变前提或直接交互**的实体；
  3. `indirect_impacts[]`：通过 1–2 跳显式依赖或带证据的隐式语义关联**间接受到波及**的实体；
  4. `inspect_only_entities[]`：**存在显式或语义关联、需检查但经推理后判定当前无需修改**的实体（防止过度更新的关键缓冲区！）；
  5. `recommended_updates[]`：确认需要 `update` 或 `deactivate` 的既有实体子集（附 `change_location` 与 `update_intent`）；
  6. `new_entities_to_create[]`：为响应玩家行为建议新创建的实体草案（含预分配 `$tmp_*`、目标领域与简要目的）；
  7. `preserved_entities[]`：明确判定未受影响、必须原样保留的既有实体（用于审计与保留率计算）；
  8. `candidate_semantic_dependencies[]`：LLM 识别出的带原文证据的隐式语义边；
  9. `uncertain_candidates[]`：存在模糊或冲突证据、不确定是否需修改的候选项（标明 `uncertainty_reason` 与保守处理策略）。

---

## 2. 候选影响识别方法比较（DD-05）

| 维度 | Method A：LLM-only（仅完整世界 JSON + 玩家行为） | Method B：纯显式图遍历传播（k-hop BFS/DFS） | Method C：Hybrid 依赖感知两阶段识别（推荐主方案） | Method D：多异构模型投票 + Judge（DRILS 原版） |
| :--- | :--- | :--- | :--- | :--- |
| **核心原理** | 直接将 `world_context` 与 `player_observation` 交给 LLM 推理受影响实体 | 从玩家行为涉及的种子实体沿 `explicit_dependency_graph` 遍历 k 跳作为影响集 | **Stage 1（确定性）**：从 `committed_engine_outcomes` 提取种子实体并附着 1–2 跳显式依赖子图与敏感度标签；**Stage 2（LLM 语义）**：在完整世界上下文 + 显式依赖三元组下输出分桶影响集、证据、拟改位置与候选语义边 | 2 个异构前沿 LLM 独立生成候选影响集，再由第 3 个跨家族 LLM Judge 过滤假阳性 |
| **直接影响识别** | 高 | 高（若种子显式） | **高** | 极高 |
| **多跳间接影响召回** | 中（长上下文易漏跳，EV-06） | 高（但伴随大量假阳性） | **高**（显式三元组显性提示关联路径，EV-06） | 极高 |
| **隐式语义影响识别** | 中-高 | **0%（完全盲区）** | **高**（LLM 仍看到完整世界，可发现无外键语义关联） | 高 |
| **防止过度更新（Precision）** | 中 | **极低**（遍历极易波及全图） | **高**（显式区分 `inspect_only` vs `recommended_updates` + 强制 Rationale，EV-07） | 极高（76.3% on SRS） |
| **Token 与延迟成本** | 低（1 次 LLM 调用） | 零 LLM 成本 | **低-中（1 次结构化 Manager 调用，无额外 RAG/聚类）** | **高（3+ 次异构 API 调用，延迟 2–3×）** |
| **本科 FYP 可行性与公平性** | 极高（**作为 Baseline 核心能力**） | 高（但单独不可用） | **极高（最小必要复杂度，直接检验显式依赖图的净增益）** | 成本过高且引入“多模型集成”混淆变量 |

**选型结论（DD-05）** `[Adapted Method + Research Hypothesis]`：
- 推荐采用 **Method C（Hybrid 依赖感知两阶段识别）**，将 DRILS（EV-06, EV-07）的“显式依赖三元组 + 强制 Rationale & Change Location”与 Ripple（EV-18）的“Seed-to-Scope 依赖提示 + 精确裁剪”浓缩为**单次高信号结构化推理**（面向中小规模 RPG 世界不引入 DBSCAN 聚类与 RE-RAG，顺应 DRILS D2 小数据集全量输入更优的实证，EV-07）。
- **Method A（LLM-only）** 作为 Single-Agent Baseline 与无依赖图消融组的内置能力，在 RQ1 实验中与 Method C 公平对比。

---

## 3. 核心研究机制与防错设计

### 3.1 种子事实提取与有界依赖提示（Stage 1 — 纯确定性，非硬编码路由）
确定性前置器仅做**客观事实索引**，绝不决定“要改什么”：
1. 从 `player_observation.player_actions` 与 `committed_engine_outcomes` 提取本次直接涉及的客观实体/标志集合 $S_{\text{seed}}$（例如 `reg_whispering_ruins`, `npc_bandit_kestrel`, `dlg_kestrel_confront`, `item_ancient_seal`, `flag:kestrel_spared_and_paid`, `quest_recover_seal`）。
2. 在内存 `ContentDependencyGraph` 中提取 $S_{\text{seed}}$ 的 **1–2 跳邻域显式三元组**（带 `relation_type` 与 `change_sensitivity`），标注跳数（`hop=1` / `hop=2`），但不裁剪 `world_context`——LLM 依然拥有 100% 完整世界快照，以发现图外隐式语义影响。

### 3.2 防止依赖遍历爆炸与过度更新（Over-update）的四大机制
1. **分桶强制隔离**：Prompt 与 JSON Schema 强制 LLM 将任何关联实体明确归入 `recommended_updates` 或 `inspect_only_entities` 之一，禁止“凡相关必修改”。
2. **强制双证据字段（EV-07）**：每条 `recommended_updates` 必须给出 `evidence_refs`（引用的玩家动作/状态变化/依赖边 ID）与 `target_fields`（拟修改的具体字段路径，对应 DRILS 的 Change Location）。若模型无法说明具体哪个字段已过时或矛盾，则倾向归入 `inspect_only_entities`。
3. **非校准置信度警示**：允许模型输出 `certainty_level`（`high|medium|low`）作为结构化审计标签，但**严禁将其当作经过校准的数学概率**；`low` 项自动进入 `uncertain_candidates` 并在默认保守策略下不触发破坏性删除。
4. **矛盾证据与未知组合处理**：当玩家执行未预设分支的合法行为组合（如和平收买反派却仍持有原剿匪任务），若某实体面临矛盾前提，要求模型在 `rationale` 中显式列出冲突事实，并在更新建议中以**已提交的真实玩家行为（`committed_engine_outcomes`）为最高事实优先级**（EV-14，严禁改写历史）。

---

## 4. 处理流程伪代码（`HybridImpactAnalyzer`）

```python
def analyze_impact(world_context: WorldContext,
                   player_obs: PlayerObservation,
                   explicit_graph: ContentDependencyGraph) -> ImpactAnalysisResult:
    # Stage 1: Deterministic objective seed & bounded explicit neighborhood indexing (NO hard-coded domain rules)
    seeds = extract_objective_seeds(player_obs)  # entity_ids & changed flags directly touched by engine
    neighborhood_triples = explicit_graph.get_bounded_neighborhood(
        seeds=seeds, max_hops=2, include_reverse_edges=True
    )

    # Stage 2: LLM semantic impact reasoning with full world snapshot + explicit dependency triples
    prompt_payload = {
        "world_snapshot": world_context.world_snapshot,   # Full inline definitions + post-action runtime state
        "world_history": world_context.world_history,
        "player_observation": player_obs,
        "objective_seeds": list(seeds),
        "explicit_dependency_triples": neighborhood_triples,
    }
    raw_result = llm_manager.call_structured(
        schema=ImpactAnalysisResult,
        payload=prompt_payload,
        temperature=0.2  # Convergent analytical reasoning (EV-04, EV-07)
    )

    # Stage 3: Deterministic structural sanity check (NO semantic override)
    validate_all_referenced_ids_exist(raw_result, world_context)
    validate_evidence_fields_non_empty(raw_result)
    enforce_disjoint_buckets(raw_result)  # recommended_updates ∩ inspect_only ∩ preserved == ∅
    return raw_result
```

---

## 5. 七类对比场景演练（人工构造技术示例，非真实 LLM 实验输出）

> **透明声明**：以下 7 个场景基于 Oakwatch Frontier 世界构造，用于阐明输入-输出契约与边界判断逻辑，**不代表任何实际 LLM 已在实验中达到对应准确率**。

### 场景 1：相同玩家行为，在不同世界状态下产生不同影响
- **玩家行为**：玩家在 `reg_hub_oakwatch` 向 `npc_smith_talia` 购买 1 株 `item_healing_herb`（金币 −10）。
- **状态 A（常规和平状态）**：据点资源充足，无相关任务/事件 → `no_update_needed: true`，所有实体归入 `preserved_entities`。
- **状态 B（世界事件 `evt_plague_shortage` 激活，且 Talia 仅剩最后 1 株草药，任务 `quest_cure_elder` 需要草药）**：`item_healing_herb` 库存归零且 `quest_recover/cure` 条件变化 → `direct_impacts: [npc_smith_talia, item_healing_herb]`，`indirect_impacts: [quest_cure_elder, evt_plague_shortage]`，建议更新 Talia 对话与补货/替代来源任务。

### 场景 2：不同玩家行为，在相同世界中产生相同或相近影响
- **世界状态**：初始 Oakwatch 世界，玩家拥有任务 `quest_recover_seal`（需取回 `item_ancient_seal`）。
- **行为 A**：玩家战斗击败 `enc_ruins_bandits` 并从战利品拾取 `item_ancient_seal`。
- **行为 B**：玩家和平支付 30 金币从 `npc_bandit_kestrel` 处买下 `item_ancient_seal`。
- **共同影响**：两者均完成 `obj_obtain_seal`，均导致 `evt_ruins_seal_missing` 的前提（“封印仍在土匪手中”）失效，且 `npc_elder_rowan` 的对话需从“去夺回封印”更新为“接收封印”；**差异影响**：行为 A 导致 `npc_bandit_kestrel` 战败/死亡，行为 B 导致 `enc_ruins_bandits` 需软停用且 Kestrel 转为线人。

### 场景 3：直接影响与多跳间接影响（主端到端案例，对应 `examples/impact_analysis.json`）
- **玩家行为**：在 `reg_whispering_ruins` 与 `npc_bandit_kestrel` 谈判，付 30 金币换得 `item_ancient_seal`，触发 `kestrel_spared_and_paid=true` 且未战斗。
- **直接影响（Hop 0）**：`npc_bandit_kestrel`、`dlg_kestrel_confront`、`item_ancient_seal`、`quest_recover_seal`（子目标已完成）。
- **1 跳间接影响**：`enc_ruins_bandits`（`led_by: npc_bandit_kestrel`，`functional_prereq` → 需 `deactivate`）；`reg_whispering_ruins`（Kestrel 透露苔藓拱门下有暗门 → 需新增 `exit` 并创建新区域）。
- **2 跳间接影响**：`npc_elder_rowan`（`social_relation` 敌视 Kestrel 且为 `quest_recover_seal` 发布者 → 需更新对话以回应和平交易）；`evt_ruins_seal_missing`（涉及 Rowan 与 Kestrel 的世界局势变化）。

### 场景 4：显式引用存在，但实际上不需要修改的内容（防 Over-update）
- **显式边**：`npc_smith_talia` 与 `npc_elder_rowan` 存在 `social_relation (ally)`；`quest_forge_ore` 由 `npc_smith_talia` 发布。
- **判断**：玩家在 `reg_whispering_ruins` 与 Kestrel 达成交易，尚未返回据点宣扬此事；Talia 的铁匠铺业务与矿石锻造任务 `quest_forge_ore` 不受该交易直接影响。因此 `npc_smith_talia` 归入 `inspect_only_entities`（理由：虽与 Rowan 有盟友显式边，但当前事实未波及其锻造业务），`quest_forge_ore` 归入 `preserved_entities`。

### 场景 5：不存在显式引用，但存在隐式语义影响的内容
- **世界事实**：`npc_scout_maren` 驻守在 `reg_hub_oakwatch`，其 JSON 中仅有 `home_region_id: reg_hub_oakwatch`，**无指向 `npc_bandit_kestrel` 或 `enc_ruins_bandits` 的显式外键**；但其 `personality` 与 `dlg_maren_watch` 台词明确写着“我正严密监视东边遗迹中 Kestrel 土匪团的动向，一旦开战便吹响警报”。
- **判断**：LLM 提出 `candidate_semantic` 边 `(dlg_maren_watch → npc_bandit_kestrel, implicit_narrative_link)` 并引用台词原文；将其标为 `indirect_impacts` / `inspect_only` 或可选更新，避免其继续错误声称“土匪仍准备突袭”。

### 场景 6：普通玩家行为无需生成更新（`no_update_needed: true`）
- **玩家行为**：玩家在 `reg_hub_oakwatch` 从广场走到铁匠铺，装备了已有的 `item_iron_blade` 并使用 1 株 `item_healing_herb` 恢复 20 HP。
- **判断**：仅涉及引擎内部物理/战斗数值变动，未改变任何世界标志、任务前提、NPC 关系或叙事事实 → 返回 `no_update_needed: true`，所有推荐更新集为空，0 次内容 Agent 调用。

### 场景 7：合法但未提前编写完整剧情分支的玩家行为组合
- **玩家行为**：玩家在未与 `npc_elder_rowan` 交接完 `quest_recover_seal` 之前，先绕开战斗收买了 `npc_bandit_kestrel`（获得封印与密道线索），又主动将 `item_ancient_seal` 留在背包中而直接探索苔藓拱门。
- **判断**：虽然开发者未为“带封印直闯走私者神殿”编写预置剧本，但架构根据 `committed_engine_outcomes` 识别出 `quest_recover_seal` 仍处于 `in_progress`（保留有效！）、`enc_ruins_bandits` 应停用、且可生成新区域 `$tmp_reg_smuggler_shrine` 与支线任务 `$tmp_quest_shrine_pact`，在不破坏原有主线的前提下动态延展世界。

---

## 6. 技术局限与待检验研究假设
- **核心假设（H1）**：在多跳间接影响与隐式语义场景中，向 LLM 提供确定性显式依赖三元组与变化敏感度标签（Method C），相比无图纯上下文输入（Method A），能否在保持 Precision 不降的前提下显著提高 Indirect Impact Recall 与跨次运行稳定性？
- **已知局限**：(1) 当世界实体超过数百个时，全量上下文将遭遇 Lost-in-the-Middle 问题（EV-07, EV-14），届时需考虑有界子图裁剪；(2) LLM 仍可能对 `inspect_only` 与 `recommended_updates` 的边界判断存在随机波动，需在 Pilot Study 中校准 Prompt 定义。
