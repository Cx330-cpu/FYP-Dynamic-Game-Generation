# 04 — Conflict Localization & Dependency-aware Repair Scope Identification Specification (Task 3.8.4)

本规范定义 RQ2 的核心研究组件之一：**如何在检测出冲突后，区分冲突表现、错误来源与修复目标，并利用显式与语义依赖确定有界、克制的修复范围**。

---

## 1. 问题定义与五集合分离原则

给定权威状态 $S_1$、玩家行为观测 $O_p$、候选补丁包 $B$（含操作集 $\mathcal{O}_B$ 与运行态调整 $\mathcal{R}_B$）、任务图 $G_{\text{task}}$、依赖图 $G_{\text{dep}} = (V, E_{\text{exp}} \cup E_{\text{sem}} \cup E_{\text{func}})$ 以及验证报告与冲突集 $\mathcal{C}$，范围识别模块必须显式分离以下五个集合（**严禁混为一谈**）：

1. **Direct Conflict Locations ($L_{\text{conf}}$)**：验证器报告冲突直接出现的实体与操作集合（如 `CONF-003` 中的 `{quest_explore_crypt, reg_sunken_crypt}` 与 `{op_qe_001, op_wc_001}`）。
2. **Failure Attributions ($A_{\text{fail}}$)**：基于操作来源追踪（Provenance）与上游依赖推断出的疑似致错 Agent、Task 与 Operation。注意：`LIT-05` (Who&When) 证明纯 LLM 事后归因步骤准确率仅 14.2%，因此本项目依赖**结构化操作 Provenance 字段**（`agent_id`, `task_id`, `operation_id`）确定候选归因，而非纯文本猜测。
3. **Candidate Inspection Scope ($S_{\text{inspect}}$)**：从 $L_{\text{conf}}$ 沿显式依赖图与任务依赖图传播（受跳数 $h_{\max}$ 限制，默认 $h_{\max}=1$，Pilot 调优 $h_{\max} \in \{1, 2\}$）得到的**需要检查**的实体与操作集合。
4. **Proposed Repair Scope ($S_{\text{repair}}$)**：经语义与约束权衡后，**实际需要修改**的操作与实体子集（满足 $S_{\text{repair}} \subseteq S_{\text{inspect}} \cup L_{\text{conf}}$，且 $S_{\text{repair}} \cap H_{\text{immutable}} = \emptyset$）。
5. **Preservation Scope ($S_{\text{preserve}}$)**：明确受保护、不得修改的内容，进一步细分为：
   - **Dependent-but-Valid**（位于 $S_{\text{inspect}} \setminus S_{\text{repair}}$，如 Oakwatch 中的 `dlg_lyra_crypt_rumor` 与 `enc_crypt_guardian`）；
   - **Unrelated-Valid**（位于图邻域之外的既有与新生成有效内容，如 `npc_blacksmith_torin`、`evt_oakwatch_celebration`）；
   - **Immutable S1 History & Player State**（如 `evt_kane_defeated`、`quest_clear_woods`、`player_state`）。

> **核心原则（Principle 6）**：*Dependency Does Not Imply Regeneration*。依赖传播的输出永远首先是 $S_{\text{inspect}}$，绝不将依赖邻居自动划入 $S_{\text{repair}}$。

---

## 2. 候选修复范围识别方法比较

| 候选方法 | 机制简述 | 优点 | 局限与风险 | 文献依据 |
|---|---|---|---|---|
| **Method A: Error-only Localization** | 仅将 $L_{\text{conf}}$ 作为修复范围 | 简单、零图开销 | 遗漏跨领域间接影响，修复后易触发级联新冲突 | `LIT-15` (79% 不一致存在依赖) |
| **Method B: Pure LLM Scope Identification** | 将完整世界与冲突报告交给 LLM 自主决定修改范围 | 无需维护依赖图，具备语义灵活性 | 长上下文下易遗漏多跳依赖或过度重写有效内容（对应 RQ2 基线 `R2`） | `LIT-01` Sec. 2.1, `LIT-14` |
| **Method C: Pure Dependency Graph Propagation** | 将 $k$-跳显式依赖邻域全部纳入修复范围 | 确定性高、覆盖面广 | **过度修复**：强制重生大量仍有效的邻居；无法捕捉隐式语义依赖 | `LIT-11` (KLPEG 用于聚焦检查而非盲目重写) |
| **Method D: Hybrid Dependency-aware Scope Identification（推荐）** | 确定性提取 1–2 跳显式/任务/功能依赖构建 $S_{\text{inspect}}$，再由 LLM Manager 在保护约束下筛选最小充分 $S_{\text{repair}}$ | 兼顾结构覆盖与语义克制；显式区分检查与修改；可量化对比 R2 | 增加一次范围规划逻辑，受显式图完整度与 LLM 判断质量影响 | `LIT-01`, `LIT-03`, `LIT-11`, `LIT-15` (`E4`) |
| **Method E: Formal MCS / Repair Trees** | 基于形式化约束求解全部最小修正集或修复树 | 理论完备性高 | 无法处理自然语言叙事约束，本科 FYP 建模成本过高 | `LIT-03` (适合 UML/OCL) |

**推荐选择（`DEC-05`）**：采用 **Method D (Hybrid Dependency-aware Scope Identification)** 作为 RQ2 候选方法（`R3`），并以 Method B 作为公平对照基线（`R2`）。

---

## 3. 依赖传播规则、修复粒度与多冲突处理

### 3.1 依赖传播规则与停止条件
- **起始点**：所有 `BLOCKING` / `MAJOR` 冲突的 `involved_entities` 与 `involved_operations`。
- **传播边类型**：
  1. `CONTENT_EXPLICIT`（双向 1 跳）：实体间显式 ID 引用（如 `quest -> region`, `dialogue -> npc`, `encounter -> region`）。
  2. `FUNCTIONAL_DEPENDENCY`（上游回溯 + 下游前推 1 跳）：任务目标所需物品/区域/前置条件。
  3. `TASK_DEPENDENCY`（受限）：仅当冲突源自上游任务输出失效时，检查直接下游任务操作（`read_entities` 与冲突实体有交集者）。
  4. `CONTENT_SEMANTIC`（候选）：仅作提示，不触发无界扩散。
- **合法循环处理**：使用 `visited` 集合与深度上限 $h_{\max}$ 保证 BFS 必然终止，合法实体引用循环（如 `Rowan <-> Lyra`）不会导致死循环。
- **停止条件**：(a) 达到跳数上限 $h_{\max}$（默认 1，首次局部修复引入新冲突时允许有界扩展至 2）；(b) 遇到只读不可变边界（`immutable_history_ids` / `player_state`）停止传播；(c) 候选检查操作数达到单次上限（如 $\le 50\%$ 候选包大小，否则提示评估全局回退）。

### 3.2 修复粒度选择（`DEC-06`）
比较 Agent 级、Task 级、Entity 级、Operation 级与 Field 级后，推荐采用 **Operation-level 为主、Field-level 辅助（针对 `runtime_adjustments` 与局部属性更新）**：
- **排除 Agent/Task 级**：一个任务常同时产出 1 条冲突操作与 2–3 条有效操作（如 `task_wc_01` 同时产出冲突的 `op_wc_001` 与有效的 `op_wc_002`、`rt_wc_001`），按 Task 级整包重生会直接破坏有效候选内容。
- **排除纯 Field 级**：过度碎片化会丢失操作内聚上下文（如修改任务目标往往需同步更新目标描述与条件原语）。
- **Operation-level 优势**：与 Task 3.6 `ContentUpdateBundle` 的 `operations[]` / `runtime_adjustments[]` 契约天然对齐，便于 Provenance 追踪与权限校验。

### 3.3 多冲突聚类与排序
- **独立冲突**（`involved_entities` 与 1 跳邻域无交集，如 Oakwatch 中 `CONF-001`、`CONF-002`、`CONF-003`）：可拆分为独立 `RepairTask` 并行修复，互不干扰。
- **耦合冲突**（共享实体或 1 跳邻域重叠）：依据 `LIT-15` (Marchezan26) 将其聚类为同一协调组，优先选择能**同时消除多个冲突（正副作用）**且保护有效依赖的修复方案（例如在 Oakwatch 中修复 `op_wc_001` 恢复 `reg_sunken_crypt` 活跃状态，一次性保全 `quest_explore_crypt` 与 `enc_crypt_guardian`）。

### 3.4 最小性声明的严谨表述
本项目**不宣称**能够找到全局最优或数学意义上的最小基数修复（Minimum-cardinality Repair）。因为：(1) 开放游戏存在多个合理修复方案；(2) 修改数量最少不等于叙事与玩法质量最高（`LIT-03`）；(3) 缺少完备形式化语义求解器。因此统一采用准确术语：**Dependency-aware Heuristic / Sufficient Repair Scope Identification**。

---

## 4. 伪代码

```python
def identify_repair_scope(world_s1, bundle, dep_graph, conflicts, max_hops=1):
    # 1. 提取直接冲突位置与结构化归因
    direct_entities = union(c.involved_entities for c in conflicts)
    direct_ops = union(c.involved_operations for c in conflicts)

    # 2. 确定性有界 BFS 构建候选检查范围 (Candidate Inspection Scope)
    visited = {e: 0 for e in direct_entities}
    queue = deque((e, 0) for e in direct_entities)
    while queue:
        cur, dist = queue.popleft()
        if dist >= max_hops or cur in world_s1.immutable_history_ids:
            continue
        for nxt in dep_graph.undirected_neighbors(cur):
            if nxt not in visited:
                visited[nxt] = dist + 1
                queue.append((nxt, dist + 1))

    cand_inspect_ops = direct_ops | {
        op.operation_id for op in bundle.operations if op.entity_id in visited
    } | {
        rt.adjustment_id for rt in bundle.runtime_adjustments if rt.entity_id in visited
    }

    # 3. LLM Manager 在 S1 保护与非破坏约束下筛选实际修复范围 S_repair
    proposed_repair_ops = manager_select_sufficient_repair_ops(
        world_s1=world_s1,
        conflicts=conflicts,
        candidate_inspect_ops=cand_inspect_ops,
        protected_immutable=world_s1.immutable_history_ids
    )

    # 4. 明确构建 Preservation Scope (Dependent-but-Valid + Unrelated-Valid)
    dep_valid_ops = cand_inspect_ops - proposed_repair_ops
    unrelated_valid_ops = bundle.all_change_ids() - cand_inspect_ops
    return RepairScopeAnalysis(
        direct_conflict_locations=conflicts,
        candidate_inspection_scope=(visited.keys(), cand_inspect_ops),
        proposed_repair_scope=proposed_repair_ops,
        preservation_scope=(dep_valid_ops, unrelated_valid_ops, world_s1.immutable_history_ids)
    )
```

完整机器可读契约与样例见 `contracts/repair_scope.schema.json` 与 `examples/repair_scope_analysis.json`。

---

## 5. 研究假设与局限
- **假设**：显式实体依赖与操作 Provenance 能覆盖大部分跨领域结构/功能冲突的必要检查邻域（`H1`）；明确告知 Manager “检查不等于重写”可降低不必要修改率（`H2`）。
- **局限**：对于完全未通过 ID 引用体现的纯文本隐式语义依赖（如两条无共同实体的剧情台词隐含时间线矛盾），显式依赖图无法自动召回，仍依赖 Layer B 语义 Critic 与 LLM 推理。
