# IMP-702 First Real Single-Agent Victory Report（首次真实 Single-Agent 通关证据审查）

日期：2026-12-05。会话：`real-20261205T120925Z`。决策：RD-022。问题：U-36（Closed）、U-37、U-38、U-39。

本轮为离线证据审查：未调用真实 API，未重跑，未修改原始模型输出或游戏运行证据，未修改 Prompt、Validator、CAS 或游戏逻辑。IMP-801 未开始，RQ2 未开展，未选择正式模型，未 commit、push 或暂存。IMP-701 保持 PARTIAL — Accepted for progression to IMP-801；DEC-U10 Open。

原始运行目录（只读）：`fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/`（下称 RUN）。
审查产物目录：`fyp/results/phase7/imp702/first-real-victory-review/`（下称 REVIEW），由两个只读工具生成：

```zsh
backend/.venv/bin/python fyp/tests/imp702/trace_region_provenance.py real-20261205T120925Z --out fyp/results/phase7/imp702/first-real-victory-review/region_provenance.json
backend/.venv/bin/python fyp/tests/imp702/analyse_real_victory.py real-20261205T120925Z --verify
```

| 产物 | 内容 |
|---|---|
| `archive_manifest.json` | RUN 内 23 个原始文件的 SHA-256；配置、limits、健康检查、契约版本、Prompt 版本与渲染 SHA、Validator 规则集与配置指纹、模型与 profile、预算账本；游戏代码版本（git HEAD、源文件哈希） |
| `archive_verify.json` | 重新计算 23 个文件哈希：PASS（RUN 未被修改） |
| `region_provenance.json` | 五个生成区域逐项来源 |
| `victory_analysis.json` | 全部检查点、7 次提交（A–F 分类）、失败候选、并发、计量、多样性、最终状态、B1 对照 |
| `ncc_dev_samples.json` | 2 个开发诊断样本，不是 Gold Standard |

## 1. 成功运行概述

研究人员在游戏窗口中用键盘亲自游玩，从圣殿开局，进入全部五个生成区域，依次获得风、水、火、土四颗宝珠，在 v34 由确定性目标检查记录 `goal_completed`（4/4），距会话开始 179.7 s。研究人员已确认并接受这是项目首次在新环境中、对未经人工修正的真实模型内容完成通关。

| 项目 | 值 |
|---|---|
| 世界 profile | `goal_world_v1`（圣殿起点，四宝珠目标） |
| 模型 profile | `deepseek_flash_dev`（`deepseek-v4-flash`，thinking 关闭） |
| Prompt | `single_agent_baseline` 1.2；16 次请求的渲染 SHA 均与按模板重渲染一致 |
| Validator | 规则集 IMP-702.1，配置指纹 `sha256:eaf29a23…0770720`，`unknown_policy=reject`，语义层 NOT_EXECUTED |
| 单次上限 | 输入 120,000 / 输出 8,192 / 150 s（RD-021 冒险会话覆盖），调用 1 次、重试 0 |
| 检查点 | 18 次开启：7 VALIDATED_UPDATE、3 NO_UPDATE_DECLARED、2 REJECTED_KEEP_S1、1 INVALID_MODEL_OUTPUT、3 REQUEST_CANCELLED、2 HTTP 422（未发送上游） |
| 人工修正 | 无。所有提交内容与模型原始输出逐项一致；失败均保留 S1，无重试、无修补、无固定剧情兜底 |

通关判定由 Godot 的确定性目标检查给出（玩家背包中持有四颗宝珠），不是脚本直接写入胜利状态。

## 2. 真实模型内容来源

五个生成区域全部来自开场请求（v2，`opening_completed`）的同一个模型响应：provider response ID `e11e0355-f92c-4cac-8c5c-7ed9ee7044f9`，原始文本 SHA-256 `06f1db44…981b2`，审计 `RUN/backend-audit/real/f6fc5845….json`。

| 区域 | 名称 | 创建操作 | 请求输入中 | 初始世界中 | 代码 / fixture / 回放脚本中 | S2 定义 | 后续修改 | 首次进入 |
|---|---|---|---|---|---|---|---|---|
| `reg_crossroads` | 四风岔路 | `op_001_create_region_crossroads` | 否 | 否 | 否 | 与原始输出一致（加 `status: active`） | v6 更新 POI | v4 |
| `reg_wind_tower` | 风鸣高塔 | `op_011_create_region_wind_tower` | 否 | 否 | 否 | 同上 | 无 | v9 |
| `reg_water_lake` | 静水之湖 | `op_009_create_region_water_lake` | 否 | 否 | 否 | 同上 | 无 | v14 |
| `reg_fire_depths` | 熔岩深处 | `op_007_create_region_fire_depths` | 否 | 否 | 否 | 同上 | v21、v24、v26 描述 / POI | v21 |
| `reg_earth_tomb` | 沉土古墓 | `op_013_create_region_earth_tomb` | 否 | 否 | 否 | 同上 | v29 描述 / POI | v29 |

核查方法：
- “请求输入”指该请求的完整 WorldContext 和按 Prompt 模板重渲染的提示词（SHA 与审计一致）；
- “初始世界”指 `goal_world_v1` profile；
- “代码 / fixture / 回放脚本”指全仓库搜索 ID 与名称（排除 `fyp/results`、`fyp/docs`、`*.md`、`.godot`、`__pycache__`），以及所有 `fyp/tests/**/script.json`。

固定区域只有 `reg_sanctuary`（序章圣殿），由 developer_base 管理，属于初始世界。

外部核对：DeepSeek response ID、返回模型名、provider 创建时间和 usage 已逐次记录，可作为与服务商用量记录对账的索引。本地日志是证据，不是不可伪造的证明；外部对账状态为 **EXTERNAL_VERIFICATION_PENDING**。

## 3. 全部生成更新分析

开场响应本身就是完整的冒险骨架，共 14 个操作和 1 个运行时调整：
- 五个区域，以及圣殿出口；
- 守卫 NPC「巡路守卫·凯尔」及其对话；
- 任务 `quest_four_orbs`，含四个 `has_item` 目标；
- 四个守护者遭遇（`spike_spin`），每个遭遇的 loot 表里放一颗宝珠；
- 运行时标志 `quest_orbs_accepted = false`。

所有区域、宝珠路径、守护者和任务都在这一个响应里生成。

分类说明：
- A：开场世界生成；
- B：开场后新增内容；
- C：调整已有内容；
- D：玩法效果；
- E：仅文本或描述（多数描述与 POI 标签在当前运行时不渲染）；
- F：提交本身改变运行时状态，或之后被玩家触发、交互。

| 版本 | 触发 | 操作 | 主要内容 | 分类 | 之后玩家交互 | 对主线影响 |
|---|---|---|---|---|---|---|
| v2 | `opening_completed` | 14 + 1 | 上述完整骨架 | A、B、D、F | 全部使用 | 定义了全部通关条件 |
| v6 | `quest_accepted` | 2 | 守卫对话加入任务跟踪分支；岔路口 3 个 POI 标记（不渲染） | C、E | v8 再次进入守卫对话（根节点 accept）；跟踪分支可能已显示，但未记录 | 无 |
| v14 | 首次进入湖区 | 3 + 1 | 新 NPC「湖畔守望者·梅拉」及对话；世界事件 `evt_lake_stillness`（无效果）；NPC 运行时 | B、E、F | v16 与梅拉对话（选项「湖心水祠里有什么？」），事件触发 | 无 |
| v21 | 首次进入火区 | 3 | 事件 `evt_fire_heatwave`（v23 触发）；区域描述；一次无实际变化的 loot 更新 | B、E、F | 事件触发 | 无 |
| v24 | 火之守护者被击败 | 4 | 描述；移动一个 POI（未被引用）；守卫对话加入土之提示分支 | C、E | 未使用 | 无（功能校验 INFO PRE_EXISTING_IN_S1，见 U-38） |
| v26 | 拾取火之宝珠 | 2 + 2 | 描述；守卫对话改写（未使用）；守卫态度改为 friendly；标志 `orb_fire_taken_told`（未被引用） | C、E、F | 未使用 | 无 |
| v29 | 首次进入土区 | 3 | 描述；POI；事件 `evt_earth_tomb_chill`（v31 触发） | B、E、F | 事件触发 | 无 |

开场之后的提交都没有改变通关条件，也没有改变宝珠的获得方式。7 次提交全部满足 Godot S2 相等性：下一次导出的 S1 内容与该候选一致。

结论：这次通关**主要来自开场的一次性世界生成**，之后是正常游玩，伴随规模不大的玩家触发增量：
- 1 个 NPC 及其对话；
- 3 个没有效果的叙事事件；
- 若干对话和描述修改。

不能称为“依靠增量演化通关”，也不能说增量更新没有发生。

## 4. 玩家行为与实际世界变化

| 时刻 | 玩家行为 | 世界变化 |
|---|---|---|
| v2–v4 | 离开圣殿，进入四风岔路 | 开场生成内容已提交 |
| v5–v8 | 与守卫对话，接受任务 | v6 守卫对话追加任务跟踪分支 |
| v9–v12 | 进入风鸣高塔，击败守护者，拾取风之宝珠（1/4） | v9 与 v11 的生成被取消（见 §7） |
| v14–v19 | 进入静水之湖，与新 NPC 梅拉对话，击败守护者，拾取水之宝珠（2/4） | v14 新增梅拉与湖面事件；v18、v19 候选被拒，世界保持 S1 |
| v21–v26 | 进入熔岩深处，击败守护者，拾取火之宝珠（3/4） | 热浪事件；区域描述随状态变化；守卫对话更新 |
| v29–v34 | 进入沉土古墓，击败守护者，拾取土之宝珠（4/4），通关 | 寒意事件；v32 生成因拾取而取消；v34 `goal_completed` |

记录到 3 次对话选择：v5、v8 与守卫，v16 与梅拉。引擎不记录不改变状态的对话浏览，因此对话使用次数是下限（U-39）。

最终状态为 **PARTIAL_RECONSTRUCTION**：
- 最后一次导出的完整快照是 v32（state hash `17ad22e8…`）；
- v33（土之宝珠）和 v34（`goal_completed`）只来自遥测事实；
- 游戏没有导出最终快照（U-39）；
- v30 之后没有新的 S2 提交，内容定义与 v32 S1 相同。

## 5. 失败候选分析

| 版本 | 结果 | 原始候选 | 冲突与阶段 | 不受影响的有效内容 | NCC 适用性 |
|---|---|---|---|---|---|
| v5（对话选择） | INVALID_MODEL_OUTPUT / INVALID_JSON | 第 806 字符处多一个 `}`（guide 节点后）；`finish_reason=stop` | 解析阶段，未进入契约与 Validator | 无可用候选；v6 提交了相似的跟踪内容 | 不适用（输出格式错误，不是内容冲突） |
| v18（水之守护者被击败） | REJECTED_KEEP_S1 | 对话更新，以及事件状态 / 描述 | 功能层 `QUEST_FEASIBILITY_BUDGET_EXHAUSTED`（max_states，WARNING）→ UNKNOWN → 按 `unknown_policy=reject` 拒绝 | 候选内容本身无冲突 | 不适用：已知 Validator 限制（U-38）。同一配置下 S1 为 PROVEN_INFEASIBLE，而这是误判：模型不表示“已掉落未拾取”的 loot |
| v19（拾取水之宝珠） | REJECTED_KEEP_S1 | 4 个操作 + 2 个运行时调整 | `IMMUTABLE_ENTITY_RUNTIME_MODIFIED`（BLOCKING，确定性证明）：运行时调整修改了历史 NPC `npc_lake_keeper` 的 `affinity_to_player`，Prompt 明确禁止 | 离线反事实：去掉两个运行时调整后候选有效，0 冲突；对话、目标、新事件 `evt_lake_orb_taken`、区域描述均有效 | 适合作为 NCC 开发候选（自然产生的确定性冲突） |

开发诊断样本：`REVIEW/ncc_dev_samples.json` 记录 IMP702-RV-v18（不适用）和 IMP702-RV-v19（适用）。两者均为 `gold_standard: false`、`human_truth_review: NOT_DONE`、`counts_as_rq2: false`。没有独立的人工真值，不升为 Gold Standard，也不计入 RQ2。没有自动修复。

## 6. 游戏内容多样性

| 维度 | 本局实际 |
|---|---|
| 宝珠顺序 | 风（v12）→ 水（v19）→ 火（v26）→ 土（v33） |
| 获取机制 | 1 种：击败守护者后拾取掉落（四颗均为 `item_pickup`） |
| 每颗宝珠 | 1 个守护者遭遇；任务目标均为 `has_item`；无额外任务 |
| NPC 与对话 | 守卫负责发布和引导任务；梅拉提供湖区背景，不影响获取 |
| 路线 | 星形：岔路口连通四个宝珠区域和圣殿，所有出口未上锁 |
| 非线性 | 四个区域可任意顺序完成；本局顺序由玩家选择 |
| 替代路径 | 无（每颗宝珠只有一条获取方式） |
| 未使用内容 | v24 的土之提示分支、v26 的对话改写和标志、v6 的跟踪分支（未确认显示）、所有 POI 标记（不渲染） |

机制单一是对模型输出的观察，不是违规：契约和 Prompt 都没有要求不同机制。按 RD-022，不强制、不硬编码多样机制。

## 7. 并发及取消问题

| 版本 | 现象 | 期间的状态变化 | 处理 | 判定 |
|---|---|---|---|---|
| v9 | 首次进入风塔的生成被取消 | v10 玩家与敌人交战 | 发送取消，后端丢弃迟到结果；原因重新排队，v10 送达 | 正确保护 |
| v11 | 击败风之守护者的生成被取消 | v12 拾取风之宝珠 | 同上，v12 送达 | 正确保护 |
| v32 | 击败土之守护者的生成被取消 | v33 拾取土之宝珠，v34 通关 | 通关后按设计不再生成；遥测文件已关闭，因此无 `generation_finished` 行（U-39） | 正确保护 |
| v8、v16 | HTTP 422 STALE_WORLD_VERSION（未发送上游） | 无 | 原因被丢弃，不重新排队 | **缺陷 U-37** |

判断依据：
- 取消通过取消令牌、请求绑定检查（base version、hash、request_id、generation）和 CAS 三层保护；
- 没有重复的 request ID 或 response ID，重试为 0；
- 不存在迟到提交的风险；
- 被取消的原因事件都保留在历史中，下一次请求带着更新的观察送达。

两次 422 的根因：失败的交互（`fail_action`）追加了一条 before == after、没有 delta 的观察，但没有新的世界版本。检查点导出的是最后一条观察，与触发它的已提交动作不一致，后端按设计拒绝。两次都发生在 NPC 对话之后，因此 `npc_state` 和 `world_event` 两个由对话驱动的检查点没有作为 PlayerObservation 到达模型。

这两次 422 没有成本、没有状态损害，但会丢失玩家事件。这一根因由请求 ID 和代码路径推断，失败交互的具体内容没有被记录，也没有复现。已登记为 U-37（P1），在 IMP-801 正式运行前修复，不放宽后端检查。

## 8. 实际资源计量

| 指标 | 值 |
|---|---|
| 上游发送 | 16 次：13 次有 response ID，3 次在途取消；另 2 次 422 未发送 |
| 已计量 token | 输入 146,862（其中缓存命中 74,112），输出 12,266 |
| 已计量成本 | 0.03699 USD（按 deepseek-flash 峰值单价的本地估算，上界，不是账单） |
| 取消调用 | provider token 与费用 UNKNOWN；账本按估算输入 + 输出上限保留 0.06344 USD |
| 会话账本结算 | 0.10043 USD = 0.03699 已计量 + 0.06344 保留上界 |
| 最终账单 | UNKNOWN，待与服务商用量记录核对（EXTERNAL_VERIFICATION_PENDING） |

单次计费输入从 7,327（v2）增长到 13,620（v29）。本地估算输入从 25,954 增长到 43,605，自 v24 起超过默认 40,000 one-shot 防护，因此冒险会话上限是必要的（U-27）。

各比率（分母明确，仅描述本局，不是成功率）：

| 比率 | 值 |
|---|---|
| 提交 / 上游发送 | 7/16 |
| 提交 / 有响应 | 7/13 |
| 提交 / 检查点开启 | 7/18 |
| 校验通过 / 解析出的更新候选 | 7/9 |
| 无更新 / 有响应 | 3/13 |
| 输出无效 / 有响应 | 1/13 |
| Validator 拒绝 / 解析出的更新候选 | 2/9 |
| 取消 / 上游发送 | 3/16 |
| 422 / 检查点开启 | 2/18 |

时延：

| 指标 | 次数 | 最小 | 中位 | 最大 | 合计 |
|---|---|---|---|---|---|
| 模型调用 | 13 | 0.63 s | 3.90 s | 14.09 s（开场） | 56.1 s |
| 提交在 Godot 端耗时 | 7 | 2.92 s | 4.21 s | 14.59 s | — |
| Validator | 12 | 3 ms | 15 ms | 412 ms | — |
| 玩家控制锁定 | 17 | — | — | — | 63.7 s（占会话 35.5 %，U-30） |

## 9. B1 对照

B1 是开发者整理的脚本对照（developer-curated scripted control，由编码代理编写，U-31），不是独立的人工编写模型基准。两局的内容、玩家行为和部分预算配置都不同，下表只是描述性对照，**不是正式受控的模型性能实验**。

| 维度 | B1（`manual-playtest`） | 真实 Single-Agent（`real-20261205T120925Z`） |
|---|---|---|
| 固定初始环境 | `goal_world_v1`，圣殿起点 | 相同 |
| 公共游戏规则 | 同一契约、Validator（IMP-702.1）、检查点规则、CAS、运行时 | 相同 |
| 生成来源 | HUMAN_AUTHORED_CONTROL / MOCK_MODEL_CALL（预写回放） | 真实 DeepSeek 调用（`deepseek_flash_dev`，Prompt 1.2） |
| 动态区域数量 | 3 | 5 |
| 成功提交 | 4 | 7 |
| no-update | 5 | 3 |
| Validator 拒绝 | 0 | 2 |
| 输出无效 | 0 | 1 |
| 请求取消 | 0 | 3（另有 2 次 422 未发送） |
| 宝珠获取机制种类 | 4（拾取、任务奖励、对话选择、战后事件），由开发者设计 | 1（守护者掉落拾取） |
| 实际收集顺序 | 火 → 水 → 风 → 土 | 风 → 水 → 火 → 土 |
| 实际人工通关 | 是，研究人员亲自游玩，v25 | 是，研究人员亲自游玩，v34 |
| Token | 0 | 输入 146,862 / 输出 12,266（不含 3 次取消） |
| 已知费用 | 0 | 已计量 0.03699 USD；取消部分 UNKNOWN |
| 生成与游戏时长 | 通关 90.9 s；回放生成时延不可比 | 通关 179.7 s；模型调用合计 56.1 s；锁定 63.7 s |
| 玩家事件影响 | 每次更新按脚本步骤匹配状态，预写内容 | 开场后 6 次提交：1 个 NPC、3 个无效果事件、对话 / 描述修改；不改变通关条件；2 个对话驱动检查点因 U-37 未到达模型 |
| 内容多样性 | 机制多样，来自人为设计 | 机制单一；区域与 NPC 名称、描述由模型自拟 |
| 主要限制 | 内容由编码代理编写（U-31）；不证明模型能力 | 单局；主体内容开场一次生成；外部对账待完成；最终快照缺失（U-39） |

## 10. 已验证结论

1. 真实 Single-Agent 在新的四宝珠环境中生成了一局完整、可通关的冒险，生成内容未经人工修正。研究人员亲自游玩，确定性目标检查记录了通关。
2. 五个动态区域都能追溯到同一个真实模型响应（provider response ID 已记录）。它们不在请求输入、初始世界、代码、fixture 或回放脚本中。
3. 开场之后有 6 次玩家行为触发的更新通过校验并原子提交，玩家实际遇到了其中的新 NPC 与三个事件。
4. 失败均被安全处理：无效输出和被拒候选都保留 S1；取消没有造成迟到提交；本地计量把未知用量计为上界而不是零。
5. 原始运行目录未被修改（`archive_verify.json` PASS）。

## 11. 尚未验证事项

- 成功率：只有一局，不推断任何比率或可重复性。
- 外部对账：response ID 与 usage 尚未与服务商记录核对（EXTERNAL_VERIFICATION_PENDING）；3 次取消调用的真实费用未知。
- 动态适应能力：主体内容在开场一次生成，后续更新不改变主线；本局不能说明模型对玩家事件的响应深度。
- 对话驱动检查点：两次因 U-37 未到达模型。
- 内容质量与可玩性体验：未做参与者评估；描述与 POI 标签在运行时不渲染。
- 最终世界快照：未导出（U-39）。
- 死亡 / 复活、新游戏重置：本局未覆盖（U-32）。
- 与 Multi-Agent 的比较：未进行，不声称任何一方更好。
- 正式模型、资源上限与协议：未决定（DEC-U10、RD-019）。

## 12. 对 IMP-801 的实际研究启示

1. 停止以通关为目标的 Single-Agent 试错，本案例作为开发诊断成功案例保留（RD-022）。
2. 比较“动态增量生成”时，需要区分开场一次性生成与后续增量；不禁止一次生成多个区域，但评价指标应分开统计两者（如开场后新增实体、改变进度条件的提交、玩家实际遇到的新增内容）。
3. U-37 会让 Single-Agent 和 Multi-Agent 都丢失对话驱动的检查点，应在 IMP-801 正式运行前修复，不放宽后端检查。
4. U-38 会在“击败到拾取”窗口内拒绝无害内容，影响所有架构的拒绝率；需在后续 Validator 任务中审核，`unknown_policy` 仍为 reject。
5. U-39：正式会话需要在结束时导出最终快照并保留迟到的生成结果，否则无法完整重建终态。
6. 输入随会话增长（单次计费 7k → 14k，本地估算 26k → 44k）；Multi-Agent 的上下文与上限需要在 Pilot 前按 DEC-U10 决定。
7. 本局的 response ID 索引、归档清单和来源工具可直接复用于 IMP-801 的证据流程。

IMP-801 readiness：Single-Agent 侧的链路和证据工具已就绪；开始 IMP-801 前仍需研究人员完成本报告的最终审核，并决定 U-37 修复的时机以及 DEC-U10 / Pilot 方案。
