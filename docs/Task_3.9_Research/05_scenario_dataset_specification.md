# File 05 — Shared Scenario Dataset Specification (Task 3.9.5)

## 1. 数据集结构与版本控制
- **数据集版本**：`0.9.0-pilot-draft`
- **当前契约版本**：`1.1.0-task3.9-bridge`（严格复用 Task 3.6/3.7 规范世界表示，包含 7 大领域 `content_definitions`、`runtime_state` 与 `world_history`，并在 `contracts/contract_integration_notes.md` 中列明 Task 3.10 v1.2 迁移项）。
- **物理目录**：全部场景位于 `datasets/`，所有 SHA-256 哈希、路径、家族标识与就绪状态记录于 `datasets/manifest.json`，并经 `scripts/validate_dataset.py` 实测校验通过。

## 2. 三个独立基础世界模板（Shared World Fixtures）

| World ID | World Family | 规模（总实体数） | 核心机制侧重 | 领域覆盖 |
|---|---|---|---|---|
| `world_oakwatch_001` | `wf_oakwatch` | **18 实体**（3 区域、4 NPC、4 物品、4 对话、2 任务、2 遭遇、1 事件） | NPC 关系、任务分支、阵营冲突与和平绕过战斗 | 7/7 完整 |
| `world_irondeep_002` | `wf_irondeep` | **16 实体**（3 区域、3 NPC、3 物品、3 对话、2 任务、1 遭遇、1 事件） | 锁-钥匙门禁可达性、战斗掉落与受困 NPC 营救 | 7/7 完整 |
| `world_valecrest_003` | `wf_valecrest` | **42 实体**（6 区域、10 NPC、6 物品、10 对话、4 任务、4 遭遇、2 事件） | 多阶段任务、隐式政治背叛语义依赖、**中等规模防天花板效应**（回应 Audit `P3-001`） | 7/7 完整 |

所有世界均包含直接受影响实体、间接受影响实体、关联但无需修改实体与明确无关实体，且**未**预先写入唯一后续剧情。

## 3. 完整可执行场景清单（共 18 个）

### 3.1 RQ1 Pilot Scenarios（6 个）+ Development（2 个）
| Scenario ID | Split | World | 依赖/场景类型 | 核心玩家动作 | 就绪状态 |
|---|---|---|---|---|---|
| `pilot_rq1_001` | Pilot | `world_oakwatch_001` | 普通行为，无需更新（No-op） | 在据点使用 Sunleaf Herb 回血 | Complete + Schema-validated |
| `pilot_rq1_002` | Pilot | `world_oakwatch_001` | 单一内容领域受影响 | 向铁匠 Talia 交付 2 份铜矿完成支线 | Complete + Schema-validated |
| `pilot_rq1_003` | Pilot | `world_oakwatch_001` | 多领域独立更新 | 清除史莱姆遭遇并向斥候 Maren 汇报 | Complete + Schema-validated |
| `pilot_rq1_004` | Pilot | `world_irondeep_002` | 跨领域直接依赖 | 击败铁魔像、拾取钥匙、解锁内库大门 | Complete + Schema-validated |
| `pilot_rq1_005` | Pilot | `world_oakwatch_001` | 多跳间接依赖 | 和平谈判付 30 金币从 Kestrel 换取第一古印 | Complete + Schema-validated |
| `pilot_rq1_006` | Pilot | `world_valecrest_003` | 隐式语义依赖（42 实体） | 违背护送任务将巡逻表泄露给反抗军 Soren | Complete + Schema-validated |
| `dev_rq1_001` | Dev | `world_irondeep_002` | 无更新对照 | 与学者 Lyra 对话了解遗迹背景 | Complete + Schema-validated |
| `dev_rq1_002` | Dev | `world_valecrest_003` | 跨领域直接依赖 | 清理下水道史莱姆遭遇 | Complete + Schema-validated |

### 3.2 RQ2 Pilot Scenarios（8 个）+ Development（2 个）
| Scenario ID | Split | World | 冲突类型 | E2-A 检测 | E2-B 修复分母 | 实测冲突复现 |
|---|---|---|---|---|---|---|
| `pilot_rq2_001` | Pilot | `world_oakwatch_001` | **无真实冲突负例** | 纳入（测 FPR） | **排除**（`eligible=false`） | 0 确定性冲突（PASS） |
| `pilot_rq2_002` | Pilot | `world_oakwatch_001` | 局部结构/悬空引用冲突 | 纳入 | 纳入 | `DANGLING_REFERENCE`（PASS） |
| `pilot_rq2_003` | Pilot | `world_oakwatch_001` | 互斥写入与嵌套路径冲突（`P1-002`） | 纳入 | 纳入 | `WRITE_CONFLICT`（PASS） |
| `pilot_rq2_004` | Pilot | `world_oakwatch_001` | 跨领域语义与死亡 NPC 冲突 | 纳入 | 纳入 | `DEAD_NPC_INTERACTION`（PASS） |
| `pilot_rq2_005` | Pilot | `world_irondeep_002` | 功能不可达（锁-钥匙死锁，`P0-005`） | 纳入 | 纳入 | `FUNCTIONAL_KEY_LOCK_DEADLOCK`（PASS） |
| `pilot_rq2_006` | Pilot | `world_oakwatch_001` | 多跳依赖冲突 + 多合法修复路径（`P1-008`） | 纳入 | 纳入 | `INACTIVE_TARGET_REGION_IN_QUEST`（PASS） |
| `pilot_rq2_007` | Pilot | `world_valecrest_003` | 42 实体多独立/耦合复合冲突 | 纳入 | 纳入 | `WRITE_CONFLICT` + `DANGLING_REFERENCE`（PASS） |
| `pilot_rq2_008` | Pilot | `world_irondeep_002` | 级联冲突与范围扩大（门锁+悬空 NPC） | 纳入 | 纳入 | `FUNCTIONAL_KEY_LOCK_DEADLOCK` + `DANGLING_REFERENCE`（PASS） |
| `dev_rq2_001` | Dev | `world_oakwatch_001` | 非法引擎 Prefab | 纳入 | 纳入 | `INVALID_ENGINE_PREFAB`（PASS） |
| `dev_rq2_002` | Dev | `world_oakwatch_001` | 篡改玩家金币（`P0-002`） | 纳入 | 纳入 | `PLAYER_OUTCOME_REVERSAL`（PASS） |

## 4. 数据集划分、防污染规则与就绪状态说明
- **Development / Pilot / Held-out 严格分离**：Development 用于 Prompt 调试；Pilot 用于预算、参数与协议校准；Held-out 协议见 `datasets/held_out/held_out_protocol.json`，正式实验前新编写未见场景，绝不将调过 Prompt 的场景计入 Held-out。
- **相关性标记**：每个场景均携带 `scenario_family_id` 与 `world_family_id`，禁止仅改 NPC 名称或文案就充当独立样本。
- **诚实就绪声明**：当前全部 18 个场景达到 `Complete Data Fixture` + `Schema-validated Fixture` + `Independently Replayed Fixture`（Python 模拟校验），**尚未**达到 `Godot Runtime-verified Fixture`（待 Godot 4.3 接入），RQ2 场景均非 `Natural LLM-generated Fixture`。
