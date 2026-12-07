# 目标宝珠完整性规则提案（Objective Integrity Rule Proposal）

- 状态：**Proposed - Requires Review**（未实施；Shared Validator 未修改）
- 日期：2026-12-05；关联：U-25、RD-015
- 证据：`fyp/tests/imp702/audit_orb_integrity.py` → `fyp/results/phase7/imp702/audit/orb_integrity_audit.json`

## 1. 现状（审计结果，R5 S1，确定性，无 LLM）

Shared Validator 一列为实际运行结果；Godot staging 一列由 `content_runtime.gd::compat_errors` / `_static_update_errors` 代码推断（静态物品仅 `name/description/value_gold` 可变、静态内容不可删除），未在 Godot 中逐项运行。

| 候选操作 | Shared Validator | Godot staging | 结论 |
|---|---|---|---|
| 写 `player_state.inventory.item_orb_fire` | 拒绝 `PROTECTED_PATH_WRITE` | — | 已保护 |
| 写 `world_flags.__goal__victory` | 拒绝 `ENGINE_RESERVED_FLAG_WRITE` | — | 已保护 |
| `items.item_orb_fire` deactivate | **通过** | 拒绝（静态字段不可改） | 运行时层才拒绝 |
| `items.item_orb_fire` stackable=true | **通过** | 拒绝 | 运行时层才拒绝 |
| `items.item_orb_water` remove | **通过** | 拒绝（静态内容不可删） | 运行时层才拒绝 |
| `items.item_orb_fire` 改名 | **通过** | 通过（name 可变） | 未保护 |
| 新建 `archetype_prefab=orb` 的“火之宝珠”冒充物 | **通过** | 通过 | 未保护（不能完成目标，可能误导） |

## 2. 最小规则设计（供审核）

- 规则 ID：`OBJECTIVE_ITEM_DEFINITION_IMMUTABLE`（BLOCKING，deterministic，stage `history_protection`）
- 范围：S1 中 `content_definitions.items` 里 `item_type == "relic"` 且 `archetype_prefab == "orb"` 的条目（即四颗宝珠；对 legacy 与 goal 环境都成立）。
- 判定：候选对这些条目的任何字段变化、`deactivate`、`remove` 均阻断。新建条目不受影响（冒充物只能误导，不能完成目标；属于语义评价，见 RD-015 第 9 点）。
- 不包含：获取渠道限制、获取难度判断、`orb` prefab 保留（需研究者另行决定）。
- 适用：所有来源（Human Control、G1、G4、RQ2 修复）相同。
- 版本：Validator 规则集版本递增并写入 `config_fingerprint`；契约 v1.2.1 不变。

## 3. 测试计划

1. 七个审计探针转为单元测试：改名/deactivate/stackable/remove 被阻断；写背包与保留 flag 仍阻断；新建冒充物通过（记录为语义问题）。
2. 回放 R1–R5 原始候选与 fixture 17、IMP-501/701 bundle：验证结论不变（预期不变：历史候选均未修改宝珠定义）。
3. Godot staging 与 Python 结论一致性测试。

## 4. 历史影响

预期无历史结论变化；若出现变化，按新规则版本另行记录，不改写历史报告。

## 5. 审核前状态

IMP-702 不实现该规则；B1 人工冒险不修改宝珠定义；U-25 保持 Open。

## 6. Gate G 运行时观察（2026-12-05，未改变本提案状态）

正式环境宝珠探针（`fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`）中，已持有的火之宝珠被改为 stackable 时，Shared Validator 以 `IMMUTABLE_ENTITY_MODIFIED` 拒绝（宝珠已被历史事件引用）；停用尚未获得、但被对话效果引用的土之宝珠时，以 `REFERENCE_TO_UNAVAILABLE_ENTITY` 拒绝。两者都依赖当时的引用状态：§1 的审计状态下，宝珠未被引用，同类编辑通过。改名与冒充物未在 Godot 中测试。因此 §1 的结论不变，本提案仍为 Proposed - Requires Review。

## 7. 实施状态（反馈轮，2026-12-05）

研究人员指示“完成之前已经要求的 Objective Integrity Rule”，本提案据此按 §2 实施为**规则集 IMP-702.1**（RD-015 Automated-verified；U-25 Integration-tested，未关闭）。§5 “审核前状态”保留为历史记录。

- 实现：`backend/app/services/validation_rules.py::check_objective_items`；`backend/app/services/validator.py` 中 `ValidationConfig.objective_item_integrity`（默认 True）。BLOCKING WORLD_STATE，subtype `OBJECTIVE_ITEM_DEFINITION_IMMUTABLE`，约束 `objective_item_definitions_unchanged`，阶段 `world_state_integrity`。目标物品 = S1 中 `item_type=relic` 且 `archetype_prefab=orb` 的物品。
- §3 测试计划执行结果：`backend/tests/test_imp702_objective_rule.py` 19 项通过（legacy R5 S1 与目标世界 B1 上下文；改名、描述、价值、stackable、停用、删除均被拒；冒充新物品可创建；背包与胜利写入仍由既有规则拒绝；`objective_item_integrity=False` 的指纹等于 R5 存档 `sha256:f01d75ad…` 并复现原判定）。
- §4 历史影响：`fyp/tests/imp702/replay_objective_rule.py` 对 67 份存档审计以新旧规则集各验证一次，判定变化 0，未移除任何冲突，存档无漂移；两份本已被拒的宝珠探针审计多出本规则发现（`fyp/results/phase7/imp702/objective-rule/historical_replay.json`）。§1 审计以新规则集重跑：四类宝珠编辑被拒，冒充物通过（`objective-rule/orb_integrity_audit_rule_imp702_1.json`；Gate A 审计文件未改）。
- Godot：反馈轮重跑中 OC07（stackable）与 OC09（停用）由本规则拒绝（`fyp/results/phase7/imp702/rerun-20261205-feedback-2/orb-objective/`）。
- 未改变：契约 v1.2.1、`unknown_policy=reject`、其他规则；历史报告与 ValidationReport 不改写。
