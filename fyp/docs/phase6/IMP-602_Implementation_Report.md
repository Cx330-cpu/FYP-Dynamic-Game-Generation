# IMP-602 实施报告 — Shared Validator & Model Client

- 日期：2026-12-04
- 分支 / 基线：`development` @ `81d185a`（IMP-401 完成提交）。IMP-602 全部改动均未提交：没有 commit、push、reset、clean 或切换分支
- 契约：Unified Contract v1.2.1（未修改）
- 真实模型调用：均经研究人员授权，共 2 轮 5 个请求，0 次重试。第 1 轮为 DeepSeek 开发冒烟运行（2026-12-03，4 个请求）；第 2 轮为 U-18 提示 v2 复核（2026-12-04，1 个请求）。之后没有再次调用 API
- 结论：**PASS**（AC-602-01 至 AC-602-28 全部满足，AT-PAT-002、AT-DEP-001 已复现）。U-01 提升为 Unit-tested，但不关闭；限制见 I 节，是否关闭由研究人员决定

## A. Implementation Summary

### 实际完成

1. **Shared Validator**：`backend/app/services/validator.py`，包括 `validate_update` 与 `avalidate_update`。所有架构使用同一入口，没有架构参数。
2. **严格原始 JSON 边界**：`raw_json.py`。重复键、NaN/Infinity、尾随数据、超深或超大输入一律拒绝；只允许去掉一层包住整个文档的 Markdown 代码块，并记录。
3. **原始契约边界**：`contract_input.py`，供 PatchProcessor、Validator 和 ModelClient 共用。类型感知规范化检查、Godot 交换边界和 `contract_version` 检查都在这里做。
4. **引用提取**：`references.py`，只报告契约声明的引用。
5. **Layer A 确定性规则**：`validation_rules.py`，包括：
   - 引用完整性；
   - Bundle 级和候选级引擎能力检查；
   - 世界状态完整性：历史、玩家已提交结果、死亡 NPC、已击败遭遇、已完成或失败的任务、已提交 world flag、不可变历史实体（含运行态，MI-001）。
6. **有限功能验证**：`functional_validation.py`，在抽象状态空间上做 BFS，做严格和宽松两遍搜索，判定可以是 PROVEN_INFEASIBLE 或 UNKNOWN。
7. **Layer B 语义验证接口**：`semantic_validation.py`，通过 ModelClient 获取结构化发现，并检查证据路径能否解析。它从不修复内容。
8. **模型层 `backend/app/llm/`**：
   - `ModelClient`（`client.py`）；
   - `ModelProfile`、`RetryPolicy`、`Pricing`（`config.py`）；
   - `ExecutionBudget`（`budget.py`）；
   - `UsageLedger` 与 `NormalizedUsage`（`accounting.py`）；
   - 错误分类（`errors.py`）；
   - 凭证脱敏（`redaction.py`）；
   - Schema 适配（`structured_output.py`）；
   - 提示模板（`prompts.py`）；
   - 冒烟契约（`smoke_contracts.py`）；
   - Provider：`MockProvider` 与 `OpenAICompatibleProvider`（官方 `openai` SDK）。
9. **配置**：`backend/config/llm_profiles.json`（不含秘密）和 `backend/.env.example`（只列变量名）。
10. **脚本**：
    - `run_imp602_demos.py`：Validator 与 Mock 客户端演示；
    - `llm_smoke_test.py`：真实冒烟测试，未授权时阻塞；
    - `replay_semantic_evidence.py`：离线复核已记录的真实输出；
    - `collect_imp602_artefacts.py`：运行测试和检查脚本并汇总 artefacts；
    - `semantic_prompt_v2_check.py`：U-18 单次授权复核，包含离线输入一致性证明和单次锁。
11. **测试**：12 个新测试文件，共 223 项。全套 613 项在 Python 3.13.18 与 3.14.9 下全部通过。

### 复用模块

`app/contracts`（v1.2.1）、`app/core/hashing.py`、`app/core/json_compare.py`、`app/core/exchange.py` 和 `app/services/patch_processor.py` 均直接复用，没有第二套 PatchProcessor 或哈希。PatchProcessor 只有两处改动：

- `_validate_raw_input` 改为调用共享的 `contract_input.validate_raw_contract`，行为不变，原有测试全部通过；
- 新增 `PatchResult.diagnostic_candidate`，只在 `REJECTED_CANDIDATE_INVALID` 时保留投影出的非法候选，用作证据。它不是 WorldSnapshot，永远不会被提交。

### 未实施（范围外）

以下内容都没有实现：Single-Agent 基线、Manager、Agents、Scheduler、DAG、修复引擎、Godot patch applier、`/v1/world/update`、S2 提交、实验运行器、Oracle、RAG、Redis，以及任何 Validator 或模型代理 HTTP 端点。

### 本轮（真实冒烟之后）的修改

| # | 内容 | 原因 | 测试 |
|---|---|---|---|
| 1 | 语义提示 v1 改为 v2，明确路径语法：从 `world_snapshot` 根开始写完整点路径，列表下标写作 `.N`，不写 `[N]`，不得省略前缀 | 真实运行中模型使用了 `[1]` 写法；v1 没有规定路径语法 | `test_semantic_prompt_states_the_path_grammar` |
| 2 | 证据检查把 `[N]` 规范化为 `.N`，并在 `normalised_paths` 中记录；省略前缀的路径仍判失败，不猜测前缀 | 两种写法指向同一节点，不放宽验证 | `test_bracket_index_citation_is_canonicalised_but_dropped_prefix_still_fails` |
| 3 | MI-001 补全：不可变历史实体的运行态（`npc_runtime`、`quest_runtime`、`encounter_runtime`、`faction_affinity`）不得被修改，新增子类型 `IMMUTABLE_ENTITY_RUNTIME_MODIFIED` | 对照 Task 3.10 参考实现（`contracts/engine/validator.py` 第 267–280 行）发现缺口：原先只保护内容定义 | `test_mi001_immutable_history_entity_via_create_and_runtime_adjustment` |
| 4 | MI-002 回归测试：父对象整体覆盖、先删后建 | 补足复活绕过路径的测试 | `test_mi002_revival_via_parent_object_or_recreate_is_blocked` |
| 5 | MI-009：通过 Validator 入口验证缺失或空的 `agent_id`、`task_id` 被拒绝 | AT-PAT-002 覆盖 MI-009 | `test_bundle_input_errors_are_located`（3 个溯源用例） |
| 6 | DeepSeek 兼容：`extra_body` 透传；HTTP 402 归为 PROVIDER_QUOTA；`finish_reason` 为 `insufficient_system_resource` 或 `aborted` 时归为 PROVIDER_SERVER；`reasoning_content` 只记录长度，不记录正文 | 依据 DeepSeek 官方文档 | `test_imp602_openai_adapter.py` 新增 6 项 |
| 7 | `.env.example` 恢复原有的 `BACKEND_HOST` 与 `BACKEND_PORT` | 此前改写时误删 | 人工核对 `git diff` |

## B. Shared Validator Specification

### 入口

```python
from app.services.validator import validate_update, avalidate_update, ValidationConfig, SYNTHETIC_TEST_CAPABILITIES
result = validate_update(world_context, bundle, *, capabilities=None, capability_profile="REAL_RUNTIME_CAPABILITIES",
                         config=ValidationConfig(), semantic_validator=None, budget=None)   # -> SharedValidationResult
```

输入可以是原始 JSON 文本、dict 或模型。传入模型时会得到 `RAW_INPUT_UNAVAILABLE` 警告。`SharedValidationResult` 是服务层结果，不是契约，包含以下字段：

- `validation_report`：v1.2.1 契约；
- `stages`；
- `failure_class`：INPUT_ERROR 或 CONTENT_ERROR；
- `candidate_world`；
- `diagnostic_candidate`；
- `conflict_traces`；
- `functional`；
- `semantic`；
- `config_fingerprint`。

### 阶段与责任

| 阶段 | 责任 | 失败后 |
|---|---|---|
| `input_contract` | 严格 JSON、WorldContext 与 Bundle 契约、类型感知规范化、交换边界、`contract_version` | INPUT_ERROR，后续全部 NOT_EXECUTED |
| `base_snapshot` | S1 哈希、阶段、Bundle 基线 CAS（由 PatchProcessor 执行） | INPUT_ERROR（STALE / S1_HASH_INVALID） |
| `bundle_engine_compatibility` | 操作类型、运行态调整、前置的预制件、谓词与效果是否在真实 EngineCapabilities 之内 | 记录后继续，以便收集完整证据 |
| `patch_processing` | `$tmp_*` 解析、写冲突、保护路径、隔离投影、完整 WorldSnapshot 校验 | CONTENT_ERROR；保留 `diagnostic_candidate` |
| `referential_integrity` | 缺失、领域错误或不可用的目标。合法循环和历史引用不报 | BLOCKING 记录 |
| `engine_compatibility` | 候选世界中实际出现的能力 | BLOCKING 记录 |
| `world_state_integrity` | 依据 S1→候选的实际差异判断，不依据操作声明 | BLOCKING 记录 |
| `functional_validation` | 有限可达性（见 C 节） | FAILED 为 BLOCKING；UNKNOWN 不算通过 |
| `semantic_validation` | 可选的 Layer B，通过 ModelClient；确定性阶段已失败时默认跳过 | UNCERTAIN 或调用失败不算通过 |

S1 中已存在的问题按 INFO（`PRE_EXISTING_IN_S1`）报告，不归咎于候选。功能验证 FAILED 或 UNKNOWN、且全部发现都已存在于 S1 时，判为 PASSED（NO_REGRESSION），并附 `FUNCTIONAL_BASELINE_*` 警告。BUDGET_EXHAUSTED 永远不当作基线。

### ConflictRecord

由 `validator.py::_to_records` 生成，规则如下：

- `conflict_id` 为 `CONF-NNN`，按位置键排序后编号，因此与运行次序和操作顺序无关；
- `involved_operations` 与 `involved_adjustments` 依据写集归因；
- `related_tasks` 来自操作的 `task_id`；
- `evidence` 末尾附 `[field_path=...]`，因为契约没有路径字段，见 U-14；
- 同一根因合并为一条记录，`merged_diagnostics` 保存在 `conflict_traces` 中。

### 候选失败处理

`REJECTED_CANDIDATE_INVALID` 时，`candidate_world` 为 None，`diagnostic_candidate` 保存投影出的 dict 和错误路径，S1 不变（`test_failed_candidate_evidence_preserved_and_later_stages_not_executed`、demo b3、b8）。

## C. Functional Validation

- **状态**：玩家区域、背包计数、金币、world flags、已击败遭遇、NPC 好感度、已解锁出口、已接受、完成和失败的任务、已锁存的目标、已用过的对话选项。
- **谓词**：`has_item`、`in_region`、`flag_equals`、`encounter_defeated`、`player_gold_gte`、`npc_affinity_gte`、`npc_alive`、`all_of`、`any_of`。
- **效果**：`set_flag`、`give_item`、`remove_item`、`modify_gold`、`modify_npc_affinity`、`unlock_exit`。`trigger_encounter` 与 `heal_player` 不改变可达性。
- **转移**：
  - 通过出口移动：出口可以是已解锁、此前解锁、持有 `lock_item_id`，或 `unlock_condition` 成立；
  - 击败当前区域的遭遇并拾取战利品（假设战斗可赢）；
  - 选择存活 NPC 的可达对话；
  - 接受任务；
  - 锁存目标；
  - 完成任务或任务失败。
- **搜索**：BFS，做两遍。严格遍消耗钥匙、对话选项只能用一次；宽松遍保留钥匙、对话可重复。所有必需目标要求联合可行。
- **预算**（`FunctionalBudget`）：`max_states=20000`、`max_depth=200`、`max_transitions=200000`、`max_runtime_ms=2000`。
- **UNKNOWN 政策**：
  - 预算耗尽判 BUDGET_EXHAUSTED；
  - 只在宽松遍可达，或可达状态涉及结果相关的未建模机制时，判 UNMODELLED；
  - 两者都属于 UNKNOWN_INCONCLUSIVE，在 `unknown_policy=reject`（默认）下不算通过。
  - 不支持的谓词或效果只记录为未建模，绝不当作 PROVEN_INFEASIBLE。
  - `relevant_unmodelled` 会忽略与目标无关的机制，例如只治疗的物品。
- **尚不支持**：NPC 商店购买、世界事件时序、使用物品效果、战斗平衡和实际运行可执行性。这些需要 Godot，标为 NOT_VERIFIED。功能验证只证明符号可达性，不等于完整可玩性。
- **证据**：
  - `test_imp602_functional.py`，20 项，含 12 个反例；
  - demo b5：钥匙锁在它自己开的门后，BLOCKING；
  - demo b6：替代通道，判有效；
  - demo b7：预算耗尽，UNKNOWN；
  - `functional_validation_results.json`。

## D. Model Client

- **Provider**：
  - `OpenAICompatibleProvider`（`providers/openai_compat.py`），基于 `openai` 3.63.0，`AsyncOpenAI(max_retries=0)`，`stream=False`；
  - `MockProvider` 用于测试和演示。
  - 没有 HTTP 代理端点。
- **ModelProfile**：冻结对象，不含秘密。字段包括 provider、model_id、base_url、api_key_env、采样参数、`max_output_tokens`、`request_timeout_s`、`structured_output_mode`、`supported_params`、`output_token_param`、retry、concurrency、pricing 和 `extra_body`。
  - 只发送 `supported_params` 中列出的参数，其余记为 unsupported；未设置的参数记为 provider default。
  - 每个结果都记录 `requested_config` 与 `effective_config`。
- **结构化输出**：
  - 先请求 provider 侧的 JSON 模式（`json_schema` strict 只用于完全封闭的模型，否则用 `json_object`）；
  - 然后严格解析原始 JSON；
  - 再做完整 Pydantic 契约校验，包括类型感知规范化和交换边界；
  - 格式重试默认关闭；
  - 从不补字段、替换 ID 或二次调用修复。
- **错误分类**（`errors.py`）：REFUSAL、CONTENT_FILTER、EMPTY_RESPONSE、OUTPUT_TRUNCATED、INVALID_JSON、DUPLICATE_KEY、SCHEMA_VIOLATION、NORMALIZATION_CHANGED、UNSUPPORTED_EXCHANGE_VALUE、CONTEXT_LIMIT、PROVIDER_AUTH/PERMISSION/QUOTA/NOT_FOUND/BAD_REQUEST、RATE_LIMIT、PROVIDER_SERVER/CONNECTION/ERROR、TIMEOUT、DEADLINE_EXCEEDED、CANCELLED、BUDGET_EXHAUSTED、CONFIGURATION_ERROR、REAL_CALLS_DISABLED。其中只有 RATE_LIMIT、PROVIDER_SERVER、PROVIDER_CONNECTION、TIMEOUT 可以重试。
- **配置要求**：
  - 真实调用需要 `FYP_LLM_REAL_CALLS=1`，并设置 `api_key_env` 指定的环境变量；
  - 缺少任一项时结果为 BLOCKED（`REAL_MODEL_CALL_BLOCKED`）或 CONFIGURATION_ERROR，不发送请求；
  - 日志按 `mock/`、`real/`、`blocked/` 分目录。
- **真实 API 接入状态**：已执行，详见 F 节。

### DeepSeek 实际生效配置（依据 2026-12-03 查阅的官方文档）

| 项目 | 值 | 依据 |
|---|---|---|
| Profile | `deepseek_flash_dev`（`purpose=development`） | `backend/config/llm_profiles.json` |
| Base URL / 模型 | `https://api.deepseek.com` / `deepseek-flash`；返回的模型名为 `deepseek-flash`，`system_fingerprint=bc19ba97cbe016479903222bb1578db6` | Models & Pricing、实际响应 |
| 结构化输出 | `response_format={"type":"json_object"}`。DeepSeek 只支持 `text` 和 `json_object`，没有 `json_schema`；完整 Schema 放在提示中，所有提示都含 "JSON" | JSON Output 指南、Chat Completion API |
| 思考模式 | `extra_body={"thinking":{"type":"disabled"}}`。默认开启；开启时推理 token 计入 `max_tokens`，在 2048 上限下有截断风险，开发测试因此关闭 | Thinking Mode 指南 |
| 实际发送的参数 | 只有 `max_tokens`（A=512、B=512、C=2048、语义=2048）。`temperature`、`top_p`、`seed` 都没有发送，记为 provider default。文档没有 `seed`；非思考模式下 flash 的 `top_p` 固定为 1.0 | Chat Completion API |
| 价格（估算） | 采用峰时价作为上限：输入未命中缓存 $0.3/1M、命中缓存 $0.006/1M，输出 $1.2/1M。来源 URL 和日期写在 profile 中 | Models & Pricing |
| 模型快照 | `model_snapshot_confirmed=false`；DEC-U10 保持开放 | — |

## E. Resource Budget and Accounting

- **接口**：`ExecutionBudget(BudgetLimits(...))`。限额包括：
  - `max_calls`、`max_api_retries`、`max_concurrent_calls`；
  - `max_input_tokens`、`max_output_tokens`、`max_total_tokens`；
  - `max_cost` 与 `cost_currency`；
  - `max_wall_clock_s`、`stage_call_limits`；
  - 研究计数器：`max_rq1_replans`、`max_rq2_repair_iterations`、`max_rq2_scope_expansions`。
- **并发安全**：所有计数由 `threading.Lock` 保护。`reserve()` 原子地预约调用槽、并发槽、估算输入 token、输出上限和估算成本，然后依次 `mark_sent()`、`settle()`；未发送的请求 `release()`。
  - 最后一个槽位的竞争测试（asyncio 与线程两种）通过；
  - 并发达到上限时等待，而不是失败。
- **Timeout**：单次请求的超时取 `request_timeout_s` 与运行剩余时间中的较小者；退避等待同样受运行截止时间约束。
- **Retry**：
  - 只重试可重试错误，不超过 `max_network_retries` 与预算中的 `max_api_retries`；
  - 遵守 `Retry-After`，但不超过截止时间；
  - SDK 内部重试关闭。
- **Cancellation**：
  - 发送前取消：不发请求，状态为 CANCELLED；
  - 请求进行中取消：丢弃迟到的响应，用量记为 UNKNOWN，预约额度保持扣除；
  - 退避期间取消：不再发起新请求。
- **Token**：
  - 保留 provider 返回的原始数值；
  - `cached_input_tokens` 与 `reasoning_tokens` 是子集，不重复计入；
  - 缺失的用量记为 UNKNOWN，不记为 0；
  - 输入 token 预估采用 1 字符 = 1 token 的保守估计。
- **调用与延迟**：每次尝试都生成一条 `CallRecord`，写入 `UsageLedger` 和 JSONL，内容包括 `request_ms`、`retry_wait_ms`、`budget_wait_ms` 和尝试类型。
- **成本**：只有配置了 Pricing 时才估算（ESTIMATED），否则为 UNKNOWN。设置了 `max_cost` 却没有价格表时直接拒绝调用。
- **证据**：`test_imp602_budget_accounting.py`（20 项）、`test_imp602_fairness.py`（10 项）、`resource_budget_results.json`。

## F. Verification Results

| 命令 | Python | 结果 | Exit |
|---|---|---|---|
| `cd backend && .venv/bin/python -m pytest -q` | 3.13.18 | 613 passed, 0 failed, 0 error, 0 skipped | 0 |
| `cd backend && .venv314/bin/python -m pytest -q` | 3.14.9 | 613 passed, 0 failed, 0 error, 0 skipped | 0 |
| `python backend/scripts/export_schemas.py --check` | 3.13 | Schema check OK（v1.2.1） | 0 |
| `python backend/scripts/generate_hash_vectors.py --check` | 3.13 | 向量为最新 | 0 |
| `python backend/scripts/generate_godot_boundary_vectors.py --check` | 3.13 | 向量为最新 | 0 |
| `python backend/scripts/run_integration_check.py` | 3.13 | 15/15 | 0 |
| `python backend/scripts/validate_godot_export.py --s0 … --context …`（IMP-401 真实导出） | 3.13 | 6 项检查全部 PASS | 0 |
| `python backend/scripts/render_issue_register.py --check` | 3.13 | OK | 0 |
| `python backend/scripts/run_imp602_demos.py` | 3.13 | a1–a2、b1–b8（含 b4b）、c1–c8 均与预期一致 | 0 |

IMP-602 新增测试共 223 项：raw_json 20、validator_structural 19、rules 35、validation_report 11、functional 20、real_world_context 4、semantic 18、model_client 40、openai_adapter 20、budget_accounting 20、fairness 10、redaction 6。其余 390 项测试（含 `test_issue_register` 新增的 2 项）全部通过。没有 BLOCKED 或 SKIP。

### 真实模型冒烟（REAL_MODEL_CALL，开发模型，2026-12-03 16:40 UTC）

| 阶段 | 状态 | finish | 输入 / 输出 / 合计 tokens | 请求延迟 | 估算成本（峰时价上限） | 检查 |
|---|---|---|---|---|---|---|
| Smoke A 连接 | SUCCESS | stop | 175 / 17 / 192 | 646.8 ms | $0.0000729 | `{"status":"ok","echo_token":"imp602-smoke-a"}` |
| Smoke B 结构化 | SUCCESS | stop | 253 / 34 / 287 | 431.4 ms | $0.0001167 | int 42、bool true、"火焰之境"、[1,2,3]，6/6 类型与精确值检查通过 |
| Smoke C 真实 WorldContext | SUCCESS | stop | 6392 / 80 / 6472 | 916.3 ms | $0.0020136 | 完整输入 17,288 字符，未截断；5/5 事实与 Godot 导出一致 |
| Semantic（合成样例 + 真实 LLM） | SUCCESS（调用） | stop | 6993 / 447 / 7440 | 2436.7 ms | $0.0026343 | 契约有效；`semantic_status=UNCERTAIN`（见下文） |
| **合计** | 4 个请求，0 次重试，0 次失败 | — | 13813 / 578 / 14391 | 合计 4431.2 ms；总耗时 4.69 s | $0.0048375 | 缓存命中 0；`reasoning_tokens` 未报告（思考模式已关闭） |

- 预算使用：调用 4/5，输出 token 578/8192，重试 0/1，没有超支。
- 运行时间（16:40 UTC）属于文档定义的非峰时段，实际费用应低于上面的峰时价上限。表中金额是估算，不是 provider 账单。
- DeepSeek 没有返回 `x-request-id` 头，因此 `provider_request_id` 为 null，改为记录 `response_id`。
- 所有结果文件扫描后都没有凭证样式字符串；密钥没有写入任何文件。

**语义结果分析（未再次调用 API）**：模型返回一条 INTENT_MISMATCH 发现（SEMANTIC_JUDGEMENT，置信度 0.6，需要进一步验证）。它引用的路径中有两条无法解析：

- `world_flags.kestrel_spared_and_paid` 缺少 `runtime_state.` 前缀，是模型的引用错误；
- `world_history.recent_events[1]` 使用了方括号下标，v1 提示没有规定路径语法。

证据检查失败，因此判为 UNCERTAIN，`overall_valid=false`。这是设计上的 fail-closed 行为，不是 Provider 或客户端故障。随后的修改见 A 节第 1、2 项。离线复核（`offline_replay_semantic_evidence.json`，标签 `OFFLINE_REPLAY_OF_RECORDED_REAL_OUTPUT`）显示，方括号路径已能解析，但省略前缀的问题仍在，结果仍是 UNCERTAIN。提示 v2 的真实复核见下一小节。

### U-18：提示 v2 真实复核（授权 1 次请求；研究人员于 2026-12-04 13:45（UTC+8）执行）

- **脚本**：`backend/scripts/semantic_prompt_v2_check.py`；输出目录 `fyp/results/phase6/imp602/real_semantic_v2/`。第一轮目录 `real_smoke/` 只读，脚本拒绝写入。
- **限制**：
  - `BudgetLimits(max_calls=1, max_api_retries=0, max_concurrent_calls=1, max_output_tokens=2048)`；
  - profile 为 `deepseek_flash_dev`，只把 `max_network_retries` 从 1 改为 0；
  - 其余字段在发送前与第一轮的 `requested_config` 逐项比对，任何不一致都拒绝发送。
- **输入一致性（离线证明，未联网）**：把 v2 去掉路径语法句即得到重建的 v1。用当前输入渲染重建的 v1，哈希为 `sha256:0024beaa…f90`，与第一轮记录的 `prompt_sha256` 完全相同；user 消息（全部数据）在 v1 和 v2 下逐字节相同；只有 system 消息不同（v2 哈希为 `sha256:94637b92…c17`）。
- **单次保护**：发送前写入 `attempt_lock.json`，只要它存在，脚本就拒绝运行。
- **检查项**（不放宽生产环境的 `check_evidence`）：
  - 路径是否完整，是否使用点语法并从 snapshot 根开始；
  - 证据是否全部可解析；
  - 按引用路径提取 S1 和候选中的实际值，供人工核对客观事实声明；
  - verdict 与 findings 是否一致；
  - UNCERTAIN 的原因。

**执行结果（REAL_MODEL_CALL）**：

| 项目 | 第 1 轮（提示 v1） | 第 2 轮（提示 v2） |
|---|---|---|
| 请求 / 重试 | 1 / 0 | 1 / 0（锁文件已写入，不会再发送） |
| 返回模型 / finish | deepseek-flash / stop | deepseek-flash / stop；`system_fingerprint` 同为 `bc19ba97…` |
| 输入 / 输出 / 合计 tokens | 6993 / 447 / 7440 | 7106 / 383 / 7489（输入多出的 113 tokens 来自路径语法说明） |
| 请求延迟 / 估算成本 | 2436.7 ms / $0.0026343 | 1985.2 ms / $0.0025914（峰时价上限） |
| 模型 verdict | CONFLICTS_FOUND，1 条发现 | CONFLICTS_FOUND，1 条发现 |
| 引用路径 | 5 条中 2 条无法解析（省略前缀、方括号下标） | 5 条全部为完整点路径、从 snapshot 根开始、可以解析；未触发任何规范化 |
| 证据检查 | 失败 | 通过 |
| `semantic_status` / `overall_valid` | UNCERTAIN / false | CONFLICTS_FOUND / true |

**第 2 轮发现的人工核对**：

- 发现内容：GAME_RULE_CONTRADICTION，basis 标为 OBJECTIVE_FACT，置信度 0.65，需要进一步验证。理由是候选让 Kestrel 死亡，而以他为首领的 `enc_ruins_bandits` 仍处于 active 且未被击败。
- **事实声明**：4 项全部与数据一致，包括 S1 中 `npc_runtime.npc_bandit_kestrel.alive=true`、候选中为 false、`enc_ruins_bandits.leader_npc_id=npc_bandit_kestrel`、`status=active`、`encounter_runtime.enc_ruins_bandits.defeated=false`。
- **“规则”的性质**：v1.2.1 契约和 Validator 都没有“active 遭遇的首领必须存活”这条显式规则；UNAVAILABLE 只覆盖 inactive 或 removed 的内容。因此把它标为 OBJECTIVE_FACT 言过其实，它实际上是基于真实事实的推断。模型自己标了需要进一步验证，置信度低于 0.8，按未改动的既有策略（`test_low_confidence_or_judgement_basis_is_warning`）只算 WARNING（SUSPECTED_UNCERTAIN），不阻塞，所以 `overall_valid=true`。这是策略的预期行为，不是验证被放宽。
- **一致性**：verdict CONFLICTS_FOUND 对应 1 条发现，二者一致；本轮没有出现 UNCERTAIN。
- **与第 1 轮的差异**：模型没有再提第 1 轮的意图不符问题。语义判断只按观察记录，不评分；单个样本不能说明判断准确率。
- **结论**：在这个样例上，提示 v2 解决了引用语法问题。U-18 保持 Open，原因有二：只有 1 个样本，无法得出引用有效率；basis 标注偏强的问题需要在 IMP-901 和 Pilot 中用多个样例测量。“首领死亡而遭遇仍 active 是否属于游戏规则”是运行时语义问题，交给 IMP-501，这里不预先设计。
- **第 1 轮证据保持不变**：`real_smoke/` 下文件的时间戳仍为 2026-12-04 00:40–00:42；`artefact_index.json` 的 `raw_real_call_records` 记录了两轮共 13 个原始文件的 SHA-256。

### Artefacts（`fyp/results/phase6/imp602/`）

| 文件 | 标签 |
|---|---|
| `real_world_context_validation.json` | REAL_GODOT_EXPORTED_CONTEXT |
| `deterministic_validation_results.json`、`functional_validation_results.json`、`conflict_report_examples.json` | SYNTHETIC_VALIDATION_FIXTURE |
| `model_client_mock_results.json` | MOCK_MODEL_CALL |
| `resource_budget_results.json`、`structured_output_results.json`、`semantic_validation_results.json` | Mock 与真实部分分别标注 |
| `regression_results.json` | ACTUAL_COMMAND_RESULTS |
| `real_model_smoke_test.json`、`real_model_usage.json`、`real_model_structured_output.json` | REAL_MODEL_CALL |
| `real_smoke/`（`smoke_A/B/C.json`、`smoke_semantic.json`、`summary.json`、`usage_ledger.jsonl`、`logs/real/`、`offline_replay_semantic_evidence.json`） | 原始记录（第 1 轮，未改动） |
| `real_semantic_v2/`（`semantic_v2_result.json`、`summary.json`、`usage_ledger.jsonl`、`logs/real/model_calls.jsonl`、`attempt_lock.json`） | REAL_MODEL_CALL（U-18 提示 v2，第 2 轮） |
| `demo_a_real_context/`、`demo_b_synthetic/`、`demo_c_model_client_mock/`、`manifest.json`、`artefact_index.json`（SHA-256） | 演示输出与索引 |

## G. Acceptance Matrix

| AC | 结果 | 证据 |
|---|---|---|
| AC-602-01 Production Validator | PASS | `validator.py` 导入 `app.contracts` 和生产 `process_bundle`，没有第二套实现 |
| AC-602-02 Raw Input Integrity | PASS | `contract_input.py` 用于输入、候选和模型输出三处；`test_imp602_raw_json.py`（20）；`test_bundle_input_errors_are_located`（规范化与 2^63 交换边界）；`test_type_coercion_is_rejected_as_normalization_change`；`test_exchange_boundary_on_output` |
| AC-602-03 Full Candidate Structural Validation | PASS | 候选做完整 WorldSnapshot 校验；`test_invalid_region_width_keeps_diagnostic_candidate`、`test_candidate_normalization_change_rejected`；demo b3、b8 |
| AC-602-04 Referential Integrity | PASS | `test_imp602_rules.py` 中 11 项引用测试，含合法循环（`test_legal_cycle_is_not_reported`）和历史引用（`test_legal_history_reference_to_missing_entity_is_not_dangling`）；demo b2 |
| AC-602-05 Engine Compatibility | PASS | 依据真实 EngineCapabilities 检查，空列表表示不支持，不做默认填充（`test_no_capability_is_filled_in_by_default`、`test_real_capabilities_*`）；合成能力必须带标签（`test_synthetic_capabilities_must_be_labelled`）；demo a2 |
| AC-602-06 S1 Protection | PASS | `test_inputs_are_never_mutated`、`test_failed_candidate_does_not_pollute_s1`、`test_real_unsupported_candidate_is_rejected_and_s1_unchanged`；demo b8；集成 F3 |
| AC-602-07 History and Player Outcome Protection | PASS | 独立反例：历史直接编辑与父对象覆盖、玩家结果（4 个参数）、死亡 NPC 与遭遇、父对象复活与先删后建、任务结果与目标、已完成任务定义、不可变实体的 create 与运行态、world flags；demo b4、b4b |
| AC-602-08 Functional Validation | PASS | C 节；20 项测试；demo b5、b6、b7；边界明确为符号可达性 |
| AC-602-09 Unknown Handling | PASS | `test_search_budget_exhaustion_is_unknown_not_pass_or_fail`、`test_unsupported_condition_is_unmodelled_not_proven_infeasible`、`test_uncertain_functional_result_is_not_a_pass`、`test_failed_semantic_call_is_uncertain_never_pass`、`test_semantic_timeout_is_uncertain`；第 1 轮真实语义 UNCERTAIN 时 `overall_valid=false`；第 2 轮低置信度发现按既有策略判为 WARNING |
| AC-602-10 ValidationReport | PASS | 报告可通过 v1.2.1 `ValidationReport.model_validate` 再验证；`test_imp602_validation_report.py`（11）；`conflict_report_examples.json`。路径字段缺口见 U-14 |
| AC-602-11 Failed Candidate Evidence | PASS | `diagnostic_candidate` 与错误路径；`test_failed_candidate_evidence_preserved_and_later_stages_not_executed` |
| AC-602-12 Semantic Validation Interface | PASS | `SemanticValidator` 输出结构化发现并检查证据，不修复（`test_validator_does_not_modify_candidate_or_inputs_and_never_repairs`）；Mock 测试 18 项；1 次真实 REAL_LLM_SEMANTIC 调用 |
| AC-602-13 Model Client | PASS | `ModelClient` 加 SDK 适配器；本地 MockTransport 测试 20 项；真实 Provider 调用共 5 次（2 轮） |
| AC-602-14 Model Configuration | PASS | `ModelProfile`、`llm_profiles.json`；每个结果记录 requested、effective、unsupported、provider default、SDK 版本、返回模型名和 fingerprint |
| AC-602-15 Secret Management | PASS | 密钥只从环境变量读取；`test_imp602_redaction.py`（6）；`test_ledger_jsonl_contains_no_credentials`；`.env` 已加入 ignore；输入方式为隐藏 `read -rs` 的子 shell；artefacts 扫描无凭证 |
| AC-602-16 Structured Output | PASS | 严格 JSON 加完整契约；Mock c1–c4；真实 A、B、C 和语义输出均通过契约校验 |
| AC-602-17 Timeout and Retry | PASS | `test_transient_errors_retried`、`test_permanent_errors_not_retried`、`test_retries_exhausted`、`test_retry_after_respected_but_bounded_by_deadline`、`test_run_deadline_bounds_request_timeout`、`test_sdk_does_not_retry_internally`；格式重试默认关闭 |
| AC-602-18 Cancellation | PASS | `test_cancel_before_send`、`test_cancel_in_flight_discards_late_response`、`test_cancel_during_backoff_starts_no_new_request`、`test_cancelled_call_state` |
| AC-602-19 Shared Execution Budget | PASS | `test_stages_share_one_total_budget`、`test_callers_share_one_budget`、`test_semantic_shares_the_run_budget`；真实运行中 4 个阶段共用一个预算 |
| AC-602-20 Concurrent Budget Safety | PASS | `test_last_slot_race_async`、`test_last_slot_race_threads`、`test_concurrency_limit_waits_rather_than_fails`、`test_overrun_blocks_later_reservations` |
| AC-602-21 Usage Accounting | PASS | `test_missing_provider_usage_is_unknown_not_zero`、`test_failed_calls_are_counted_and_charged_conservatively`、`test_retry_cost_is_counted`、`test_failures_and_retries_recorded_with_latency`；真实 `usage_ledger.jsonl` |
| AC-602-22 Experimental Fairness | PASS | 没有架构参数，也没有 Ground Truth 参数；同输入得到同结果；配置指纹；不隐藏修复（`test_imp602_fairness.py`，10 项） |
| AC-602-23 Actual WorldContext Compatibility | PASS | IMP-401 真实导出能严格解析且哈希校验通过；无更新时判有效；不支持的候选被拒绝且 S1 不变；Smoke C 全量输入，事实 5/5 |
| AC-602-24 Real Provider Smoke Test | PASS（开发模型） | 获授权后共 2 轮真实调用 5 次，全部成功，结构化输出全部通过契约校验；提示 v2 的引用全部可解析（F 节）。没有用 Mock 代替。模型快照未确认，DEC-U10 开放 |
| AC-602-25 Regression | PASS | 613/613（3.13 与 3.14），schema、哈希与边界向量 `--check`，集成 15/15，Godot 导出 6 项 PASS |
| AC-602-26 Issue Traceability | PASS | register：U-01 提升为 Unit-tested；新增 U-13 至 U-19；新增 MI-001/002/005/013 小节；更新 MI-009 与 MI-013 证据；`--check` OK |
| AC-602-27 Scope Control | PASS | 没有实现 RQ1、RQ2、Single-Agent、Manager、S2 提交或 HTTP 端点；没有修改 Godot、`docs/`（Task 3.10 冻结文件）、历史 fixture 或哈希向量 |
| AC-602-28 Next Task Readiness | PASS | 见 J 节 |

Task 3.10 原始 IMP-602 验收（`implementation_task_graph.json`：关闭 P0-001、P0-002、P0-005、P1-002、P1-005、P2-002）：

| 项目 | 结果 | 证据 |
|---|---|---|
| AT-PAT-002（MI-001、MI-002、MI-009） | PASS | 复现参考 `test_state_protection.py` 的场景，即通过 create 和运行态调整篡改不可变历史、复活死亡 NPC；溯源缺失被拒绝 |
| AT-DEP-001（MI-005，以及 MI-017、MI-023） | PASS（MI-005） | 复现参考 `test_dependency_graph.py` 的两个场景：合法内容循环（`test_legal_cycle_is_not_reported`）和钥匙在门后的死锁（`test_key_locked_behind_its_own_door_is_proven_infeasible`、demo b5）。MI-017 已在 IMP-601 完成；MI-023 属于 IMP-1001 |
| P1-002（MI-006） | 已在 IMP-601 完成 | Validator 复用 PatchProcessor 的写冲突检测，并合并同根因记录 |
| P2-002（MI-013） | PASS | `test_read_write_overlaps_reported_once` |

## H. Issue Status

- **U-01**：Open 改为 Unit-tested，未关闭。剩余工作是与 Manager、Scheduler、Godot applier、S2 的集成，以及 U-13。
- **相关 MI**：MI-001、MI-002、MI-005、MI-013 为 Unit-tested（新增 `master_issues_linked_to_imp602` 小节）。MI-009 增加了 Validator 入口证据。
- **U-12** 保持 Closed，v1.2.1 允许空能力列表的修订没有回退。
- **其他未关闭问题**：U-02 至 U-08、U-11 保持 Open；U-09、U-10 保持 Integration-tested。
- **新增问题**：
  - U-13（P1）：真实 EngineCapabilities 无法接受任何有效更新；
  - U-14（P2）：ConflictRecord 缺少 `field_path` 与 fingerprint；
  - U-15（P2）：没有历史压缩策略；
  - U-16（P2）：No-op 在指标中的解释待定；
  - U-17（P1）：fixture S1 中的必需任务不可行；
  - U-18（P2）：真实模型引用路径不可解析；
  - U-19（P2）：不可变历史实体的运行态被冻结。
- **本次发现并修复的缺陷**：MI-001 运行态缺口（A 节第 3 项）、`.env.example` 误删（第 7 项）。

### 研究人员验收决定（2026-12-04）

| 事项 | 决定 | 登记状态 |
|---|---|---|
| DEC-U10 模型选择 | 暂不冻结正式实验模型。DeepSeek Flash 继续作为开发测试模型，思考模式保持关闭。IMP-701 完成真实生成闭环并取得初步 Pilot 数据后，再确定正式模型、快照和思考模式 | Open（register `open_decisions`） |
| U-18 语义验证 | 授权额外 1 次真实请求，只验证提示 v2：不自动重试，使用 `deepseek_flash_dev`，思考模式关闭，最多 2048 输出 tokens，输入与第一轮完全相同，不重跑 Smoke A/B/C，保留第一轮证据。不放宽证据验证；结果即使是 UNCERTAIN 也不再调用 | 已执行 1 次，引用全部可解析，没有出现 UNCERTAIN；U-18 保持 Open（单个样本），详见 F 节 |
| U-19 不可变实体运行态 | 不接受“有历史记录的实体整体冻结”作为最终研究规则。保护不可逆历史事实和真实玩家结果，允许符合游戏规则的合法运行态变化。暂时保留保守策略，在 IMP-501 中依据真实实现细化字段级保护，并在正式 Single-Agent（IMP-701）和 RQ1（IMP-801/802）实验前检查是否妨碍合法生成或架构公平性。IMP-602 不预先设计 NPC、Quest、World Event 的状态转换规则 | Open |
| U-01 | 保持 Unit-tested，不关闭。待真实运行链路及相关集成验收完成后，按原始关闭条件决定 | Unit-tested |

U-01 至 U-19 全部保留，U-12 保持 Closed，所有 MI 问题保持原状态。

### U-14 至 U-17 完整定义

| ID | 优先级 | 定义 | 影响范围 | 后续任务 | 是否阻塞 IMP-501 |
|---|---|---|---|---|---|
| U-14 | P2 | v1.2.1 `ConflictRecord` 没有 `field_path` 和 fingerprint 字段。Validator 把 `[field_path=...]` 附在 evidence 文本末尾，结构化的 `location_key`、fingerprint 和 `merged_diagnostics` 保存在非契约的 `SharedValidationResult.conflict_traces` 中 | 只读取 ValidationReport 的消费方（Godot、指标、修复适配器）无法结构化获取冲突位置和稳定身份。冲突编号 CONF-NNN 本身已是确定性的 | 在 IMP-902（R1/R2/R3 修复适配器需要目标路径）和 IMP-1001（冲突级指标）之前，由研究人员决定是否做 v1.2.x 契约修订。在此之前，IMP-701 在 Python 侧读取 `conflict_traces` | 否：IMP-501 只应用已通过验证的 Bundle，不读取 ConflictRecord 路径 |
| U-15 | P2 | Layer B 发送完整 WorldContext（全部 `recent_events` 和 `compressed_summary`），没有历史压缩策略 | 输入随游玩时长增长，长会话可能触及上下文或成本上限。真实开发运行中，Smoke C（真实导出）用了 6,392 输入 tokens，语义验证（fixture）用了 6,993。无策略地截断会丢失证据。Layer A 的历史保护不受影响 | IMP-901（Layer B 语义评审）确定上下文预算和保留证据的压缩策略，并在 IMP-1002（Pilot）之前完成测量 | 否：IMP-501 在 Godot 侧，不调用 LLM |
| U-16 | P2 | NO_UPDATE_DECLARED 和 NO_EFFECTIVE_CHANGE 被判为有效，同时附带警告，说明 no-op 不能证明更新意图已满足。它在指标中如何计分尚未决定 | 如果各架构放弃更新的频率不同，把有效 no-op 计为成功会使 G1 与 G4 的比较产生偏差 | IMP-701 把 no-op 记为独立的结果类别；IMP-1001（指标）定义它在 RQ1/RQ2 中如何计分。Validator 行为保持不变 | 否：no-op Bundle 不需要应用 |
| U-17 | P1 | IMP-601 合成 fixture（`backend/tests/fixtures/world_context.json`）中，`quest_recover_seal.obj_return_rowan` 需要 `seal_delivered_to_rowan`，但没有可达的效果会设置它，因此在 S1 中已被证明不可行 | 只影响这个 fixture：在它上面，功能验证只能得出 NO_REGRESSION，无法证明候选保持了任务可完成。真实 IMP-401 导出不受影响，但因为 U-13，还没有针对它做过功能验证 | IMP-1001 数据集审计复核这个 fixture，确认后另建新版本 fixture（历史 fixture 不修改）。IMP-701 和 IMP-1002 使用的数据集需先通过 S1 可行性检查 | 否：IMP-501 使用真实 Godot 世界，不使用这个 fixture |

U-13（由 IMP-501 解决）、U-18（Layer B）、U-19（在 IMP-501 中细化；保守规则只会多拒绝，不会放行非法变更）同样不阻塞 IMP-501。另外，IMP-501 在任务图中的前置任务是 IMP-401 和 IMP-601，不依赖 IMP-602。

## I. Known Limitations

- **真实引擎支持范围**：真实 EngineCapabilities 的 `allowed_patch_ops` 等字段为空，任何有效变更都会被拒绝。正向路径只能使用带标签的 `SYNTHETIC_TEST_CAPABILITIES`（U-13）。
- **功能验证范围**：只覆盖 C 节列出的原语，结论是符号可达性，不是可玩性。商店、事件时序、物品使用和战斗平衡尚未建模，运行时可执行性为 NOT_VERIFIED。
- **语义验证**：只用开发模型对同 1 个合成样例做过 2 次真实调用。提示 v1 的结果为 UNCERTAIN（引用无法解析）；提示 v2 的引用全部可解析，但 basis 标注偏强。引用有效率和语义判断准确率都尚未评估。
- **模型快照**：未确认。DeepSeek Flash 仅用于开发测试；正式实验模型未选定（DEC-U10 开放）。
- **未实现**：完整 Single-Agent、RQ1、RQ2、真实 S2 提交和正式实验。
- **其他**：
  - 输入 token 预估采用保守的字符计数；
  - 成本采用峰时价上限，未核对账单；
  - ConflictRecord 的路径写在 evidence 文本中（U-14）；
  - fixture S1 本身包含不可行的必需任务（U-17）；
  - 不可变历史实体的整个运行态暂时被冻结。研究人员不接受这作为最终规则，将在 IMP-501 中细化（U-19）。

## J. IMP-501 / IMP-701 Handoff

```python
# 确定性 + 可选语义验证
from app.services.validator import avalidate_update, ValidationConfig, REAL_RUNTIME_CAPABILITIES, SYNTHETIC_TEST_CAPABILITIES
from app.services.semantic_validation import SemanticValidator, SemanticPolicy
# 模型调用、预算与用量
from app.llm import ModelClient, ModelRequest, ExecutionBudget, BudgetLimits, UsageLedger, CancellationToken
from app.llm.config import load_profiles, profile_from_env
from app.llm.prompts import PromptTemplate

profile = profile_from_env(load_profiles(Path("backend/config/llm_profiles.json"))["deepseek_flash_dev"])
budget = ExecutionBudget(BudgetLimits(max_calls=5, max_api_retries=1, max_output_tokens=8192, max_concurrent_calls=1), budget_id="run_001")
ledger = UsageLedger("run_001")
client = ModelClient(profile, ledger=ledger, log_dir=Path("…/logs"))
messages, digest = template.render(schema=..., **vars)
res = await client.invoke_structured(ModelRequest(prompt_id=template.prompt_id, prompt_version=template.version,
                                                  prompt_sha256=digest, messages=messages, stage="generation", caller="baseline"),
                                     ContentUpdateBundle, budget=budget)
result = await avalidate_update(world_context_json, res.raw_text, semantic_validator=SemanticValidator(client), budget=budget)
report = result.validation_report   # v1.2.1 ValidationReport；ConflictRecord 由 validator._to_records 生成
```

- **真实引擎能力校验**：使用 `capability_profile=REAL_RUNTIME_CAPABILITIES`（默认值），能力取自 `world_context.engine_capabilities`；`validation_rules.check_bundle_capabilities` 与 `check_candidate_capabilities` 可以单独调用。
- **生产模型导入路径**：`app.contracts`（v1.2.1）。
- **用量**：`ledger.totals()`、`ledger.write_jsonl(path)`、`budget.snapshot()`。
- **真实测试 artefacts**：`fyp/results/phase6/imp602/real_smoke/`，以及三份 `real_model_*.json`。
任务编号以 Task 3.10 `implementation_task_graph.json` 为准。本报告初版把两者的范围写反了，现已更正：

- **IMP-501**（Godot Dynamic Content Loaders、AtomicPatchApplier 与 Checkpoint HTTP Client；前置任务为 IMP-401、IMP-601，不依赖 IMP-602）：
  - 实现 Preflight、Staging、Commit、Rollback，以及 Dialogue、Quest、NPC、Region、Encounter 加载器；
  - 如实导出 `allowed_patch_ops`、谓词、效果和预制件能力，以解决 U-13；
  - 依据真实实现细化 U-19 的字段级保护；
  - 可以使用的 IMP-602 能力：`contract_input.validate_raw_contract`（共享原始契约边界），以及用 `validate_update` 对 Python 侧候选做预检。
  - IMP-602 遗留问题都不阻塞 IMP-501（见 H 节）。
- **IMP-701**（Single-Agent 基线 G1 与 Godot→Python→Godot 端到端切片；前置任务为 IMP-501、IMP-602）：
  - 直接使用上面代码中的 Validator、ModelClient、ExecutionBudget 和 UsageLedger；
  - 在真实能力下重跑真实 WorldContext 验证；
  - 完成 S2 原子提交与 CAS 的端到端链路；
  - 把 no-op 记为独立的结果类别（U-16）；
  - 完成真实生成闭环后，为 DEC-U10 提供初步 Pilot 依据。
- **仍待研究人员确认的模型配置**（DEC-U10 开放，在 IMP-701 闭环并获得初步 Pilot 数据后再定）：
  - 正式实验模型、快照或版本；
  - 是否开启思考模式；
  - 正式价格表；
  - 正式预算上限。
