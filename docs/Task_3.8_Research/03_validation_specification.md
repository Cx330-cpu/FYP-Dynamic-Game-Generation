# 03 — Deterministic & Semantic Validation Specification (Task 3.8.3)

本规范依据 `LIT-01` (ALAS Validator Isolation)、`LIT-07` (LLM-Modulo)、`LIT-09` (G-KMS)、`LIT-10` (IVIE) 与 `LIT-13` (CRT)，设计三层分离验证架构，同时确保 RQ1/RQ2 实验公平性与防循环自证。

---

## 1. 三层验证架构与实验边界

为防止系统“既当运动员又当裁判”（Circular Verification，`LIT-01` Sec. 1），将验证基础设施严格划分为三层：

```
Candidate ContentUpdateBundle (based on S1)
        │
        ▼
[Lightweight Deterministic Normalizer]  ← 仅做无歧义格式规范化，禁止解决语义冲突
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer A — Shared Basic Validator (所有实验架构共享，纯确定性) │
│  A1. Structural & Schema (JSON Schema / Pydantic v2)        │
│  A2. State Integrity (Version, SHA-256 Hash, S1/History)    │
│  A3. Write Conflict (Operations + runtime_adjustments)      │
│  A4. Referential Integrity (两阶段注册，容忍合法循环引用)     │
│  A5. Bounded Functional Reachability (引擎动作 + BFS/物品)   │
└─────────────────────────────────────────────────────────────┘
        │ (附带 Read-Write 重叠证据)
        ▼
┌─────────────────────────────────────────────────────────────┐
│ Layer B — Semantic Conflict Detector (独立隔离调用，受控研究) │
│  B1. Evidence-grounded LLM Critic (独立上下文，无生成历史)   │
│  B2. 角色知识/客观事实分离提示 + 不确定性弃权 (Abstention)    │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
ValidationReport + List[ConflictRecord]  ──► RQ2 Repair Pipeline

==============================================================
Layer C — Independent Evaluation Oracle (仅用于离线正式评测)
  • 独立确定性规则复检 + 人工多标注者盲评 + Godot 运行冒烟测试
  • 严禁接入待测 Agent 或修复器，严禁泄露 Ground Truth
==============================================================
```

### Layer B 归属的实验公平性处理（`DEC-04`）
- **核心问题**：若 Layer B 语义检测器仅在 Proposed Method (R3) 中启用，会导致实验无法区分“检测到冲突”与“修好冲突”的贡献。
- **解决方案**：在 RQ2 的 **Repair-only 受控实验**中，所有基线（R1/R2/R3）共享完全相同的 Layer A + Layer B 冲突报告作为输入；在 **Conflict Detection 独立评估**中，单独评测 Layer A 与 Layer B 的 Precision/Recall/F1 与误报率（FPR）。

---

## 2. Deterministic Normalizer 职责边界

依据 `LIT-09` (G-KMS Sec. 4.1)，确定性 Normalizer 能显著消除格式类失败，但必须严格限权，**防止提前“偷修” RQ2 待研究的冲突**：

- **允许执行**：去除首尾空白、统一 ID 大小写/规范前缀、填充 Schema 定义的确定性缺省字段（如 `allow_posthumous: false`, `runtime_adjustments: []`）、标准类型转换（如 `"2"` → `2`）、确定性临时 ID 映射。
- **严格禁止**：猜测并替换不存在的实体引用；自动删除冲突任务或操作；自动将 `status: "inactive"` 改回 `"active"`；自动修改对话文本或任务目标以迎合冲突；自动丢弃冲突的 `runtime_adjustments`。

---

## 3. Layer A — 共享确定性验证规范（已于 PoC 实装）

对应实现：`scripts/repair_engine_poc.py::validate_candidate_bundle()`。

1. **Structural Validation (`A1`)**：校验每条操作的 `operation_id` 唯一性、`op_type` 合法性（`create | update | deactivate | remove | no_op`）、必需字段及 `additionalProperties: false`（借鉴 `LIT-13` CRT `extra="forbid"`）。
2. **State Integrity (`A2`)**：
   - 强制校验 `base_world_version == S1.world_version` 且 `base_state_hash == sha256(canonical(S1))`；不匹配时标记 `STALE_WORLD_VERSION` 且 `NON_REPAIRABLE_REJECT`。
   - 保护 `immutable_history_ids`（禁止 `update/deactivate/remove`）。
   - 保护玩家真实行为结果：禁止将 S1 中 `alive == false` 的 NPC 改回 `true`；禁止修改 `player_state` 受保护字段（`inventory`, `completed_quests`, `killed_npcs`, `committed_actions`）。
3. **Write Conflict & Read-Write Evidence (`A3`)**：
   - 将 `operations` 与 `runtime_adjustments` 统一映射为 `(entity_id, field)` 写集合（直接修复 Task 3.7 P0 #4）。
   - 同一实体的**不同无关字段**允许并发写入（防止误报）；同一字段写入不同值标记 `CONTRADICTORY_FIELD_WRITE`；同时 `remove` 与 `update/deactivate` 标记 `DELETE_UPDATE_CONFLICT`；唯一物品多归属标记 `UNIQUE_ITEM_DUPLICATE_OWNERSHIP`。
   - 扫描每条操作的 `read_entities` 与其他操作的写集合交集，记录于 `ValidationReport.read_write_overlaps`（默认 `is_conflict: false`），供 Layer B 与修复范围分析使用（修复 Task 3.7 P1 #6）。
4. **Two-Phase Referential Integrity (`A4`)**：
   - 先在 S1 副本上注册全部 `create` 实体并应用 `remove`，再统一解析所有引用字段（`region_id`, `location_id`, `speaker_id`, `connected_regions`, `objectives[*].target_*` 等）。
   - **天然容忍合法实体循环引用**（修复 Task 3.6 Issue #4），同时捕获 `remove` 后遗留在既有实体上的悬空引用（`POST_DELETE_DANGLING_REFERENCE`）。
5. **World-State Invariants**：检查活跃对话的 `speaker_id` 必须为存活 NPC（除非 `allow_posthumous == true`）。

---

## 4. Layer A5 — 有界功能验证规范与能力边界

为避免将简单的地图连通性等同于完整游戏可玩性（`LIT-10` IVIE 教训：通过 DFS 校验的世界仍有 2/8 因物品未分配位置而不可解），明确区分六个可玩性层级：

| 层级 | 含义 | 本项目 Layer A5 是否覆盖 | 实现方式与复杂度 |
|---|---|---|---|
| 1. Spatial Reachability | 从玩家当前区域/据点经 `active` 区域连接图可达目标区域 | **是（实装）** | 标准 BFS，$O(|V|+|E|)$ |
| 2. Game Object Accessibility | 任务所需 NPC 与物品存在且位于可达 `active` 区域或玩家背包 | **是（实装）** | 集合查询，$O(|O|)$ |
| 3. Condition/Effect Reachability | 简单前置条件（如解锁密钥未锁在门后）在有界步数内满足 | **有限覆盖（PoC 覆盖单层锁-钥匙检查）** | 有界前向可达性检查（最大深度 $d \le 5$） |
| 4. Quest Completion Feasibility | 多阶段复杂分支任务在状态空间中存在完整通关路径 | **仅离线/扩展探索** | 完整规划或蒙特卡洛搜索（`LIT-12` LLMEGQT）开销过高，不纳入在线循环 |
| 5. Runtime Executability | 目标动作在 Godot `engine_capabilities.supported_actions` 范围内且资产/节点可实例化 | **动作表检查实装；节点实例化待 Godot 联调** | 引擎能力白名单比对 |
| 6. Actual Gameplay Playability | 玩家真实战斗胜率、数值平衡、操作手感与随机事件体验 | **否（明确声明局限）** | 需人工 Playtesting 或自动化游玩测试（`LIT-11` KLPEG） |

> **诚实边界声明**：Layer A5 仅提供**有界符号可达性与引擎动作兼容性保证（Bounded Symbolic Feasibility）**，不能宣称从数学上证明了完整游戏可玩性。

---

## 5. Layer B — 语义冲突检测规范

- **隔离原则（`LIT-01`）**：语义 Critic 必须是独立无状态 LLM 调用，**不得复用生成 Agent 或 Manager 的对话历史**，仅输入：(a) 精简后的 S1 客观事实与历史摘要、(b) 候选变更操作及其文本、(c) Layer A 提取的 `read_write_overlaps` 与相关实体邻域。
- **模型选择与共同错误缓解**：
  - 优先采用**跨家族模型**（如生成用 Model A，独立评测 Oracle 用 Model B + 人工抽检）以降低同源偏见；在成本受限的在线 Layer B 阶段，若使用同模型独立调用，必须在评测中显式报告其与独立 Oracle 的一致性，**绝不假设同模型独立调用等于完全无偏验证**。
- **防幻觉与角色知识区分**：
  - 强制要求 Critic 为每条 `CANDIDATE_SEMANTIC` 冲突输出**逐字引用的实体字段证据（`facts` + `field_paths`）**，无证据引用的指控直接丢弃。
  - 提示词显式注入规则：区分 `world_history`（客观事实）与 `npc.known_facts`（角色主观认知），明确豁免 `false_conflict_examples.json` 中的五类合法情境。
  - 若证据存在歧义，输出 `evidence_status: "SUSPECTED_UNCERTAIN"` + `severity: "ADVISORY"`，避免虚构冲突破坏有效内容。

---

## 6. `ValidationReport` 数据契约与测试条件

对应契约：`contracts/validation_report.schema.json`，样例：`examples/validation_report.json`。明确记录每条检查的 `layer` 与 `mode`（`REAL_DETERMINISTIC` vs `MOCK_SEMANTIC`），杜绝将模拟语义检查伪装为真实检测。所有测试条件均已在 `scripts/verify_repair_poc.py` 与 `scripts/verify_boundary_cases.py` 中以断言验证（详见 `12_technical_verification_report.md`）。
