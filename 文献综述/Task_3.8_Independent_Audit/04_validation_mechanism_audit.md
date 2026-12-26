# 04 — Validation Mechanism Audit (Audit Area 4)

**审核范围**：审核 `03_validation_specification.md`、`contracts/validation_report.schema.json`、`scripts/repair_engine_poc.py::validate_candidate_bundle()` 与 `scripts/schema_validator.py`，逐项核验确定性验证、语义验证、功能验证、独立 Oracle 与 Normalizer 的真实能力边界。  
**审核依据**：代码逐行审计、正式 `jsonschema 4.23.0` 校验（`audit_schemas.py`）与对抗测试 `A04/A07/A08/A12/A22/A23/A24/A30`。

---

## 1. 已确认正确的内容

1. **三层分离架构思想清晰**：Layer A（共享确定性）+ Layer B（隔离语义 Critic）+ Layer C（离线独立 Oracle）在方法论上有效防止了循环验证与检测/修复混淆。
2. **Normalizer 职责红线明确**：文档严格禁止 Normalizer 自动修补引用或语义冲突，防止预处理掩盖 RQ2 待测问题。
3. **部分确定性检查真实有效**：版本/哈希校验（`A22`/`A23` PASS）、合法循环引用容忍（`A11` PASS）、唯一物品双归属（`ADV-05` PASS）、不支持的引擎动作（`ADV-06` PASS）、同字段 `runtime_adjustments` 冲突（`A05` PASS）均经独立运行验证通过。

---

## 2. 完整验证能力矩阵（Claimed vs Actual）

| Validation Capability | Claimed (Doc 03 / Doc 12) | Implemented | Independently Tested | Result | Limitation / Defect |
|---|---|---|---|---|---|
| **JSON Schema Validation** | 7 个 Draft 2020-12 契约完整校验 | Implemented | `audit_schemas.py` (`jsonschema 4.23.0`) | **PARTIAL FAIL** | 7/7 元 Schema 合法，但 `ValidationReport` 拒绝真实语义模式、`RepairPatch` 缺条件约束、`RepairScope` 缺 `FIELD_LEVEL`（`P1-010`）。 |
| **Referential Integrity** | 两阶段注册容忍合法循环 + 删后悬空检测 | Implemented | `A11`, `A14`, `ADV-03` | **PASS** | 仅扫描硬编码的 14 个字段名，且未支持 Task 3.6/3.7 的 `$tmp_*` 临时 ID 与嵌套条件引用的实体。 |
| **Engine Capability Validation** | 引擎动作白名单比对 | Implemented | `ADV-06` | **PASS** | 仅校验 `objectives[*].action`，未校验 Task 3.6 的 `valid_*_prefabs` 与 `allowed_condition_predicates` / `allowed_effect_ops`。 |
| **State Version & Hash Validation** | 绑定 S1 `world_version` 与规范 SHA-256 | Implemented | `A22`, `A23` | **PASS** | `apply_candidate_bundle()` 遗漏更新 `state_stage` 导致输出哈希与样例不一致（`P2-003`）。 |
| **Immutable History Protection** | 严禁修改 `immutable_history_ids` | **Broken** | `A07` | **FAIL (`P0-001`)** | `op_type="create"` 覆写历史实体与 `runtime_adjustments` 修改历史实体**完全绕过校验**！ |
| **Player State Protection** | 严禁篡改玩家状态与撤销玩家击杀 | **Broken** | `A08`, `ADV-08` | **FAIL (`P0-002`)** | 经 `runtime_adjustments` 复活已死 NPC `kane.alive=True`**完全绕过校验**！ |
| **Write Conflict Detection** | 覆盖 `operations` 与 `runtime_adjustments` | **Partial** | `A04`, `A05` | **FAIL (`P1-002`)** | 顶层字段有效，但父对象与嵌套子路径（`metadata` vs `metadata.danger`）**漏检**。 |
| **Provenance Validation** | 强制要求操作来源追踪 | **Not Implemented** | `A24` | **FAIL (`P1-005`)** | 缺少 `agent_id`/`task_id` 的操作直接返回 `overall_valid=True`。 |
| **Unique Ownership** | 唯一物品单归属 | Implemented | `ADV-05` | **PASS** | 仅检查 `owner_id` 与 NPC/玩家 `inventory`，未检查非唯一但任务消耗物品数量。 |
| **Functional Reachability** | 空间可达 + NPC/物品可达 + **单层锁-钥匙检查** | **Broken / Overclaimed** | `A30` | **FAIL (`P0-005`)** | **严重夸大**：`_check_spatial_reachability()` 完全忽略 `lock_item_id`，且代码从未检查 `target_npc_id` 所在区域或存活状态！钥匙锁门后与 NPC 困停用区均被判有效！ |
| **Layer B Semantic Critic** | 独立隔离、逐字证据引用、区分角色知识与客观事实 | **Not Implemented** | `A12` | **NOT VERIFIED (`P1-004`)** | 仅存在 `MOCK_SEMANTIC` 注入钩子；未接入真实 LLM。 |
| **Layer C Independent Oracle** | 独立规则复检 + 人工盲评 + Godot 冒烟 | **Not Implemented** | 静态核查 | **NOT IMPLEMENTED** | 仅在文档中设计，无可执行实现或标注指南。 |
| **Deterministic Normalizer** | 轻量限权格式规范化 | **Not Implemented** | 静态核查 | **NOT IMPLEMENTED** | 文档详述但 PoC 未实现任何 Normalizer 函数。 |

---

## 3. 夸大验证能力与核心风险剖析

1. **最严重夸大（`P0-005`）**：`03_validation_specification.md` 第 4 节表格明确宣称“任务所需 NPC 与物品存在且位于可达 active 区域（**是，实装**）”以及“简单前置条件（如解锁密钥未锁在门后）（**PoC 覆盖单层锁-钥匙检查**）”。独立测试 `A30` 证伪了两项声明：代码中只有注释 `# Key-behind-locked-door check`，实际仅判断 `item_loc not in reachable_regions`，而 `_check_spatial_reachability()` 根本不读 `lock_item_id`，导致锁门区域永远被当成可达，钥匙锁在门后 100% 漏检！
2. **确定性防线被 `runtime_adjustments` 与 `create` 撕开缺口（`P0-001`, `P0-002`）**：验证器对 `operations` 和 `runtime_adjustments` 采用了分裂的保护逻辑，未对投影后的最终状态 $S_2^{\text{cand}}$ 做 S1 不变量后置断言。
3. **语义验证与独立 Oracle 尚未落地（`P1-004`）**：绝不能将 PoC 的 `MOCK_SEMANTIC` 钩子或 42/42 通过率等同于语义冲突检测能力。
4. **Schema 阻塞真实语义接入（`P1-010`）**：`validation_report.schema.json` 的 `mode` 枚举仅有 `REAL_DETERMINISTIC` 与 `MOCK_SEMANTIC`，接入真实 LLM 时会触发 Schema 报错。

---

## 4. 推荐修订方案、验收条件与最终状态

- **推荐修订**：
  1. 在 `validate_candidate_bundle()` 中增加**投影后状态不变量检查**（对比 `S1` 与 `S2_cand`，确保 `immutable_history_ids`、`killed_npcs` 与 `player_state` 零变更，彻底封堵 `create` 与 `runtime_adjustments` 绕过）。
  2. 将 `_check_spatial_reachability()` 升级为**有界不动点锁-钥匙 BFS**（迭代解锁：仅当 `lock_item_id` 在玩家背包或当前可达区域中时才扩展该区域），并增加 `target_npc_id` 存活与区域可达性校验。
  3. 强制校验 `agent_id`/`task_id` 非空，实现嵌套路径写冲突检测，更新 `validation_report.schema.json` 增加 `REAL_LLM_SEMANTIC`。
- **验收条件**：`A04`, `A07`, `A08`, `A24`, `A30` 与 `PROBE-01` 全部转为 **PASS**。
- **尚未验证**：真实 LLM Layer B 精度/误报率、Layer C 人工标注一致性、Godot 运行时节点实例化校验。
- **最终审核状态**：**FAIL**（存在 3 项 P0 级验证漏洞与文档夸大，必须在实现与实验前修复）。
