# IMP-501 实施报告 — Dynamic Content Runtime & Atomic Patch Application

- 日期：2026-12-04
- 分支 / 基线：`development` @ `5279ad9`（含已提交的 IMP-602）
- 引擎：Godot `4.3`（`~/Downloads/Godot.app`）；Python 3.13（`backend/.venv`）与 3.14（`backend/.venv314`）
- 是否提交：否。没有 commit、push、reset、clean 或强制切换分支
- 结论：**PASS（有受控边界）**。真实游戏 → S1 → Shared Validator `/v1/validate` → AtomicPatchApplier（CAS / 暂存 / 原子提交）→ S2 → 玩家与生成内容交互 → WorldContext 导出，全链可复验。U-13、U-11 关闭（fixture 17 文件未改）；U-12 保持 Closed；U-10 保持 Integration-tested；U-19 字段级细化后仍 Open（公平性复核留给 IMP-701）
- 权威问题状态：`fyp/docs/development_issue_register.json`
- 运行证据：`fyp/results/phase5/imp501/`

## A. Implementation Summary

### 实际完成

1. **PatchSemantics / ConditionExecutor / EffectExecutor**（`Scripts/World/`）：与 Python PatchProcessor / 条件效果契约对齐的白名单投影与执行；禁止任意脚本、路径、反射与网络。
2. **AtomicPatchApplier**（六阶段）：preflight（信封绑定 + CAS）→ 投影与候选对账 → 引用 → 运行时兼容（离树构建）→ commit（Registry 备份、S2 冻结、节点挂接）→ 故障回滚（`PUBLISH_FAILED_ROLLED_BACK`）。
3. **ContentRuntime**（autoload）：七域节点挂接、对话桥接（Dialogue Manager + 安全转义）、任务接受/提交、动态区域 / 遭遇 / 战利品、世界事件（检查点求值、`delay_turns`、深度预算）、增量更新时按签名复用未变节点。
4. **CheckpointClient + `POST /v1/validate`**：最小 HTTP；确定性 Shared Validator；语义阶段显式 `NOT_EXECUTED`；无 API Key、无 LLM。
5. **EngineCapabilities**：由真实注册表生成；`capability_usage` + runner 录取检查（33/33 ADMITTED）。
6. **U-19 字段级规则**、引擎保留 flag、生成区域 spatial_layout（与 `RegionBuilder.plan` 同构）写入 Python Shared Validator。
7. **探针与编排**：`fyp/tests/imp501/run_imp501.py`（6 探针 + 冷/热导入 + 伪迹重验 + S2 派生 + 能力录取）。
8. **演示场景**：`Scenes/Debug/imp501_demo.tscn`（见 L 节）。

### 复用

移动 / 碰撞 / 战斗（HurtBox）、交互、库存、SceneManager、Dialogue Manager、中文本地化、WorldRegistry / CanonicalHash / WorldCatalog（IMP-401）、PatchProcessor / Validator（IMP-601/602）。未重写上述稳定系统。

### 未实施（任务边界）

Single-Agent、Manager、DAG、Scheduler、各 Agent、Repair、RQ Runner、Oracle、ECS、图/向量库、Redis、RAG、消息队列、自定义脚本语言、`/v1/world/update`（IMP-701）、真实 LLM API。

## B. Runtime Architecture

```
Player action → WorldRegistry S1
             → CheckpointClient export WorldContext
             → POST /v1/validate (Python Shared Validator, REAL_RUNTIME_CAPABILITIES)
             → envelope (bundle/capabilities digests, candidate_world, candidate_state_hash)
             → AtomicPatchApplier begin/commit
             → WorldRegistry S2 + ContentRuntime attach
             → derived state (quests/events) on later player commits
```

权威状态始终在 Godot Registry；Python 只校验并返回候选，不提交。

## C. Seven Domains

| 域 | 运行时 | 证据探针 |
|---|---|---|
| regions | `RegionBuilder` + `dynamic_region.tscn` / 静态区装饰 | dynamic_region, seven_domain |
| npcs | `npc.tscn` + `NpcActor` | vertical_slice, seven_domain |
| items | `Globals.inventory.dynamic_items` + `DynamicPickup` | vertical_slice, seven_domain |
| dialogues | `DialogueAdapter` + Dialogue Manager balloon | vertical_slice, world_events |
| quests | accept / turn-in / tracker UI | vertical_slice, seven_domain |
| encounters | 复用 `spike_spin` + HurtBox | dynamic_region, seven_domain |
| world_events | 检查点求值、延迟、预算、取消 | world_events, seven_domain |

## D. Atomic Patch Application

- CAS：staging 后玩家行动 → `STALE_WORLD_REJECTED`；陈旧 `base_*` → Python / Godot 拒绝（A40–A43）。
- 篡改：绑定 / 候选 / 能力摘要 / 报告伪造 → 拒绝且世界不变（A50–A54）。
- 回滚：Registry 交换后 / 节点挂接后注入故障 → 哈希恢复（A30–A31）。
- 无操作：显式 `noop` 与等值写入 → `NO_UPDATE_DECLARED` / `NO_EFFECTIVE_CHANGE`，`world_version` 不变（A20–A21）。
- S2：`publish_candidate` 追加 `content_update` 历史事件并重算哈希；runner `s2_derivation` 全 PASS。

## E. HTTP and Capabilities

- `backend/app/api/validate.py`：严格 JSON 边界解析；provenance ∈ `{MANUAL_TEST_BUNDLE, SYNTHETIC_ADVERSARIAL_BUNDLE}`；信封字段供 Godot 再校验。
- 能力录取：每个 `valid_*` / `allowed_*` 取值必须在至少一个全 PASS 探针的 `capability_usage` 中出现；`immutable_paths` 与描述性 `implemented_player_actions_status` 不走运行时路径录取。

## F. Verification Results

| 套件 | 结果 |
|---|---|
| Python 3.13 / 3.14 | **662 passed**（基线 613 + IMP-501 规则/API/问题清单测试） |
| Godot worktree 回归 | PASS 56, FAIL 4, ERROR 0, NOT IMPLEMENTED 5, MANUAL REQUIRED 4, NOT VERIFIED 1（与 HEAD 基线一致，无新回归） |
| IMP-401 runner | exit 0；export_validation_overall PASS；reset PASS |
| schemas / hash / boundary `--check` | OK |
| `run_integration_check.py` | 15/15 PASS |
| `render_issue_register.py --check` | OK |
| IMP-501 probes | applier_core 34, vertical_slice 25, dynamic_region 27, world_events 18, seven_domain 19, reset_isolation 9；全部 PASS；能力录取 PASS（33） |
| 最终 WorldContext | `validate_world_context` PASS |

### 性能（`client_timings_ms`，seven_domain）

| 周期 | export_ms | http_ms | apply_ms | total_ms |
|---|---|---|---|---|
| cycle1 | ~4 | ~26 | ~31 | ~61 |
| cycle2 | ~5 | ~33 | ~39 | ~77 |
| cycle3 | ~6 | ~28 | ~46 | ~80 |

## G. Acceptance Matrix（摘要）

对 AC-501 与 AT-GOD-001：凡本任务范围内且有探针/伪迹证据的条目记 **PASS**；明确留给后续任务或需人工游玩的记 **PARTIAL / NOT VERIFIED**（见 I/J）。完整检查表见仓库伪迹与本节 F；未为“凑 PASS”降低验证标准。

代表性 PASS：真实 S1→校验→S2；七域两周期；事件延迟/预算/取消；CAS/回滚/对账；能力录取；重置隔离；跨语言 S2 哈希；保留 flag / 布局规则。

PARTIAL / 已知边界：序章 intro 对话按场景实例重播；开关状态非目录对象不持久；`leader_npc_id` / 物品 use 效果 / 部分 runtime 调整 / 未知 layout_template 按未实现拒绝；静态出口 `target_spawn` 忽略；S2 派生规则含新增 `content_update` 事件（不同于 fixture 17）。

## H. Issue Status

| ID | 状态 | 说明 |
|---|---|---|
| U-11 | **Closed** | 真实 Godot S2 可重算；fixture 17 文件未改 |
| U-12 | Closed | 不变 |
| U-13 | **Closed** | 真实 EngineCapabilities + 有效更新 |
| U-10 | Integration-tested | 重置探针 PASS；等 IMP-1001 |
| U-19 | Open | 字段级细化已落地；公平性复核待 IMP-701 |
| U-01, U-14..U-18 | 不变 | 超出本任务或仍 Open |
| MI-016 | Integration-tested（更新） | 含 S2 哈希伪迹 |
| MI-026 | Integration-tested | AtomicPatchApplier 原子性 |

## I. Known Limitations

1. 生成内容不得携带任意 GDScript/Python/Shell/路径/网络/反射。
2. 能力列表只声明已被探针走过的运行时路径；未实现能力保持拒绝。
3. `/v1/world/update` 与真实 LLM 生成属于 IMP-701。
4. U-19 公平性需在真实生成日志上再核。
5. 演示场景成功路径依赖本地 uvicorn；离线路径只演示 CAS 拒绝。

## J. IMP-701 Handoff

- 输入：真实 `WorldContext`（含非空 capabilities）+ `ContentUpdateBundle` → 已有 `/v1/validate`。
- 生成侧可替换 CheckpointClient 的“填 base”角色，但不得绕过 CAS / 录取能力。
- 建议：用 seven_domain 伪迹作垂直切片基线；先跑 U-19 公平性抽样再开 RQ。

## K. Security / Safety Compliance

- 未调用真实 DeepSeek / 未写入 API Key。
- 未修改 Task 3.10 冻结文件、fixture 17、哈希向量、正式生产契约版本。
- 生产交换路径使用 `CanonicalHash.parse_json`，未用 Godot 内置 JSON 解析器。
- 未升级 Godot 主版本；未替换 Dialogue Manager；未重写移动/碰撞/战斗。
- 未 `git reset --hard` / `git clean` / 强制切分支 / commit / push。

## L. Demo Steps

1. 终端：`cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765`
2. Godot 4.3 打开工程，运行 `Scenes/Debug/imp501_demo.tscn`（或设置 `FYP_BACKEND_URL`）。
3. 场景自动：主菜单 → 序章 → 消化 intro → 同步 S1 → `POST /v1/validate` 应用 `core_minimal.json`。
4. 与 **看门人洛克** 对话，选择领取令牌；确认物品与 flag 写入。
5. 自动化等价路径：`backend/.venv/bin/python fyp/tests/imp501/run_imp501.py`（输出默认 `fyp/results/phase5/imp501/`）。

### 手工步骤（可选）

- 垂直切片：药草委托接受 → 取草 → 提交 → 奖励。
- 七域：林间威胁 → 进入空地 → 击败尖刺怪 → 事件 → 交任务 → 尾声木牌。
