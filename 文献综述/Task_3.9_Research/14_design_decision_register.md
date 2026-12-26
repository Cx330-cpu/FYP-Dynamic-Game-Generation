# File 14 — Experiment Design Decision Register (Task 3.9)

Status 枚举说明：`Accepted Existing Constraint`、`Recommended`、`Requires User Approval`、`Requires Pilot Verification`、`Requires Human Annotation`、`Requires Ethics Confirmation`、`Requires Runtime Verification`、`Deferred to Task 3.10`。

| Decision ID | Problem | Alternatives | Recommendation | Evidence | Risk | Status |
|---|---|---|---|---|---|---|
| `ED-01` | E1（RQ1）与 E2（RQ2）之间如何避免耦合污染 | A: 仅做端到端比较<br>B: E1 禁用 RQ2 修复；E2-B 冻结相同冲突候选包独立对比 | 采用 B（E0–E3 四层解耦；E1 强制 `rq2_repair_enabled=false`；E2-B 冻结候选输入） | `EV-01`, `EV-07` | 需维护两套独立场景加载配置 | **Accepted Existing Constraint** |
| `ED-02` | RQ2 保留率指标是否继续使用 JSPS 综合分 | A: JSPS 主指标<br>B: 并列报告 `RSR`, `CVOPR`, `EVCPR`（含双轨失败感知） | 采用 B，正式取消 JSPS 主指标，避免单分遮蔽失败或大世界稀释 | `EV-04`, `EV-09`, `EV-12` | 论文需呈现二维权衡图而非单一数字 | **Accepted Existing Constraint** |
| `ED-03` | RQ2 无冲突负例（`pilot_rq2_001`）是否进入 RSR 分母 | A: 混入三组修复共 72 次<br>B: 仅入 E2-A 检测（测 FPR），严格排除出 E2-B RSR 分母（63 次修复） | 采用 B（`eligible_for_e2b_repair_rsr: false`），杜绝虚高 RSR | `EV-12` | Pilot 总核心运行数调整为 99 次（36+63） | **Recommended** |
| `ED-04` | E2-B 中是否允许 `R3` 在预算耗尽后回退至全局重生成 | A: 仅 `R3` 允许回退<br>B: 全组统一禁用全局回退 | 采用 B（已在 `configs/rq2_*.json` 强制校验），消除 Audit `P2-005` 不公隐患 | `EV-01`, `EV-12` | `R3` 失败率暴露更直接（符合科研诚实原则） | **Recommended** |
| `ED-05` | 正式基座 LLM 模型快照与 API 预算参数尚未确定 | A: 提前猜定模型与价格<br>B: 配置设为 `TBD_*`，预算脚本仅接受用户/假设参数 | 采用 B，由研究人员在 Pilot 前锁定精确 `model_id`/`model_version` | `EV-03`, `EV-05` | Pilot 前无法给出真实美元成本 | **Requires User Approval** |
| `ED-06` | 工作区未发现最新 Project Proposal 原文 | A: 自行改写 RQ<br>B: 严格沿用当前 RQ1/RQ2 表述并提交研究人员与 Proposal 原文核对 | 采用 B，不擅自增删或修改 RQ | `EV-01` | 若 Proposal 措辞有微调，需同步修订 File 02 | **Requires User Approval** |
| `ED-07` | 是否在 Pilot 阶段直接运行全套消融组（`G2, G3, R3_NO_DEP`） | A: 一次性全跑<br>B: 先跑 `G1/G4` 与 `R1/R2/R3`，若差异 $\ge 10\text{pp}$ 再按需触发单变量消融 | 采用 B，符合本科 FYP 最小充分与预算控制原则 | `EV-05`, `EV-12` | Pilot 阶段不能拆解多智能体内部单因素贡献 | **Requires Pilot Verification** |
| `ED-08` | `max_repair_iterations=3` 与 `max_scope_expansions=1` 是否最优 | A: 永久写死<br>B: 设为 Pilot 初始预算，依收敛曲线校准后冻结 | 采用 B | `EV-12` | 若 3 轮不足收敛需调整后重冻配置 | **Requires Pilot Verification** |
| `ED-09` | 当前 18 份 Ground Truth 均为 LLM 辅助草案 | A: 直接当真值使用<br>B: 强制标记 `DRAFT_REQUIRES_HUMAN_REVIEW`，经 7 步人工审核后冻结 | 采用 B，绝不虚构人工审核或第二标注者 $\kappa$ | `EV-08`, `EV-12` | 人工审核需投入约 3–5 小时工作量 | **Requires Human Annotation** |
| `ED-10` | E3-B 真人试玩采用何种设计及问卷（GEQ vs PXI/自定义） | A: 盲用 GEQ + 复杂组内对比<br>B: 轻量单条件探索性试玩 + 8 题精简问卷（区分 PXI 改编题与自定义题） | 采用 B，但当前工作区无伦理审批文档，须先确认正式伦理批准范围 | `EV-10`, `EV-11` | 未获伦理确认前不得招募参与者 | **Requires Ethics Confirmation** |
| `ED-11` | 小世界（17–20 实体）易出现天花板效应（Audit `P3-001`） | A: 仅用 Oakwatch 18 实体<br>B: 新增 42 实体中等世界 `world_valecrest_003` | 采用 B（已交付 `pilot_rq1_006` 与 `pilot_rq2_007`） | `EV-12` | 更大世界增加单次输入 Token 消耗 | **Recommended** |
| `ED-12` | 18 个场景尚未在 Godot 4.3 真实引擎中运行验证 | A: 宣称已可运行<br>B: 诚实标记为 `Complete/Schema-validated Fixture`，将引擎重放排入 Phase 4 | 采用 B | `EV-03`, `EV-12` | 离线验证无法覆盖 Godot 场景树事务问题（`P3-002`） | **Requires Runtime Verification** |
| `ED-13` | Task 3.6/3.7 与 Task 3.8 存在跨阶段契约分裂（Audit `P1-007`） | A: 在 Task 3.9 私自重构全部系统代码<br>B: Task 3.9 采用 `1.1.0-task3.9-bridge` 对齐 3.6/3.7 规范，并将 v1.2 统一规范移交 Task 3.10 | 采用 B（详见 `contracts/contract_integration_notes.md`） | `EV-12` | Runner 真实适配器须在 Task 3.10 冻结 v1.2 后编写 | **Deferred to Task 3.10** |
