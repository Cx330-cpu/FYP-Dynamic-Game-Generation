# File 05 — Godot Runtime & Python Backend Protocol（Task 3.10.4）

## 1. 权威状态边界（Authority Boundary）

- **Godot 4.3 是唯一权威世界状态所有者**：真实玩家移动、战斗伤害、道具消耗、金币收支、任务完成与 S0 → S1 → S2 状态提交均由 Godot 确定性执行。
- **Python Backend 是无权直写权威世界的只读候选生成与验证引擎**：仅接收 S1 快照、分析行为、生成/验证/修复候选 `ContentUpdateBundle` 并返回补丁；任何专业 Agent 均无权限直接调用游戏状态修改接口。

## 2. 完整 14 步更新请求生命周期

1. 玩家在 Godot 中执行真实游戏行为；
2. Godot 确定性提交行为结果（更新 HP/金币/背包/NPC 存活/历史事件）；
3. Godot 形成并锁定权威 **S1**（`world_version += 1`）；
4. `WorldRegistry` 导出完整 `WorldContext`（含 S1、规范化 `state_hash`、`PlayerObservation`、`EngineCapabilities`）；
5. `CheckpointController` 向本地 FastAPI 服务发起 `POST /v1/world/update`；
6. Python 执行 RQ1（或 G1）生成候选操作；
7. `OutputAggregator` 聚合候选内容并解析 `$tmp_*`；
8. `SharedValidator` 执行 Layer A 确定性+功能校验与 Layer B 语义校验；
9. 若存在阻塞冲突且启用 RQ2，执行有界局部修复（<=3 轮、<=1 次范围扩大）与全局重验；
10. Python 返回最终合法 `ContentUpdateBundle`（或 `NO_UPDATE_NEEDED` / `REJECTED_KEEP_S1`）；
11. Godot 执行 **Preflight**：核查 `contract_version == "1.2.0"`、`base_world_version == current_world_version`、`base_state_hash == current_state_hash`（CAS 检查）；**若玩家期间触发了新状态提交导致版本号前进，立即拒收过期补丁（`STALE_WORLD_REJECTED`），严禁强制覆盖**；
12. Godot 在隔离 Staging 副本中预应用补丁并检验资源/预制体兼容性；
13. Godot 执行 **Atomic Commit**：切换注册表指针、实例化场景节点并刷新对话/任务注册；
14. 提交成功后递增 `world_version` 形成 **S2**，并触发非破坏性 UI 刷新信号。

## 3. 最小本地 HTTP REST 协议（`localhost:8000`）

单人小型游戏无需引入消息队列或分布式微服务。鉴于多智能体 + 修复循环耗时可能达 15–55 秒，采用**轻量异步任务提交 + 短轮询**（同步小请求可直接返回，长请求返回 `202 Accepted`）：

| Endpoint | Method | 用途 | 核心请求/响应字段 |
|---|---|---|---|
| `/v1/health` | `GET` | 健康与版本探测 | 返回 `{"status": "ok", "contract_version": "1.2.0", "backend_mode": "..."}` |
| `/v1/world/update` | `POST` | 提交内容更新请求 | Request: `WorldContext`（含 `request_id`, `contract_version`, `world_snapshot.world_version`）；Response: `200 OK` 或 `202 Accepted`（含 `request_id`, `poll_url`）；契约错返回 `422` |
| `/v1/world/update/{request_id}` | `GET` | 查询任务状态与结果 | 返回 `status` (`running\|completed\|rejected\|failed\|cancelled`), `bundle`, `validation_report`, `termination_status`, `error_code` |
| `/v1/world/update/{request_id}/cancel` | `POST` | 取消在途请求 | 玩家主动退出或版本过期时中止后端 LLM 调用，节约 Token |
| `/v1/validate` | `POST` | 独立公共验证接口 | Request: `{world_snapshot, bundle, engine_capabilities}`；Response: `ValidationReport` |

- **幂等性**：按 `request_id` 幂等去重；重复提交同一 `request_id` 返回已有任务句柄而不重复扣减 LLM 预算。
- **超时与重试**：Godot 客户端单次轮询超时 5s、总等待上限 `total_update_timeout_sec + 5s`（默认 65s）；仅对网络瞬断重试 GET 轮询，不对 `POST /v1/world/update` 做无界重试。
- **应用错误码**：`CONTRACT_VERSION_UNSUPPORTED`, `VALIDATION_SCHEMA_ERROR`, `STALE_WORLD_VERSION`, `BUDGET_EXHAUSTED`, `REPAIR_REJECTED_KEEP_S1`, `UPSTREAM_LLM_ERROR`, `REQUEST_CANCELLED`。

## 4. 检查点与玩家交互策略（`DEC-U08` — Engineering Default）

在 LLM 后端生成期间（通常 5–30 秒），采用适合单人小型 ARPG 的最小可靠策略：
- **允许**：玩家可在当前区域内自由移动、查看背包与任务日志；HUD 右上角显示非阻塞 `"World Updating..."` 提示。
- **软锁（Soft-lock）**：检查点更新期间暂时阻止重复触发新的世界更新检查点；若玩家在更新期间触发了不可避免的新真实状态变更（如进入新战斗并消耗药水），Godot 立即递增 `world_version`、向后端发送 `/cancel` 并在旧响应到达时按 `STALE_WORLD_REJECTED` 丢弃。
- **失败降级**：若模型超时或验证拒收，HUD 显示温和提示（不弹窗阻断），保持 S1 完整可玩。

## 5. Godot 4.3 原子运行时提交设计（关闭 `P3-002` 风险）

必须严格区分 **Python 字典 `deepcopy` 隔离** 与 **Godot 场景树副作用**：Python 内存深拷贝不等于 Godot 原子性。Godot 端 `AtomicPatchApplier` 必须分六阶段执行：
1. **Preflight**：CAS 校验 `base_world_version` 与 `base_state_hash`，核对 `EngineCapabilities`。
2. **Staging**：深拷贝 `WorldRegistry` 字典并应用 `ContentUpdateBundle`，在内存中完成两阶段 `$tmp_*` 校验。
3. **Reference Resolution**：核对所有新/改实体的目标预制体路径（`ResourceLoader.exists()`）与 DialogueManager 脚本语法。
4. **Runtime Compatibility Check**：验证玩家当前位置、存活 NPC 与活动任务无破坏性冲突。
5. **Commit（仅在此步修改场景树）**：原子替换 `WorldRegistry` 权威字典 → 批量更新/实例化场景节点 → 注册新对话与任务 → **最后**发射 UI 更新信号（严禁在校验前发放奖励、删除节点或修改 `world_history`）。
6. **Failure Recovery**：若步骤 1–4 任一步失败，直接释放 Staging 字典，**零节点变更、零奖励发放、零信号触发、S1 完好保留**。

> **验证状态声明**：上述 Godot 4.3 原子提交协议当前标为 **`NOT VERIFIED`**（尚未在 Godot 4.3 引擎中实机运行），须在 Phase 5（`IMP-501`）通过 `AT-GOD-001` 实机验收测试关闭。
