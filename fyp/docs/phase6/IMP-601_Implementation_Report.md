# IMP-601 实施报告 — Python Unified Contracts, PatchProcessor and Canonical Hash Service

- 日期：2026-12-03（含最终补充修订）
- 分支 / 基线：`development` @ `b7e745e`（IMP-400 审核基线为 `947a016`，之后只有一个文档提交）
- 是否提交：否。没有 commit、push、reset、clean 或切换分支
- 审核历史：首轮报告审核通过，最终验收为 CONDITIONAL PASS；本版本完成六项补充要求（见 A.1）
- 结论：**PASS**（AC-601-01 至 AC-601-16 及补充要求 S-1 至 S-6 全部满足；限制见 G 节）

## A. Implementation Summary

### 实际完成

1. 在 `backend/` 建立正式 Python 后端（`pyproject.toml`，包名 `app`）。
2. 把 Task 3.10 的 v1.2.0 五个模型模块迁入 `backend/app/contracts/`，字段定义逐行未改。
3. 哈希实现集中到 `backend/app/core/hashing.py`。`app.contracts.common` 只做再导出，后端没有第二套哈希。
4. 从生产模型导出 22 份 Draft 2020-12 Schema 到 `backend/schemas/`。它们与 Task 3.10 参考 Schema 逐字节一致。
5. 实现生产 PatchProcessor（`backend/app/services/patch_processor.py`），覆盖：
   - 输入校验、原始输入规范化检查、契约版本、S1 阶段与 S1 哈希完整性；
   - 基线版本与哈希 CAS；
   - 两阶段 `$tmp_*` 解析；
   - 写集冲突检测、运行态路径防护；
   - 始终生效的系统内置保护路径，加上调用方追加的保护路径；
   - 补丁应用后完整 `WorldSnapshot` 校验（U-01 边界）与候选规范化检查（fail-closed）；
   - 三类 No-op 区分。
6. 两阶段 `$tmp_*` 解析（`backend/app/services/temp_ids.py`）只改写契约声明的 ID 字段，并检查映射合法性和领域兼容性。
7. 递归、JSON 类型感知的比较器：`backend/app/core/json_compare.py`。
8. 最小 FastAPI：`GET /v1/health`（路径按 SDS File 05）与 `GET /v1/contracts/version`。
9. 15 个跨语言哈希测试向量：`backend/test_vectors/canonical_hash_vectors.json`。
10. 310 项自动化测试，在 Python 3.13.18 和 3.14.9 下全部通过。
11. Python 数据链集成脚本：15/15 步骤通过。
12. 全局问题清单：`fyp/docs/development_issue_register.json`（唯一权威来源），Markdown 视图由脚本生成。
13. 依赖锁定文件：`backend/requirements-lock.txt`。

### A.1 最终补充修订（CONDITIONAL PASS 后）

| # | 要求 | 处理 | 源码位置 | 测试 | 结果 |
|---|---|---|---|---|---|
| S-1 | 默认基础保护（P0） | 新增 `SYSTEM_PROTECTED_PATHS`，内容为冻结 `immutable_paths` 中的运行态条目：`runtime_state.player_state.hp/gold/inventory`。它始终生效。`protected_paths` 只能追加，非法路径 fail-closed（`INVALID_PROTECTED_PATH`）。契约元数据、`world_version`、`state_stage`、`state_hash`、`meta`、`world_history` 由现有根路径限制保证不可写，没有重复实现，只用测试固定 | `patch_processor.py` L57–66（常量）、L385 `effective_protected_paths`、L406 `_check_writes`、L539/L564（调用） | `tests/test_protected_paths.py`（37 项），见下文 | 37/37 PASS |
| S-2 | 输入与输出规范化检查（P0） | 原先只有候选边界，比较方式是规范字节比较；原始输入边界没有检查。现在新增递归、JSON 类型感知比较器，两个边界都使用它 | `core/json_compare.py` L66 `json_type_aware_diff`；`patch_processor.py` L179 `_normalization_issue`、L192 `_validate_raw_input`（输入边界）、L514（候选边界） | `tests/test_normalization.py`（35 项）；原有 `test_patch_processor.py::test_normalisation_change_fails_closed` | 35/35 PASS |
| S-3 | 临时 ID 映射验证 | 原有功能保留。逐项核查后发现并修正 4 个实际问题：未声明（无 create）的映射被静默接受；跨领域重复稳定 ID 未检测；跨领域与 S1 冲突未检测；没有永久 ID 格式和领域兼容检查 | `temp_ids.py` L31 `STABLE_ID_PATTERN`、L69/L105（带领域的 ID 字段表）、L231、L268、L282、L292、L354 | `tests/test_temp_ids.py` 新增 13 项（共 26 项） | 26/26 PASS |
| S-4 | 全局缺陷清单位置 | 迁移到 `fyp/docs/development_issue_register.json`。Markdown 由 `backend/scripts/render_issue_register.py` 生成，并支持 `--check`。删除了 phase6 中的 `issue_tracker.{json,md}`（均为本任务此前新建的未跟踪文件）。Task 3.10 冻结文件未改 | `fyp/docs/development_issue_register.{json,md}`、`backend/scripts/render_issue_register.py` | `tests/test_issue_register.py::test_register_is_the_single_authoritative_list`、`test_markdown_view_is_generated_from_json` | PASS；`--check` OK |
| S-5 | 新增 U-11 | 已登记：P1、Expected S2 Fixture Hash Mismatch、Open、IMP-401，并附完整哈希。历史 fixture 未修改 | register 中的 `U-11` 条目 | `test_issue_register.py::test_u11_entry_fields`、`test_u11_fixture17_hash_evidence_is_current` | PASS |
| S-6 | 依赖复现 | 新增 `backend/requirements-lock.txt`，含全部 27 个已安装第三方包，并标注直接或传递依赖。`requires-python` 收紧为 `>=3.13`，并加入 3.13/3.14 classifiers。依赖管理方案（pyproject + pip）不变 | `backend/requirements-lock.txt`、`backend/pyproject.toml` | `tests/test_dependency_lock.py`（2 项）；另在 `/tmp` 新建 venv 按锁文件安装，`pip freeze` 与锁文件逐行一致，该环境中 310/310 通过 | PASS |

**S-1 测试明细**（`tests/test_protected_paths.py`）：

- 默认调用、不传 `protected_paths`：`test_default_call_without_protected_paths_blocks_player_outcome`。覆盖 5 种写法：gold、带前缀的 hp、整个 inventory、inventory 子键、对 gold 使用 `__DELETE__`。
- 传空列表也无法关闭保护：`test_empty_protected_paths_cannot_disable_system_protection`。
- 父路径覆盖：`test_parent_path_replacement_is_blocked_even_with_unchanged_child`，即使整体替换 `player_state` 时子值未变也被拒绝。
- 追加保护范围（运行态）：`test_caller_paths_extend_system_protection`。覆盖叶子写入、父对象写入，并验证追加后系统保护仍然生效、去重顺序正确。
- 追加保护范围（内容操作）：
  - `test_caller_protected_entity_blocks_content_operations`：覆盖 update、deactivate、remove；
  - `test_content_parent_and_child_overlap_with_protected_field`：覆盖空父字典、删除父字段、嵌套子路径、实体 remove，以及不相关字段仍放行；
  - `test_caller_protected_domain_blocks_create`。
- 根路径限制已保证的部分：
  - `test_structurally_unwritable_roots_are_exactly_the_non_state_fields`：若契约新增根字段会失败；
  - `test_unwritable_roots_unreachable_by_runtime_adjustments`：7 个根 × 4 种路径写法；
  - `test_unwritable_roots_unreachable_by_content_operations`。
- 调用方传入非法路径：`test_invalid_caller_protected_paths_fail_closed`。覆盖相对路径、空串、空段、空白、未知根，以及误传单个字符串。
- 系统集合与冻结设计对齐：`test_system_paths_are_the_runtime_entries_of_frozen_immutable_paths`。
- 黄金路径与失败样例：
  - `test_golden_bundle_passes_with_default_protection`：fixture 16 哈希仍然复现；
  - `test_failure_fixture_rejected_by_default`：gold 写入样例在不传参数时即被拒绝。集成步骤 F2 也改为不传参数。
- 原有测试的调整：`test_runtime_adjustments.py` 中有 4 处原本写 `hp`/`gold`，现在会被默认保护拦截。它们改为写 `max_hp`，测试的仍是同一机制（无有效变化、不可穿越标量、类型不兼容、输入不变）。断言没有放宽。

**S-2 说明**：

- **为何不能用 dict 相等**：Python 中 `{"x": True} == {"x": 1}` 和 `1 == 1.0` 都成立。比较器先比较 JSON 类型（null、boolean、number、string、array、object；bool 不算 number），再比较值。只有规范哈希也无法区分的数值形式（`10` 与 `10.0`、`4e-7` 与 `0`）被视为合法规范化。字符串必须完全一致；对象比较键集合；数组比较长度和顺序；非有限数和非 JSON 对象一律报告。见 `test_python_equality_is_not_type_aware_but_the_comparator_is`。
- **边界 1（原始输入经 Pydantic 解析）**：对 WorldSnapshot 和 ContentUpdateBundle 的原始 JSON 分别比较 `model_dump(mode="json", exclude_unset=True)`，有差异即返回 `REJECTED_INVALID_INPUT/INPUT_NORMALIZATION_CHANGED`，并给出路径和类别。
  - `test_world_snapshot_input_normalisation_rejected`、`test_bundle_input_normalisation_rejected`：各覆盖字符串转数字、整数转布尔、布尔转整数、空白裁剪。每个用例先证明 Pydantic 本身接受该输入。
  - `test_canonical_numeric_input_is_accepted`：`max_hp: 100.0`、`base_world_version: 2.0` 被接受。
  - `test_reference_fixtures_are_already_canonical`：现有样例不受影响。
- **边界 2（补丁后候选经 Pydantic 校验）**：`test_candidate_normalisation_rejected` 覆盖相同四类情况；`test_candidate_canonical_numeric_normalisation_is_accepted` 证明 `float` 与 `int` 两种写法得到相同候选哈希。这一边界仍然必要，因为 `ContentOperation.patch` 与 `RuntimeAdjustment.value` 在契约中是 `Any`，输入边界看不到实体字段类型。
- **已构造模型的限制**：调用方传入已构造的 Pydantic 模型时，原始 JSON 已无法恢复，因此无法检查输入规范化。处理方式是接受该模型并给出 `RAW_INPUT_UNAVAILABLE` warning（`test_prebuilt_models_skip_the_input_check_with_a_warning`，该测试同时证明同样内容以原始 JSON 传入时会被拒绝）。**规定**：后续 FastAPI 端点和 LLM 输出解析必须把原始 JSON（dict）传给 `process_bundle`，或在自身边界调用 `json_type_aware_diff` 后再构造模型，不得先 `model_validate` 再传模型。

**S-3 核查结果**：

| 情况 | 原有测试 | 本次补充或修正 |
|---|---|---|
| 未声明的临时 ID 映射 | 引用了既无 create 也无映射的 `$tmp_*`：`test_unresolved_temp_id` | **修正缺陷**：`temp_id_map` 中有映射但没有对应 create 时，原先会被静默使用，可能把引用别名到已有实体。现在报 `TEMP_ID_MAPPING_WITHOUT_CREATE`：`test_undeclared_temp_id_mapping_rejected` |
| 多个临时 ID 映射到同一永久 ID | 同领域：`test_two_temp_ids_mapping_to_same_stable_id` | **修正缺陷**：跨领域原先不检测，现在全局唯一：`test_two_temp_ids_mapping_to_same_stable_id_across_domains` |
| 与既有实体冲突 | 同领域：`test_collision_with_existing_permanent_id` | **修正缺陷**：与其他领域的 S1 实体冲突原先不检测：`test_mapping_collides_with_existing_entity_in_another_domain` |
| 非法格式 / 领域不兼容 | `target_id` 格式：`test_malformed_temp_id_rejected` | 新增 `test_illegal_mapping_format_rejected`（6 例：键格式、值为 `$tmp_`、空值、含 `.`、含空格与大写）。新增 `STABLE_ID_PATTERN`，因为永久 ID 会作为点分路径段使用。新增 `test_domain_incompatible_temp_reference_rejected`（3 例：物品临时 ID 放进区域字段、区域临时 ID 作 NPC 操作目标、区域临时 ID 作 `npc_runtime` 键），报 `TEMP_ID_DOMAIN_MISMATCH` |
| 叙事文本不被替换 | `test_narrative_text_is_not_rewritten` | 新增 `test_dialogue_and_reason_text_mentioning_temp_ids_is_not_rewritten`：对话节点文本、操作 `reason`、描述字段 |

永久 ID 的领域交叉引用（非 `$tmp_*`）仍属 IMP-602 的引用完整性校验。

### 复用

- 模型：`docs/Task_3.10_Unified_Architecture/contracts/models/*.py`，原样复制。
- 补丁语义：`recursive_merge`、`flatten_dot_paths`、`paths_overlap` 及 create/update/deactivate/remove/noop 语义，取自参考 `patch_processor.py` 和 `validator.py`。
- 导出：`export_schemas.py` 的 `$schema`、`$id`、`x-contract-version` 规则。
- 测试：参考 `test_contracts.py` 的 4 项、`test_patch_semantics.py` 的 4 项（迁移为 pytest）。参考 `test_contracts.py` 的第 5 项检查参考 schema 目录，已由 `test_schema_export.py` 针对生产 schema 替代。
- 样例：9 份 Task 3.10 样例复制到 `backend/tests/fixtures/`，生产测试不读取 `docs/` 中的模型代码。
- 系统保护集合：取自冻结 `EngineCapabilities.immutable_paths` 的运行态条目。

### 相对参考实现的修改（均为向后兼容的修复或收紧，全部有回归测试）

| # | 位置 | 参考行为 | 问题 | 本次行为 | 兼容性 |
|---|---|---|---|---|---|
| 1 | 哈希 | `json.dumps` 默认允许 NaN/Infinity | 产生非标准 JSON，Godot 无法复现 | 抛出 `CanonicalizationError` | 仅影响非法输入 |
| 2 | 哈希 | 先判断 `is_integer()` 再 `round(x, 6)`，`4e-7` 输出为 `0.0` | 与“整数浮点归一化为整数”的规则矛盾，跨语言易分歧 | 先 round，结果为整数则输出 int | 36 份历史快照哈希全部不变（仅 17 号原本就不一致，见 U-11） |
| 3 | 哈希 | 未知类型原样传给 `json.dumps` | 错误信息不明确 | 明确抛错 | 仅影响非法输入 |
| 4 | `$tmp_*` | 对任何整串匹配的字符串或键做替换 | 可能误改非 ID 字段；运行态路径段 `npc_runtime.$tmp_x` 不被解析 | 只改写契约声明的 ID 字段，包括运行态路径段与 ID 键字典；非 ID 字段残留记为 warning | 现有样例结果不变（fixture 16 复现） |
| 5 | `$tmp_*` | 不检查格式错误、稳定 ID 冲突、与 S1 冲突、无 create 的映射、领域兼容 | 静默错误或别名 | 报 `INVALID_TEMP_ID`、`INVALID_TEMP_ID_MAPPING`、`DUPLICATE_STABLE_ID`、`TEMP_ID_COLLIDES_WITH_EXISTING`、`TEMP_ID_MAPPING_WITHOUT_CREATE`、`TEMP_ID_DOMAIN_MISMATCH`；稳定 ID 全局唯一 | 收紧；`docs/Task_3.10_Unified_Architecture/` 中全部 13 份 ContentUpdateBundle 在新规则下都没有临时 ID 错误（只读检查） |
| 6 | 投影 | 返回 dict 和错误列表，即使有错也返回部分候选 | 部分结果可能被误用；U-01 | 任一失败时 `candidate_world=None`，并带结构化状态 | 新服务接口（参考函数未被生产代码使用） |
| 7 | 投影 | 不验证 S1 自身哈希，不限制基线阶段 | 被篡改的 S1 可能被接受 | 要求 `S1_POST_PLAYER_ACTION` 且 `state_hash` 可复算 | 收紧 |
| 8 | 写冲突 | 只在 `validator.py`（IMP-602）检查；投影静默 last-write-wins | MI-006 | 冲突检测函数移入 `patch_semantics.py`，PatchProcessor 先检查再应用 | IMP-602 可复用同一函数 |
| 9 | 写冲突 | `remove` 只记录 `status`；运行态父路径整体替换被展开为叶子 | update 与 remove 同一目标、父对象替换与子路径写入，结果都依赖顺序 | `remove` 占用整个实体路径；运行态父路径按整体值比较子路径 | 收紧，见测试 |
| 10 | 运行态 | 缺失中间路径自动创建空 dict；可写任意根 | 可构造非法结构 | 根必须是 `RuntimeState` 字段；缺失父路径报错；不能穿过列表或标量；可选 `runtime_state.` 前缀被接受（`dev_rq2_002` 使用此写法） | 收紧 |
| 11 | 候选 | 无规范化检查 | Pydantic lax 强转或去空白会让 Python 与 Godot 看到的值不同 | 校验后按 exclude_unset 导出，与原始候选做 JSON 类型感知比较，有差异即报 `CANDIDATE_NORMALIZATION_CHANGED`（研究人员已确认 fail-closed） | 契约模型本身仍是 lax，未改合法输入范围 |
| 12 | API | 无 | — | 使用 SDS 规定的 `/v1/health`，未使用任务书示例中的 `/health` | — |
| 13 | 保护路径 | 参考 Validator 只在传入 `EngineCapabilities` 时检查 `immutable_paths` | 调用方漏传即无保护 | 玩家结果路径始终受保护，调用方只能追加；非法保护路径被拒绝 | 收紧；全部 Task 3.10 成功样例不写这些路径 |
| 14 | 输入 | 不检查原始输入规范化 | `"10"`、`1`→`true`、空白会被静默改写，S1 或 Bundle 的含义可能变化 | `INPUT_NORMALIZATION_CHANGED`；已构造模型给出 `RAW_INPUT_UNAVAILABLE` warning | 收紧；全部参考样例已是规范 JSON（有测试） |

### 未实施（按任务边界）

Godot WorldRegistry、Exporter 和 PatchApplier，以及以下全部 RQ1/RQ2 和实验机制均未实施：

- 真实 LLM Client、Single-Agent Baseline、LLM Manager；
- Scheduler、专业 Agent、完整冲突检测；
- Semantic Validator、Reachability、Repair；
- Experiment Runner。

`validator.py`、`scheduler.py`、`repair_engine.py`、`metrics_and_isolation.py` 及其 25 项参考测试没有迁移，留在 `docs/` 作为冻结基线。TaskPlan、AgentOutput、RepairPlan、ValidationReport 等只作为数据契约迁入，对应机制并未实现。`POST /v1/world/update` 未实现。本次修订没有提前开发 IMP-401 的任何内容。

## B. Changed Files

本任务没有修改任何已跟踪文件。`git diff --stat` 中唯一的条目是仓库根目录的 `.DS_Store`（macOS Finder 元数据）。本任务的任何命令都不写这个文件，因此保持原样，未还原也未提交。新增文件如下（`.venv*`、`__pycache__`、`*.egg-info` 由 `backend/.gitignore` 忽略）。

| 路径 | 用途 |
|---|---|
| `backend/pyproject.toml` | 依赖声明（范围）；`requires-python >=3.13`；包 `app`；pytest 配置 |
| `backend/requirements-lock.txt` | **新增**：实际测试环境的精确快照（27 个第三方包，含直接与传递依赖） |
| `backend/README.md`、`backend/.env.example`、`backend/.gitignore` | 使用说明；仅 host/port；忽略本地环境 |
| `backend/app/__init__.py`、`backend/app/main.py` | FastAPI 应用 |
| `backend/app/core/version.py` | `CONTRACT_VERSION`、`SCHEMA_VERSION`、Schema 方言 |
| `backend/app/core/hashing.py` | 唯一的规范化哈希实现 |
| `backend/app/core/json_compare.py` | **新增**：递归 JSON 类型感知比较器 |
| `backend/app/contracts/{__init__,common,world,coordination,validation_repair,experiment}.py` | v1.2.0 权威契约（`CONTRACT_REGISTRY` 含 22 项） |
| `backend/app/contracts/schema_export.py` | Schema 生成与漂移检查 |
| `backend/app/services/patch_semantics.py` | 合并语义、路径工具、写冲突规则 |
| `backend/app/services/temp_ids.py` | 契约感知的两阶段 `$tmp_*` 解析（本次增加映射与领域检查） |
| `backend/app/services/patch_processor.py` | `process_bundle()`、`PatchResult`、`PatchStatus`、`SYSTEM_PROTECTED_PATHS`（本次增加默认保护和输入规范化） |
| `backend/schemas/*.schema.json`（22） | 生成的 JSON Schema（本次未变） |
| `backend/scripts/_bootstrap.py` | 脚本直接运行时把 backend 加入 `sys.path`（基于 `__file__`） |
| `backend/scripts/export_schemas.py` | `--out`、`--check` |
| `backend/scripts/generate_hash_vectors.py` | 生成或检查哈希向量（向量本次未变） |
| `backend/scripts/run_integration_check.py` | Python 数据链验证（F2 改为默认保护） |
| `backend/scripts/render_issue_register.py` | **新增**：由 JSON 生成问题清单 Markdown，支持 `--check` |
| `backend/test_vectors/canonical_hash_vectors.json` | 15 个跨语言向量 |
| `backend/tests/fixtures/*.json`（9） | Task 3.10 样例副本 |
| `backend/tests/{__init__,conftest}.py` 与 13 个 `test_*.py` | 测试（新增 `test_protected_paths`、`test_normalization`、`test_issue_register`、`test_dependency_lock`） |
| `fyp/docs/development_issue_register.json` | **新增**：全局权威问题清单 |
| `fyp/docs/development_issue_register.md` | **新增**：由上面的 JSON 自动生成 |
| `fyp/docs/phase6/IMP-601_Implementation_Report.md` | 本报告 |

已删除：`fyp/docs/phase6/issue_tracker.json`、`issue_tracker.md`。它们是本任务上一轮新建、从未被跟踪的文件，内容已并入全局清单。

## C. Contract Compatibility

- **迁移模型**：`common`、`world`、`coordination`、`validation_repair`、`experiment` 五个模块全部迁移。逐行 diff 只有模块 docstring、`CONTRACT_VERSION` 改为从 `app.core.version` 导入、哈希函数迁到 `app.core.hashing` 后再导出，以及 `__init__` 的 `__all__` 扩充。字段、必填与可选、默认值、枚举、Union、校验器全部不变。本次修订没有改动契约。
- **契约数量**：22 份逻辑契约，涵盖：
  - World：WorldSnapshot、EngineCapabilities、PlayerObservation、WorldContext，以及 RuntimeState、WorldHistory 等子模型；
  - 七领域实体，以及 Condition、Effect；
  - ContentOperation、RuntimeAdjustment、ContentUpdateBundle（`temp_id_map`、内联溯源）；
  - RQ1 / RQ2 / 实验契约。
- **Schema 数量**：22 份，与 `docs/.../contracts/schemas/` 逐字节一致（`test_production_schemas_structurally_equal_task310_reference`；`--check` OK）。
- **与 v1.2.0 的差异**：契约层无差异。行为差异只在服务层（见 A 节修改表）。
- **样例兼容性**：
  - 27 份 Task 3.10 历史样例（含列表型的 `08_agent_outputs`、`11_conflict_records`）全部通过生产模型；
  - 3 个迁移世界通过校验，哈希可复算；
  - 对 `15_repaired_content_update_bundle` 的投影与 `16_repaired_candidate_world` 完全相同，哈希为 `sha256:48267959…2342`，在默认保护下仍然成立；
  - S1 与三份 bundle 样例都是规范 JSON，不触发输入规范化检查。
- **兼容性风险**：
  1. 模型仍是 lax 类型（例如 `"45"` 会被转成 `45`）。这是 v1.2.0 原行为。PatchProcessor 在原始输入和候选两个边界都会 fail-closed，但其他直接使用模型的模块必须遵守 A.1 S-2 的原始 JSON 规定。
  2. `RuntimeAdjustment.path` 在 v1.2.0 中是点分字符串（SDS 中“路径数组”指一组 path-scoped 调整），本次保持不变。
  3. S1 哈希以已设置字段（exclude_unset）计算。如果在 Python 中手工构造 WorldSnapshot 而省略默认字段，其哈希与包含默认值的导出不同。Godot 导出器应导出它参与哈希的全部字段。
  4. `17_expected_s2_world_snapshot.json` 的 `state_hash` 与其内容不一致，已登记为 **U-11**（见 F 节）。文件未修改。
  5. `09_aggregated_candidate_bundle`（含悬空区域引用）在结构上合法，PatchProcessor 返回 `CANDIDATE_STRUCTURALLY_VALID`。悬空引用属于 IMP-602 的语义和引用校验。
  6. 系统保护会拒绝任何写入玩家 `hp`、`gold`、`inventory` 或整体替换 `player_state` 的 Bundle。v1.2.0 设计中这些路径本就是 `immutable_paths`，因此不改变合法内容范围。若将来设计允许内容生成修改它们，需要修改冻结设计，而不是在调用时关闭。

## D. Test Results

| 项 | 值 |
|---|---|
| 支持的 Python | CPython 3.13 与 3.14（`requires-python = ">=3.13"`）。3.11 和 3.12 未测试，因此不再声明支持 |
| 实际测试的 Python | 3.13.18（`backend/.venv`）；3.14.9（`backend/.venv314`）；3.13.18（`/tmp` 中按锁文件新建的临时 venv，验证后已删除） |
| 依赖 | 见 `backend/requirements-lock.txt`。两个解释器的 `pip freeze --exclude-editable` 完全相同。主要版本：fastapi 0.165.0、starlette 1.10.0、pydantic 2.14.4、pydantic-core 2.50.5、uvicorn 0.55.0、pytest 9.2.0、httpx 0.29.0、jsonschema 4.26.0 |
| 安装 | `python3.13 -m venv .venv && .venv/bin/python -m pip install -r requirements-lock.txt && .venv/bin/python -m pip install --no-deps -e ".[dev]"` |
| 测试命令 | 在 `/tmp` 下执行 `backend/.venv/bin/python -m pytest backend/tests -q`，并以 `.venv314` 重复 |

| 解释器 | Exit Code | PASS | FAIL | ERROR | SKIP |
|---|---|---|---|---|---|
| 3.13.18（`.venv`） | 0 | 310 | 0 | 0 | 0 |
| 3.14.9（`.venv314`） | 0 | 310 | 0 | 0 | 0 |
| 3.13.18（按锁文件新建） | 0 | 310 | 0 | 0 | 0 |

唯一的 warning 是 Starlette 对 TestClient 依赖 `httpx` 的 `StarletteDeprecationWarning`，不影响结果。

各文件测试数：

| 文件 | 数量 | 本次变化 |
|---|---|---|
| `test_contracts.py` | 57 | — |
| `test_schema_export.py` | 36 | — |
| `test_hashing.py` | 30 | — |
| `test_patch_processor.py` | 43 | — |
| `test_runtime_adjustments.py` | 30 | 4 处写入路径由 `hp`/`gold` 改为 `max_hp`（见 A.1 S-1） |
| `test_temp_ids.py` | 26 | +13 |
| `test_protected_paths.py` | 37 | 新增 |
| `test_normalization.py` | 35 | 新增 |
| `test_issue_register.py` | 4 | 新增 |
| `test_dependency_lock.py` | 2 | 新增 |
| `test_portability.py` | 5 | — |
| `test_api.py` | 4 | — |
| `test_integration.py` | 1 | — |
| **合计** | **310** | +91 |

开发过程中出现过的失败：

- 首轮：3 项失败。测试数据中的 `$tmp_x` 本身不符合临时 ID 格式，以及同领域重复创建先被 `DUPLICATE_CREATE` 捕获，已修正测试数据。
- 本次修订中：
  - 接入默认保护后，4 个原有测试因写入 `hp`/`gold` 被拦截，属于预期行为，已改写为写 `max_hp`；
  - 新测试中有 2 处测试自身的错误：已构造模型用例错误地对强转后的原始数据重算了哈希；父路径用例错误地期望报告全部 3 个保护路径，而实现报告第一个命中的路径。两处均已修正测试本身；
  - `test_markdown_view_is_generated_from_json` 最初依赖测试执行顺序（在锁文件新建的环境中暴露），已改为以子进程在临时工作目录运行脚本。

以上处理都没有删除断言或放宽验收标准。

其他实际执行的命令（均在 `/tmp` 工作目录下运行，退出码均为 0）：

- `export_schemas.py --check`：Schema check OK。
- `generate_hash_vectors.py --check`：Hash vectors up to date。
- `render_issue_register.py --check`：OK。
- `run_integration_check.py`（3.13 和 3.14）：15/15 steps passed，包括：
  - S1 加载、输入验证、版本与哈希一致；
  - 临时 ID `$tmp_quest_smuggler_trail` 映射为 `quest_smuggler_trail`；
  - 3 个操作和 1 个运行态调整已应用；
  - 候选通过完整 WorldSnapshot 校验，哈希等于 fixture 16；
  - S1 不变；
  - 失败用例：过期版本被 `STALE_WORLD_VERSION` 拒绝；gold 写入在**不传 `protected_paths`** 时被 `PROTECTED_PATH_WRITE` 拒绝。两种情况都不产生候选，S1 不变。
- 锁文件复现：在 `/tmp` 新建 venv，执行 `pip install -r requirements-lock.txt`，`pip freeze --exclude-editable` 与锁文件逐行 diff 为空。
- uvicorn 实际启动（首轮执行，本次修订未改动 `app/main.py`）：`GET /v1/health` 返回 200，`GET /v1/contracts/version` 返回 200，`POST /v1/world/update` 返回 404。

未执行：

- Godot（任何形式）；
- 跨语言哈希对比；
- 真实 LLM；
- Python 3.11 和 3.12；
- `docs/` 中参考测试的重跑（不属于生产代码）。U-11 取证时只以 `PYTHONDONTWRITEBYTECODE=1` 只读调用了参考哈希函数，之后 `git status docs` 为空。

## E. Acceptance Matrix

| AC | 结果 | 证据 |
|---|---|---|
| AC-601-01 Backend Project | PASS | `backend/pyproject.toml` 可编辑安装；锁文件可复现；uvicorn 实际启动；测试独立运行 |
| AC-601-02 Authoritative Contracts | PASS | 契约位于 `backend/app/contracts`；`test_no_docs_imports_or_sys_path_hacks_in_app`；`test_app_imports_without_docs_tree_on_path` |
| AC-601-03 Contract Compatibility | PASS | 字段零差异（逐行 diff）；27 份历史样例和 3 个世界通过；行为差异记录在 A 节 |
| AC-601-04 Schema Generation | PASS | 22/22 导出；Draft 2020-12 `check_schema` 通过；与 live model 一致；与参考逐字节一致；`--check` OK |
| AC-601-05 Canonical Hash | PASS（Python 侧） | 30 项哈希测试；15 个向量复算（`--check` OK）；fixture 17 不一致已登记为 U-11，未用作期望值 |
| AC-601-06 Patch Processing | PASS | create、update、deactivate、remove、noop、合并、数组替换、null、`__DELETE__` 测试；fixture 16 在默认保护下复现 |
| AC-601-07 Temporary IDs | PASS | 26 项测试：原有 13 项，加上未声明映射、跨领域重复和冲突、映射格式、领域不兼容、对话和 reason 文本不改写（A.1 S-3） |
| AC-601-08 State Isolation | PASS | 成功和失败两种情况下比较输入（dict 与 model 两种形式）的深拷贝；集成步骤 12 和 F3 |
| AC-601-09 Stale Input Rejection | PASS | `STALE_WORLD_VERSION`、`BASE_HASH_MISMATCH`、`S1_HASH_INVALID`、`BASE_STAGE_INVALID` 测试；集成步骤 F1 |
| AC-601-10 Runtime Adjustments | PASS | 30 项运行态测试，加上 37 项保护路径测试。默认保护覆盖叶子、子键、父路径替换和删除；纯运行态更新不被当作 No-op |
| AC-601-11 Candidate Validation Boundary | PASS | 非法候选返回 `REJECTED_CANDIDATE_INVALID` 且无候选；候选与原始输入两个边界的类型感知规范化检查共 35 项测试。U-01 本身仍为 Open，待 IMP-602 |
| AC-601-12 FastAPI Startup | PASS | TestClient 4 项测试，加上真实 uvicorn 启动与 curl 探测 |
| AC-601-13 Portability | PASS（生产范围） | `test_portability.py` 5 项；新脚本 `render_issue_register.py` 在临时工作目录运行通过。`docs/` 中两个历史脚本仍为 U-08 剩余项 |
| AC-601-14 Regression Tests | PASS | 310/310，3.13.18 与 3.14.9 均通过，按锁文件新建的环境也通过 |
| AC-601-15 Scope Control | PASS | 本任务未修改任何已跟踪文件（唯一 diff 为 Finder 写入的 `.DS_Store`，未触碰）；未改 Godot、`project.godot`、本地化、`docs/` 或 Task 3.10 冻结文件；未实现 RQ1/RQ2 或 IMP-401 |
| AC-601-16 Next Task Readiness | PASS | 见 H 节；U-11 已明确交给 IMP-401 |

补充要求验收：

| 要求 | 结果 | 证据 |
|---|---|---|
| S-1 默认基础保护（P0） | PASS | A.1；`test_protected_paths.py` 37/37；集成 F2 |
| S-2 输入及输出规范化检查（P0） | PASS | A.1；`test_normalization.py` 35/35 |
| S-3 临时 ID 映射验证 | PASS | A.1；`test_temp_ids.py` 26/26；修正 4 个实际缺陷 |
| S-4 全局缺陷清单位置 | PASS | `fyp/docs/development_issue_register.json`；`--check` OK；phase6 中没有其他清单 |
| S-5 新增 U-11 | PASS | register 中的 U-11 条目；`test_u11_*` 2 项 |
| S-6 依赖复现 | PASS | `requirements-lock.txt`；`test_dependency_lock.py` 2 项；`/tmp` 重建一致 |

## F. Issue Status

权威来源：`fyp/docs/development_issue_register.json`。Markdown 视图为同目录的 `development_issue_register.md`，由脚本生成。本报告不另行维护问题清单。摘要：

- **U-01**：Open。PatchProcessor 输出边界（完整模型校验和类型感知规范化检查）已实现并单测，正式关闭需要 IMP-602 集成验收。
- **U-08**：Open。生产 backend 已实现并单测；`docs/` 中两个历史脚本按研究人员决定未改。
- **U-11（新增）**：P1，Expected S2 Fixture Hash Mismatch，Open，主任务 IMP-401。
  - fixture：`docs/Task_3.10_Unified_Architecture/examples/end_to_end_success/17_expected_s2_world_snapshot.json`（文件 SHA-256 `c20adab212d769c916c54b371d3060f1f9bfc15b79d89d9120a9d517f7ca4ddc`，最后提交 `947a016`，`S2_COMMITTED`，`world_version` 3）；
  - 原始记录：`sha256:c926ef6bcca91c7cd33348ad4d58aedee81ebcf39dfc50f3d31bad048068592d`；
  - 重新计算：`sha256:62bd808191bb0623a080f8e28992a7376a04e9169524e6f8a6325c5b5e5c8434`；
  - 生产哈希服务与冻结参考实现算出相同的重算值，因此问题在 fixture 本身而非算法；
  - fixture 未修改。
- **U-02 至 U-07、U-10**：Open，不在本任务范围。
- **U-09**：Not Verified。
- **MI 条目**：MI-006、007、010、017 为 Unit-tested（生产实现）；MI-009 为 Unit-tested（契约层）；MI-013 为 Implemented（仅 state_stage 部分）；MI-016 为 Addressed in Design（Python 侧已单测，并注明 U-11）。

## G. Known Limitations

- 当前只是 Python 后端基础设施，没有游戏端到端闭环。
- 尚未完成 Godot 集成，跨语言哈希一致性未验证（IMP-401）。V11 向量（超过 2^53 的整数）是已知的 Godot 浮点风险。
- 未接入真实 LLM，没有任何模型调用。
- 未实现完整 Validator（IMP-602）。以下内容 PatchProcessor 都不判断：
  - 依赖 S1 状态的玩家结果保护：死亡 NPC 复活、已击败遭遇重置、已完成任务逆转；
  - 不可变历史 ID；
  - 玩家所在区域停用；
  - 悬空跨实体引用（永久 ID 的领域交叉引用）；
  - 可达性与语义一致性。
- 系统内置保护只覆盖设计中固定的玩家结果路径（`hp`、`gold`、`inventory`）。其他路径（例如特定世界标记或实体）仍需调用方通过 `protected_paths` 追加，例如传入 `EngineCapabilities.immutable_paths`。整体替换 `player_state` 一律被拒绝，即使受保护子值未变；这是有意的保守行为。
- 调用方传入已构造的 Pydantic 模型时，无法检查原始输入规范化，只给出 `RAW_INPUT_UNAVAILABLE` warning。后续 API 和 LLM 边界必须传原始 JSON（A.1 S-2）。
- 未实现 RQ1/RQ2 机制。迁移的 TaskPlan、AgentOutput、RepairPlan、ValidationReport 只是数据类型。
- 操作按列表顺序应用。同一实体上的 create 与 update 只在写集不冲突时允许。
- 只实际测试了 Python 3.13 和 3.14，锁文件只在 macOS arm64 上生成和复现。

## H. IMP-401 Handoff

| 项 | 位置或规则 |
|---|---|
| 模型导入 | `from app.contracts import WorldSnapshot, WorldContext, PlayerObservation, EngineCapabilities, ContentUpdateBundle, CONTRACT_REGISTRY` |
| 哈希 | `from app.core.hashing import compute_world_state_hash, verify_world_state_hash, canonicalize_world_state` |
| 补丁 | `from app.services.patch_processor import process_bundle, PatchStatus, SYSTEM_PROTECTED_PATHS` |
| 规范化比较 | `from app.core.json_compare import json_type_aware_diff` |
| WorldSnapshot Schema | `backend/schemas/WorldSnapshot.schema.json` |
| WorldContext Schema | `backend/schemas/WorldContext.schema.json` |
| PlayerObservation Schema | `backend/schemas/PlayerObservation.schema.json` |
| ContentUpdateBundle Schema | `backend/schemas/ContentUpdateBundle.schema.json`（另有 `ContentOperation`、`RuntimeAdjustment`、`EngineCapabilities`） |
| 哈希向量 | `backend/test_vectors/canonical_hash_vectors.json`（15 个；每个包含 `input`、`expected_canonical`、`expected_sha256`，以及 `equals_vector` 或 `differs_from_vector` 关系） |
| 示例世界 | `backend/tests/fixtures/s0_world_snapshot.json`、`s1_world_snapshot.json`、`world_context.json`、`player_observation.json`、`expected_candidate_world.json` |
| **不得使用** | `17_expected_s2_world_snapshot.json` 中记录的 `state_hash` 不能作为 S2 期望哈希（U-11），应由真实 Godot 提交生成新的、单独命名的 S2 期望样例 |
| 契约版本 | `contract_version == schema_version == "1.2.0"`，不支持的版本应拒绝 |
| 哈希规则 | 只对 `world_version`、`state_stage`、`content_definitions`、`runtime_state`、`world_history` 计算；键递归排序；数组保序；浮点 round 6 位，整数结果输出为 int；UTF-8，无空白；`sha256:` 前缀 |
| 状态版本规则 | S0（行为前）→ S1（Godot 提交玩家行为，`world_version += 1`）→ CANDIDATE_UNCOMMITTED（Python 投影，`world_version` 与 S1 相同，`state_stage` 改变，因此哈希改变）→ S2（Godot CAS 与原子提交后递增 `world_version`） |
| 过期规则 | `base_world_version` 或 `base_state_hash` 与当前 S1 不一致时必须拒绝，不能覆盖 |
| 导出要求 | Godot 导出的 S1 必须是规范 JSON：整数字段不能输出为字符串，布尔字段不能输出为 0/1，字符串不能带首尾空白，否则 Python 返回 `INPUT_NORMALIZATION_CHANGED`。整数值的浮点形式（`10.0`）可以接受 |
| 保护规则 | Godot 提交侧应与 Python 一致地保护 `runtime_state.player_state.hp/gold/inventory`，并对 `EngineCapabilities.immutable_paths` 做父子路径重叠检查 |
| Godot 侧注意 | GDScript 中 `JSON.parse` 把数字解析为 float，需要按向量 V08 和 V09 归一化；超过 2^53 的整数不要放进世界状态；字典键按 Unicode 码点排序；中文按 UTF-8 原样输出（V04） |
| 已知限制 | 见 G 节；Python 侧 U-01 边界已就位，完整 Validator 待 IMP-602 |
