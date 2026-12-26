# 00 — Executive Summary (Task 3.8 — RQ2)

**研究任务**：Task 3.8 — Conflict Identification, Validation & Dependency-aware Repair（核心研究问题 **RQ2**）  
**检索与验证日期**：2026-12-02  
**原则遵循**：Evidence First · Reuse Before Reinvention · Independent Critical Judgment · No Fabrication

---

## 1. 七项子任务完成状态总览

| 子任务 | 对应报告 | 完成状态 | 说明 |
|---|---|---|---|
| **Task 3.8.1** 文献与开源实现调查 | `01_literature_and_implementation_review.md` | **Partially Completed** | 全部 12 篇 Seed 论文 + 6 篇扩展文献元数据与方法已核实；`IVIE`(`a6e35e7`)、`MAST`(`a70542e`)、`Arcane Quest`(`b829118`) 已核查；`FYP-Dynamic-Game-Generation` 与 `Agents_Failure_Attribution` 仓库网络访问受限（**Blocked**），ALAS/CoAgent/CRT 尚未公开源码（**Not Verified**） |
| **Task 3.8.2** 游戏内容冲突分类 | `02_conflict_taxonomy_specification.md` | **Completed** | 确定 5 主类冲突体系、五类非冲突反例边界与最小 `ConflictRecord` 契约 |
| **Task 3.8.3** 确定性与语义验证 | `03_validation_specification.md` | **Completed** | 设计三层分离验证架构（Layer A/B/C）、限权 Normalizer 与有界功能可达性边界 |
| **Task 3.8.4** 冲突定位与依赖感知修复范围 | `04_repair_scope_identification_specification.md` | **Completed** | 严格分离五集合（冲突位置、归因、检查范围、修复范围、保留范围）与 Operation 级主粒度 |
| **Task 3.8.5** 局部修复与迭代重验 | `05_local_repair_mechanism_specification.md` | **Completed** | 提出零新增 Agent 的 Hybrid 局部修复机制、写集合权限强制、振荡指纹检测与 S1 原子保护 |
| **Task 3.8.6** 有效内容保留评价 | `06_valid_content_preservation_specification.md` | **Completed** | 建立 EVCPR/CVOPR/UMR/JSPS 双层分离与防作弊联合指标体系 |
| **Task 3.8.7** RQ2 对照实验与技术验证 | `07_preliminary_rq2_evaluation_design.md` & `12_technical_verification_report.md` | **Completed (PoC)** / **Not Verified (Real LLM/Godot)** | 完成公平配对实验方案、7 个 JSON Schema、20 个内部一致 JSON 样例及 4 个 Python 验证脚本（全部断言实测通过）；尚未接入真实 LLM 与 Godot 运行时 |

---

## 2. 最重要的文献发现与可复用机制

1. **隔离验证与有界局部修复有效但不可夸大**：ALAS（`EVID-01`）证明非循环独立验证 + 有界局部级联修复可显著降低 Token（-52.3%）并防止系统崩溃，但同一模型骨干下其成功率未必高于单体，且 LCRP 决策问题为强 NP-hard（`EVID-02`）。
2. **Read-Write 重叠不等于语义冲突**：CoAgent（`EVID-03`）证明多数 RW 重叠无害，选择性局部修复远优于 OCC 整包重做；双向无序修复易活锁（`EVID-04`）。本项目不移植其实时外部 Undo，仅复用 RW 证据与选择性修复思想。
3. **纯 LLM 事后归因不可靠，必须依赖结构化 Provenance**：Who&When（`EVID-08`）表明纯 LLM 读轨迹的决定性步骤归因仅 14.2%；MAMI（`EVID-10`）表明事实分散在多 Worker 中会令冲突检测率下降。因此必须在聚合后的完整 `ContentUpdateBundle` 上结合操作级 Provenance 做统一校验。
4. **禁用 LLM 自报置信度，严格保护历史与意图**：CRT（`EVID-11`）证明排除自报置信度、引入振荡冻结与近分弃权可大幅降低错误覆盖；模型修复研究（`EVID-05`–`EVID-07`）证明 79% 不一致存在依赖，最少修改不等于最优，且不得回退先前合法变更。
5. **静态验证存在盲区，不可宣称完整可玩性**：IVIE（`EVID-15`）尽管具备 Pydantic + DFS 校验，人类实测中仍有 2/8 世界因物品未分配位置而无解，3/16 被玩家越狱绕过。

---

## 3. 核心推荐设计摘要（均待用户审核确认）

- **冲突分类**：5 大类（`STRUCTURAL`, `WRITE_CONFLICT`, `WORLD_STATE`, `FUNCTIONAL`, `SEMANTIC`）；RW 重叠记为证据；显式豁免 NPC 信息不完整、观点分歧、合法任务失败、合法循环引用与同实体无关字段并发写入。
- **验证架构**：轻量限权 Normalizer → **Layer A** 共享确定性验证（含 `runtime_adjustments` 写冲突、两阶段循环容忍引用与有界 BFS 可达性）→ **Layer B** 独立隔离语义 Critic → **Layer C** 独立评测 Oracle。
- **修复范围与局部修复**：**零新增 Agent**；确定性 1 跳显式依赖提取 `Candidate Inspection Scope`（检查 $\neq$ 重生），由现有 Manager 筛选 Operation 级 `Proposed Repair Scope` 并生成带 `allowed_write_set` 的 `RepairPlan`，调度既有 3 个专业 Agent 产出带 Provenance 的 `RepairPatch`；经确定性权限拦截、语义指纹振荡检测与完整全局重验后提交，预算耗尽或不可修时安全保留 $S_1$。
- **有效内容保留**：分离 **EVCPR**（既有有效实体）与 **CVOPR**（本轮有效候选操作），引入 **UMR** 与严格受控于真实修复成功的联合主指标 **JSPS**，阻断空补丁、整体拒收与删任务作弊。
- **RQ2 实验组**：采用冻结候选包配对设计，同步比较 **`R1`（Global Regeneration）**、**`R2`（Conventional Local Repair，允许完整语义推理）** 与 **`R3`（Dependency-aware Local Repair）**，先跑 8 场景 × 3 重复的小规模 Pilot Study 再定正式样本量与消融。

---

## 4. 主要技术风险与尚待用户确认项

- **核心科学风险**：在中小规模世界上下文中，`R2`（纯 LLM 常规局部修复）可能已具备与 `R3` 相当的表现且调用成本更低；本项目已按独立批判原则将该负面结果纳入合法研究结论规划（`09_research_gap_and_contribution_analysis.md`）。
- **需用户确认决策**（详见 `11_design_decision_register.md`）：`DEC-04`（三层验证与 Layer B 共享边界）、`DEC-07`（零新增 Agent 的 Hybrid 局部修复架构）、`DEC-10`（EVCPR/CVOPR/JSPS 指标定义）以及 Pilot 启动参数（`max_iterations=3`, `max_hops=1`, 3 组同步 Pilot）。
- **对 Task 3.9 与 Task 3.10 的输入**：提供冻结的 7 个 JSON Schema 契约（`contracts/`）、16 类 RQ2 场景目录与隔离 Ground Truth 结构（`examples/`）、配对统计方案（McNemar + Wilcoxon）及最小研究原型分阶段开发路线（`10_implementation_roadmap.md`）。
