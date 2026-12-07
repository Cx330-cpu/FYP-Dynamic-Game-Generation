<!-- IMP-702 任务说明原文存档（2026-12-05 研究者在对话中提供）。正文逐字保存，未作编辑。
     研究者在计划阶段的补充决定（宝珠完整性、检查点策略、初始装备、死亡处理）见
     fyp/docs/research_decision_register.json RD-015..RD-018。 -->

# IMP-702 — Goal-oriented Dynamic Game Environment, Human Output Control and Research Documentation Synchronisation

## 0. 任务背景与正式研究决策

你现在负责继续开发我的 FYP 项目 FYP-Dynamic-Game-Generation。

本项目研究主题为：

Dependency-aware Multi-Agent Coordination and Conflict Repair for Dynamic Game Content Generation.

两个核心研究问题保持不变：

- RQ1：如何通过依赖感知的多智能体协调，提高动态游戏内容生成的世界状态一致性与功能可玩性。
- RQ2：如何通过依赖感知的冲突修复，解决生成内容中的冲突，同时尽可能保留未受影响的有效内容。

当前项目基于 Arcane Quest，使用 Godot 4.3、Python FastAPI、Pydantic v2、统一声明式数据契约、权威世界状态、动态内容运行时和 Shared Validator。

此前已经完成：

- IMP-400：原始游戏代码及架构分析。
- IMP-601：公共数据契约及 PatchProcessor。
- IMP-401：权威世界状态管理。
- IMP-602：Shared Validator 及模型客户端。
- IMP-501：动态内容运行时。
- IMP-701：Single-Agent Baseline。

IMP-701 当前正式状态为：

**PARTIAL — Accepted for progression to IMP-801。**

该状态不得被错误改写为完整 PASS。

此前共进行了五轮真实 LLM 测试：

| Round | Model | Prompt | Result |
|---|---|---|---|
| R1 | DeepSeek Flash | v1 | 合法 no_update |
| R2 | DeepSeek Flash | v1 | NPC 引用完整性冲突 |
| R3 | DeepSeek Flash | v1.1 | 历史 NPC 好感度保护冲突 |
| R4 | DeepSeek Pro | v1.1 | 补丁删除标记结构冲突 |
| R5 | DeepSeek Pro | v1.2 | 功能可达性不确定，被 reject-unknown 策略拒绝 |

这些测试表明：

1. LLM 已能够生成非空剧情、任务、NPC 和世界事件候选。
2. 生成候选可能存在结构、引用、历史保护及功能依赖问题。
3. Shared Validator 能够拦截不符合当前提交政策的候选。
4. R4 和 R5 的人工修正候选已通过真实 Godot 运行时诊断。
5. 尚未获得未经人工修正的真实 LLM 原始候选成功形成 S2 并完成玩家交互的证据。
6. 现有证据不能证明所有问题都来自 LLM，也不能证明 Multi-Agent 必然优于 Single-Agent。
7. Functional Validator 存在已知的建模覆盖与诊断局限。

当前已登记：

- NCC-IMP701-R2。
- NCC-IMP701-R3。
- NCC-IMP701-R4。
- NCC-IMP701-R5。

以上均属于 development/diagnostic cases，不属于独立 held-out 实验数据，也不是已经人工审核的 Gold Standard。

当前已知最新回归结果为：

- Python 3.13：687 passed。
- Python 3.14：687 passed。

实际最新状态仍需在任务开始时核查。

---

## 1. 最新正式游戏设计决策

经过研究人员讨论，现正式确定新的实验游戏设计：

**Fixed Initial World, Fixed Terminal Objective, Dynamically Generated Intermediate Adventure。**

即：

固定初始世界、固定最终目标、动态生成全部中间冒险过程。

新的正式游戏必须：

1. 完全移除原始 Arcane Quest 的后续固定关卡，使其不再属于正式可玩世界。
2. 仅保留当前序章圣殿作为固定初始关卡。
3. 保留原始游戏可复用的美术资源、引擎功能和基础玩法。
4. 使用收集四颗元素宝珠、拯救世界作为统一宏观目标。
5. 所有后续冒险内容由生成架构根据玩家行为及完整世界状态动态生成。
6. 不提前确定玩家必须经历的地图、NPC、任务、战斗、剧情和宝珠获取路线。
7. 不提前确定四颗宝珠的收集顺序。
8. 由权威游戏状态及确定性引擎规则判定最终胜利。
9. 支持连续多次动态内容更新，形成完整冒险。
10. 为 Human Control、Single-Agent、Multi-Agent 和 Conflict Repair 提供相同的游戏环境。

本次调整不改变 RQ1/RQ2，不推翻此前的技术架构。

本次主要调整：

- 初始实验世界。
- 游戏宏观目标。
- 原始关卡隔离。
- 后续动态世界生成流程。
- 全局目标进度与胜利机制。
- 完整冒险实验。
- 人工输出对照。
- 相关研究文档及实施路线。

本任务暂定编号：

**IMP-702 — Goal-oriented Dynamic Game Environment & Controlled Runtime Demonstration。**

该任务位于 IMP-701 与 IMP-801 之间。

IMP-801 在本任务完成及研究人员审核后继续开展。

---

## 2. 首要任务：同步当前代码库与研究记录

在任何生产代码修改之前，先全面检查当前代码库和研究记录。

必须读取：

- FYP_Complete_Handoff.md。
- 当前研究 Proposal 或正式研究设计文档。
- Task 3.1–3.10 的设计产物。
- 当前开发路线及 Implementation Plan。
- IMP-400/401/501/601/602/701 实施报告。
- development_issue_register.json。
- development_issue_register.md。
- 当前项目 README。
- 当前 Architecture Specification。
- 当前实验设计文档。
- 当前数据集、fixture 和 ground-truth 管理说明。
- 当前 Prompt 版本管理。
- 当前人工试玩指南。
- 当前测试与验收矩阵。
- 当前研究决策记录。
- 已有 Supervisor 汇报相关记录。
- 仓库中其他描述当前游戏设计、任务状态、技术架构或未来计划的文档。

不局限于上述文件名。

需要实际搜索仓库中的 Markdown、JSON、YAML、研究说明及其他记录类文件，识别哪些文档仍然描述旧的游戏设计或旧的开发路线。

首先生成 Documentation Inventory，至少记录：

| File | Purpose | Current Version | Relevant Decisions | Required Update | Historical Protection |
|---|---|---|---|---|---|

必须区分：

- 当前维护文档。
- 当前执行规范。
- 已冻结研究设计。
- 历史实施报告。
- 不可修改的历史实验记录。
- 自动生成文档。
- 需要更新的索引。
- 已被新决策替代的历史计划。

不要将“更新所有记录”理解为覆盖所有历史文档。

历史决策及证据必须保留，但当前执行文档应明确反映最新研究决策。

---

## 3. 仓库安全及历史保护

开始前记录：

- 当前 Git branch。
- 当前 HEAD。
- Git working tree 状态。
- 当前已修改文件。
- 当前未跟踪文件。
- 当前测试状态。
- 当前 Python 环境。
- 当前 Godot 版本。

不得：

- 自动 git reset。
- 自动 git clean。
- 覆盖研究人员已有修改。
- 删除历史证据。
- 修改原始真实模型输出。
- 修改 R1–R5 原始审计文件。
- 修改历史 S1/B0/ValidationReport。
- 删除 NCC。
- 重新标记未审核 Gold Standard。
- 创建 commit 或 push。
- 擅自暂存文件。

必须保留现有许可证、原项目 attribution 和复用资源的许可信息。

所有涉及原始关卡删除的操作，应先建立依赖清单并确认历史测试复现不会受到破坏。

---

## 4. 已有架构保护与复用原则

本次不得重新开发已经完成的公共基础设施。

重点保护：

- Production Contract v1.2.1。
- Canonical Hash Specification v1.2.0。
- 现有 JSON Schema。
- PatchProcessor。
- DependencyExtractor。
- ExecutionBudget。
- ModelClient。
- Shared Validator。
- Functional Validator。
- WorldRegistry。
- WorldCatalog。
- ContentRuntime。
- RegionBuilder。
- ConditionExecutor。
- EffectExecutor。
- AtomicPatchApplier。
- GeneratedCheckpoint。
- 现有 CAS。
- 原子提交与回滚。
- Full WorldContext。
- PlayerObservation。
- Single-Agent Service。
- 既有七领域内容表示。
- 历史状态保护。
- 统一临时 ID 机制。
- 历史 Prompt 版本。
- 既有测试和 fixture。
- Task 3.7 的 RQ1 架构。
- Task 3.8 的 RQ2 架构。

保持完整状态生命周期：

S0 → PlayerObservation → S1 → Candidate → Validation → S2。

首先建立能力差异矩阵：

| Capability | Existing Implementation | Required Capability | Reuse Decision | Evidence |
|---|---|---|---|---|

分类：

- REUSE_AS_IS。
- REUSE_WITH_CONFIGURATION。
- MINIMAL_EXTENSION_REQUIRED。
- NOT_SUPPORTED。
- REQUIRES_RESEARCHER_DECISION。

优先使用已有机制，不额外创建重复的数据模型或游戏运行系统。

如果确实需要修改生产契约、Schema、核心 Validator 或世界状态管理机制，必须首先说明：

1. 原有能力为什么不足。
2. 是否可以通过现有数据表达解决。
3. 最小必要修改。
4. 是否需要版本升级。
5. 对已有实验结果的影响。
6. 对 G1/G4 和后续 RQ2 的公平性影响。
7. 对历史 fixture 的兼容性影响。

未经研究人员审核，不实施重大契约或研究方法变更。

---

## 5. 移除原始固定关卡

### 5.1 正式要求

新的正式游戏中，仅保留当前初始序章圣殿。

原始游戏的全部其他固定关卡必须从正式运行环境中移除。

需要检查：

- 原始场景文件。
- 关卡注册表。
- Scene Manager。
- WorldCatalog。
- WorldRegistry 初始数据。
- PackedScene 加载逻辑。
- 原始出口。
- 原始传送目标。
- 固定剧情。
- 原始宝珠位置。
- 固定主线任务。
- 原始通关逻辑。
- 自动关卡切换逻辑。

不能仅仅隐藏旧关卡入口，但继续在正式 WorldContext 中预加载全部旧地区。

新的初始世界应该只包含实际允许存在的初始地区及必要的通用物品和能力定义。

### 5.2 保留范围

原始关卡可以通过以下方式得到历史保护：

- Git 历史。
- 独立 legacy 归档。
- 历史回归测试专用目录。
- 独立历史实验入口。

不得将旧关卡作为正式游戏的隐藏后续内容。

继续保留可复用的：

- 地砖和地图素材。
- NPC prefab。
- 敌人 prefab。
- 武器。
- 动画。
- 音乐和音效。
- 宝箱。
- 门和机关。
- 通用交互逻辑。
- 物品资源。
- UI 组件。
- 关卡构建所需通用资源。

### 5.3 验证

必须证明：

- 新游戏初始只有序章圣殿。
- 原始后续关卡不属于正式世界。
- 玩家不能通过旧场景切换进入固定关卡。
- 原始后续关卡不会被自动加载。
- 不存在失效出口。
- 历史 IMP-501/701 场景仍可独立复现。
- 游戏基础机制没有回归。

生成完整原始关卡清理清单，说明每个场景是：

- 保留。
- 移出正式运行环境。
- 归档。
- 复用部分资源。
- 删除失效引用。

---

## 6. 固定初始世界

正式初始世界应尽可能简洁且统一。

固定内容包括：

- 当前序章圣殿地图。
- 玩家出生位置。
- 初始生命值。
- 初始装备。
- 初始金币。
- 基础战斗及交互能力。
- 最小必要的世界背景。
- 最小必要的开场引导。
- 四颗宝珠宏观目标。
- 初始世界状态。

可以保留一个固定引导 NPC 或最小开场事件。

开场应向玩家解释：

世界正面临危机，必须寻找火、水、风、土四颗元素宝珠，集齐后才能拯救世界。

但是不能预先告诉玩家：

- 每颗宝珠必然在哪个区域。
- 必须依次前往哪四个地牢。
- 必须击败哪些固定 Boss。
- 必须完成哪些固定任务。
- 必须按什么顺序收集。

当前药草委托属于已完成的开发诊断场景。

必须继续保留其历史复现能力，但不能未经审核就将其变成新正式游戏所有玩家必经的固定剧情。

新的初始引导应尽可能少预设未来冒险。

---

## 7. 四宝珠宏观主线目标

游戏最终目标统一为：

**Collect the four elemental orbs and save the world.**

固定的四颗宝珠：

- Fire Orb。
- Water Orb。
- Wind Orb。
- Earth Orb。

首先检查原始游戏中实际已有的宝珠系统。

确认：

- 是否具有独立 ID。
- 是否属于独立 ItemDefinition。
- 是否具有通用 orb prefab。
- 是否已有独立图标。
- 是否已经存在拾取效果。
- 是否已有宝珠计数。
- 是否已有通关触发。
- 是否存在与固定关卡绑定的逻辑。

优先复用已有实现。

四颗宝珠具有稳定、唯一的身份。

宝珠身份属于固定游戏规则。

但生成架构可以自主决定：

- 宝珠出现在哪个地区。
- 宝珠由谁持有。
- 宝珠通过什么方式获得。
- 获取宝珠需要哪些任务。
- 宝珠是否受到敌人守护。
- 是否需要 NPC 帮助。
- 是否需要解决某个地区的问题。
- 是否存在替代获取途径。
- 玩家收集顺序。
- 一个剧情链是否涉及多颗宝珠。
- 已有世界内容如何受到宝珠收集的影响。

禁止硬编码为四个固定章节：

Fire Level → Water Level → Wind Level → Earth Level。

不要让四宝珠目标退化为传统线性关卡流程。

---

## 8. 宝珠获取及权威状态

LLM 只能生成合法的宝珠获取机会。

例如：

- 在可达区域创建宝珠拾取物。
- 将宝珠设置为合法战斗掉落。
- 创建包含宝珠的宝箱。
- 通过合法 NPC 交互获得。
- 通过任务奖励获得。
- 通过现有声明式事件机制获得。

以上具体能力必须以真实 EngineCapabilities 为准。

未实现的交易、谜题或其他机制不能仅通过 Prompt 声称已经支持。

宝珠必须通过真实玩家行为及引擎支持的效果获得。

禁止生成架构：

- 直接修改玩家背包以伪造获得宝珠。
- 直接将未获得宝珠标记为已获得。
- 删除已经获得的宝珠历史。
- 重复计数同一颗宝珠。
- 将普通物品冒充主线宝珠。
- 直接写入胜利状态。
- 跳过游戏完成条件。

优先使用现有 WorldRegistry、玩家物品状态及历史记录表达宝珠进度。

避免建立第二套独立、可能与真实背包不一致的状态管理系统。

如果必须新增权威全局目标状态，需先说明原因并等待必要审核。

建议四颗主线宝珠不可通过普通玩法永久丢失、消耗或出售。

如果已有游戏机制无法保障这一点，提出最小修正方案。

---

## 9. 确定性通关机制

最终游戏结局为：

四颗不同元素宝珠全部通过合法玩家行为获得，世界得到拯救。

胜利条件由游戏引擎确定性判定。

LLM 可以生成结局叙事或剧情回顾，但不能通过文字宣布一个尚未真实发生的胜利。

优先复用已有 Victory Screen、结局 UI 或结局机制。

本次不额外增加固定最终 Boss、固定返回圣殿流程等未经研究人员批准的胜利前置条件。

必须验证：

- 0/4：不能通关。
- 1/4：不能通关。
- 2/4：不能通关。
- 3/4：不能通关。
- 4/4：满足通关条件。
- 重复获得同一宝珠不会增加唯一数量。
- 不同合法收集顺序都可以通关。
- 胜利不会重复触发。
- 新游戏重置后正确清空进度。
- 区域切换不丢失收集结果。
- 历史世界状态得到保留。

提供清晰的宝珠进度 UI。

应显示四颗宝珠各自状态及总收集进度。

不要将进度 UI 实现为固定顺序章节列表。

---

## 10. 全部后续游戏内容动态生成

从初始世界出发，正式游戏的后续内容必须由生成架构决定。

继续使用现有七领域内容契约：

- Regions。
- NPCs。
- Dialogues。
- Quests。
- Items。
- Encounters。
- World Events。

需要支持：

- 新区域创建。
- 新地图布局。
- 已有区域更新。
- 动态区域连接。
- 新 NPC。
- NPC 关系和行为。
- 新对话。
- 新任务。
- 任务依赖。
- 新物品。
- 物品获取路径。
- 战斗遭遇。
- 世界事件。
- 剧情推进。
- 宝珠获取机会。
- 已有内容增量演化。

不得引入另一个绕过研究架构的固定关卡生成系统。

LLM 输出声明式内容。

Godot 将声明式内容转换为实际地图、角色、交互对象和游戏机制。

不得允许模型直接返回可执行 GDScript 作为游戏内容。

不得使用预先写好的四个固定地牢模板替代动态生成。

已有通用 RegionBuilder 和 TileMap 构建机制可以继续复用。

---

## 11. 动态区域连接与持久世界

必须确保新的后续区域实际可访问，而不是仅存在于 JSON 中。

验证：

1. 初始区域能够连接动态创建的新区域。
2. 新区域能够连接另一个动态区域。
3. 玩家能够通过合法连接返回旧区域。
4. 区域转换使用真实引擎逻辑。
5. 出口引用正确。
6. 地图可行走区域正确。
7. 新区域不会把玩家困在不可离开的空间。
8. 已拾取物品不会因重新进入区域而恢复。
9. 已完成任务不会重新变成未完成。
10. 已击败敌人不会因场景重新加载而错误复活。
11. 已获得宝珠不会丢失。
12. 原始后续固定关卡未参与任何运行。

至少验证：

- 一个动态线性连接。
- 一个具有返回路径或分支的动态连接。

这些仅属于开发测试拓扑，不是正式游戏固定路线。

---

## 12. 持续玩家事件驱动生成

保持此前 Full WorldContext 的研究决策。

生成输入应包含：

- 当前完整世界状态。
- 最新真实 PlayerObservation。
- 相关游戏历史。
- 全局游戏目标。
- 当前宝珠进度。
- 已完成及活动任务。
- 当前区域及其他已有区域。
- 真实 EngineCapabilities。
- 公共契约语义。
- 实际执行预算。

生成架构应该自主决定：

- 是否需要更新。
- 哪些内容需要更新。
- 是否需要新区域。
- 是否需要新任务。
- 是否需要新的宝珠获取路径。
- 已有内容是否需要调整。
- 当前剧情如何继续发展。

不允许通过固定事件类型映射确定剧情。

例如，不允许硬编码：

- 完成任务必然生成下一个地图。
- 获得火之宝珠必然生成水之地牢。
- 与某个 NPC 对话必然触发指定剧情。
- 某个玩家行为必然调用某个 Agent。

可以设置统一、可记录的生成检查点机制，但检查点不应预先决定内容或 Agent 路由。

保留合法 no_update。

同时明确区分：

- no_update 且现有内容可以继续推进。
- no_update 但缺少实际推进路径。
- 候选生成失败。
- 候选验证拒绝。
- 玩家仍可继续其他探索。
- 玩家真正陷入停滞。
- 预算耗尽。
- 技术运行失败。

不得使用隐藏的预设剧情、自动发放宝珠或绕过验证等方式掩盖生成失败。

必须考虑多轮生成，而不是继续将正式游戏限制在 IMP-701 的单次检查点测试模式。

原有单次调用保护继续保留用于独立诊断，但不能作为完整冒险模式的永久限制。

---

## 13. 统一内容生成接口

新的游戏环境应支持三类内容来源，并继续为未来 Repair Mechanism 保留统一边界。

### 13.1 Human Control

人工提供符合正式契约的原始生成响应。

用途：

- 工程正向对照。
- 完整冒险验证。
- Supervisor 展示。
- 运行时缺陷定位。

### 13.2 Single-Agent Baseline

复用当前 G1。

单一 LLM 根据完整 WorldContext 生成 BaselineProposal。

不增加 Manager、Scheduler 或专业 Agent。

### 13.3 Multi-Agent Architecture

未来 IMP-801 实现。

由 LLM Manager、Rule-based Scheduler 和三个专业 Agent 协调生成候选内容。

本任务不提前实现它们。

所有架构必须共享：

- 相同初始世界。
- 相同宏观目标。
- 相同游戏能力。
- 相同公共契约。
- 相同 Shared Validator。
- 相同 unknown_policy。
- 相同历史状态保护。
- 相同 AtomicPatchApplier。
- 相同游戏运行时。
- 相同通关规则。

不得给 Human Control、Single-Agent 或未来 Multi-Agent 特殊的内容执行权限。

---

## 14. 公共目标上下文与 Prompt 版本管理

保留：

- PROMPT v1。
- PROMPT v1.1。
- PROMPT v1.2。
- 对应历史公共语义块。
- 原始渲染哈希。
- R1–R5 历史复现能力。

当前 v1.2 包含已经澄清的公共删除语义。

四宝珠目标应作为所有生成架构共同获得的客观游戏规则或目标上下文。

优先复用现有 WorldContext 或统一的环境配置。

如果必须新增游戏目标上下文版本：

- 与公共契约语义版本明确区分。
- 保留历史 Prompt。
- 记录实际配置。
- 记录渲染后的 Prompt 哈希。
- 确保 G1/G4 获得相同客观游戏信息。

不得只给未来 Multi-Agent 提供完整目标信息，而让 G1 缺少对应说明。

不得把人工完整冒险路线写入正式 Prompt。

不得针对 NCC-R2–R5 注入案例答案。

不得通过大量额外 Prompt 规则对 G1 进行新的专项优化。

当前 G1 默认 Prompt 与正式新游戏环境的显式 Prompt 选择必须分别记录，避免历史运行被意外改变。

---

## 15. 预算与持续上下文管理

当前旧环境中，PROMPT v1.2 的保守输入估算已经达到约39,060/40,000 tokens。

新的游戏世界可能随着动态区域、任务、NPC 和历史不断增长。

必须离线检查：

- 新初始世界输入大小。
- 完成第一次动态更新后的输入大小。
- 多个新区域后的输入大小。
- 四宝珠完整冒险过程中的输入大小。
- 当前保守估算方式。
- 实际供应商历史 token 用量。
- 输入预算。
- 输出预算。
- 单次及整局执行预算。
- 多轮调用成本。
- 最大历史长度。
- 状态传递方式。

不得未经研究人员批准：

- 截断必要世界状态。
- 移除对研究结果重要的历史信息。
- 增加真实调用预算。
- 改变此前 Full WorldContext 研究设计。

如果完整冒险超过现有预算，应提出明确的预算及上下文管理方案，说明对研究公平性的影响。

不得隐瞒预算问题。

本任务不调用真实 LLM API。

---

## 16. 人工输出对照实验

本任务必须完成此前研究人员要求的 Human-authored Output Control Experiment。

实验分为两个部分。

### Experiment A：旧环境下的失败根因对照

保持此前 IMP-701 药草委托环境。

#### A1 — Archived Original Model Output

使用第五轮真实 DeepSeek Pro + PROMPT v1.2 的原始 model_call.raw_text。

不得修改。

通过接近真实 Provider 的响应注入边界，进入正式 Single-Agent 响应处理流程。

验证：

- 原始输出。
- Strict JSON Parsing。
- BaselineProposal。
- B0。
- Shared Validator。
- Functional Validation。
- REJECTED_KEEP_S1。
- 权威 S1 保留。

目标是复现 R5 的实际失败。

#### A2 — Human-corrected Model Output

复用 R5 的人工修正内容。

尽可能保留原始模型生成的剧情和任务。

修复：

- item_key 缺少获取路径。
- 重复非堆叠 item_gen_charm 奖励。
- 其他已确认的必要问题。

完整记录人工修改差异。

通过与 A1 相同的生产处理链路。

验证：

- 候选结构合法。
- 功能验证通过。
- 实际 S2。
- 新对话。
- 新任务。
- 玩家实际获得物品。
- 玩家实际完成任务。
- 原有历史状态保留。

不得将 A2 描述为未经人工修正的真实 LLM 成功。

### Experiment B：新四宝珠环境完整工程可行性对照

#### B1 — Human-authored Full Adventure

在新的正式游戏环境中，人工编写一条完整可通关的动态冒险。

该冒险内容仅属于测试 fixture。

禁止将其直接预加载到初始世界或写入正式游戏固定剧情。

人工内容应作为原始 BaselineProposal JSON，在多个实际玩家检查点依次返回。

完整验证：

1. 玩家从唯一固定初始关卡开始。
2. 首次人工生成响应创建后续内容。
3. 新区域经过正式 Validator 和 Applier 提交。
4. 玩家实际进入新区域。
5. 玩家实际与生成 NPC、任务、事件或战斗交互。
6. 玩家实际完成游戏目标相关行为。
7. 世界产生新的权威状态。
8. 后续人工生成响应基于最新状态继续生成内容。
9. 玩家通过合法实际行为取得四颗不同宝珠。
10. 原有任务与区域历史正确保留。
11. 游戏引擎根据真实收集进度触发胜利。

至少需要：

- 多次成功增量更新。
- 两个以上动态生成区域。
- 实际区域切换。
- 实际任务推进。
- 实际 NPC 对话。
- 实际物品获取。
- 四颗宝珠合法获得。
- 实际通关。

建议在现有能力允许的范围内使用不同的宝珠获取方式。

不强制为每颗宝珠新增一种复杂游戏机制。

### 实验结论边界

Experiment A 用于比较原始模型输出与人工最小修正输出，定位失败根因。

Experiment B 用于证明新的完整游戏环境能够支持动态生成冒险。

二者不能被混合描述为相同 S1 下的严格模型比较。

Human Control 不是正式 RQ1/RQ2 的模型性能基线。

---

## 17. 人工响应注入位置

这是工程对照实验最重要的要求之一。

人工内容必须尽可能在真实模型响应进入系统的边界注入。

不能：

- 直接修改权威 WorldRegistry。
- 直接加载构造好的 S2。
- 直接调用 AtomicPatchApplier 跳过正式生成响应链路。
- 为人工内容关闭 Validator。
- 为人工模式使用不同的状态保护。
- 为人工模式修改 unknown_policy。
- 为人工模式开放额外游戏机制。
- 在响应中偷偷完成尚未发生的玩家行为。

必须经过：

Raw JSON Response  
→ Strict JSON Parser  
→ BaselineProposal  
→ ContentUpdateBundle/B0  
→ Shared Validator  
→ HTTP Response  
→ CAS  
→ Staging  
→ Atomic Commit  
→ Authoritative S2  
→ Real Player Interaction。

可以复用已有 Mock Provider，或建立隔离的 test-only replay provider。

人工多轮输出必须绑定真实检查点及实际合法基础状态。

如果玩家实际行为与人工 fixture 的预期状态不一致，应报告 mismatch。

不得自动修正玩家状态或跳到预设剧情。

保留原始响应与人工修改记录。

所有输出来源必须明确标记：

- ARCHIVED_MODEL_OUTPUT。
- HUMAN_CORRECTED_MODEL_OUTPUT。
- HUMAN_AUTHORED_CONTROL。
- REAL_MODEL_OUTPUT。

---

## 18. Single-Agent 与 Multi-Agent 公平比较基础

本次游戏环境调整的主要目的之一，是为正式 RQ1 比较提供更适合的统一游戏载体。

未来必须区分两类实验。

### 18.1 单次生成受控实验

复用此前 Task 3.9 的冻结 S1 实验。

在相同的：

- WorldContext。
- PlayerObservation。
- 初始目标。
- EngineCapabilities。
- 生成契约。
- Shared Validator。
- 模型政策。
- 预算政策。

下比较 Single-Agent 与依赖感知 Multi-Agent。

主要测量：

- 内容更新有效性。
- 依赖识别能力。
- 世界状态一致性。
- 功能可达性。
- 生成延迟。
- 调用次数。
- Token。
- 计算成本。
- 最终提交结果。

原有 natural-resource comparison 和 compute-matched comparison 均保留。

### 18.2 完整冒险系统实验

所有玩家从相同固定初始世界出发，并使用相同四宝珠最终目标。

比较：

- 收集宝珠数量。
- 是否通关。
- 实际通关时间。
- 生成次数。
- 更新成功率。
- 世界一致性。
- 功能可玩性。
- 实际任务完成率。
- 剧情连贯性。
- 内容多样性。
- 玩家自主性。
- 游戏停滞。
- 生成失败。
- 总模型成本。

需要承认：

随着动态冒险推进，不同架构的实际世界状态会逐渐分化。

完整冒险实验不能代替冻结 S1 的受控架构实验。

不能直接将通关差异全部归因于依赖感知协调。

本次不修改原有 RQ1/RQ2 方法，不选择正式模型。

DEC-U10 保持 Open。

---

## 19. 功能验证及已知研究局限

继续保留：

unknown_policy=reject。

不得为了人工通关演示而放宽验证器。

重点关注此前 IMP-701 的实际发现。

### U-19

历史状态保护范围及其对不同架构的公平性。

### U-20

删除语义已澄清，状态为 Unit-tested，真实模型稳定遵守能力尚未证明。

### U-21

Functional Validator 诊断文案可能错误暗示已完成前置任务尚未满足。

### U-22

与当前目标无关的未建模机制可能影响功能不确定性判断。

### 非堆叠奖励问题

R5 中玩家已经拥有非堆叠 item_gen_charm，重复奖励可能导致实际任务提交失败。

核查该问题是否已作为独立功能验证覆盖缺口登记。

如果尚未登记，应增加适当问题记录，使用当前实际问题编号，不覆盖已有编号。

必须区分：

- Structural Validity。
- Referential Integrity。
- World-state Consistency。
- Symbolic Feasibility。
- Runtime Executability。
- Functional Playability。
- Semantic Consistency。
- Terminal Objective Completion。

不能将它们全部简化为 overall_valid。

必须保留：

- FOUND。
- PROVEN_INFEASIBLE。
- UNKNOWN_INCONCLUSIVE。

等功能结果的独立统计。

UNKNOWN 不等于已经证明不可玩。

FOUND 不等于真实引擎一定可玩。

四宝珠目标允许未来内容逐步生成。

不要要求所有未获得宝珠在每次增量更新时都已经存在完整获取路线。

需要区别：

- 当前发布的必要任务是否可完成。
- 当前世界是否仍可推进。
- 未来宏观目标是否尚未生成完整路径。

如需新增全局目标进展验证逻辑，应先审计已有能力并提交最小设计方案，避免未经批准改变 Shared Validator 的研究语义。

---

## 20. 玩家体验及问卷研究准备

四宝珠目标是为了建立共同游戏终点，提高后续真人研究的可比性。

但不能将相同终点误认为所有体验条件完全相同。

新的游戏需要记录：

- 玩家是否通关。
- 实际收集宝珠数量。
- 收集顺序。
- 实际试玩时间。
- 访问区域。
- 完成任务。
- 未完成任务。
- 实际玩家选择。
- 内容更新次数。
- 玩家等待生成时间。
- 游戏生成失败。
- Validator 拒绝。
- 功能验证未知情况。
- 玩家停滞。
- 技术失败。
- 最终退出原因。

未来问卷可以围绕：

- Narrative Coherence。
- Player Agency。
- World Consistency。
- Functional Playability。
- Goal Clarity。
- Adaptivity。
- Immersion。
- Overall Experience。

本次仅建立研究所需可观测性及初步实验准备。

不正式开展真人问卷实验。

不擅自招募参与者。

不擅自修改已提交或已批准的研究伦理文件。

如新的完整冒险目标、试玩时长或实验流程超出此前伦理审批范围，应登记需要研究人员核查的事项。

暂以20–30分钟作为待 Pilot 检验的完整冒险设计目标，不是硬编码要求。

不能只允许成功通关的玩家填写问卷。

无法通关及停滞本身属于研究结果。

---

## 21. 研究证据与运行日志

每次动态更新记录：

- Run ID。
- Environment Version。
- Generation Source。
- Architecture ID。
- Prompt Version。
- 目标上下文版本。
- Checkpoint ID。
- PlayerObservation。
- S0。
- S1。
- Raw Response。
- BaselineProposal。
- B0。
- ValidationReport。
- ConflictRecord。
- Functional Status。
- Semantic Status。
- 是否实际调用 Applier。
- 提交结果。
- S2。
- S2 哈希。
- 玩家后续交互。
- 游戏进度。
- 宝珠收集状态。
- 区域切换记录。
- 任务完成记录。
- 实际失败原因。
- 生成、验证及提交延迟。
- 预算消耗。

对于人工输出实验，明确区分：

- 人工编写。
- 历史模型输出回放。
- 人工修正模型输出。
- 真实模型响应。

不能将人工编写的零 API 成本与真实 LLM 的成本直接比较，得出模型效率结论。

---

## 22. 分阶段实施计划

### Gate A — Repository Audit, Decision Synchronisation and Architecture Delta

本阶段首先执行。

完成：

1. 仓库现状核查。
2. 原始关卡及依赖分析。
3. 原始宝珠机制分析。
4. 原始胜利逻辑分析。
5. 当前动态地图能力分析。
6. 当前区域连接能力分析。
7. 当前七领域契约能力分析。
8. 当前多轮内容更新能力分析。
9. 当前功能验证局限分析。
10. 当前预算分析。
11. 新旧游戏设计差异矩阵。
12. 文档清单。
13. 最新研究决策登记。
14. 更新当前任务路线。
15. 更新 IMP-702 的正式任务状态。
16. 提出文件级实施计划。
17. 提出回归及验收计划。

在本阶段可以更新记录最新已确认决策的维护文档。

不得提前宣称新功能已经实现。

涉及重大契约、核心验证政策、研究方法或新游戏机制决策时，完成审计后暂停，等待研究人员审核。

### Gate B — Initial World Isolation

移除正式运行路径中的原始后续固定关卡。

建立新的最小固定初始世界。

完成初始世界及历史环境隔离验证。

### Gate C — Global Objective and Deterministic Ending

实现或复用：

- 四宝珠唯一身份。
- 权威目标进度。
- 宝珠合法获取。
- UI。
- 胜利规则。
- reset。

完成确定性测试。

### Gate D — Dynamic World and Continuous Generation

完成：

- 后续动态区域。
- 真实区域连接。
- 多轮增量更新。
- 持久世界。
- 生成检查点。
- 公共目标上下文。
- 连续游戏状态。

验证新世界不依赖旧固定关卡。

### Gate E — Human Output Control

完成：

- 旧环境原始 R5 回放。
- 旧环境人工修正 R5。
- 新环境人工完整四宝珠冒险。

所有内容经过正式响应处理链路。

### Gate F — Automated Runtime Tests and Human Playable Entry

完成真实 Godot 自动化验证。

提供可视化游戏启动入口。

研究人员必须可以通过实际游戏操作，从初始圣殿开始，经历动态生成内容并收集全部四颗宝珠。

### Gate G — Final Audit and Documentation Synchronisation

完成：

- 完整验收矩阵。
- 全部测试结果。
- 新旧环境差异说明。
- 实际代码变更。
- 全部问题状态。
- 历史证据保护核验。
- 文档最终一致性检查。
- Supervisor 汇报材料。
- IMP-801 readiness。

不能将研究人员尚未执行的人工试玩标记为 PASS。

---

## 23. 测试要求

保留已有 Python 和 Godot 测试。

不得为了使新功能通过而删除旧测试。

如果历史测试失败，需要区分：

- 合法的新环境预期变更。
- 旧功能回归。
- 测试环境混用。
- 数据契约兼容问题。
- 测试断言错误。
- 真实运行时缺陷。

优先将旧环境与新环境隔离，而不是覆盖历史 fixture。

新增测试至少涵盖：

### Initial World

- 只有一个正式初始区域。
- 旧关卡不可访问。
- 无旧关卡自动加载。
- 无失效出口。
- 初始状态可复现。

### Orb Objective

- 四颗宝珠唯一身份。
- 真实获得。
- 重复计数保护。
- 不同合法收集顺序。
- 进度准确。
- 提前胜利禁止。
- 真实胜利。
- reset。
- 历史保护。

### Dynamic Regions

- 创建区域。
- 创建可行走地图。
- 区域连接。
- 实际进入。
- 实际返回。
- 持久状态。
- 失效连接处理。

### Generation Pipeline

- 人工原始 JSON。
- 正式 BaselineProposal。
- Shared Validator。
- CAS。
- Staging。
- Atomic Commit。
- 哈希一致。
- 非法候选拒绝。
- 失败后权威状态保留。
- 连续多轮更新。

### Full Adventure

- 初始世界开始。
- 多轮动态生成。
- 多个动态区域。
- 实际玩家行为。
- 真实获取四颗宝珠。
- 4/4 通关。
- 全部过程中没有使用旧固定关卡。

### Research Documentation

- 历史 Prompt 可复现。
- 历史审计哈希未变。
- 历史 Handoff 前缀未变。
- 问题清单 JSON/Markdown 同步。
- 当前任务路线与当前文档状态一致。
- 新决策没有被旧计划静默覆盖。

完整区分：

- Unit-tested。
- Integration-tested。
- Automated Godot runtime verification。
- Human manual verification。
- Not executed。

---

## 24. 最终验收标准

至少包括以下验收项。

AC-01：正式游戏仅保留当前初始关卡。

AC-02：原始后续固定关卡不再属于正式可玩世界。

AC-03：历史游戏环境和原始研究证据得到保留。

AC-04：通用美术资源和基础游戏机制继续正常使用。

AC-05：初始世界能够稳定复现。

AC-06：四颗宝珠具有固定唯一身份。

AC-07：宝珠进度来自权威状态。

AC-08：生成架构不能直接伪造宝珠收集结果。

AC-09：收集顺序不被硬编码。

AC-10：宝珠获取位置和获取方式不被提前写死。

AC-11：后续地区通过正式动态更新机制创建。

AC-12：玩家能够实际进入动态生成地区。

AC-13：区域连接及返回正常。

AC-14：世界历史具有持久性。

AC-15：动态 NPC、对话、任务、物品、事件等可以实际运行。

AC-16：连续多轮内容生成和提交正常。

AC-17：非法候选不会污染世界。

AC-18：重复宝珠不会增加唯一收集数量。

AC-19：未集齐四颗宝珠不能通关。

AC-20：实际集齐四颗宝珠后由引擎触发胜利。

AC-21：Human Control 使用正式生成响应处理链路。

AC-22：Human Control 不绕过 Validator。

AC-23：旧 R5 原始输出失败可以复现。

AC-24：人工修正的 R5 能够形成实际 S2 及玩家交互。

AC-25：新环境人工完整冒险能够实际通关。

AC-26：人工完整冒险未使用预加载固定剧情。

AC-27：所有生成架构共享统一游戏规则。

AC-28：历史 Prompt 保持可复现。

AC-29：R1–R5 原始证据完整保留。

AC-30：NCC 样本分类正确保留。

AC-31：全部未关闭 U/MI 问题保留。

AC-32：Python 和 Godot 回归测试完成。

AC-33：实际人工试玩入口已经提供。

AC-34：研究人员可以在零真实 API 条件下试玩。

AC-35：研究文档全面同步最新决策。

AC-36：历史文档未被无记录覆盖。

AC-37：实验设计明确区分冻结 S1 比较与完整冒险评价。

AC-38：Human Control 未被错误视为正式架构性能基线。

AC-39：未进行未经批准的契约或验证政策变更。

AC-40：IMP-701 的历史 PARTIAL 结论未被错误改写。

AC-41：当前真实模型成功证据和人工成功证据得到明确区分。

AC-42：IMP-801 准备状态得到实际评估。

每项验收必须有：

- PASS。
- PARTIAL。
- FAIL。
- NOT EXECUTED。
- NOT APPLICABLE。

及对应实际证据路径。

---

## 25. 所有记录类文档的全面更新

本次任务必须更新所有与当前研究设计、开发状态、系统架构和实验计划相关的维护文档。

这不是可选要求。

### 25.1 统一最新决策源

建立或复用仓库已有的研究决策管理机制。

如果现有 Decision Register 足以表达新决策，应直接扩展。

如果没有适当的统一决策记录，可以新增：

fyp/docs/research_decision_register.json

以及对应 Markdown 视图。

具体文件名遵循当前仓库约定。

至少记录：

- Decision ID。
- Decision Date。
- Decision Title。
- Previous Decision。
- Current Decision。
- Rationale。
- Impacted Components。
- Impacted Documents。
- Implementation Status。
- Evidence。
- Supersedes。
- Requires Further Review。

不要复用或覆盖已有 Decision ID。

最新必须登记的决策包括：

#### Decision A — Fixed Initial World

正式游戏仅保留当前序章圣殿。

#### Decision B — Original Level Removal

原始后续固定关卡从正式游戏运行环境移除，但历史复现及可复用资源保留。

#### Decision C — Fixed Terminal Objective

收集火、水、风、土四颗宝珠，拯救世界。

#### Decision D — Dynamic Intermediate Adventure

所有后续地图、任务、NPC、剧情及获取路线由生成架构动态决定。

#### Decision E — Non-linear Orb Acquisition

不固定宝珠收集顺序、位置和获取方式。

#### Decision F — Deterministic Victory

由权威游戏状态及引擎判定通关，不由 LLM 文本决定。

#### Decision G — Human Output Control

使用人工原始响应经过相同生产链路验证完整冒险可行性。

#### Decision H — Common Experimental Environment

G1、未来 G4 和 Repair Mechanism 共用相同游戏环境、目标和验证政策。

#### Decision I — Evaluation Extension

保留冻结 S1 实验，并增加完整四宝珠冒险系统评价。

#### Decision J — IMP-701 Final Status

PARTIAL — Accepted for progression。

停止此前单智能体专项优化。

保留五轮真实结果、人工诊断和四份 NCC。

#### Decision K — IMP-702 Introduction

新增游戏环境准备任务，先于 IMP-801。

#### Decision L — Questionnaire and Participant Evaluation

使用共同最终目标提高真人游戏体验比较的可解释性。

保留未通关玩家及失败结果。

#### Decision M — Research Scope Preservation

RQ1、RQ2 和此前正式协调/修复设计不变。

#### Decision N — Historical Evidence Protection

此前实验、Prompt、架构版本及决策历史不可覆盖。

所有记录必须明确区分：

- 已批准设计。
- 已开始实施。
- 已实现。
- 已通过自动化验证。
- 已通过人工验证。
- 尚未决定。
- 已被替代的历史设计。

### 25.2 FYP_Complete_Handoff.md

必须更新。

继续严格采用 EOF append-only。

追加内容至少包含：

1. IMP-701 最终五轮真实测试总结。
2. R4/R5 人工反事实诊断。
3. U-20/U-21/U-22 当前状态。
4. 重复非堆叠奖励发现。
5. 停止进一步单智能体真实测试的决定。
6. 人工输出对照研究动机。
7. 新游戏设计决策。
8. 原始后续关卡移除决策。
9. 四宝珠统一终点。
10. 非线性动态冒险。
11. 权威胜利条件。
12. Single-Agent/Multi-Agent 公平对照环境。
13. 问卷及完整冒险评价扩展。
14. 新增 IMP-702。
15. 最新完整开发路线。
16. 本轮实际代码状态。
17. 本轮实际测试状态。
18. 未关闭风险。
19. 需要研究人员审核事项。
20. 后续 IMP-801 接入约束。

追加前后核验历史前缀：

- 字节长度。
- SHA-256。
- 逐字节一致性。

不得修改此前任何历史段落。

### 25.3 Task 3.2–3.6 相关游戏设计文档

同步：

- 固定初始世界。
- 最小开场。
- 四宝珠宏观主线。
- 动态地图。
- 动态区域连接。
- 玩家驱动生成。
- 全局目标进度。
- 胜利规则。
- 非固定收集顺序。
- 动态内容范围。

如果原文档属于冻结版本，不直接覆盖。

新增 Design Addendum 或 Revision，并在当前文档索引中标明最新有效版本。

### 25.4 Task 3.7 — RQ1 Coordination Design

保持核心机制不变：

- LLM Manager。
- 显式依赖图与语义推理。
- 动态 Task DAG。
- 三个专业 Agent。
- Rule-based Scheduler。
- 并行执行。
- 共享状态。
- 最多一次受控重新规划。

只同步新实验环境约束：

- 完整世界状态包含全局目标。
- Manager 可判断剩余宝珠及实际推进需求。
- 不预定义宝珠对应 Agent。
- 不硬编码固定章节路由。
- 新地区和宝珠获取依赖可以成为实际协调对象。

不得提前实现 IMP-801。

### 25.5 Task 3.8 — RQ2 Repair Design

保持核心修复方法不变。

增加或同步：

- 宝珠相关内容依赖。
- 全局目标进展与历史保护。
- 完整冒险中有效内容保留。
- 已生成区域、NPC、任务和剧情的保留价值。
- R2–R5 development/diagnostic 样本。
- U-21 诊断准确性问题。
- U-22 未建模机制相关性问题。
- Symbolic Feasibility 与 Runtime Executability 的区别。

不得修改已经冻结的研究算法设计，除非存在正式研究者决策。

### 25.6 Task 3.9 — Experiment Design

保留原有受控实验。

明确增加完整冒险评价层。

更新：

- 新统一实验环境。
- 固定终点。
- 宝珠收集数量。
- 通关情况。
- 游戏停滞。
- 未完成会话。
- 实际任务完成。
- 玩家体验指标。
- 试玩时间记录。
- 生成成本。
- 问卷研究控制条件。
- Human Control 的工程定位。
- 冻结 S1 与完整冒险实验区别。
- 不同架构后续世界状态分化问题。

保留原有自然资源和匹配资源比较。

不擅自修改正式样本量、参与者人数、统计方法或伦理范围。

将需要重新审核的实验参数明确列为待决策。

### 25.7 Task 3.10 — Unified Architecture

保留原始 v1.2.0 冻结架构及历史文件。

通过 Architecture Delta 或正式增量版本表达：

- 统一实验游戏环境。
- 最小固定初始世界。
- 全局目标上下文。
- 权威收集进度。
- 确定性胜利机制。
- 多轮生成生命周期。
- Human Control 注入边界。
- 原始关卡隔离。
- 统一 G1/G4 接口。
- 完整冒险评价。
- 新的预算风险。

不得将环境变化错误描述为整个五层研究架构被替换。

不得擅自提升生产契约版本。

### 25.8 Implementation Roadmap

将 IMP-702 正式加入当前路线。

更新为：

- IMP-400：保持历史状态。
- IMP-601：保持历史状态。
- IMP-401：保持历史状态。
- IMP-602：保持历史状态。
- IMP-501：保持历史状态及未关闭验收项。
- IMP-701：PARTIAL — Accepted。
- IMP-702：当前任务。
- IMP-801：待 IMP-702 完成后实施。
- IMP-802：RQ1 集成。
- IMP-901：RQ2 修复。
- IMP-902：RQ2 集成。
- IMP-1001：实验运行器。
- IMP-1002：Pilot 与正式实验。
- 后续论文、演示及交付任务。

以仓库实际正式任务编号为准，不覆盖已有正式编号。

如果 IMP-702 已被其他任务使用，保留原任务并提出不冲突的编号。

不要随意更改以前任务的 PASS/PARTIAL 状态。

### 25.9 Development Issue Register

更新：

- development_issue_register.json。
- development_issue_register.md。

保留所有历史 U/MI/DEC 问题。

核查 U-01 至 U-22 及实际新增问题。

保持：

- U-15。
- U-16。
- U-18。
- U-19。
- U-20。
- U-21。
- U-22。
- DEC-U10。

及其他全部未关闭事项。

根据实际审计新增：

- 原始关卡隔离风险。
- 目标状态表达风险。
- 宝珠历史保护风险。
- 多轮生成预算风险。
- 动态区域连接缺口。
- 完整冒险功能模型覆盖问题。
- 重复非堆叠奖励覆盖问题。
- 完整冒险验证缺口。
- 伦理范围待确认事项。

只有真实存在的问题才登记。

不能为了满足清单虚构问题。

JSON 保持权威，Markdown 通过既有工具生成。

执行现有同步检查。

### 25.10 README、开发指南和试玩指南

更新当前 README 和所有现行开发入口说明。

确保描述：

- 新正式游戏目标。
- 正式游戏启动方式。
- 历史药草诊断入口。
- Human Control 入口。
- 正式 Single-Agent 入口。
- 将来的 Multi-Agent 接入边界。
- 所需环境。
- 零真实调用人工试玩方式。
- 当前限制。
- 当前真实模型尚未通过原始闭环的事实。
- 当前开发状态。
- 下一步任务。

不要让新的 README 继续声称正式游戏需要游玩原始固定后续关卡。

保留历史启动命令的适用范围。

### 25.11 Proposal、伦理与已提交研究材料

对于已经提交给学校、Supervisor 或伦理审查的正式文件：

不得静默重写已提交版本。

如本次游戏环境调整需要补充说明，建立：

- Research Design Change Summary。
- Supervisor Review Notes。
- Ethics Impact Assessment。

明确：

- 哪些变化属于游戏载体细化。
- 哪些变化可能影响实验流程。
- 是否涉及研究目标变化。
- 是否需要 Supervisor 确认。
- 是否需要伦理审批补充。

本次不擅自提交新文件或修改已经正式提交的材料。

### 25.12 文档一致性审计

最后建立：

Documentation Synchronisation Report。

记录每一份相关文档：

| Document | Previous Status | Current Status | Updated Sections | Decision References | Evidence |
|---|---|---|---|---|---|

对于不更新的相关文档，也必须说明原因。

例如：

- Historical frozen artifact。
- Immutable experiment evidence。
- Already consistent。
- Submitted version — preserved。
- Superseded by explicit addendum。

需要搜索潜在冲突描述，例如：

- 正式游戏仍包含原始全部关卡。
- 后续固定地牢仍然存在。
- 四宝珠具有固定顺序。
- 原始药草任务是唯一固定正式主线。
- IMP-801 已经开始。
- IMP-701 已完整 PASS。
- 人工候选被描述为真实 LLM 成功。
- UNKNOWN 被描述为确定不可玩。
- Human Control 被描述为正式模型基线。
- 正式模型已经选定。
- 已经完成真人实验。
- 已实现尚未实现的多智能体或修复机制。

历史文档中的旧表述允许保留，但当前文档必须有清晰的版本、时间和 superseded 标识。

不得用无记录覆盖的方式消除历史矛盾。

---

## 26. 最终交付文档

建议新增或复用现有文档结构：

fyp/docs/phase7/IMP-702_Coding_Agent_Prompt.md

fyp/docs/phase7/IMP-702_Implementation_Report.md

fyp/docs/phase7/IMP-702_Game_Environment_Specification.md

fyp/docs/phase7/IMP-702_Architecture_Delta.md

fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md

fyp/docs/phase7/IMP-702_Acceptance_Matrix.md

fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md

fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md

fyp/docs/phase7/IMP-702_Documentation_Synchronisation_Report.md

fyp/docs/phase7/IMP-702_Research_Design_Change_Summary.md

文件名可根据实际仓库约定调整。

如果现有文档足以承载内容，可以合并，不需要为了满足文件数量重复维护相同信息。

建议证据目录：

fyp/results/phase7/imp702/

包含：

- audit/
- design-delta/
- initial-world/
- legacy-isolation/
- orb-objective/
- dynamic-regions/
- continuous-generation/
- human-control-legacy/
- human-control-full-adventure/
- runtime-tests/
- regression/
- acceptance/
- documentation-sync/
- supervisor-demo/

以实际实现为准。

---

## 27. 人工试玩入口与运行方式

最终必须提供研究人员可执行的准确启动命令。

要求：

- macOS。
- Godot 4.3。
- 现有 Python 虚拟环境。
- 独立后端端口。
- 无需 API Key。
- 零真实 API 调用。
- 独立运行证据目录。
- 可安全重置。
- 可重复人工试玩。
- 不覆盖 R1–R5 历史证据。

研究人员应能选择：

1. 旧 R5 原始输出回放模式。
2. 旧 R5 人工修正模式。
3. 新四宝珠 Human Control 完整冒险模式。

正式真实模型模式可以保留接入能力，但本轮不授权实际发送模型请求。

提供：

- 后端启动命令。
- Godot 启动命令。
- 场景路径。
- 实际配置。
- 控制按键。
- 角色位置。
- 生成触发方式。
- 任务推进方式。
- 宝珠获取方式。
- 最终通关操作。
- 日志位置。
- 停止和重置方式。

不允许提供尚未创建的启动脚本或不存在的场景路径。

---

## 28. Supervisor 汇报材料

准备一份适合向 Bryan 汇报的英文技术总结。

必须基于实际结果撰写。

主要内容：

### Research Environment

新的实验游戏采用：

A fixed initial world and a fixed terminal objective, with dynamically generated intermediate adventure content.

### Single-Agent Findings

- 单智能体能够生成非空动态内容。
- 此前候选因不同约束问题被拒绝。
- 未出现未经人工修正的真实候选完整提交成功。
- 不能将所有失败简单归因于模型。
- Functional Validator 存在已知局限。

### Controlled Runtime Evidence

根据实际测试说明：

- 原始 R5 输出能否复现失败。
- 人工修正内容能否通过相同链路。
- 新四宝珠环境能否通过人工合法增量响应完成完整冒险。
- 是否真正创建并访问了动态区域。
- 是否真实获得四颗宝珠。
- 是否触发了实际结局。

### Research Implications

说明人工正向对照可以验证部分运行架构能力，但不能证明所有动态内容都可以正确运行。

如果人工完整冒险通过，可以支持以下有限结论：

The runtime architecture can execute valid incremental game-content updates and support a complete goal-oriented adventure under the tested conditions.

同时保留：

The current single-agent generation process has not yet reliably produced valid and playable updates without human intervention.

不得声称：

- 所有问题都是 LLM 的问题。
- 底层架构绝对没有缺陷。
- Multi-Agent 已经证明更优。
- 已完成正式 RQ1/RQ2 实验。
- 人工对照等于真实模型生成成功。

提供简洁的展示顺序和录屏指南。

建议展示：

1. 初始世界只有序章圣殿。
2. 四宝珠初始进度0/4。
3. 人工响应触发后动态创建新内容。
4. 玩家实际进入新地区。
5. 实际完成任务及获得宝珠。
6. 多次动态更新。
7. 最终4/4。
8. 确定性通关。
9. 与原始模型拒绝结果的对照。
10. 当前研究局限及后续 IMP-801 方向。

---

## 29. 全部禁止事项

本任务禁止：

- 擅自调用真实 LLM API。
- 擅自增加真实调用预算。
- 重新开展无限次 Single-Agent 试错。
- 提前实现 IMP-801。
- 提前实现 RQ2。
- 针对个别历史失败样本不断调优 G1。
- 放宽 Shared Validator。
- 将 unknown_policy 改为 accept。
- 增加隐藏自动修复。
- 增加隐藏自动重试。
- 使用固定剧情兜底掩盖失败。
- 直接给予玩家宝珠以伪造通关。
- 直接写入胜利状态。
- 跳过正式响应处理。
- 跳过 CAS 或原子提交。
- 将人工响应预加载为正式完整世界。
- 为不同架构提供不同客观游戏规则。
- 覆盖历史 Prompt。
- 修改 R1–R5 原始证据。
- 删除 NCC。
- 错误标记 Gold Standard。
- 将人工诊断计入正式 RQ2 修复结果。
- 将开发样本当作独立 held-out。
- 擅自选择正式模型。
- 擅自修改已提交学校的正式文档。
- 擅自开展参与者研究。
- 伪造测试结果。
- 擅自 git add、commit 或 push。

---

## 30. 第一阶段返回要求

收到本任务后，先执行 Gate A。

第一阶段需要返回：

1. 实际仓库状态。
2. 当前代码架构。
3. 全部原始关卡及其依赖关系。
4. 当前初始世界实际内容。
5. 原始宝珠及胜利机制。
6. 动态地图与区域连接能力。
7. 多轮动态更新能力。
8. 新游戏是否需要契约扩展。
9. 新游戏是否需要核心 Validator 修改。
10. 现有组件复用矩阵。
11. 最小必要代码修改范围。
12. 新旧环境隔离方案。
13. 人工响应注入方案。
14. 完整四宝珠冒险验证方案。
15. 正式 G1/G4 统一环境方案。
16. 当前预算风险。
17. 全部相关记录类文档清单。
18. 本轮已经同步的最新研究决策。
19. 尚需等待实际实现结果才能更新的文档。
20. 当前完整开发路线。
21. 新增及已有问题状态。
22. Gate B–G 的实施计划。
23. 需要研究人员审核的重大设计决策。

第一阶段可以完成所有已经确认的最新决策登记、任务路线更新和历史记录追加。

但不能提前记录尚未实现的功能为已完成。

如果存在重大契约、Validator 或架构变更，完成 Gate A 后暂停等待审核。

如果只是复用现有组件的普通工程实现，不需要为每一个低风险文件修改重新询问研究人员，但必须按照 Gates 记录实施结果。

---

## 31. 最终任务完成标准

本任务不是以生成大量代码或文档作为完成标准。

真正目标是：

研究人员可以启动一个只有固定序章圣殿的游戏，通过人工编写的合法生成响应，使用正式动态内容生成链路不断创建新的地图、NPC、剧情、任务及宝珠获取机会。

玩家通过真实游戏行为，最终集齐火、水、风、土四颗宝珠并拯救世界。

所有后续正式冒险均不依赖原始固定关卡。

整个游戏环境可以继续被 Single-Agent 和未来 Multi-Agent 共同使用。

同时，仓库内所有当前维护的研究记录、架构文档、实验计划、开发路线及交接文档，都必须准确反映这一最新设计。

历史证据及冻结研究版本完整保留。

最终返回：

- IMP-702 实际完成状态。
- 代码修改清单。
- 复用组件清单。
- 删除或隔离的原始关卡清单。
- 四宝珠目标实现说明。
- 全部自动化测试结果。
- 真实 Godot 运行证据。
- 人工试玩入口。
- 人工输出对照结果。
- 完整冒险结果。
- 当前实际阻塞项。
- 未关闭研究风险。
- 文档同步矩阵。
- 历史证据保护校验。
- 最新开发路线。
- IMP-801 readiness。
- 可用于 Bryan 汇报的英文总结。

未经人工试玩确认的验收项继续保留 PARTIAL 或 NOT EXECUTED。

不要为了结束任务而虚构 PASS。

本次任务的最终目的，是在不推翻此前研究架构的前提下，建立一个真正具有明确目标、能够持续动态演化、可以完整通关，并适用于 Single-Agent 与 Dependency-aware Multi-Agent 公平对照研究的实验游戏环境。
