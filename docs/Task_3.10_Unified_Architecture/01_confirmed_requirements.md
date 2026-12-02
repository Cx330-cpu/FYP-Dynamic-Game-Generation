# File 01 — Confirmed Requirements & Decision Integration（Task 3.10.1）

## 1. 输入材料完整索引（Input Inventory）

| 来源路径 | 阶段 | 用途 | 读取状态 | 含代码 | 含已确认决策 | 含待修订/缺陷 | Mock/Synthetic |
|---|---|---|---|---|---|---|---|
| `task 3.6/`（14 文件） | Task 3.6 | 公共内容表示、运行时接口、6 份 JSON 样例 | 成功读取 | 否 | 是（Full Context / 7 领域 / HTTP） | 是（T3.6-01..08） | 样例为人工构造 |
| `Task_3.7_Research/`（35 文件） | Task 3.7 | RQ1 依赖感知协调、5 份 Schema、12 份样例、2 脚本 | 成功读取 | 是（PoC） | 是（DD-01..DD-16） | 是（T3.7-01..09） | 含 Mock-Agent PoC |
| `Task_3.8_Research/`（48 文件） | Task 3.8 | RQ2 冲突分类/验证/局部修复、7 Schema、6 脚本 | 成功读取 | 是（PoC） | 是（DEC-01..DEC-15） | 是（23 项审核缺陷） | 含 Mock Semantic PoC |
| `Task_3.8_Independent_Audit/`（44 文件） | Audit 3.8 | 独立对抗审计、23 项问题清单、10 复现样例 | 成功读取 | 是（审计脚本） | 是（决策评审） | 发现 5 P0 / 10 P1 / 5 P2 / 3 P3 | 含对抗复现样例 |
| `Task_3.9_Research/`（91+ 文件） | Task 3.9 | E0–E3 集成实验设计、3 世界、18 场景、18 GT | 成功读取 | 是（指标/校验） | 是（ED-01..ED-13） | 是（T3.9-01..12） | 含 Synthetic 干跑样例 |
| 最新正式 Project Proposal | Phase 1–2 | 权威 Aim / RQ / Objectives 原文 | **缺失/未提供** | — | — | 记为 `DEC-U11` 待核对 | — |
| `Cx330-cpu/FYP-Dynamic-Game-Generation` | Phase 4+ | 当前 FYP 实际源码状态 | **无法访问** | — | — | 记为 `DEC-U12` 与 `IMP-400` | — |
| Research Ethics 批准文件 | Ethics | E3-B 真人招募伦理许可边界 | **缺失/未提供** | — | — | 记为 `MI-025` 阻塞 E3-B | — |

## 2. 来源冲突解决优先级

当各阶段文档冲突时，严格按以下顺序裁决：
1. 最新正式 Project Proposal 中的 Aim、RQ 与 Objectives（当前待核对原文，暂以已确认方向为准）；
2. 研究人员明确确认的设计决策（Task 3.7 5 项、Task 3.8 7 项、Task 3.9 7 项）；
3. 已确认游戏设计与研究边界（*Fixed Mechanics, Generative Content, Persistent History*）；
4. Task 3.8 独立审核提出并被接受的必要修订（P0-001..P0-005、P1-001..P1-010 等）；
5. 已确认的公共技术约束（Godot 4.3、FastAPI、Pydantic v2、无外部图/向量数据库）；
6. 原始研究报告候选方案；
7. Mock PoC 与人工构造样例（绝不覆盖目标架构）。

## 3. 统一需求登记表（Requirements Register）

完整机器可读版本见 `machine_readable/requirements_register.json`（共 12 项核心需求类别全覆盖）。

| Req ID | 分类 | 需求描述 | 来源阶段 | 优先级 | 实现状态 | 验证状态 |
|---|---|---|---|---|---|---|
| `REQ-FUNC-001` | Functional | 在 Arcane Quest（Godot 4.3）上支持 7 大动态内容领域增量生成与更新 | Task 3.1–3.6 | P0 | 契约完成 / Godot 待实现 | `NOT_VERIFIED_IN_GODOT` |
| `REQ-FUNC-002` | Functional | 坚持 Fixed Mechanics, Generative Content, Persistent History；禁止运行时生成 GDScript | Task 3.6 | P0 | v1.2 契约强制 | `UNIT_TESTED_IN_REFERENCE` |
| `REQ-RES-001` | Research | RQ1：1 LLM Manager + 3 专业 Agent + 确定性 DAG 调度器 + 最多 1 次有界重规划 | Task 3.7 | P0 | 参考调度器完成 | `UNIT_TESTED_IN_REFERENCE` |
| `REQ-RES-002` | Research | RQ2：复用现有 1+3 Agent 执行依赖感知局部修复，零新增常驻修复 Agent | Task 3.8 | P0 | 参考引擎完成 | `UNIT_TESTED_IN_REFERENCE` |
| `REQ-DATA-001` | Data Integrity | 单一权威 Pydantic v2 契约 `v1.2.0`，导出 JSON Schema，支持两阶段 `$tmp_*` 与路径数组 `runtime_adjustments` | Task 3.6–3.10 | P0 | 已实现 | `EXECUTED_PASS` |
| `REQ-DATA-002` | Data Integrity | 严格区分 S0 → S1 → Candidate World → S2；失败保留 S1，禁止回滚至 S0 | Task 3.6–3.8 | P0 | 参考验证器完成 | `UNIT_TESTED_IN_REFERENCE` |
| `REQ-RT-001` | Runtime | Godot 4.3 独占权威状态；本地 FastAPI HTTP REST 交互；版本/哈希 CAS 检查与原子提交 | Task 3.6, 3.10 | P0 | 协议定稿 / Godot 待实现 | `NOT_VERIFIED_IN_GODOT` |
| `REQ-VAL-001` | Validation | 三层验证分离：Layer A 确定性+有限锁钥/NPC可达性、Layer B 真实 LLM 语义 Critic、Layer C 离线 Oracle | Task 3.8 | P0 | Layer A 完成 / Layer B 待实现 | `PARTIALLY_VERIFIED` |
| `REQ-REP-001` | Repair | 有界局部修复（默认最多 3 轮、1 次范围扩大）+ 两阶段范围控制 + 意图保护防全删 + 全局重验 | Task 3.8 | P0 | 参考引擎完成 | `UNIT_TESTED_IN_REFERENCE` |
| `REQ-EXP-001` | Experiment | E0–E3 实验体系：E1（G1 vs G4，36 次，关 RQ2）、E2-A（24 次）、E2-B（R1/R2/R3，63 次，禁全局回退）、GT 隔离、修正 F1/CVOPR/EVCPR | Task 3.9 | P0 | 指标/隔离参考完成 | `UNIT_TESTED_IN_REFERENCE` |
| `REQ-NFR-001` | Non-functional | 统一单次更新资源预算（超时、调用数、Token、重试上限）与全链路无密钥泄露日志 | Task 3.10 | P1 | 契约完成 | `DESIGN_VERIFIED` |
| `REQ-ETH-001` | Ethics | E3-B 探索性真人试玩须先确认正式伦理审批范围方可招募参与者 | Task 3.9 | P1 | 门禁阻塞中 | `NOT_VERIFIED_PENDING_ETHICS` |

## 4. 统一设计决策登记表（Decision Register）

完整机器可读版本见 `machine_readable/design_decisions.json`（共 15 项统一决策 `DEC-U01`–`DEC-U15`）。本阶段新提出的工程默认值严格标记为 `Engineering Default`，绝不冒充 `Confirmed`：
- **Confirmed（6 项）**：`DEC-U01`（1+3 Agent）、`DEC-U02`（确定性 DAG + 最多 1 次重规划）、`DEC-U03`（Hybrid 影响识别）、`DEC-U04`（三层验证与复用现有 Agent 修复）、`DEC-U05`（`RSR/CVOPR/EVCPR` 并列、取消 JSPS 主指标）、`DEC-U06`（E0–E3 与 Pilot 运行规模）。
- **Engineering Default（3 项）**：`DEC-U07`（Pydantic v2 `v1.2.0` 单源契约与路径数组）、`DEC-U08`（Godot 更新期间非阻塞 HUD + 叙事/任务触发软锁 + 过期补丁拒收）、`DEC-U09`（1 次范围扩大计入 3 轮修复总上限内，防止预算嵌套膨胀）。
- **Requires User Approval（3 项）**：`DEC-U10`（正式 LLM 模型快照与费率）、`DEC-U11`（核对最新 Proposal 原文）、`DEC-U15`（正常游玩模式是否启用可选全局回退）。
- **Requires Repository / Runtime / Pilot Verification（3 项）**：`DEC-U12`（FYP 源码盘点 `IMP-400`）、`DEC-U13`（Godot 4.3 场景树原子提交实测）、`DEC-U14`（Pilot 校准 `max_iterations=3` 与依赖跳数）。

## 5. Current Implementation Assessment（As-is → Target 缺口说明）

由于工作区未提供且沙箱无法访问 `Cx330-cpu/FYP-Dynamic-Game-Generation`，**禁止假设当前仓库仍停留在原始 Arcane Quest 状态**。所有 FYP 仓库侧模块（Godot 场景、Autoload、`WorldRegistry`、现有 HTTP 客户端或 Python 后端）当前统一标记为 **`Not Verified`**。Coding Agent 必须在 **`IMP-400`** 中实地检查 Git Commit、分支、`project.godot`、Autoload、已有场景与后端目录，为每个模块填写 `Reuse As-is / Adapt Existing / Replace Existing / New Implementation Required` 后再写入任何业务代码。
