# 03 — Conflict Taxonomy Audit (Audit Area 3)

**审核范围**：审核 `02_conflict_taxonomy_specification.md`、`contracts/conflict_record.schema.json`、`examples/conflict_records.json`、`examples/false_conflict_examples.json` 及 `repair_engine_poc.py` 中的冲突分类落地情况。  
**审核依据**：概念区分一致性、可操作性、12 类合法场景误判分析与 7 类漏判反例构造。

---

## 1. 已确认正确的内容

1. **概念边界清晰**：`02_conflict_taxonomy_specification.md` 清楚区分了 Error、Failure、Constraint Violation、Inconsistency、Conflict、Invalid Content 与 Functional Unplayability，避免将 MAST 通用运行故障直接混为游戏内容冲突。
2. **Read-Write 重叠处理得当**：依据 CoAgent 将 RW 重叠记录在 `ValidationReport.read_write_overlaps` 中作为候选依赖/语义检查证据而非直接判冲突，大幅降低误报。
3. **证据状态三态化**：`DETERMINISTICALLY_PROVEN` / `CANDIDATE_SEMANTIC` / `SUSPECTED_UNCERTAIN` 取代未校准的 LLM 自报置信度，符合 CRT 实证原则。
4. **结构性防误判经实测验证**：`ADV-01`（合法循环引用）与 `ADV-02`（同实体无关字段并发写入）在 PoC 中确认为 0 误报（**VERIFIED**）。

---

## 2. 冲突分类审核表

| 主类别 | 检测对象 | 判定依据 | 可执行验证状态 | 评价与发现的问题 |
|---|---|---|---|---|
| `STRUCTURAL` | 操作契约与实体引用 | Schema + 两阶段 ID 解析 | **Implemented (Partial)** | 未强制校验 `agent_id`/`task_id` Provenance（`P1-005`）；未处理 `$tmp_*` 临时 ID（`P1-007`）。 |
| `WRITE_CONFLICT` | 操作与 `runtime_adjustments` 写集合 | 字段级互斥值、删除-更新、唯一物品多归属 | **Implemented (Partial)** | 仅比对顶层键，**漏检父对象与嵌套子字段互斥写入**（`A04`, `P1-002`）。 |
| `WORLD_STATE` | S1 版本/哈希、不可变历史、玩家状态、亡者对话 | 状态哈希、`immutable_history_ids`、实体不变量 | **Implemented (Broken)** | `op_type="create"` 覆写不可变历史与 `runtime_adjustments` 篡改历史/复活亡者均被绕过（`A07`/`A08`, `P0-001`/`P0-002`）。 |
| `FUNCTIONAL` | 引擎动作、空间/物品/NPC 可达性 | 动作白名单 + BFS | **Implemented (Broken)** | 仅查区域 `status=="active"` 与 `target_item_id`；**完全未实现锁钥依赖与目标 NPC 可达性**（`A30`, `P0-005`）。 |
| `SEMANTIC` | 跨领域叙事/前提/角色知识矛盾 | Layer B 独立 LLM Critic | **Not Implemented (Mock Only)** | 仅在文档中定义，无真实 LLM 验证（`A12`, `P1-004`）。 |

---

## 3. 分类重叠、误判风险与漏判反例

### 3.1 分类重叠与实验计数风险
- `UNIQUE_ITEM_DUPLICATE_OWNERSHIP` 在代码中归入 `WRITE_CONFLICT`，但实际同时具有 `WORLD_STATE` 不变量违例属性；`CONF-003`（停用区域导致任务不可达）同时关联写操作与功能不可玩。
- **缺陷**：文档允许一冲突多层面表现，但**未明确正式实验（Exp A）中冲突的去重与计数规则**（若同一根因同时触发 `STRUCTURAL` 和 `FUNCTIONAL`，将导致 Recall/Precision 失真）。

### 3.2 误判风险核查（12 类合法情况 vs `false_conflict_examples.json`）
- `false_conflict_examples.json` 覆盖了 5 类：`FC-001`（NPC 信息不完整）、`FC-002`（观点分歧）、`FC-003`（可选任务合法失败）、`FC-004`（合法循环引用）、`FC-005`（同实体无关字段写入）。
- **缺口**：另外 7 类合法情境——**NPC 错误认知、NPC 故意说谎、NPC 改变目标、玩家合理放弃任务、已有任务合法失败结局、世界合理不可逆后果、新旧任务不同但兼容目标**——仅在文档中零散提及，未构造可执行反例或 `false_conflict_examples.json` 条目；且 `FC-001`–`FC-003` 均属语义层面，在真实 Layer B 上**完全未验证**（**NOT VERIFIED**）。

### 3.3 构造的新增漏判反例（均已实测或静态确认）
1. **父字段与子字段互斥写入（`A04`, `P1-002`, VERIFIED FAIL）**：`payload={"metadata": {"danger": "low"}}` 与 `runtime_adjustment(field="metadata.danger", value="extreme")` 被 PoC 漏判。
2. **钥匙锁在门后与 NPC 困于停用区域（`A30`, `P0-005`, VERIFIED FAIL）**：所有引用合法但必要目标不可完成，PoC 漏判。
3. **经 `runtime_adjustments` 复活亡者或篡改不可变历史（`A07`/`A08`, `P0-001`/`P0-002`, VERIFIED FAIL）**：PoC 漏判。
4. **重复 `read_write_overlaps` 噪声（`C03`, `P2-002`, VERIFIED）**：`deactivate` 同时含 `payload.status="inactive"` 导致 `validation_report.json` 中 10 条 RW 重叠有 2 条完全重复。
5. **任务完成条件引用已发生且不可重复的一次性事件 / NPC 已离开某区域但任务仍要求在原位交互**：因 Task 3.8 丢弃了声明式 `Condition/Effect` 且未校验 NPC 位置与任务区域一致性，当前系统无法检测。
6. **跨对象纯语义矛盾（无共享实体 ID）**：完全依赖未实现的 Layer B 真实 LLM Critic（**NOT VERIFIED**）。

---

## 4. 推荐修订方案、验收条件与最终状态

- **推荐保留分类**：保留现有 5 主类 + RW 证据机制，无需新增主类；补充 `Exp A` 单一冲突规范签名去重规则；扩充 `false_conflict_examples.json` 覆盖说谎/错误认知/合法放弃任务。
- **验收条件**：修复 `P0-001`/`P0-002`/`P0-005`/`P1-002`/`P2-002` 后，上述漏判反例 100% 检出，且 `FC-001`–`FC-005` 在真实 Layer B 评测中记录实测 FPR。
- **尚未验证**：真实 LLM Layer B 对语义冲突的召回率与对 12 类合法场景的误报率。
- **最终审核状态**：**CONDITIONAL PASS**（分类体系设计合理，但落地检测存在严重漏判与去重缺陷）。
