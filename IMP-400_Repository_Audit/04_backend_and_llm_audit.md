# 04 后端与 LLM 审核

## 1. 是否存在 Python 后端

正式运行后端不存在。仓库没有 `backend/`、`pyproject.toml`、`app/main.py` 或 `FastAPI()`。

可复用的参考代码在：

`docs/Task_3.10_Unified_Architecture/contracts/`

| 部分 | 路径 | 角色 |
|---|---|---|
| 模型 | `contracts/models/{common,world,coordination,validation_repair,experiment}.py` | Pydantic v2 严格模型，`extra=forbid` |
| Schema | `contracts/schemas/*.schema.json`，22 份 | 由模型导出。本机重跑 `validate_contracts.py` 为 22/22 一致 |
| 版本 | `contracts/contract_version.json` | `contract_version` = `1.2.0` |
| 补丁 | `contracts/engine/patch_processor.py` | 纯函数投影、`$tmp_*` 两阶段解析、递归合并、SHA-256 |
| 验证 | `contracts/engine/validator.py` | Layer A 确定性与功能性检查。语义层接受注入的冲突记录 |
| 调度 | `contracts/engine/scheduler.py` | DAG 入口校验和波次循环 |
| 修复 | `contracts/engine/repair_engine.py` | 修复计划、范围、意图门 |
| 指标 | `contracts/engine/metrics_and_isolation.py` | F1 与双轨保留指标、GT 键扫描 |
| 测试 | `tests/test_*.py` | 34 项，本机 PASS |

`requirements.txt` 记录的已验证环境是 Python 3.14.9 与 `pydantic>=2.10,<3`。FastAPI、uvicorn、httpx、pytest、jsonschema 被注释，表示尚未作为本仓库运行依赖安装。本机确实没有 fastapi、jsonschema 和 pytest。当前测试不依赖它们：Schema 同步用 `model_json_schema()` 比较已提交的 JSON。

## 2. API、模型与配置

| 检查项 | 结果 |
|---|---|
| FastAPI 端点 | 无 |
| Request / Response 模型 | 无 HTTP 模型。领域模型是参考契约，不是接口层 |
| JSON Schema | 22 份已提交，并与 Pydantic 一致 |
| LLM Client | 无类、无 SDK 导入 |
| Prompt 模板 | 无 |
| 模型配置 | 无模型名、温度或快照。设计中的 `DEC-U10` 仍待锁定 |
| Agent 抽象 | 只有 `AgentId` 枚举：`llm_manager`、`agent_world_combat`、`agent_npc_narrative`、`agent_quest_event`。没有智能体类 |
| 日志 | 引擎把错误放进返回的字符串列表。没有运行日志服务 |
| 错误处理 | 验证器把问题收成 `ConflictRecord`。调度器收成错误字符串 |
| 重试 | 无 |
| 超时 | 无 |
| 并发 | 调度器的波次是顺序 `for` 循环，没有线程或异步执行 |
| 凭证 | 无 API Key 文件，无相关环境变量名 |

## 3. LLM 接入进度

| 阶段 | 状态 |
|---|---|
| 仅配置 API | 未做 |
| 已实现模型调用 | 未做 |
| 已获得真实模型响应 | 未做。本审核未发起付费请求 |
| 已实现结构化输出 | 契约能够表示 `AgentOutput`。没有把模型输出解析进该类型的客户端 |
| 已实现内容补丁 | 参考处理器能把夹具补丁投影到字典 |
| 已接入 Godot | 未做 |
| 已实现真实游戏更新闭环 | 未做 |

`ValidationMode` 含 `REAL_LLM_SEMANTIC` 与 `MOCK_SEMANTIC`。测试只检查枚举能被模型接受。`validate_candidate_bundle()` 的默认语义模式是 `MOCK_SEMANTIC`，真实语义冲突由参数注入。

## 4. 参考实现与生产实现的界限

参考引擎值得移植，原因是模型、Schema、哈希向量和 34 项对抗测试已经在本机重新通过。它还不值得原样当作后端，原因是：

- 没有服务进程和端点。
- `apply_bundle_to_candidate()` 返回字典，之后没有 `WorldSnapshot.model_validate`（U-01，留给 IMP-602）。
- 调度器接受缺少声明输出的结果，也不核对返回对象上的任务 ID、智能体 ID 和写入路径（U-02、U-03，留给 IMP-801）。
- 波次没有真实并发（U-07，留给 IMP-801）。
- 修复补丁可以覆盖已有操作，也可以用修改 `optional` 避开必要任务删除检查（U-04、U-05，留给 IMP-901）。
- `migrate_experiment_datasets.py` 与 `verify_issue_traceability.py` 使用本机绝对路径（U-08，应在 IMP-601 移植时处理）。

更早的 Task 3.7 `verify_scheduler_poc.py` 和 Task 3.8 `repair_engine_poc.py` 是研究阶段草稿。Task 3.10 引擎才是当前应移植的参考。移植时以 v1.2.0 模型为准，不把旧 PoC 再实现一遍。
