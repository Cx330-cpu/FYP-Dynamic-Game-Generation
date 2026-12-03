# IMP-401 实施报告 — Godot WorldRegistry, PlayerObservation, Export and Cross-language Hash

- 日期：2026-12-03（第 1 轮实施；同日第 2 轮针对性修订）
- 分支 / 基线：`development` @ `720c252`（IMP-601 提交）
- 引擎：Godot `4.3.stable.official.77dcf97d8`（未升级）；Python 3.13.18（`backend/.venv`）与 3.14.9（`backend/.venv314`）
- 是否提交：否。没有 commit、push、reset、clean 或切换分支；全部改动位于工作区
- 第 1 轮结论：PARTIAL（真实 WorldContext 因 EngineCapabilities 四个列表为空而 PARTIAL，登记 U-12），已被研究人员接受
- **第 2 轮结论：PASS（有受控边界）**。经授权的生产契约 v1.2.1 放宽四个列表的非空约束后，真实 Godot WorldContext 在两个解释器上通过契约校验，U-12 关闭。跨语言交换边界已形式化：Python 不再把 Godot 无法表示的数据视为可交换候选；生产读取路径上没有非预期的兼容失败。六项补充要求均有源码位置、测试名称与运行证据（K 节）。U-10、U-11 及其余开放项保持开放
- 权威问题状态：`fyp/docs/development_issue_register.json`（本报告不维护独立问题清单）
- 第 1 轮证据原样保留：`fyp/results/phase4/imp401_round1_v1.2.0/`、`fyp/results/phase4/godot_regression/imp401_worktree_round1/`

## A. Implementation Summary

### 实际完成（第 1 轮）

1. **CanonicalHash**（`Scripts/World/canonical_hash.gd`）：GDScript 版规范化哈希，算法逐项对照 `backend/app/core/hashing.py`（哈希基：`world_version`、`state_stage`（缺省 `S1_POST_PLAYER_ACTION`）、`content_definitions`、`runtime_state`、`world_history`；键按 Unicode 码点排序；浮点 `round(x, 6)` 后输出 Python `repr`；整数值浮点归一为整数；`ensure_ascii=False`；SHA-256 加 `sha256:` 前缀）。另含保留 int64 精度的 JSON 读取器 `parse_json`，对超出 int64 的整数和 U+0000 显式报错。
2. **WorldCatalog**（`Scripts/World/world_catalog.gd`）：从 5 个真实关卡场景（离树实例化后释放）提取稳定 ID 与内容定义：5 个 Region、37 个可交互对象、7 个 Encounter、9 个 Item；重复或非法 ID 显式报告（`DUPLICATE_STABLE_ID` / `INVALID_STABLE_ID`）。
3. **WorldRegistry**（`Scripts/World/world_registry.gd`，autoload，排在 `Globals` 之后）：权威世界版本、阶段、历史、观测与 Registry 自有的 `world_flags`/`encounter_runtime`；行为事务（begin/commit/fail/cancel）；S0→S1 生命周期；只读导出；CAS 前置检查；实验重置。
4. **真实行为接入**：在 9 个现有游戏脚本中加入最小钩子（宝箱、钥匙、金币、宝珠、钥匙门、受伤/击败敌人、关卡出口、玩家出生点、Globals 重置入口），原有逻辑与顺序不变。
5. **Python 导出验证工具**：`backend/app/services/godot_export_validation.py`、`backend/scripts/validate_godot_export.py`。
6. **跨语言边界向量**：`backend/scripts/generate_godot_boundary_vectors.py` 由生产 `hashing.py` 生成 1639 个边界用例与 1583 个浮点 repr 用例（`backend/test_vectors/godot_boundary_vectors.json`，`--check` 可复验）。
7. **U-09**：回归夹具新增 `--source worktree|<commit>`，用当前工程（含中文字体与本地化）构建临时工程；`game_probe.gd` 的对话断言改为读取被测 `.dialogue` 文件。
8. **U-10**：`Globals.reset_inventory_for_experiment` 与 `WorldRegistry.experiment_reset`；保留原游戏“死亡后库存不清空”的行为。
9. **Godot 探针与编排器**：`fyp/tests/imp401/`（6 个探针 + `run_imp401.py`），在临时副本中运行真实游戏并生成全部证据。

### 第 2 轮修订（本次）

1. **契约 v1.2.1**（经研究人员授权）：只移除 `valid_npc_prefabs`、`allowed_condition_predicates`、`allowed_effect_ops`、`allowed_patch_ops` 的非空约束（L 节）。
2. **跨语言交换边界**：新增 `backend/app/core/exchange.py`（复用 `json_compare` 的类型判定与路径拼接）；`PatchProcessor` 拒绝 Godot 无法表示的候选世界（`CANDIDATE_NOT_GODOT_EXCHANGEABLE`）；Godot 导出校验增加边界与版本检查；结果按四类结论分级（M 节）。哈希算法未改动。
3. **补齐的运行时保护**（K 节）：`equipped_weapon_id` 改为读取 `CombatManager` 的实际持握武器；同步钩子未提交的孤儿事务在下一帧取消，异步关卡事务在离开世界场景或 10 s 超时后取消；重置导致出生令牌失效时仍建立新基线。
4. **新增测试**：Python `test_contract_v121.py`（11）、`test_exchange.py`（8）及若干既有测试按 v1.2.1 更新；Godot 探针新增 9 项检查（武器 2、关卡重入 2、重复提交、历史窗口、孤儿事务 2、令牌恢复）。

### 复用

- 移动、碰撞、战斗（`HurtBox`/`Health`/`CombatManager`）、交互（`InteractionArea.interact`）、库存（`Globals.inventory_*` API）、场景切换（`SceneManager`）、对话（Dialogue Manager）与中文本地化全部沿用；钩子只读取或包裹这些入口。
- Python 侧直接导入生产 `app.contracts` 与 `app.core.hashing`；没有第二套模型或哈希。边界检查复用 `app.core.json_compare`。
- U-09 夹具复用 IMP-601 前已有的 `run_tests.py` 与全部原有测试用例。

### 未实施（按任务边界）

LLM、完整 Validator、RQ1/RQ2、AtomicPatchApplier 与 S2 提交、NPC/任务/对话/世界事件内容域、Condition/Effect 执行器、PatchApplier、HTTP 客户端、ECS、图/向量数据库、Redis；IMP-501、IMP-602 均未提前开发。

## B. Existing Runtime State Mapping

| 契约字段 | 真实来源（状态所有者） | 读取方式 |
|---|---|---|
| `runtime_state.player_state.gold` | `Globals.inventory.coins`（Inventory 资源） | `_capture_player` |
| `runtime_state.player_state.inventory` | `Globals.inventory` 的 keys、boss_key、sword、bow、bomb、四种 orb | 映射为 `item_*` 计数字典 |
| `runtime_state.player_state.equipped_weapon_id` | **第 2 轮修正**：`CombatManager` 当前持握的武器——弓处于激活状态（`bow._active`，仅在 State_Bow 中）为 `item_bow`，剑可见为 `item_sword`，否则 `null`。第 1 轮按“持有剑/弓”推导，与真实装备状态不符 | `_weapon_in_hand`（`world_registry.gd:451`） |
| `runtime_state.player_state.hp` / `max_hp` | 当前 `Player.health.health_data`（`Health` 组件） | `_capture_player` |
| `runtime_state.player_state.position` | `Player.global_position` 转关卡本地坐标后除以 60 px 网格 | `WorldCatalog.to_grid` |
| `runtime_state.player_state.current_region_id` | 当前关卡场景（由 `PlayerSpawn` 进入时确定） | `on_player_spawned` |
| `runtime_state.world_flags` | Registry 自有：`obj_<region>_<path>__opened/__collected/__unlocked` | 在对应钩子中写入 |
| `runtime_state.encounter_runtime` | Registry 自有：`engaged`/`defeated`，由 `HurtBox.take_damage` 前后的 `Health` 变化推导 | `begin_damage`/`commit_damage` |
| `content_definitions.regions/items/encounters` | 关卡 `.tscn`（TileMapLayer、Interactable、Enemy、LevelExit 节点）与 Inventory 字段 | `WorldCatalog.build` |
| `npc_runtime`、`quest_runtime`、`faction_affinity`、`npcs`、`quests`、`dialogues`、`world_events` | 游戏中不存在对应的契约级实体 | 导出为空，不虚构 |

所有权规则：玩家数值由游戏组件拥有，Registry 只在提交时读取，不保存第二份权威副本。`world_flags` 与 `encounter_runtime` 在原游戏中没有持久存储（拾取后节点直接释放、重新进入关卡会重载场景），因此由 Registry 拥有。重新进入关卡时这些标志按场景重载复位，与游戏实际表现一致；持久的 `Globals` 状态不会被场景定义覆盖（K 节第 3 项）。

## C. Changed Files

### 已跟踪文件修改（`git diff --stat`：45 个文件，+428/−145）

| 文件 | 作用 |
|---|---|
| `project.godot` | 注册 `WorldRegistry` autoload（+1 行） |
| `Scripts/Helpers/Globals.gd` | 受保护的 `inventory` setter + `reset_inventory_for_experiment` |
| `Scripts/Helpers/player_spawn.gd` | 区域进入事务；`await playerNode.ready` 后调用 `on_player_spawned` |
| `Scripts/Entities/Interactables/treasure_chest.gd`、`door.gd`、`level_exit.gd` | 宝箱、钥匙门（成功/失败）、关卡出口钩子 |
| `Scripts/Entities/Objects/coin.gd`、`key.gd`、`orb.gd` | 拾取钩子 |
| `Scripts/Entities/Hazards/hurtbox.gd` | 伤害前后记录 `Health` 变化 |
| `backend/app/core/version.py` | 第 2 轮：`CONTRACT_VERSION`/`SCHEMA_VERSION` = 1.2.1；`SUPPORTED_CONTRACT_VERSIONS`；`HASH_SPEC_VERSION` = 1.2.0 |
| `backend/app/contracts/world.py` | 第 2 轮：`EngineCapabilities` 四个字段移除 `min_length=1` |
| `backend/app/services/patch_processor.py` | 第 2 轮：接受受支持的版本标签；拒绝不可交换候选 |
| `backend/schemas/*.schema.json`（22 个） | 第 2 轮：由 `export_schemas.py` 重新生成（差异见 L 节） |
| `backend/scripts/generate_hash_vectors.py` | 第 2 轮：向量文件的版本取 `HASH_SPEC_VERSION`，文件字节不变 |
| `backend/tests/test_api.py`、`test_contracts.py`、`test_schema_export.py` | 第 2 轮：按 v1.2.1 更新版本期望；Schema 参照测试改为“Task 3.10 参考 + 文档化的 v1.2.1 差异” |
| `backend/scripts/render_issue_register.py`、`backend/tests/test_issue_register.py` | 显示 IMP-401 进展；第 2 轮：U-12 为唯一 Closed 项，U-10/U-11 保持开放 |
| `fyp/tests/original_game/run_tests.py`、`test_scripts/game_probe.gd` | U-09 夹具修复 |
| `fyp/docs/development_issue_register.json` / `.md` | 问题清单更新（Markdown 由脚本生成） |

### 新增未跟踪源码与测试

| 文件 | 行数 | 作用 |
|---|---:|---|
| `Scripts/World/canonical_hash.gd` | 702 | CanonicalHash 与 int64 保留 JSON 读取器 |
| `Scripts/World/world_catalog.gd` | 362 | 稳定 ID 与内容定义提取 |
| `Scripts/World/world_registry.gd` | 520 | WorldRegistry autoload（第 2 轮：v1.2.1 标签、孤儿事务取消、持握武器、令牌恢复） |
| `backend/app/core/exchange.py` | 78 | 第 2 轮：Godot 可交换性检查 |
| `backend/app/services/godot_export_validation.py` | 193 | 导出校验、类型感知比对、转移检查；第 2 轮：边界与版本检查 |
| `backend/scripts/validate_godot_export.py` | 97 | CLI（0 PASS / 2 PARTIAL / 1 FAIL） |
| `backend/scripts/generate_godot_boundary_vectors.py` | 335 | 边界向量生成器（`--check`）；第 2 轮：每个用例带 `godot_unsupported` |
| `backend/test_vectors/godot_boundary_vectors.json` | 生成文件 | 1639 边界 + 1583 浮点 + 15 原向量类型树 |
| `backend/tests/test_godot_export_validator.py` | 197 | 15 个单测 |
| `backend/tests/test_contract_v121.py` | 105 | 第 2 轮：11 个单测 |
| `backend/tests/test_exchange.py` | 93 | 第 2 轮：8 个单测 |
| `fyp/tests/imp401/run_imp401.py` | 534 | 编排器；第 2 轮：结论分级、生产 JSON 解析器扫描 |
| `fyp/tests/imp401/probes/*.gd` | 874 | `probe_base`、`hash_parity_probe`、`world_registry_probe`、`gameplay_e2e_probe`、`reset_isolation_probe`、`fixture17_probe` |

### 验证 artefacts

- 第 2 轮：`fyp/results/phase4/imp401/`（14 个结果文件、8 个日志、1 个 U-11 文件）与 `fyp/results/phase4/godot_regression/imp401_worktree/`。
- 第 1 轮（只复制、未修改）：`fyp/results/phase4/imp401_round1_v1.2.0/`、`fyp/results/phase4/godot_regression/imp401_worktree_round1/`。
- 基线：`fyp/results/phase4/godot_regression/baseline_720c252/`。

## D. Cross-language Hash Verification

### 算法对照（第 2 轮未改动）

| 规则 | Python `hashing.py` | Godot `CanonicalHash` |
|---|---|---|
| 哈希基 | 5 个字段，缺省 `state_stage` 为 S1 | `HASH_BASIS_FIELDS` + `DEFAULT_STATE_STAGE` |
| 键排序 | `sort_keys=True`（码点序） | `codepoint_less` |
| 浮点 | `round(x, 6)` → `repr`；整数值浮点 → int | `canonical_float`（大整数十进制运算实现 round-half-even）+ `py_float_repr`（最短往返） |
| 非有限数 | 拒绝 | 拒绝（`error`） |
| 字符串 | `ensure_ascii=False`，JSON 转义 | `escape_string`，与 Python 输出逐字节一致 |
| 整数 | 任意精度（可交换范围由 `exchange.py` 限定为 int64） | int64；超出范围在读取时显式拒绝 |

### 三个测试层

- **A_native**：在 Godot 中直接由类型树构建值，不经 JSON 数字解析。生产层。
- **B1_godot_json_parse**：交换 JSON 文本经 Godot 内置 `JSON.parse_string` 解析。**非生产层**，用于证明内置解析器不可用于交换数据。
- **B2_preserving_reader**：交换 JSON 文本经 `CanonicalHash.parse_json` 解析。生产层。

生产代码扫描（`godot_hash_boundary_results.json::production_json_parser_scan`，PASS）：`Scripts/` 中没有任何 `JSON.parse_string`/`JSON.new()`；只有 Dialogue Manager 插件的设置读取与更新检查使用内置解析器，不在交换路径上。

### 结论分级规则（第 2 轮）

| 结论 | 条件 |
|---|---|
| HASH_PARITY_PASS | 输入可交换，Godot 规范化文本与哈希等于 Python |
| EXPECTED_UNSUPPORTED_INPUT_REJECTION | 输入被 Python `exchange.py` 判定为不可交换，且 Godot 给出显式错误、未产出哈希 |
| UNEXPECTED_COMPATIBILITY_FAILURE | 可交换输入的哈希不同或报错；或不可交换输入却产出了哈希（静默接受） |
| NOT_VERIFIED | 该层无法构造输入（BLOCKED） |

不可交换输入一旦产出哈希即判为非预期失败，因此真实的哈希差异不会被归入“预期拒绝”。

### 15 个原有向量（`godot_hash_parity_results.json`，两轮结果相同）

| 层 | HASH_PARITY_PASS | UNEXPECTED_COMPATIBILITY_FAILURE |
|---|---:|---:|
| A_native | 15 | 0 |
| B1_godot_json_parse（非生产） | 14 | 1（V11） |
| B2_preserving_reader | 15 | 0 |

V11 在 B1 失败：内置 `JSON.parse_string` 把 2^53+1 解析为 double，精度丢失。V11 是 int64 范围内的合法输入，因此判为非预期兼容失败，而不是预期拒绝；生产路径（A、B2）15/15。预期哈希均来自 Python 生成的向量文件，没有修改（`generate_hash_vectors.py --check` 通过，向量仍标记 1.2.0）。Godot 规范化文本再由 Python 解析重算：B1 14/15、B2 15/15。

### 边界用例（`godot_hash_boundary_results.json`，1639 个/层）

第 1 轮原始状态统计（保留，`imp401_round1_v1.2.0/`）：

| 层 | PASS | FAIL | BLOCKED |
|---|---:|---:|---:|
| A_native | 1633 | 2（S06、K00） | 4 |
| B1_godot_json_parse | 1519 | 120 | 0 |
| B2_preserving_reader | 1633 | 6 | 0 |

第 2 轮分级结果：

| 层 | HASH_PARITY_PASS | EXPECTED_UNSUPPORTED_INPUT_REJECTION | UNEXPECTED_COMPATIBILITY_FAILURE | NOT_VERIFIED |
|---|---:|---:|---:|---:|
| A_native（生产） | 1629 | 4 | **0** | 6 |
| B1_godot_json_parse（非生产） | 1513 | 4 | 122 | 0 |
| B2_preserving_reader（生产） | 1629 | 10 | **0** | 0 |

浮点 repr（1583 个，含舍入边界、次正规数、负零、大指数）：1583/1583 PASS。

逐类说明：

- **Python 判定不可交换的 10 个用例**：I11、I12、I13、J08（超出 int64 的整数，`INTEGER_OUT_OF_INT64_RANGE`）；S06、K00（U+0000，`NUL_CHARACTER_UNSUPPORTED`）；NF0、NF1、NF2、J11（NaN/Infinity，`NON_FINITE_NUMBER`）。B2 拒绝的集合与 Python 判定完全相同（`unsupported_cases_python_vs_godot_b2`）。
- **A 层 NOT_VERIFIED 6 项**：4 个超 int64 整数与 2 个 NUL 用例无法在 Godot 中原生构造。第 1 轮 A 层 S06/K00 的 FAIL 原因是：原生构造前用内置 `JSON.parse_string` 载入边界容器，它会静默丢弃 U+0000，于是构造出的是另一个值。第 2 轮对 NUL 用例与超 int64 用例同样标记为 BLOCKED，不再构造一个不同的值去比较。第 1 轮 FAIL 证据保留在归档中。
- **B1 的 122 项非预期失败** = 第 1 轮的 120 个 FAIL，加上 I11、I13 两项。这两项在第 1 轮计为 PASS，因为内置解析器对超 int64 的整数产出了哈希；按第 2 轮规则，静默接受不可交换输入就是非预期失败。构成：大于 2^53 的整数被转换为 double（随机世界 R00–R14 中的 109 项，以及 I06、I07、I09、J06、J09）、F055/F057 两例浮点舍入边界、U+0000 被静默丢弃（S06、K00）、超 int64 整数被静默近似（I11、I12、I13、J08）。B1 不是生产路径，这些失败如实计为非预期失败，没有归类为预期拒绝。第 1 轮 B1 中 NF0–NF2、J11 的 PASS（显式报错）现在归为预期拒绝。
- 第 1 轮修复过一个读取器问题：键中含 U+0000 时，原先报告的是误导性的 `expected ':'`，现在报告 `NUL_CHARACTER_UNSUPPORTED`。

**Python 侧的对应保护**：`exchange.py::godot_exchange_violations` 对超出 [−2^63, 2^63−1] 的整数、字符串或键中的 U+0000、NaN/±Infinity 以及非 JSON 值给出带路径的违规；`bool` 不视为整数；不修改输入；中文和其他 Unicode、int64 边界值、有限浮点都允许。`PatchProcessor._validate_candidate` 在计算哈希后调用它，任何违规都会让候选以 `REJECTED_CANDIDATE_INVALID` / `CANDIDATE_NOT_GODOT_EXCHANGEABLE` 被拒绝，不截断、不舍入、不替换。Godot 导出校验对 S0、S1、Observation、Context 执行同一检查。

### Canonical bytes

每个用例同时比较规范化文本与 SHA-256。E 节所有真实导出由 Godot 计算 `state_hash`，Python 由同一文件重算并比较；U-11 复核中 Python 与 Godot 的 fixture 16/17 规范化文本逐字节相同。

## E. Actual Godot Runtime Verification

### 执行方式

`run_imp401.py` 把当前工作区游戏文件（449 个）复制到临时目录，加入探针，隔离 HOME，先做冷导入和热导入，再以 `--headless --fixed-fps 60` 运行各探针。冷导入日志中的字体/ProCam 图标 “Parse Error” 是首次导入时资源顺序造成的，热导入为 0 条；各探针日志中仅有与基线 `shutdown_leak` 相同的退出泄漏信息。探针通过游戏自身的公开入口驱动行为：主菜单 `play.pressed`、`InteractionArea.interact`、`HurtBox.take_damage`、`aim` 输入事件（`Input.parse_input_event`）、把玩家放到金币或出口碰撞体上、Boss 触发区 `body_entered`、对话气球输入。探针不直接写 Registry 字典。

### 真实行为（gameplay_e2e，`gameplay_e2e_run1_raw.json`）

| 观测 | 行为 | 版本 | 结果 |
|---|---|---|---|
| —（基线） | 主菜单 Play → 序章生成玩家 | 1（S0） | 无观测 |
| obs_000001 | 序章出口 → 火焰之境 | 1→2 | region_transition |
| obs_000002 | 玩家受到 3 点伤害（20→17） | 2→3 | player_damaged |
| obs_000003 | 无钥匙开门 | 3→3 | 失败观测，版本与哈希不变 |
| obs_000004 | 拾取钥匙 | 3→4 | key_pickup |
| obs_000005 | 用钥匙开门 | 4→5 | door_unlock |
| obs_000006 | 碰撞拾取金币 | 5→6 | coin_pickup |
| obs_000007 | 宝箱交互信号连发两次 | 6→7 | 只产生一次 chest_open（获得弓） |
| obs_000008 | 按住 `aim`（弓已拉开）时拾取火焰宝珠 | 7→8 | orb_pickup；S1 `equipped_weapon_id` = `item_bow` |
| obs_000009 | 松开 `aim` 后敌人第一次受击 | 8→9 | enemy_engaged；S1 `equipped_weapon_id` = `null` |
| — | 敌人第二次受击（无运行态变化） | 9 | 事务取消，无观测 |
| obs_000010 | 敌人致命一击 | 9→10 | enemy_defeated |
| obs_000011 | 火焰之境出口 → 水流之境 | 10→11 | region_transition |
| obs_000012 | Boss 触发后致命一击 | 11→12 | enemy_defeated |
| obs_000013 | Boss 后炸弹宝箱 | 12→13 | chest_open |
| obs_000014 | 水流宝珠 | 13→14 | orb_pickup |

拉弓与松弓本身不是被观测的行为（游戏中没有对应钩子），因此持握状态的变化与位置漂移一样并入下一次 S0，不单独产生差异（见 K 节第 1 项）。

### 导出与 Python 验证（`python_export_validation_result.json`）

以 obs_000007（宝箱获得弓）作为样例导出：

- `actual_world_s0.json`：v6，`S0_PRE_PLAYER_ACTION`，`sha256:f30b9063…`（与第 1 轮相同）
- `actual_player_observation.json`：2 个已提交差异（`inventory` {}→{`item_bow`:1}；宝箱 `__opened` false→true）。第 1 轮还有一条 `equipped_weapon_id` null→`item_bow`，那是按持有物推导造成的错误差异，第 2 轮已消除
- `actual_world_s1.json`：v7，`S1_POST_PLAYER_ACTION`，`contract_version`/`schema_version` 1.2.1，`sha256:599a865f…`（第 1 轮为 `sha256:e3159c8b…`；变化只来自 `equipped_weapon_id` 由 `item_bow` 改为真实的 `null`，版本标签不在哈希基中）
- `actual_world_context.json`：`contract_version` 1.2.1；`checkpoint_type`、`request_id`、完整 S1、观测与真实 EngineCapabilities（`valid_tile_themes` = [`ground_tileset`]，`valid_enemy_prefabs` = [`spike_spin`]，7 个物品预制体，4 个 `immutable_paths`；NPC、谓词、效果、补丁操作为空）

| 检查 | 第 1 轮 | 第 2 轮 |
|---|---|---|
| WorldSnapshot S0（Pydantic + 原始 JSON 类型比对 + 哈希重算 + 边界与版本） | PASS | PASS |
| WorldSnapshot S1 | PASS | PASS（Godot 与 Python 哈希一致） |
| PlayerObservation | PASS | PASS |
| S0→观测→S1 转移 | PASS | PASS |
| WorldContext 一致性（快照等于 S1、观测等于导出） | PASS | PASS |
| WorldContext 契约校验 | PARTIAL（4 个 `too_short`） | **PASS**（`capability_gap_errors = []`，`other_errors = []`） |

CLI 退出码：第 1 轮 2（PARTIAL），第 2 轮在 `.venv`（3.13）与 `.venv314`（3.14）上均为 0，输出逐字节相同。run 1 的全部 13 个已提交转移逐一 PASS，失败观测 obs_000003 为合法观测且版本不变；Boss 击败后与最终状态的 WorldContext 均 PASS。

### WorldRegistry 探针（`world_registry_probe_results.json`，25/25 PASS）

第 1 轮 20 项：目录 ID、无目录错误、5 个区域、网格尺寸、重复 ID 检测、首次生成即基线、无观测时拒绝导出 Context、导出只读、导出为深拷贝、失败交互、无变化事务取消、所有权适配、未跟踪写入并入下一 S0、CAS、未完成事务阻止导出及嵌套 begin 被拒、取消恢复、重置后旧事务失效、`save_json` 往返、Godot 侧篡改检测、能力声明真实。第 2 轮新增 5 项：`duplicate_commit_rejected`、`history_window_policy`、`aborted_hook_cancelled`、`transition_out_of_world_cancelled`、`spawn_after_reset_creates_baseline`。

### 重置与隔离（`runtime_reset_verification.json`，PASS）

12 项进程内检查全部 PASS（第 2 轮新增 `packed_scene_does_not_overwrite_persistent_state`、`registry_mirrors_reloaded_scene`）。Run A/B 基线哈希相同（`sha256:f2f77741…`），最终哈希相同（`sha256:36a316ce…`）。跨进程：两次独立 gameplay 进程的观测序列与最终哈希（`sha256:2f706948…`）完全一致。最终哈希与第 1 轮不同，原因同样是 `equipped_weapon_id` 的修正。

## F. Regression Results

### 执行命令与结果（第 2 轮）

| 命令 | 退出码 | 结果 |
|---|---:|---|
| `run_tests.py --source 720c252 --output …/baseline_720c252`（第 1 轮，未重跑） | 0 | 56 PASS / 4 FAIL / 0 ERROR / 5 NOT IMPLEMENTED / 4 MANUAL REQUIRED / 1 NOT VERIFIED |
| `run_tests.py --source worktree --output …/imp401_worktree` | 0 | 与基线和第 1 轮逐项相同（70 个用例） |
| `run_imp401.py --regression-dir …`（最终一次） | 0 | 全部探针 COMPLETED；见 D、E 节 |
| `pytest -q -p no:cacheprovider`（3.13 / 3.14） | 0 / 0 | 388 passed / 388 passed（第 1 轮 328；1 条第三方 Starlette 弃用警告） |
| `export_schemas.py --check` | 0 | Schema 与 v1.2.1 生产模型一致 |
| `generate_hash_vectors.py --check` | 0 | 15 个哈希向量未变 |
| `generate_godot_boundary_vectors.py --check` | 0 | 边界向量与生成器一致 |
| `run_integration_check.py` | 0 | 15/15 |
| `validate_godot_export.py`（真实导出，3.13 / 3.14） | 0 / 0 | 全部 PASS |
| `render_issue_register.py --check` | 0 | Markdown 与 JSON 一致 |

（Godot 命令需设置 `GODOT_BIN`；所有 Python 命令在两个解释器上执行，结果相同。）

第 2 轮中途的一次编排器运行以退出码 1 结束：新增的历史窗口检查把多行 lambda 写在调用参数中，GDScript 解析失败，registry 探针为 NOT VERIFIED。改为普通循环后重跑，结果为上表。

### U-09 夹具

旧夹具从 `upstream-original` 标签构建工程，缺少本地化后的 `Art/Fonts/chinese_ui.tres` 和 `NotoSansSC-Subset.ttf`，复现结果为 7 PASS / 3 FAIL / 50 ERROR。新夹具从当前工作区（`git ls-files` 加未忽略的未跟踪游戏文件）或指定提交（`git archive`）构建，排除 `backend/`、`fyp/`、`docs/`、审计目录、`.godot`、`.git`。对话断言改为读取被测 `.dialogue` 文件。

4 个 FAIL 在基线与两轮改动后完全相同，属于原游戏既有问题，未被隐藏：`orphan_imports`、`shutdown_leak`、`enemy_animation`、`game_probe_log`。

### 未验证

- MANUAL REQUIRED 4 项与 NOT VERIFIED 1 项沿用原有分类，本任务未人工游玩验证。
- 未执行真实 HTTP、LLM、S2 提交（不在范围内）。

## G. Acceptance Matrix

### AC-401（第 2 轮修订）

| AC | 第 1 轮 | 第 2 轮 | 证据 / 说明 |
|---|---|---|---|
| AC-401-01 Repository Integration | PASS | PASS | `project.godot` autoload；9 个游戏脚本钩子；真实游戏流程中产生观测 |
| AC-401-02 Existing Function Reuse | PASS | PASS | 回归 70 个用例状态与基线相同；钩子只包裹原逻辑；中文摘要与本地化保留 |
| AC-401-03 Stable Entity Registration | PASS | PASS | 37 对象、7 遭遇、5 区域；`catalog_duplicate_detection` |
| AC-401-04 Real Runtime State | PASS | PASS | 第 2 轮修正 `equipped_weapon_id` 来源；`equipped_not_inferred_from_ownership`、`equipped_follows_bow_in_hand` |
| AC-401-05 PlayerObservation | PASS | PASS | 14 个真实观测，含失败行为与重复交互防护 |
| AC-401-06 WorldHistory | PASS | PASS | 每次提交只追加一条，转移检查 13/13；`history_window_policy` |
| AC-401-07 State Lifecycle | PASS | PASS | S0/S1 阶段、版本 +1、差异与重算一致；`duplicate_commit_rejected`、孤儿事务取消 |
| AC-401-08 Revision Management | PASS | PASS | 只读导出不增版本；失败或无变化不增版本 |
| AC-401-09 Godot Hash Implementation | PASS | PASS | `canonical_hash.gd`（未改动） |
| AC-401-10 Existing Hash Vectors | PASS | PASS | 生产层 15/15 HASH_PARITY_PASS；B1 V11 作为非预期失败如实报告 |
| AC-401-11 Numeric and Unicode Compatibility | PARTIAL | **PASS（有受控边界）** | 生产层 0 非预期失败；10 个不可表示输入在 Python 与 Godot 两侧一致地显式拒绝；Python 拒绝此类候选；int64、中文、有限浮点均一致 |
| AC-401-12 WorldSnapshot Export | PASS | PASS | S0/S1 契约校验 PASS（v1.2.1 标签） |
| AC-401-13 WorldContext Export | PARTIAL | **PASS** | 真实 WorldContext 通过 v1.2.1 校验 |
| AC-401-14 Truthful Engine Capabilities | PASS | PASS | 未增加虚构能力；`capabilities_truthful` |
| AC-401-15 Python Contract Validation | PARTIAL | **PASS** | Snapshot、Observation、Context、原始 JSON 类型比对与边界检查全部 PASS |
| AC-401-16 Real World Hash Parity | PASS | PASS | 全部真实导出的 Godot 哈希等于 Python 重算 |
| AC-401-17 Experiment Reset Isolation | PASS | PASS | Run A/B、3 次连续重置、跨进程两轮、关卡重入、令牌恢复 |
| AC-401-18 U-09 Regression Fixture | PASS | PASS | 0 ERROR；4 个既有 FAIL 如实保留 |
| AC-401-19 U-11 Handling | PASS | PASS | 未改 fixture 16/17；未伪造 S2；U-11 保持 Open |
| AC-401-20 Backend Regression | PASS | PASS | 两个解释器各 388 passed，所有 `--check` 通过 |
| AC-401-21 Issue Traceability | PASS | PASS | U-01 至 U-12 全部保留；只有 U-12 关闭，附第 1 轮 PARTIAL 与第 2 轮 PASS 证据 |
| AC-401-22 Scope Control | PASS | PASS | 未实现 LLM、Validator、RQ1/RQ2、S2 提交、NPC/Quest/执行器/PatchApplier |
| AC-401-23 Next Task Readiness | PARTIAL | **PASS** | IMP-501 可用 S1、哈希、CAS 与通过严格契约的 WorldContext；遗留事项见 J 节 |

### 原始 IMP-401（Task 3.10）验收

| 要求 | 结果 | 说明 |
|---|---|---|
| WorldRegistry 覆盖 7 个内容域 | PARTIAL | regions、items、encounters 有真实内容；npcs、quests、dialogues、world_events 在游戏中没有契约级实体，导出为空 |
| S0/S1 导出 | PASS | E 节 |
| 跨语言哈希测试向量 | PASS（有受控边界） | D 节 |
| 路线图验收：Godot 导出 S1 通过契约校验且哈希向量一致 | PASS | S1 通过 v1.2.1 校验（v1.2.0 数据仍可读）；15 个向量在生产读取路径上 15/15 |
| 在干净 feature 分支提交并附文件清单 | NOT VERIFIED | 用户要求未经允许不提交；改动保留在 `development` 工作区，文件清单见 C 节 |
| 关联自动化测试执行并通过 | PARTIAL | AT-CON-002 相关 Python 测试通过；AT-GOD-001 的 Godot 导出与 CAS 部分已执行，原子提交、回滚和 HTTP 属于 IMP-501 |
| 更新问题状态并诚实列出未验证项 | PASS | `development_issue_register.json`；Task 3.10 冻结的 `master_issue_register.json` 未修改 |

## H. Issue Status

权威状态见 `fyp/docs/development_issue_register.json`。

- **U-01 … U-08** → Open（不在本任务范围，未改动）。
- **U-09** → Integration-tested：第 2 轮重跑回归，与基线逐项相同。
- **U-10** → Integration-tested，**不关闭**：Godot 侧重置与隔离已验证（第 2 轮又增加关卡重入、孤儿事务与令牌恢复检查）；须待正式 Experiment Runner（IMP-1001）集成验收。
- **U-11** → Open，**不关闭**：Python 与 Godot 对 fixture 17 都重算为 `sha256:62bd8081…`，记录值 `sha256:c926ef6b…` 仍无法复现；须待实际 S2 提交流程验收。v1.2.1 不影响该问题，因为版本标签不在哈希基中。
- **U-12** → **Closed**：真实 Godot WorldContext 在研究人员授权的 v1.2.1 下通过（两个解释器），相关回归全部通过。第 1 轮 PARTIAL 证据保留在登记项中。
- **MI-016** → Integration-tested（Godot 哈希一致性、交换边界与导出；真实 WorldContext PASS）；S2 提交与过期补丁处理尚未实现（只有只读 CAS 前置检查）。
- 其余 MI 项（MI-006/007/009/010/013/017）状态未变，均未关闭。

## I. Known Limitations

1. **内容域**：NPC、任务、契约级对话、世界事件为空；Dialogue Manager 对话没有映射成 `DialogueDefinition`。EngineCapabilities 如实声明对应列表为空。
2. **跨语言边界**：超出 int64 的整数、U+0000、NaN/Infinity 不可交换。两侧都显式拒绝，没有静默降级。所有交换 JSON 必须使用 `CanonicalHash.parse_json`，不能使用 `JSON.parse_string`。
3. **运行时集成**：HP 在每次进入关卡生成新玩家时由原游戏重置（保留原行为）。Registry 之外对游戏状态的写入，以及拉弓、移动等未被观测的变化，会并入下一次 S0，不单独生成观测。重新进入关卡时 `world_flags` 按场景重载复位。
4. **孤儿事务超时**：异步关卡事务在离开世界场景或 10 s 内未生成玩家时取消。超时值按 headless 运行与正常加载时间确定，不是契约参数。
5. **时间戳**：使用逻辑时钟 `epoch(2026-01-01T00:00:00Z) + event_seq` 秒，以保证确定性。
6. **未实现**：S2 提交 / AtomicPatchApplier、HTTP 客户端、LLM、RQ1/RQ2。
7. **人工项**：原回归中 MANUAL REQUIRED 与 NOT VERIFIED 项未人工验证。

### 相对计划的偏差

- 网格尺寸按实际 TileSet 为 60 px（计划假设 16 px）。
- 遭遇共 7 个（所有 SpikeSpin 敌人加最终 Boss），不止 Boss。
- 时间戳按 `event_seq` 而非物理帧推进，使时间戳只取决于事件顺序。
- 探针在计划基础上增加 `probe_base.gd` 与 `fixture17_probe.gd`。
- 离树实例化关卡时，ProCam2D 的 PCam 会在 `_init` 中创建 Camera2D；`_free_off_tree` 显式释放它，以免引入新的退出泄漏。
- 第 2 轮：经授权修改生产契约（v1.2.1），这原本超出 IMP-401 第 1 轮的边界。

## J. Next Task Handoff

| 用途 | 接口（`WorldRegistry` autoload，除非另注） |
|---|---|
| 实验重置 | `experiment_reset(overrides := {})`（同时调用 `Globals.reset_inventory_for_experiment()`） |
| 记录行为 | `begin_action(type, target_ids, region_id)` → token；`commit_action(token, summary)`；`fail_action(token, summary)`；`cancel_action(token)`；战斗用 `begin_damage(health)` / `commit_damage(record)` |
| 稳定 ID | `object_id(node)`、`encounter_id(node)`、`exit_id(node)`；`catalog`（`WorldCatalog`） |
| 读取状态 | `export_world_snapshot()` → `{ok, snapshot}` 或 `TRANSACTION_IN_PROGRESS` / `NO_COMMITTED_STATE` |
| 观测与 Context | `observations`（`{observation, s0, s1}` 列表）；`export_world_context(checkpoint_type := "")` |
| CAS 前置检查 | `check_candidate_base(base_version, base_hash)` → ok / `STALE_WORLD_VERSION` / `STATE_HASH_MISMATCH` / `TRANSACTION_IN_PROGRESS` |
| 能力声明 | `engine_capabilities()` |
| 文件输出 | `save_json(path, value)` |
| 哈希 | `CanonicalHash.compute_world_state_hash(world)`、`verify_world_state_hash`、`parse_json(text)` |
| 通知 | 信号 `committed(snapshot_version)` |
| Python 校验 | `python backend/scripts/validate_godot_export.py --s0 … --observation … --s1 … --context …` |
| Python 可交换性 | `app.core.exchange.godot_exchange_violations(value)` / `is_godot_exchangeable(value)` |
| 真实样例 | `fyp/results/phase4/imp401/actual_*.json`（GODOT_RUNTIME_EXPORTED，v1.2.1） |

版本与阶段规则：每轮重置后首次生成玩家时建立 v1（S0，无观测）。之后每个产生运行态变化的行为把版本加 1，并追加一条历史与一个观测；导出的最新快照为 S1。失败行为只记录观测，不改变版本。没有变化的事务会被取消。存在未完成事务时拒绝导出。

必须继续处理的工程问题：

1. **IMP-501**：实现 S2 提交（AtomicPatchApplier），以 `check_candidate_base` 作为 CAS 前置，并在真正提交时重新检查（见 K 节第 1 项）；所有来自后端的 JSON 必须经 `CanonicalHash.parse_json`。
2. **U-11**：真实 S2 出现后重新生成期望值。
3. **IMP-1001**：每轮调用 `experiment_reset`（U-10）；按 L 节处理 v1.2.0 历史数据。
4. 原游戏 4 个既有 FAIL（是否修复由研究人员决定）。

## K. 六项补充要求核查（第 2 轮）

| # | 要求 | 结论 | 源码位置 | 测试与运行证据 |
|---|---|---|---|---|
| 1 | Live Runtime State / Committed S1 / CAS 区分 | 已满足，未改代码 | `world_registry.gd`：`_capture_runtime`/`_capture_player`（414）读取实时状态；`last_committed` 只在 `_freeze` 中更新；`export_world_snapshot`（333）与 `check_candidate_base`（368）只读 `last_committed` | `ownership_adapter`（未提交的写入不出现在 S1）、`ownership_absorbed_into_s0`、`cas`、`pending_blocks`、`export_is_read_only`、`export_deep_copy`：PASS |
| 2 | 嵌套事务、重复提交、异常取消、节点销毁、异步换场景 | 补齐 3 项保护 | `begin_action`（128）拒绝嵌套；`commit_action`（159）一次性消费令牌；**新增** `_process`/`_cancel_orphan`（73/88）：同步钩子未在同一帧提交即取消（覆盖钩子中途出错或节点销毁），`ASYNC_ACTIONS`（31）离开世界场景或超时 10 s 取消；**新增** `on_player_spawned`（303）在令牌失效时重新开启 `region_enter` | `pending_blocks`（嵌套 begin 返回 0）、`duplicate_commit_rejected`、`aborted_hook_cancelled`、`transition_out_of_world_cancelled`、`spawn_after_reset_creates_baseline`、`cancel_restores`、`stale_after_reset`、`stale_transition_discarded`：PASS。正常游玩两轮 diagnostics 为空，未误取消 |
| 3 | PackedScene 静态定义不覆盖持久运行态 | 已满足，补充证据 | `on_player_spawned` 只复位该区域的场景生命周期标志与遭遇；`Globals.inventory` 与 `content_definitions` 不被场景改写 | `packed_scene_does_not_overwrite_persistent_state`（死亡后重入火焰之境：库存 {`item_bow`:1,`item_key`:1} 不变，内容定义规范化文本不变）、`registry_mirrors_reloaded_scene`（宝箱与钥匙节点重新出现，标志为 false，与实际节点一致）：PASS |
| 4 | `equipped_weapon_id` 来自真实装备状态 | **修复** | `_weapon_in_hand`（451），`_capture_player` 第 437 行 | `equipped_not_inferred_from_ownership`（持有弓但未拉弓：`null`）、`equipped_follows_bow_in_hand`（拉弓中提交：`item_bow`；松弓后：`null`）：PASS；样例观测差异由 3 条变为 2 条（E 节） |
| 5 | 失败 Observation 保留与历史版本策略 | 已满足，补充证据 | `fail_action`→`commit_action(record_failure=true)`：before == after，不追加历史、不增版本；`observations` 不截断；历史保留最近 `MAX_RECENT_EVENTS`（16 行，64）条，其余计入 `compressed_count`/`compressed_summary` | `failed_interaction`、gameplay obs_000003、`history_window_policy`（70 次提交后：64 条连续事件 9–72，压缩 8 条，失败观测仍在，哈希有效）：PASS |
| 6 | 实验重置隔离旧事务、Timer、延迟回调 | 已满足，补充令牌恢复 | `experiment_reset`（98）递增 `generation` 并清空 `pending`；`commit_action` 拒绝旧 generation；`on_player_spawned` 的令牌恢复 | `stale_after_reset`、`stale_transition_discarded`、`delayed_timer_isolated`（10 s 隐藏金币计时器）、`signal_connections_stable`、`repeated_resets_clean`、`spawn_after_reset_creates_baseline`：PASS |

## L. 契约 v1.2.1（U-12）

### 四个约束的变化

| 字段 | v1.2.0 | v1.2.1 | 保持不变 |
|---|---|---|---|
| `valid_npc_prefabs` | `List[str]`，`min_length=1` | `List[str]` | 必填、元素为字符串、不可为 null |
| `allowed_condition_predicates` | 同上 | `List[str]` | 同上 |
| `allowed_effect_ops` | 同上 | `List[str]` | 同上 |
| `allowed_patch_ops` | 同上 | `List[str]` | 同上 |

`valid_tile_themes`、`valid_enemy_prefabs`、`valid_item_prefabs`、`immutable_paths` 仍要求非空。空列表、缺失字段与 null 的区别由 `test_empty_is_not_missing_or_null` 验证：空列表合法，缺失报 `missing`，null 报 `list_type`。

### 模型与 Schema 差异

- 模型：`backend/app/contracts/world.py::EngineCapabilities` 四行删除 `Field(min_length=1)`；`backend/app/core/version.py` 版本常量。
- Schema（`export_schemas.py` 生成）：`EngineCapabilities.schema.json` 与 `WorldContext.schema.json` 各删除 4 个 `"minItems": 1`（共 8 行）；22 个 Schema 的 `$id` 与 `x-contract-version` 改为 1.2.1，20 处 `contract_version`/`schema_version` 默认值改为 1.2.1。版本号来自 `version.py` 的常量并由生成器写出，没有全局替换字符串。没有其他结构变化（`test_production_schemas_equal_task310_reference_plus_v121_revision` 与 Task 3.10 参考 Schema 逐项比对）。
- 没有修改 Task 3.10 冻结文件、`backend/tests/fixtures/` 或哈希向量（`git status` 无变化）。

### v1.2.0 数据兼容策略

- v1.2.1 是严格放宽：任何合法的 v1.2.0 文档在 v1.2.1 下仍然合法（`test_v120_documents_still_validate`，含 Task 3.10 `04_world_context.json`）。
- 读取方接受 `SUPPORTED_CONTRACT_VERSIONS = ("1.2.0", "1.2.1")`；其他标签（如 1.3.0）被拒绝（`test_patch_processor_rejects_unsupported_label`）。
- 写出方使用 1.2.1（模型默认值、Godot `CONTRACT_VERSION`）；PatchProcessor 生成的候选沿用基础世界的标签，不改写历史数据。

### 哈希影响

`contract_version` 与 `schema_version` 不在哈希基中，所以只改版本标签不会改变 `state_hash`（`test_contract_version_label_does_not_change_the_hash`），CAS（版本 + 哈希）也不受影响。`HASH_SPEC_VERSION` 保持 1.2.0，15 个哈希向量与边界向量文件不变（`test_original_hash_vectors_stay_v120`）。真实快照哈希相对第 1 轮的变化只来自 K 节第 4 项的 `equipped_weapon_id` 修正。

### IMP-1001 需要处理的 v1.2.0 历史数据

| 位置 | 内容 | 处理建议 |
|---|---|---|
| `docs/Task_3.10_Unified_Architecture/{examples,machine_readable,migration,contracts,scripts}` | 冻结的设计示例与迁移材料 | 不修改；按 1.2.0 只读加载 |
| `backend/tests/fixtures/*.json`（8 个） | IMP-601 测试夹具 | 不修改；作为 1.2.0 兼容性测试输入 |
| `backend/test_vectors/canonical_hash_vectors.json`、`godot_boundary_vectors.json` | 哈希规范 1.2.0 | 不迁移（哈希规范未变） |
| `fyp/results/phase4/imp401_round1_v1.2.0/` | 第 1 轮真实导出 | 作为历史证据保留；若用于实验数据集，需按 1.2.1 重新标记或重新导出 |
| `fyp/results/phase4/imp401/u11/…SYNTHETIC_FIXTURE.json` | fixture 17 的重算副本 | 保持 1.2.0，与来源一致 |
| `IMP-400_Repository_Audit/*.json` | 审计记录中的版本字段 | 不迁移 |

IMP-1001 的实验记录在写入时应同时记录数据的 `contract_version`。混合两个版本的数据集只能在 1.2.1 下统一校验，不能反向。

## M. Git Diff Summary（未提交）

- 已跟踪文件：45 个修改，+428/−145。其中游戏脚本 10 个（`project.godot` 与 9 个钩子），后端源码 3 个，Schema 22 个，后端脚本 2 个，后端测试 4 个，回归夹具 2 个，问题清单 2 个。
- 未跟踪新增：`Scripts/World/`（3 个 GDScript）、`backend/app/core/exchange.py`、`backend/app/services/godot_export_validation.py`、`backend/scripts/{generate_godot_boundary_vectors,validate_godot_export}.py`、`backend/test_vectors/godot_boundary_vectors.json`、`backend/tests/{test_contract_v121,test_exchange,test_godot_export_validator}.py`、`fyp/tests/imp401/`、`fyp/docs/phase4/`、`fyp/results/phase4/`。
- 未修改：`docs/Task_3.10_Unified_Architecture/`、`backend/tests/fixtures/`、`canonical_hash_vectors.json`、美术资源、插件、本地化文件、Godot 版本。
