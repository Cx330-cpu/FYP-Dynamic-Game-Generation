# 12 — Design Decision Review

逐项独立审核原始 `Task_3.8_Research/11_design_decision_register.md` 中的全部 15 项设计决策（`DEC-01`–`DEC-15`），与 `machine_readable/decision_review.json` 完全一致。**严禁**将任何新建议提前标记为用户已确认。

| Decision ID | Original Recommendation | Independent Assessment | Evidence | Recommended Choice | Status |
|---|---|---|---|---|---|
| `DEC-01` | B. 严格锁定 S1 不可变边界，失败保留 S1 | 方向完全符合 Task 3.6/3.7 既定约束，但 PoC 当前存在 `create` 与 `runtime_adjustments` 绕过漏洞（`P0-001`, `P0-002`） | `A07`, `A08` | 保留 B，须在编码前彻底封堵两项 P0 绕过 | **Accept with Conditions** |
| `DEC-02` | B. 5 主类 + RW 仅作证据 | 契合 CoAgent 与 MAST 实证，避免误报；须补充 Exp A 多标签去重计数规则并修复 `read_write_overlaps` 重复 bug（`P2-002`） | `LIT-C02`, `LIT-C06`, `C03` | 采纳 5 主类 + RW 证据，补充去重规则 | **Accept with Conditions** |
| `DEC-03` | B. 三态 `evidence_status` + 禁用 LLM 自报置信度 | 获 CRT 实证直接支持，简洁可靠 | `LIT-C13` (`arXiv:2611.41382v1`) | 直接采纳 | **Accept** |
| `DEC-04` | B. 三层严格分离 + Exp A/B/C 解耦 | 方法论隔离严谨，有效防止循环验证；须修复 `validation_report.schema.json` 缺失 `REAL_LLM_SEMANTIC`（`P1-010`） | `PROBE-01`, `A12` | 修复 Schema 后提请用户批准 | **Requires User Approval** |
| `DEC-05` | D. Hybrid 依赖感知范围识别（检查 $\neq$ 修复） | 清晰界定 RQ2 待测核心机制；小世界下未必胜过 `R2`（`P3-001`），须由实证定论 | `04_repair_scope_...`, `09_research_gap_...` | 作为 R3 核心候选方法进入配对实验 | **Requires Experimental Evaluation** |
| `DEC-06` | C. Operation-level 为主 + Field-level 辅助 | 与补丁结构对齐，但 `repair_scope.schema.json` 漏掉 `FIELD_LEVEL`（`P1-010`）且嵌套字段写冲突未实现（`P1-002`） | `PROBE-03`, `A04` | 补齐 Schema 枚举与点路径写冲突规则后采纳 | **Accept with Conditions** |
| `DEC-07` | A. Hybrid 确定性引导 + 复用现有 Manager 与 3 专业 Agent（零新增 Agent） | 严格遵守 Task 3.7 Decision 2，控制复杂度；须修复 `P0-003` 后置 Diff 权限拦截并公平计入 Manager 调用成本（`P2-005`） | Task 3.7 Decision 2, `A09`, `A10` | 修复 `P0-003` 后提请用户批准 | **Requires User Approval** |
| `DEC-08` | B. 操作级补丁修补 `ContentUpdateBundle` + 纯函数投影 $S_2^{\text{cand}}$ | 设计干净，但必须解决与 Task 3.6/3.7 的严重契约分裂（`P1-007`）与 `state_stage` 漏更新（`P2-003`） | `audit_cross_file_consistency.py`, `audit_patch_replay.py` | 保留补丁层修复方向，于 Task 3.10 统一契约 | **Accept with Conditions** |
| `DEC-09` | B. 局部修复 + 完整候选世界全局重验 | 务实可靠，符合本科 FYP 规模，消除增量验证缓存风险 | `05_local_repair_...` Sec 3.3 | 直接采纳 | **Accept** |
| `DEC-10` | B. EVCPR + CVOPR + UMR + JSPS | 双层分离正确，但当前 `JSPS` 在全删候选无人工标记时仍得 `0.50`、双空集误报 `1.0`、`UMR` 被大世界严重稀释（`P1-006`） | `M02, M05, M08, M09`, `A26` | **修订**：RSR/CVOPR/EVCPR 并列主指标，拆分 `UMR_existing`/`UMR_candidate`，修复双空集与 0.50 托底 | **Revise** |
| `DEC-11` | B. 独立于 RQ1，暂设 `max_iterations=3, max_scope_expansions=1` | 正确遵守 Task 3.7 Decision 3 分离预算原则；具体数值为工程启发参数，须经 Pilot 校准 | Task 3.7 Decision 3 | 保留独立预算框架，数值交 Pilot 校准 | **Requires Pilot Verification** |
| `DEC-12` | B. R1 + R2 + R3 三组同步 Pilot + 可选 `R3-NoEnforce` | 公平基线设计合理；须补齐 8 个完整可执行场景（`P1-008`）并冻结全局回退与算力对等规则（`P2-005`） | `C04`, `07_preliminary_rq2_...` | 补齐 8 场景与对等细则后提请用户批准 | **Requires User Approval** |
| `DEC-13` | B. 有界符号可达性与引擎动作兼容性校验 | 范围定位现实，但 PoC 实际未实现锁钥检查与目标 NPC 可达性（`P0-005`） | `A30` | 保留有界符号定位，强制实装锁钥与 NPC 检查 | **Accept with Conditions** |
| `DEC-14` | B. 严格限权 Normalizer，禁止解决语义与引用冲突 | 职责红线清晰，防止预处理偷修冲突 | `LIT-C09` (G-KMS) | 直接采纳 | **Accept** |
| `DEC-15` | 先完成纯 Python 后端 RQ2 Pilot，再冻结正式样本量与 Godot 联调 | 风险收敛节奏合理，契合本科 FYP 周期 | `10_implementation_roadmap.md` | 直接采纳 | **Accept** |
