# 10 — Implementation Roadmap

本路线图以**尽早开展 RQ2 独立 Pilot 实验**为第一优先级，不要求先完成全部七个游戏领域的 Godot 美术与玩法开发。

---

## 1. 工程分类矩阵

| 类别 | 模块清单 | 说明 |
|---|---|---|
| **Direct Reuse** | Godot 4.3 + Arcane Quest 基础资产；FastAPI；Pydantic v2；`jsonschema`；Python 标准 `collections.deque` BFS 与 `hashlib.sha256` | 直接复用成熟库与基础游戏框架，不重新发明轮子 |
| **Adaptation Required** | Task 3.6 `ContentUpdateBundle` 补丁应用与版本哈希修复；Task 3.7 P0 修订（执行入口校验、输出契约检查、`runtime_adjustments` 写冲突、非空 No-op 检查）；IVIE 风格有界可达性检查 | 在已有规范上补齐审核发现的 P0/P1 缺陷 |
| **Engineering Required** | 共享 Layer A Validator（可基于 `scripts/repair_engine_poc.py` 升级为 Pydantic v2 服务）；`RepairPlan` 权限拦截器；振荡指纹检测器；实验日志与 Token/延迟采集器 | 纯确定性 Python 后端工程模块，100% 单元测试覆盖 |
| **Research Required** | Layer B 独立语义 Critic 提示与证据约束；Manager 依赖感知范围筛选（`R3`）与基线 `R1`/`R2` 提示词公平对齐；Layer C 独立评价 Oracle 与人工标注指南 | 直接对应 RQ2 核心实验变量，需经 Pilot 迭代校准 |

---

## 2. 前置修订依赖（Task 3.6 & Task 3.7 必做项）

在进入 RQ2 真实 LLM 实验前，必须关闭此前审核遗留的阻塞项（已在 PoC 中先行示范实现）：
1. **Task 3.6 修订**：全量 `world_context` 包含真实实体定义；规范化 SHA-256 哈希严格绑定 S1；两阶段加载容忍合法循环引用；明确数组替换与删除语义。
2. **Task 3.7 P0 修订**：
   - Scheduler 入口强制校验任务图 DAG；
   - 上游任务成功必须校验实际输出 Schema 契约；
   - 彻底替换 Mock Validator 为真实 Layer A 公共 Validator；
   - `runtime_adjustments` 强制纳入写冲突与 Provenance 追踪；
   - `is_effective_noop` 同时检查 `operations` 与 `runtime_adjustments`。

---

## 3. 推荐分阶段开发顺序（面向最小研究原型）

| 阶段 | 实施任务 | 输入 / 输出 | 测试与完成标准 | 主要风险 |
|---|---|---|---|---|
| **Phase 1（第 1 周）**：确定性内核硬化 | 将 `repair_engine_poc.py` 迁移为 FastAPI + Pydantic v2 服务，接入 `jsonschema` 正式校验 `contracts/*.schema.json` | 输入：S1 JSON + Bundle；输出：`ValidationReport` + `ConflictRecord[]` | 全部 T01–T24 + ADV-01–08 迁移为 `pytest` 全绿 | 实体 Schema 与 Godot 端字段命名漂移 → 共享 JSON Schema 契约冻结 |
| **Phase 2（第 2 周）**：最小 RQ2 实验沙盒（无须完整 Godot） | 实现 `R1`（全局重生）、`R2`（常规局部修复）、`R3`（依赖感知局部修复）三个独立 Runner 与统一 Token/延迟日志记录器 | 输入：`evaluation_scenarios.json` 中 8 个完整可执行场景；输出：修复后 Bundle + `RepairExecutionTrace` | 3 组 Runner 在同一冻结输入上稳定跑通，且 `R3` 权限拦截器真实生效 | 提示词无意偏向 `R3` → 独立审核 `R1/R2/R3` 提示词确保信息对称 |
| **Phase 3（第 3 周）**：Layer B 语义 Critic 与 Pilot Study | 接入真实 LLM API 运行 72 次 Pilot（3 方法 × 8 场景 × 3 次），联合 Layer C 独立评测脚本计算 EVCPR / CVOPR / UMR / JSPS | 输入：Pilot 运行日志 + `evaluation_ground_truth.json`；输出：Pilot 统计报告 | 确定最优 `max_iterations`、`max_hops`、估算正式样本量与 API 预算 | API 限流或 JSON 格式抖动 → 启用 Structured Outputs + 退避重试 |
| **Phase 4（第 4–5 周）**：RQ1 串联与 Godot 端冒烟联调 | 收集 RQ1 自然产生的 Natural Conflicts；将通过验证的 `repaired_content_update.json` 接入 Godot 4.3 Oakwatch 场景实例化校验 | 输入：真实玩家操作 S0→S1；输出：Godot 原子提交至 S2 或失败保留 S1 | 端到端联调无崩溃，失败场景 100% 保持 S1 不污染 | Godot 运行态异步状态变化导致版本过期 → 严格校验 `world_version` 拒绝过期包 |
