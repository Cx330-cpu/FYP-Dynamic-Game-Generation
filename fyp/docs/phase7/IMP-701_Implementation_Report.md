# IMP-701 实施报告｜G1 单智能体与游戏检查点

2026-12-04，研究者审核第三轮失败分析并接受 **IMP-701 PARTIAL**。真实 Flash 共发送 3 次（另保留首次缺凭证、发送 0 次的记录），依次得到合法 no_update、两处 NPC 悬空引用、一次直接写历史 NPC 好感。三次费用合计按实报 token 和归档价表估算 US$0.010336116。mock 人工试玩 PASS。真实有效 S2 与生成后玩家交互仍待验证。当前冻结 G1 v1.1，保留 v1；下一次 Pro 工程诊断仅完成离线准备，待单独明确授权。

## 开工核对

当前工作树和唯一 worktree 均在 `development`，HEAD 与本地 `origin/development` 同指 `795204c`（IMP501通过），前一提交是 `5279ad9`（IMP602完成），再前是 `81d185a`。开工时跟踪文件无差异，唯一未跟踪文件是本次委托提示。旧交接第 1–7 节与 7.1 中的未提交判断由提交记录更新。提交名、自动化探针与研究者人工验收分别记录。历史报告中的七域独立人工试玩仍无确认记录。

已按 Task 3.10 的 IMP-701、SDS、05/08/09/12/14、机器需求表及验收矩阵与 Phase 5/6 报告核对生产调用点。相关条目为 REQ-FUNC-001/002、REQ-RT-001、REQ-DATA-001/002、REQ-VAL-001、REQ-EXP-001；AT-CON-001、AT-PAT-001/002、AT-GOD-001 及 AT-LLM-001 的 G1 部分。冻结设计中的占位状态和路径以本仓库运行结果为准。生产契约来自 `backend/app/contracts/`，读 1.2.0/1.2.1，写 1.2.1，状态哈希算法维持 1.2.0。

环境为仓库根 `project.godot`、Python 3.13.18 和 3.14.9、`/Applications/Godot.app/Contents/MacOS/Godot` 4.3.stable.official.77dcf97d8。旧报告中的 Downloads 路径已失效。Godot 沙箱内版本检查退出 134，获准在沙箱外运行本机引擎与回环 HTTP。开工交接原文为 1,504,363 字节，SHA-256 为 `8e5a8f7e9f9a8f410ff625a6bced2fe0456fd5d2225a23c5968db213372e194c`。

## 怎样试玩

在仓库根开两个终端。第一个启动本地模拟服务，第二个启动独立试玩场景。要识别本机已有的旧后端，可查看 `/v1/health` 中的 `backend_mode=contracts_validation_and_g1`。

```sh
cd backend
FYP_G1_MODE=mock FYP_LLM_REAL_CALLS=0 FYP_G1_EVIDENCE_DIR="../fyp/results/phase7/imp701/play-$(date +%Y%m%d-%H%M%S)" \
  .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

```sh
/Applications/Godot.app/Contents/MacOS/Godot --path . res://Scenes/Debug/imp701_demo.tscn
```

1. 点击开始游戏，进入序章。使用 WASD 或方向键，按界面提示推进开场对话。走到出生点右上方的开关，靠近后按空格。
2. 约 10 秒后，出生点左右出现两枚金币。走到其中一枚上拾取，HUD 会显示正在生成。要看成功路径，在原格等候片刻。要看过期路径，可在等待中取得另一枚金币。正常移动始终可用，跨格移动也可能导致最终 live CAS 拒收。
3. 成功时 HUD 显示 `MOCK_MODEL_CALL` 和新版本。到序章网格 (2,3) 附近找「巡游书记」，空格对话，选择「签下记录」。观察对话记录更新，稍后再与同一人交谈，卷号会改变。这个角色与台词是本地 mock 的稳定测试输入。
4. 查看后端输出目录的 `mock/*.json`，用 `request_id` 与 Godot 用户数据目录 `user://imp701_<run_id>.jsonl` 对照。游戏日志记录引擎结果及目标 ID 命中已变更实体的后续动作。自动化探针另外保留场景节点、气泡文本、奖励、版本及哈希证据。原 501 入口仍为 `Scenes/Debug/imp501_demo.tscn`。

生成失败时 HUD 显示原因；服务未启动可查 `HTTP_REQUEST_FAILED` 或 `HTTP_TRANSPORT_ERROR`。若输出被拒，检查后端记录中的 `model_call`、`b0`、`validation.validation_report` 与 `conflict_traces`。若服务已接受但游戏拒收，检查引擎结果的 `code` 和 `stage`。保持现有世界继续游玩即可触发下一个真实检查点。

## 实现与责任边界

| 文件 | 职责 |
|---|---|
| `backend/app/contracts/baseline.py` | 模型输出的严格类型，直接复用生产操作与运行时调整。限制来源为 `single_agent_baseline/g1`，显式弃权须为空操作。 |
| `backend/app/llm/prompts.py`、`backend/app/services/single_agent.py` | 完整 WorldContext 与七域实体 schema、可用操作、真实能力、历史保护规则与最小公共契约/运行时语义块（`SHARED_CONTRACT_AND_RUNTIME_SEMANTICS`）进入版本化提示（保留 `PROMPT_V1`，启用 `PROMPT_V1_1`）。G1 自选更新范围。复用 ModelClient、ExecutionBudget、严格 JSON 边界及 Shared Validator。 |
| `backend/app/services/g1_mock.py` | 独立的可重复试玩模型适配，按检查点世界状态生成可验证增量更新。真实模式走已配置的开发 profile。 |
| `backend/app/services/validation_envelope.py`、`backend/app/api/validate.py` | 抽取共用结果序列化。两条路由各执行一次共享验证，人工验证入口保留人工或合成来源限制。 |
| `backend/app/api/world_update.py`、`backend/app/main.py` | 提交、查询、取消、输入绑定、进程内幂等、单次检查点门控（`one_shot`）、落盘证据、服务结束时结算在途请求。 |
| `Scripts/World/checkpoint_client.gd`、`generated_checkpoint.gd`、`Scripts/Runtime/content_runtime.gd` | 共享精度保持 HTTP Reader。新增继承的异步检查点，复用 501 的 AtomicPatchApplier 与 WorldRegistry。 |
| `Scenes/Debug/imp701_demo.{gd,tscn}`、`Scenes/Debug/imp701_quest_demo.{gd,tscn}` | 从常规菜单进游戏，分别覆盖序章拾币与复用 `slice_v1` 的「药草委托」任务里程碑检查点，展示中文状态与试玩说明，按 run 记录引擎结果。 |
| `backend/tests/test_imp701.py`、`test_api.py` | 20 个 G1 专项用例（含任务里程碑预算、`PROMPT_V1` 保真、`PROMPT_V1_1` 零泄题与契约/条件语义回归）；既有 API 测试更新为 701 实际接口和输入拒绝条件。 |
| `fyp/tests/imp701/{run_imp701.py,checkpoint_probe.gd,quest_milestone_probe.gd,poll_faults.py}` | 构造隔离项目，驱动同一试玩入口（支持 `--scenario coin_pickup` 与 `--scenario quest_milestone`），部分用例在回环 HTTP 上注入丢包、迟到或持续等待。 |
| `fyp/docs/development_issue_register.{json,md}`、本报告、交接末章及 Phase 7 结果目录 | 问题、证据、验收矩阵与交接。Markdown 问题表由现有脚本生成。 |

模型编写 `decision`、`generation_intent`、`operations`、`runtime_adjustments`；操作携带来源与理由。程序从原始解析结果逐字段取出内容，从请求确定性绑定 bundle ID、request ID、两处契约版本和 S1 基版本/哈希。模型声明与原始文本均保留。临时 ID 由 PatchProcessor 的两阶段解析处理，叙述文本与未解析原包可对照。新输入要求完整，不可容纳时在发送前记录预算或上下文错误。固定 JSON 规则不预选实体、任务或剧情。模型上下文仅由正常引擎导出与生产 schema 构成。

本次运行策略为 `rq2_repair_enabled=false`，Layer A 启用默认确定性与有限功能检查，Layer B 关闭，状态 `NOT_EXECUTED`、请求数 0、金额 0。生成和启用的校验共享一次运行预算。无内容重生成、模型替补或手工替换。原始输出由 `model_call.raw_text` 保留，`b0` 是实际送验包。逐项查看结构化输出、有效更新、共享验证、引擎提交和真实交互；合法的 no-op 可获 Validator 接受，但有效生成标志为假且没有可提交信封。拒绝样本中保留 S1、候选、字段位置和理由。提供者未返回的 token 或价格按模型调用记录的 UNKNOWN 解释；预算中的预留值不作实测 token 使用。

### HTTP 与权威世界

- `POST /v1/world/update` 接收 WorldContext。单 worker 中先发布任务记录再调度生成，首次返回 202。按完整输入指纹判定幂等，运行中重复提交返回同一 202 句柄，终态返回已有结果和 200。同 ID 不同合法输入返回 409，响应无轮询句柄。
- `GET /v1/world/update/{request_id}` 与 `POST /v1/world/update/{request_id}/cancel` 使用服务返回的 `poll_url`、`cancel_url`，两者含输入收据。收据错误或 ID 不存在返回 404；非法 JSON、schema、契约版本或不匹配的 S1 返回 422，过大请求返回 413。重复取消和查询保持同一终态。已完成的请求可能已有费用，取消无法撤回上游计费。
- Godot 将运行随机 ID、重置代次、版本与 observation 绑定到 request ID，只发一次生成 POST。单次 GET 最长 5 秒，传输错误最多再试 2 次，总上限为后端配置 60 秒加 5 秒。重置、退出或新权威版本先本地失效，再尽力通知服务。进程强制终止时远端取消送达无法保证。
- Godot 对 request、来源、S1、能力、bundle 摘要复核，独立重算候选投影，隔离 staging 后在最终 live CAS 通过时发布，再导出核验 S2。版本、projection 或场景检查失败时由原 applier 原子拒收或回滚。Python 只返回候选。单机任务表保留至服务进程退出，服务重启后的跨进程幂等与多 worker 不在本实现范围内。

## 实测与复现

以下证据统一位于 `fyp/results/phase7/imp701/dev-20261204/`。复跑时使用新的输出目录，701 runner 拒绝覆盖已有目录。除注明在 backend 下运行外，命令工作目录均为仓库根。表中 `P` 表示 `backend/.venv/bin/python -B`，`G` 表示上文 Godot 可执行文件，`OUT` 是新的本次输出路径。

| 检查 / 实际命令 | 退出码与结果 | 证据 |
|---|---|---|
| 在 backend 分别以 `.venv/bin/python -m pytest -q`、`.venv314/bin/python -m pytest -q` 运行开工基线 | 0 / 0，各 663 PASS；501 历史文字记录为 662 | `baseline313.log`、`baseline314.log` |
| 同两环境 `python -B -m pytest -q` | 0 / 0，各 680 PASS，较现场基线增加 17 | `python313.log`、`python314.log` |
| 在 backend 运行 `.venv/bin/python -B -m pytest tests/test_imp701.py -q` | 0，17 PASS | `units-final.log`、`u19_synthetic.json` |
| P 依次执行 `backend/scripts/{export_schemas,generate_hash_vectors,generate_godot_boundary_vectors}.py --check` | 各 0 | `schemas.log`、`hash.log`、`boundary.log` |
| P 执行 `backend/scripts/run_integration_check.py`、`backend/scripts/render_issue_register.py --check` | 均 0，15/15 及 Markdown 同步 | `integration.log`、`issues.log` |
| P `fyp/tests/original_game/run_tests.py --godot G --output OUT`，开工与最终各一次 | 均 1，逐项均为 56 PASS / 4 FAIL / 0 ERROR / 5 未实现 / 4 人工 / 1 未核验 | `original/test_results.json`、`game-regression/test_results.json` |
| P `fyp/tests/imp401/run_imp401.py --godot G --output OUT` | 0；导出、跨进程确定性、生产 Reader 边界通过；两个历史断言 FAIL | `imp401/artefact_manifest.json`、`head401/artefact_manifest.json` |
| P `fyp/tests/imp501/run_imp501.py --godot G --output OUT` | 0，34+25+27+18+19+9 = 132 PASS；能力准入 33/33 | `imp501/artefact_manifest.json`、`imp501/capability_admission.json` |
| P `fyp/tests/imp701/run_imp701.py --output OUT` | 六组 mock（常规、推进、重置、回滚、短暂丢包、持续断线）合计 55 个断言，退出 0；另两组时间测试合计 17 个断言，退出 0；可用 `--case late --case deadline` 独立复跑 | `engine-final/summary.json`、`engine-timing/summary.json` |
| `FYP_LLM_REAL_CALLS=1` P `fyp/tests/imp701/run_imp701.py --real --output OUT`（首次缺凭证尝试） | 1，真实模式游戏动作成功，生成客户端在发送前 BLOCKED（0 发送，US$0） | `authorized-real/summary.json`、`authorized-real/requests/real/` |
| 本机终端注入 `FYP_LLM_API_KEY` + `FYP_LLM_REAL_CALLS=1 WEB_CONCURRENCY=1` 运行 `--real` | 1，7 项前置检查 PASS、`s2` FAIL；真实发送 1 次（9,727 输入 / 73 输出 tokens，估算 US$0.0030057），模型返回 `no_update`，Validator 判 `NO_UPDATE_DECLARED`，保留 S1 v2 | `../real-live-20261204/summary.json`、`../real-live-20261204/real_raw.json`、`../real-live-20261204/requests/real/` |

原游戏的四项失败分别为 `orphan_imports`、`shutdown_leak`、`enemy_animation`、`game_probe_log`。401 旧探针要求部分能力列表为空，并要求重载后仍有“未打开”的宝箱/钥匙节点；501 引擎已经声明能力、保留拾取与开箱结果。分别在当前源码与只读提取的 `795204c` 游戏树上运行同一组 401 探针，两边均在 `capabilities_truthful`、`registry_mirrors_reloaded_scene` 失败。两个 runner 的退出码均为 0，按子项报告 FAIL。历史 fixture 17 仍保留原字节；原生 Godot JSON 的已知数值反例也保留，生产链使用精度保持 Reader。

### 游戏内证据

`engine-final/normal_raw.json` 记录了引擎自动驱动的实际游戏。自动化驱动菜单按钮、与开关交互、将玩家置于拾取碰撞区、操作气泡选项，游戏代码负责金币、历史与版本。它没有直接写 Registry 生成 S1。另有一项通过方向键输入验证了等待期间能移动。

**研究者人工试玩（2026-12-04，PASS）。** 研究者在试玩后确认“已经实现了既定功能”，并观察到可以连续选择「签下记录」。本机 `backend/g1-runs/mock/` 的同一运行中可见拾币，以及 v5 和 v25 等检查点对应的签名动作。

| 步骤 | 实际观察 |
|---|---|
| 拾取第一枚金币 | 金币从 0 变 1，写入收集旗标与 `coin_pickup`；S1 v2 哈希 `cb60a8d1…884888e`。 |
| 首次模拟生成 | 一次模型适配器调用创建 `npc_g1_scribe` 与 `dlg_g1_scribe`，通过共享验证与 Godot 提交。v3 哈希 `2199c9c4…354ca92`。重复送入已成功的信封，节点、奖励和版本未增加。 |
| 使用生成内容 | 气泡显示「巡游书记」「这是第 2 卷记录」，有「签下记录」选项。选择后写入 `scribe_signed_2`，得到 `dialogue_choice` 与 S1 v4。 |
| 第二次更新 | mock 自 v4 的完整世界生成对话修改，提交 v5，哈希 `e9c94b74…c0870679`。再次交互读到「这是第 4 卷记录」。 |

`advance_raw.json` 中第二枚金币和其历史在旧请求失效后保留；`reset_raw.json` 中新代次没有旧节点、金币或历史；`rollback_raw.json` 在节点挂接后注入异常，回到注入前的精确哈希；`transient_raw.json` 中丢弃 1 次 GET 后成功；`disconnect_raw.json` 中丢弃 3 次 GET 后停止，后端已完成也没有误提交。另两项测试先让服务真实完成共享验证，再由本地代理控制传输。迟到用例在成功 GET 在途时拾取第二枚金币，Godot 丢弃迟到信封，保留 v3 的拾币历史。总超时用例持续向客户端转交原来的 running 句柄，引擎在 65,051 ms 记录超时并保留原 S1。见 `engine-timing/{late,deadline}_raw.json`。

累积 token、重试、模型配置、提示摘要、校验各阶段耗时与费用状态在各次 `requests/mock/*.json`，客户端耗时、S2 和交互在同 request ID 的引擎证据。

### 真实调用授权及失败尝试

用户明确授权开发 profile `deepseek_flash_dev`，模型 `deepseek-flash`、JSON object、thinking disabled。实验输入为序章第一枚金币后的全量 WorldContext、引擎能力和契约。最多 1 次上游请求，网络/格式重试和语义检查各 0；输入估算上限 40,000 tokens，输出硬限 2,048，60 秒后端、65 秒客户端，按仓库开发价表估算最多 US$0.01446。真实模式进程只接纳一个检查点。成功、拒绝、无变化、超时或失败即停。

已执行真实模式游戏与 HTTP，S1 v2 到达服务，模型客户端记录 `REAL_MODEL_CALL_BLOCKED / CONFIGURATION_ERROR` 与环境变量缺失。**上游 0 次，无供应商 token、无费用、无真实原始 B0。** 真实端到端验收仍未通过。没有重试直到成功。配置凭证的后端进程可按上述显式 `--real` 命令使用同一预算；凭证仅由环境注入。若结果是无可互动证据的更新，仍保留该样本。当前真实探针能自动走到实际新增/改变且可达的 NPC 对话；其他域的实际玩法需依据真实候选另行交互取证。DEC-U10 仍 Open。

两次失败的 mock 运行也保留。第一次固定帧步进使 5 秒网络计时在不到半秒的墙钟时间内到期，后端接受而引擎未提交（`engine1/`，退出 1）。改用真实时钟后，第二次探针按帧等待金币，早于游戏原有的 10 秒延迟结束（`engine2/`，退出 1）。改成等待可拾取节点并设墙钟上限后，同一入口通过（`engine3/`，退出 0）。这些失败未重写为通过。

### 真实 G1 补充验收（2026-12-04）

复核时分支为 `development @ 795204c`。交接原文长 1,510,950 字节，SHA-256 为 `b4b3d5117a2014e8b674b6c4220a0c6e2b2b36aa211d0c84d4704291ec1f06c3`，范围包括研究者 mock 人工试玩结论。

| 环节 | 真实模式证据与判定 |
|---|---|
| Godot 玩家动作与 S1 | 上次序章扳动开关并拾取第一枚金币，gold 0→1，`coin_pickup`。S1 v2，`sha256:cb60a8d159784e5cf05da4f471d810bb1847d3a1155ffeb4258480a9d884888e`。请求 ID 为 `671de5cba2c8f1350b3fc1f5_g0_req_world_arcane_quest_001_v2_obs_000001`。本轮仅做离线预检。 |
| G1 调用与计量 | 仓库中唯一真实模式请求的 `attempts=[]`、`calls_sent=0`、`unknown_usage_calls=0`。输入估算 31,903 tokens。累计发送 0 次，实际费用 US$0，供应商 usage、返回状态及延迟均无。尚余原授权 1 次，估算费用上限 US$0.01446。 |
| 验证、提交与交互 | 发送前阻断，无原始输出、B0 或候选哈希。共享验证、Godot live CAS、staging、S2 及实际生成内容的交互均为 NOT_EXECUTED。无真实候选可供离线重放。 |

runner 在临时端口启动自己的 Uvicorn，将同一 URL 以 `--backend` 传给 Godot。历史服务日志中 PID 56482 在 127.0.0.1:49758 接受健康检查、拾币 POST 和同一请求的 GET，随后退出。本轮预检沿用实际启动函数构造的解释器、工作目录和环境，仅把服务入口替换为报告凭证是否非空的子进程，并禁用端口分配。沙箱内和本机执行环境的结果均为缺失，虚拟占位值均成功继承。当前阻断在 runner 的启动环境，现有传递逻辑无需修改。

单 worker 离线复测沿用 real 路由、profile 和预算，使用进程内 MockProvider。首次拾币检查点返回 202，完成后重交相同请求返回 200，已提交的对话动作作为新检查点提交时返回 429 `BUDGET_EXHAUSTED`。合计一次模拟调用，零上游发送。游戏先提交玩家动作，随后才申请生成；历史 mock 引擎记录中可复核签名后的标志与 observation。本轮另跑 IMP-701 专项测试，17 项通过。

**凭证就绪后的唯一一次启动（已于 2026-12-04 17:44 执行完毕，原 1 次授权额度现余 0 次；未经新授权请勿再次执行）。** 在 Mac「终端」打开 zsh，进入本仓库根目录，在同一窗口执行下面整段命令。输入密钥时无回显，子 shell 结束即释放本次设置。命令自行启动后端和 Godot。指定目录若已存在，先核对其中的请求记录和服务日志，再判定额度。

```zsh
(
  read -rs 'FYP_LLM_API_KEY?请输入 DeepSeek key（隐藏输入）: ' || exit 1
  printf '\n'
  [[ -n "$FYP_LLM_API_KEY" ]] || exit 1
  export FYP_LLM_API_KEY FYP_LLM_REAL_CALLS=1 WEB_CONCURRENCY=1
  backend/.venv/bin/python -B fyp/tests/imp701/run_imp701.py --real --output fyp/results/phase7/imp701/real-live-20261204
)
```

#### 真实 G1 实机运行核验（`real-live-20261204`）

本轮核验开工时分支为 `development @ 795204c`，交接文档 `fyp/docs/FYP_Complete_Handoff.md` 开工基准长度为 `1,512,958` 字节，SHA-256 为 `a041ce3c9e14f31d0c28f2848a49ab1ea02893010a44a802ac65936ae24c1b97`（包含此前 IMP-701 交接、mock 人工试玩验收及凭证预检记录）。全仓审计确认真实请求记录共 2 条：历史 `authorized-real/`（`calls_sent=0`）与本次实机运行 `fyp/results/phase7/imp701/real-live-20261204/requests/real/a3dd04c2bc4cff4af5b34a103dc3ce8c625678825436e108c269044f792e06bb.json`（`calls_sent=1`）。原授权 1 次真实上游调用已全部消耗（剩余额度 `0` 次），本轮严格保留原始证据，未发起第二次付费请求。

同一请求 `request_id = 6f44963998b5fe9744f1821f_g0_req_world_arcane_quest_001_v2_obs_000001`（输入指纹 / 轮询收据 `a3dd04c2bc4cff4af5b34a103dc3ce8c625678825436e108c269044f792e06bb`）各环节核对如下：

| 环节 | 实机验收证据与判定 |
|---|---|
| 玩家动作与 S1 | **PASS**。Godot `4.3.stable.official.77dcf97d8` 启动 `Scenes/Debug/imp701_demo.tscn`，经主菜单（`menu: PASS`）进入 `prologue_start.tscn`（`play: PASS`），完成开场对话后扳动 `SwitchSecret`（`lever: PASS`，10 秒后生成秘密金币），物理碰撞拾取 `obj_prologue_secretcoins_coinmarker1_coin`（`coin: PASS`）。提交 `obs_000001`（`action_type="coin_pickup"`，`gold` `0→1`，`obj_prologue_secretcoins_coinmarker1_coin__collected` `false→true`，`world_history.recent_events` 追加 `event_seq=1`），形成权威 `S1_POST_PLAYER_ACTION` `v2`，`state_hash = sha256:cb60a8d159784e5cf05da4f471d810bb1847d3a1155ffeb4258480a9d884888e`（Python `validate_world_context` 独立复验 `PASS`）。检查点向本机 Uvicorn（PID `84094`，`127.0.0.1:51394`）发送 `POST /v1/world/update` 获 `202 Accepted`（`automatic: PASS`），重复请求返回 `CHECKPOINT_BUSY`（`duplicate: PASS`），6 次 `GET` 轮询期间 S1 稳定未变（客户端总耗时 `1,149` ms）。 |
| 真实 G1 输出 | **结构化调用 PASS，语义决策为 `no_update`**。Profile `deepseek_flash_dev`、请求与返回模型均为 `deepseek-flash`（`system_fingerprint = bc19ba97cbe016479903222bb1578db6`，`response_id = b8924610-191f-4d8c-9fe8-f880026b911f`，`finish_reason = "stop"`，`started_at_utc = 2026-12-04T09:44:18.534+00:00`），`response_format=json_object`、`thinking=disabled`、`max_tokens=2048`、重试 `0`、Layer B 关闭（`0` 次 / `US$0`）、RQ2 关闭。实际发送 `1` 次（`calls_sent=1`、`retries=0`、`unknown_usage_calls=0`）。输入预估 `31,903` tokens（`31,879` 字符 / `32,617` UTF-8 字节）；供应商实测返回（`REPORTED`）`input_tokens=9,727`（缓存命中 `0`）、`output_tokens=73`、`total_tokens=9,800`；模型请求耗时 `928.069` ms；按峰时上限单价估算费用 **`US$0.0030057`**（预算上限 `US$0.01446`，账单实扣未另查）。脱敏原始输出 `raw_text` 通过严格 JSON 与 `BaselineProposal` 校验：`{"decision":"no_update","generation_intent":"玩家在序章圣殿拾取了一枚秘密金币，仅改变了金币数量与一个收集标记；这是预设的拾取行为，无需生成新内容或调整既有实体。保留历史与不可变路径，不做任何补丁。","operations":[],"runtime_adjustments":[]}`。程序绑定送验包 `B0`（`bundle_id = b0_6f44963998b5fe9744f1821f_g0_req_world_arcane_quest_001_v2_obs_000001`，`bundle_sha256 = sha256:408ec2b17feb49da7214a42f21a47df7b3cd17c782c09792ff26d51512ed14a9`，`operations=[]`，`runtime_adjustments=[]`）。 |
| 共享验证 | **PASS（合法无操作 `NO_UPDATE_DECLARED`，无有效候选）**。`SharedValidator` Layer A 耗时 `9.977` ms，报告 `val_b0_6f44963998b5fe9744f1821f_g0_req_world_arcane_quest_001_v2_obs_000001_f923fd21e17b`：`input_contract`、`base_snapshot`、`bundle_engine_compatibility`、`patch_processing`（`NO_UPDATE_DECLARED`）均 `PASSED`，候选级四阶段记 `NOT_APPLICABLE`，`semantic_validation` 记 `NOT_EXECUTED`；`overall_valid=true`、`conflicts=[]`、`candidate_world=null`、`candidate_state_hash=null`。服务明确区分合法 no-op 与有效更新：`validation_accepted=true`、`generation_success=false`、`termination_status="NO_UPDATE_DECLARED"`，返回 `envelope=null`。 |
| Godot 提交 | **停于 `NO_UPDATE_DECLARED`（探针 `s2: FAIL`，未触发提交，S1 完整保留）**。客户端接收终态（`finished_1: PASS`，`ok=false, code="NO_UPDATE_DECLARED"`）；因 `envelope=null`，`AtomicPatchApplier` 未执行（`applier_log=[]`、`s2_pairs=[]`，live CAS / staging / S2 发布均未触发），探针 `s2` 断言记 `FAIL`（runner 退出码 `1`）。权威世界保持 `S1 v2`（`gold=1`，哈希 `cb60a8d1…884888e`），无节点或历史污染。 |
| 后续玩家交互 | **`NOT_EXECUTED`**。`B0` 新增与修改实体均为 `0`，无生成内容可供游戏内交互，亦无有效候选可供离线重放。 |

研究人员已审核上述结果并接受当前 **PARTIAL** 结论：对于普通秘密金币拾取行为返回 `NO_UPDATE_DECLARED` 属于合理候选判断，不修改原始证据，亦不视为 API 或集成失败。为补齐“真实 LLM 生成非空有效候选 → Shared Validator → Godot AtomicPatchApplier → 真实 S2 → 玩家实际体验生成内容”闭环，已完成下一轮具有内容演化机会的真实场景与离线预检准备（本轮真实请求发送 `0` 次）。

#### 下一轮真实测试准备：任务里程碑场景与离线预检（`quest-preflight-20261204`）

1. **场景与真实玩家行为（复用 IMP-501 `slice_v1.json`，零虚构状态）**：
   - 新增独立试玩与探针场景 `Scenes/Debug/imp701_quest_demo.tscn`（`imp701_quest_demo.gd`）及配套探针 `fyp/tests/imp701/quest_milestone_probe.gd`（`run_imp701.py --scenario quest_milestone`，默认仍保持原 `coin_pickup` 不变）。
   - **初始世界**：主菜单点击开始游戏进入 `prologue_start.tscn`（`reg_prologue`），玩家向前走一步完成开场对话后，场景通过既有确定性 `POST /v1/validate`（`MANUAL_TEST_BUNDLE`，`0` 次 LLM 调用）挂载 `fyp/tests/imp501/bundles/slice_v1.json`，提交 `S2 v3`（守林人艾琳 `(4,2)`、药师米拉 `(2,2)`、物品「月光草」「林地护符」及任务「药草委托」）。
   - **玩家操作与检查点触发**：① 到 `(4,2)` 与守林人艾琳对话选择「接受任务：药草委托」（提交 `quest_accepted` `S1 v4`，不触发生成）；② 到 `(2,2)` 与药师米拉对话选择「守林人需要一株月光草。」（提交 `dialogue_choice` `S1 v5`：获得 `item_gen_herb×1`、`herb_given=true`、米拉好感 `0→5`、任务目标 `fetch` 自动完成，不触发生成）；③ 回到 `(4,2)` 与守林人艾琳对话选择「提交任务：药草委托」（提交 `quest_completed` **`S1 v6`**，`checkpoint_type="quest_milestone"`，`gold` `0→3`，获得 `item_gen_charm×1`，`quest_gen_herb_quest.state="completed"`）。此时世界唯一任务刚完成，而艾琳当前对话仍停留在索要月光草的旧台词且其「守护圣殿周围的森林」目标尚未展开，检查点自动触发 `POST /v1/world/update`。
   - **单次调用保护**：`real` 模式或 `FYP_G1_SINGLE_CHECKPOINT=1` 下，该检查点收到终态后客户端立即锁定后续自动生成（服务端 `one_shot=True` 同时兜底），后续玩家与新生成内容的交互正常提交 `WorldRegistry` 并写入 `user://imp701_quest_<run_id>.jsonl`，不会触发第二次上游发送。

2. **Prompt 检查结论（保持 `PROMPT` v1 原文不变）**：
   - `backend/app/services/single_agent.py:18-36`（`single_agent_baseline` v1）中关于持续演化目标与合法 `no_update` 的表述平衡合理，无过度保守问题，不做大规模调优，更不强制生成操作或植入预设剧情。
   - 对照 `{entities}` Schema 与 Godot `ContentRuntime` / `RegionBuilder`，记录 3 处可选最小能力边界澄清点（源码保持 v1 未改，供研究人员按需决策）：① `Scripts/Runtime/content_runtime.gd:507-508` 拒绝非空 `items.*.effects`（无使用物品动作）；② `content_runtime.gd:471-472` 拒绝非空 `encounters.*.leader_npc_id`；③ `Scripts/Runtime/region_builder.gd:16,33-47` 仅实现 `layout_template="open_chamber"`（网格 `4..64`），`content_runtime.gd:26,457` 限制任务金币奖励 `0..99`，且 `reg_prologue` 放置新实体须位于无碰撞可行走格（如 `(3,2)`、`(2..4,3..4)`、`(5,4)` 等 26 个自由格）。

3. **离线预检实测结果（`quest-preflight-20261204/`，`0` 次真实 API 调用）**：
   - **Godot + 本地 Mock 端到端**：16/16 检查项全部 `PASS`（`menu`、`play`、`seed_slice_v1`、`warden_offer`、`quest_accept`、`herbalist_offer`、`fetch_herb`、`turn_in_offer`、`s0_s1_obs`、`automatic`、`duplicate`、`finished_1`、`s2`、`replay`、`generated_interaction`、`single_checkpoint_guard`）。
   - **状态、契约与基线零冲突**：`S0 v5`（`sha256:b46c642d…5bf6ed9e`）、`obs_000004`（`quest_completed`）、`S1 v6`（`sha256:05703f0b…5bc523a9`，`checkpoint_type="quest_milestone"`）跨语言哈希一致，`validate_world_context` 返回 `PASS`；`S1 v6` 基线引用、能力、保留旗标、空间布局与有限功能验证冲突数均为 `0`。
   - **U-19 合法演化与保护矩阵**：`S1 v6` 的 `immutable_entity_ids` 为 `['npc_gen_herbalist', 'npc_gen_warden', 'quest_gen_herb_quest']`。8 类合法演化模式（更新艾琳既有对话节点、新建对话并切换 `npc_gen_warden.active_dialogue_id`/`goals`、创建带前置的新任务、在序章空闲格新建 NPC 与物品、完整七域 `slice_v2_seven_domains` 延续、调整历史 NPC 位置/态度、调整阵营好感、创建由已提交旗标触发且含 `modify_npc_affinity` 的世界事件）在 `REAL_RUNTIME_CAPABILITIES` 下 **8/8 全部 `PASS`**；5 类受保护/边界用例（篡改已完成任务、改名历史 NPC、直接覆写历史 NPC `runtime_state` 的 `affinity_to_player`、直接改玩家金币、未物化 `npc_runtime` 子路径写入）均按设计拦截。
   - **输入长度与费用估算**：渲染后总输入 `35,922` 字符（`37,276` UTF-8 字节），保守预估 `35,946` tokens（低于 `REAL_LIMITS.max_input_tokens=40,000`，余量 `4,054` tokens）；按首轮实测分词比例折算 DeepSeek 实际输入约 `10,960` tokens。预算硬上限维持 `US$0.01446`（当前输入保守峰时上限 `US$0.0132414`；按实测分词估算单次约 `US$0.00389–0.00575`）。Python 3.13 / 3.14 全套单元测试增至 **681 passed**。等待研究人员明确授权后再发起下一次真实请求。

#### 第二次真实 G1 人工试玩核验（`real-quest-manual-20261204`，Natural Conflict Candidate）

研究者在本机使用 `PROMPT_V1` 与 `deepseek_flash_dev` 亲自执行了 `imp701_quest_demo.tscn` 人工试玩。全部原始证据保持只读未改，并将该样本归档为 **Natural Conflict Candidate**（供后续 IMP-901/902 与 Pilot 自然冲突研究使用，**暂不标记为已完成审核的 Gold Standard**）：

- **原始证据与 SHA-256**：
  - 后端唯一真实请求审计文件：`fyp/results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json`（`127,365` 字节，SHA-256 `976d5e91a4b0f8e63de769e778bdf21f79f38841ebc15fd2e4d5fdb929038463`），完整保留原始 `world_context`、`S1 v6`、`model_call.raw_text`、`BaselineProposal`（`parsed_json`）、绑定后 `b0`、`validation.validation_report` 与 `conflict_traces`。
  - Godot 人工试玩日志：原始运行日志位于本机用户目录 `user://imp701_quest_e90ac1c10d55f88fcb39a3a3.jsonl`，只读归档副本保存于 `fyp/results/phase7/imp701/prompt-v1_1-preflight-20261204/round2_godot_journal_e90ac1c10d55f88fcb39a3a3.jsonl`（`11,897` 字节，SHA-256 `dc1bb671de14bc1a01608e6133428312903deda1c76d2aeb116f9deb467a01eb`）。
- **真实玩家行为顺序与权威 `S1 v6`**：
  - `v2`（`event_seq=1`）：进入序章圣殿（`checkpoint_sync`）；
  - `v3`（`event_seq=2`）：挂载 `bnd_imp501_slice_v1`（`status="COMMITTED"`，`state_hash = sha256:051addf8102efc0dd68bdb0db11c496becdc6b24de4773bb355ee10853f20390`）；
  - `v4`（`event_seq=3`）：**先**与药师米拉（`npc_gen_herbalist`）对话选择「守林人需要一株月光草。」，获得 `item_gen_herb: 1`、`herb_given=true`、米拉 `affinity_to_player=5`（未触发生成）；
  - `v5`（`event_seq=4`）：与守林人艾琳（`npc_gen_warden`）对话接受「药草委托」，同次提交内任务目标 `fetch` 自动完成（未触发生成）；
  - `v6`（`event_seq=5`，`obs_000005`）：在玩家格 `(3,2)` 向艾琳提交「药草委托」（`action_type="quest_completed"`，`checkpoint_type="quest_milestone"`，`gold` `0→3`，背包 `{"item_gen_charm": 1, "item_gen_herb": 1}`，`quest_gen_herb_quest.state="completed"`），导出权威 `S1 v6`（`state_hash = sha256:e118e71d5193446455b1e125115bd5076ae27fec53b9993489b18e86cfbf12e6`；与自动化探针 `05703f0b…` 的差异完全来自真实游玩动作顺序 `先取草后接任务` 与站位 `(3,2)` vs `(4,3)`）。
- **API 计量、模型提案与冲突判定**：
  - `request_id = e90ac1c10d55f88fcb39a3a3_g0_req_world_arcane_quest_001_v6_obs_000005`；`calls_sent=1`、`retries=0`、Layer B `0` 次、RQ2 关闭。
  - 模型 `deepseek-flash`（`response_id = e1b82b0e-d441-4ae7-ac80-b8e9228c0503`，`system_fingerprint = bc19ba97cbe016479903222bb1578db6`，`finish_reason = "stop"`，`started_at_utc = 2026-12-04T13:08:53.785+00:00`，Prompt v1 `sha256:394b89508e252dc59fd58d17b92054fe55a8c41f1d95b3703ae689c7cc77b109`）：输入预估 `35,951` tokens，供应商实测返回（`REPORTED`）`input_tokens=11,122`（缓存命中 `4,608`、未命中 `6,514`）、`output_tokens=929`、`total_tokens=12,051`；模型耗时 `5,240.831` ms，`SharedValidator` 耗时 `12.438` ms，Godot 端到端轮询耗时 `5,561` ms；按峰时开发价表估算费用 **`US$0.003096648`**。
  - 真实模型成功识别「药草委托」已完成及艾琳旧对话过时，自主返回 `decision="update"`，`B0`（`bundle_sha256 = sha256:9592efb0adad2a13bdd61272ce59e283c02bea2406dda189b24413c396064094`）含 **4 条 `operations`**（新建 `dialogues.dialogue_gen_warden_post_quest`、更新 `npcs.npc_gen_warden`、更新 `npcs.npc_gen_herbalist`、新建 `world_events.event_gen_warden_blessing`）与 **2 条 `runtime_adjustments`**（`npc_runtime.npc_gen_herbalist.disposition_to_player="friendly"`、`world_flags.herb_quest_rewarded=true`），投影候选哈希 `sha256:ae3390b5dccca4464788002210dce29b8e463b3ae5f46024d6d3778e53b2a8a9`。
  - `SharedValidator` 中 `input_contract`、`base_snapshot`、`bundle_engine_compatibility`、`patch_processing`、`engine_compatibility`、`world_state_integrity`（U-19 零冲突通过）与 `functional_validation` 均通过，仅在 `referential_integrity` 检出 **2 条阻断冲突**：
    - `CONF-001`：`STRUCTURAL / DANGLING_REFERENCE / BLOCKING`，`content_definitions.npcs.npc_gen_herbalist.relationships.player = 'player' does not exist in npcs`（关联 `op_g1_npc_herbalist_update`）；
    - `CONF-002`：`STRUCTURAL / DANGLING_REFERENCE / BLOCKING`，`content_definitions.npcs.npc_gen_warden.relationships.player = 'player' does not exist in npcs`（关联 `op_g1_npc_warden_update`）。
  - 另检出 1 处非阻断条件语义隐患：`event_gen_warden_blessing.trigger_condition` 对未设置旗标 `warden_blessing_given` 使用 `flag_equals(..., false)`，而在 Godot `ConditionExecutor` 中未设置旗标读取值为 `null`（`json_equal(null, false) == false`）。
  - 后端返回 `termination_status="REJECTED_KEEP_S1"`、`envelope=null`；Godot 未调用 `AtomicPatchApplier`，HUD 提示保留 `v6`，任务完成状态、`gold=3`、`item_gen_charm×1`、`item_gen_herb×1` 与历史事件 100% 完整保留。
- **对照诊断完成边界声明（严禁混同正式 RQ2 修复证据）**：
  - 上一轮只读分析中曾有一次临时脚本因工具配额中断，该中断命令明确记为 **`INTERRUPTED_NOT_COUNTED_AS_PASS`**，不计入任何通过项。
  - 本轮在 `prompt-v1_1-preflight-20261204/verification.json` 中重新独立执行了 **Python 内存级诊断对照**（仅在内存中移除 `b0` 两处 `relationships.player` 后调用 `validate_update`，返回 `overall_valid=true, conflicts=[]`）；**未对剥离后的该历史候选执行 Godot `AtomicPatchApplier` 提交对照（状态明确记为 `NOT_EXECUTED`）**。上述离线对照仅用于定位根因，**绝不作为正式 RQ2 修复成功证据**（`counts_as_rq2_repair_evidence=false`）。

#### Prompt v1.1 最小契约与运行时语义澄清及离线预检（`prompt-v1_1-preflight-20261204`）

经研究者批准，在不改变 `v1.2.1` 契约、Canonical Hash `v1.2.0`、`SharedValidator`（不放宽外键检查、不自动剥离 `relationships.player`、不关闭 U-19）及 `RQ2=disabled` / `Layer B=disabled` 的前提下，完成了最小公共语义澄清与全部 10 项离线预检（`0` 次真实 API 调用）：

1. **版本保留与最小公共模块（`PROMPT_V1` vs `PROMPT_V1_1`）**：
   - `backend/app/services/single_agent.py` 完整保留原始 `PROMPT_V1`（`version="1"`，在第一轮与第二轮真实 `WorldContext` 上渲染出的 `prompt.sha256` 与历史记录逐位一致：`sha256:394b89508e252dc59fd58d17b92054fe55a8c41f1d95b3703ae689c7cc77b109`），并注册 `PROMPT_VERSIONS = {"1": PROMPT_V1, "1.1": PROMPT_V1_1}`，当前默认 `PROMPT = PROMPT_V1_1`（`version="1.1"`）。
   - 在 `backend/app/llm/prompts.py` 抽取出可供未来 G1、其他 Baseline、Manager 及专业 Agent 共用的最小公共常量 `SHARED_CONTRACT_AND_RUNTIME_SEMANTICS`（`2,542` 字符，未提前实现任何多智能体功能），`PROMPT_V1` 与 `PROMPT_V1_1` 的唯一差异即插入该公共语义块，覆盖三类客观源码事实：
     1. **NPC 关系与对玩家状态语义**：`npcs.<id>.relationships` 的键只能引用已存在或同包新建的 `npcs` 实体 ID（仅限 NPC-to-NPC），`player` 不属于 `npcs` 域；NPC 对玩家状态由 `runtime_state.npc_runtime.<npc_id>` 表达；严禁直接改写历史 NPC 的 `affinity_to_player` 或 `alive`，好感度变化须通过 `dialogue` 或 `world_event` 的 `modify_npc_affinity` Effect 表达；`runtime_adjustments` 在父字典已存在时修改子字段（`position`、`region_id`、`disposition_to_player`），父字典不存在时须写入完整 `NpcRuntimeState`（历史 NPC 保持 `alive=true, affinity_to_player=0`）。
     2. **条件与旗标语义**：Godot `ConditionExecutor` 中未设置的 `world_flags` 读取为 `null` 而非 `false`，`flag_equals` 按精确 JSON 值与类型比较（匹配未设置/`null` 用 `value=null`，仅当旗标已显式设为 `false` 时才用 `value=false`；同时如实说明 Python `functional_validation` 仅加载已存在于 `world_flags` 的键，若必做任务推进依赖新游戏旗标，应在 `runtime_adjustments` 中显式初始化该旗标）；已提交 S1 旗标不可覆写，引擎保留旗标（`__*`、`obj_*__(collected|opened|unlocked)`）不可写入或由 `set_flag` 指向。
     3. **真实引擎运行时限制**：当前无主动使用物品动作，`items.<id>.effects` 必须为 `[]`（原版法球不可 `remove_item`，`item_key` 上限 `8`）；`encounters.<id>.leader_npc_id` 必须为 `null`，单场敌人总数 `1..20`，`trigger_anchor` 须为可行走 `poi_anchors` 且周围 `ENEMY_SPREAD=3` 内有足够空闲格；生成区域仅支持 `layout_template="open_chamber"`、网格宽高 `4..64`（外圈除出口格为墙，走廊宽 `1..3`，`spawn_point`/出口/POI/常驻 NPC 须无阻挡且 4 邻域可达）；所有 NPC 坐标、POI 与静态区域新增出口须落在网格内无阻挡可行走格；`quests.<id>.rewards.gold` 范围 `0..99`（玩家金币上限 `99`）；实体 ID 全局跨域唯一；必做任务（`optional=false`）须可通过已建模出口、遭遇掉落或对话效果完成。
2. **10 项离线验证结果（见 `fyp/results/phase7/imp701/prompt-v1_1-preflight-20261204/verification.json`）**：
   - `PROMPT_V1` 与 `PROMPT_V1_1` 差异核验：`only_addition_is_shared_semantics = true`，`user` 模板未变（`"{context}"`）；
   - 零泄题与自主决策核验：扫描 25 个场景专属词与强制生成短语命中 `0` 项（`leaked_tokens=[]`），合法 `no_update` 自主权完整保留；
   - 原始非法 `B0` 复验：仍返回 `overall_valid=false`，精确报出同一 `CONF-001` 与 `CONF-002`（`DANGLING_REFERENCE`）；
   - 合法 NPC-to-NPC 关系复验：既有 NPC 互指及 `$tmp_scout -> npc_gen_scout` 双向引用通过 `SharedValidator`（`overall_valid=true, conflicts=[]`）；
   - 合法 NPC-to-player 状态与 U-19 复验：已存在父记录的 `disposition_to_player` 子路径更新、缺失父记录的完整 `NpcRuntimeState` 初始化（`alive=true, affinity_to_player=0`）及对话 `modify_npc_affinity` Effect 全部通过；缺失父记录直接写子字段仍报 `RUNTIME_PATH_PARENT_MISSING`，直接改写历史 NPC `affinity_to_player` 仍被 U-19 `IMMUTABLE_ENTITY_RUNTIME_MODIFIED` 拦截；
   - `null` vs `false` 条件语义双端复验：Python `SharedValidator` 与 Godot `ConditionExecutor`（探针新增 `flag_null_vs_false_semantics: PASS`）双端实测验证一致；
   - 运行时限制与源码一致性：对照 `content_runtime.gd`、`region_builder.gd`、`condition_executor.gd`、`effect_executor.gd` 全部 10 项常量/分支断言均为 `true`；
   - 真实请求预算余量：第二轮人工试玩 `S1 v6` 在 `PROMPT_V1_1` 下保守预估输入为 **`38,494` tokens**（上限 `40,000`，余量 `1,506` tokens），峰时费用上限 **`US$0.0140058`**（上限 `US$0.01446`），自动化探针 `S1 v6` 为 `38,489` tokens / `US$0.0140043`，序章拾币为 `34,446` tokens / `US$0.0127914`，全部在既有 `REAL_LIMITS` 预算内；
   - Python 回归与 Mock Godot 端到端集成：Python 3.13 与 3.14 各 **`683 passed`**，Schema / Hash / 15 步数据链与问题清单同步检查全部 `0` 退出；激活 `PROMPT_V1_1` 后运行 `run_imp701.py --scenario quest_milestone`（`prompt-v1_1-preflight-20261204/engine-mock/`），**17/17 检查项全部 `PASS`**，落盘审计确认 `prompt.version="1.1"`、`termination_status="VALIDATED_UPDATE"`、`s2_derivation` 通过。

**历史启动记录。第三轮 Flash 授权已经使用，以下是当时的命令。当前 Pro 诊断入口见后文。**

终端 1（启动单次真实检查点后端，隐藏输入 API Key）：
```zsh
(
  read -rs 'FYP_LLM_API_KEY?请输入 DeepSeek key（隐藏输入）: ' || exit 1
  printf '\n'
  [[ -n "$FYP_LLM_API_KEY" ]] || exit 1
  export FYP_LLM_API_KEY
  export FYP_G1_MODE=real
  export FYP_G1_ONE_SHOT=1
  export FYP_LLM_REAL_CALLS=1
  export WEB_CONCURRENCY=1
  export FYP_G1_EVIDENCE_DIR="fyp/results/phase7/imp701/real-quest-v1_1-manual-20261204/requests"
  backend/.venv/bin/python -B -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8765 --workers 1
)
```

终端 2（启动 Godot 任务里程碑场景）：
```zsh
FYP_G1_SINGLE_CHECKPOINT=1 /Applications/Godot.app/Contents/MacOS/Godot --path . -- res://Scenes/Debug/imp701_quest_demo.tscn --backend=http://127.0.0.1:8765
```

## 第三轮真实样本与研究者审核

第三轮审计及其新增归档位于 [真实运行目录](../../results/phase7/imp701/real-quest-v1_1-manual-20261204/)。[审核索引](../../results/phase7/imp701/real-quest-v1_1-manual-20261204/reviewed/review.json) 给出原始审计的 JSON 指针、文件校验值和判定。该审计完整保存 S1、WorldContext、模型原文、BaselineProposal、B0、所有验证记录和计量。归档中的 [渲染消息](../../results/phase7/imp701/real-quest-v1_1-manual-20261204/reviewed/rendered_prompt.json) 由冻结模板、契约及原始上下文重新渲染，逐消息重算得到调用记录的哈希 `sha256:3dd22ae9ec6682ebe345013e85ba36955674cb335af37b1e27c7571993505340`。[Godot JSONL](../../results/phase7/imp701/real-quest-v1_1-manual-20261204/reviewed/imp701_quest_7b502dc150e96be0db1fc2a2.jsonl) 与本机原件逐字节相同，其中 G1 的报告与后端一致。

第三轮先向艾琳接任务，再向米拉取月光草，最后提交并获得 3 金币和护符。第二轮先取草再接任务。两轮最终 observation、七域内容、运行态和能力均相同；完整 WorldContext 的差异仅为请求 ID、S1 哈希及两项历史事件的类型、摘要和实体引用。[逐字段差异](../../results/phase7/imp701/real-quest-v1_1-manual-20261204/reviewed/round2_world_context_diff.json)

第三轮请求 `7b502dc150e96be0db1fc2a2_g0_req_world_arcane_quest_001_v6_obs_000005` 使用 `deepseek_flash_dev / deepseek-flash`，一次发送，零重试。供应商实报 11,746 输入（128 命中 / 11,618 未命中）、623 输出。请求 4,044.518 ms，Godot 等待 4,283 ms；费用按历史价表估算 US$0.004233768。模型更新艾琳对话，创建艾琳运行态并初始化主线旗标。三个变更项中仅 `adj_g1_warden_affinity` 命中 `CONF-001 / IMMUTABLE_ENTITY_RUNTIME_MODIFIED`。艾琳已被玩家历史引用，原本缺少运行态记录，模型直接写入好感 10，违反已说明的初始值 0 和玩法效果路径。确定性验证正确拒绝；第二轮外键和缺键等于 false 的问题未复现。研究者接受这是模型未遵守已有规则，未发现新的通用说明缺口、误拒或已证实的工程缺陷。

第三轮作为独立 **Natural Conflict Candidate** 保存，第二轮样本单独维持。三项观察留给独立人工审核：意图称更新任务描述而 B0 无任务操作；感谢选项可能重复加好感；旗标虽被写入，对话中无条件读取。均未标为 Gold Standard。第三轮 G1 的 `AtomicPatchApplier`、S2 和后续交互未执行。HUD 显示维持 v6，JSONL 的 base hash 来自输入；拒绝后未独立重导 S1。日志中的 v3 提交属于预置委托包。

## 冻结基线与 Pro 工程诊断（已授权并执行一次，结果见第四轮）

研究者冻结 `PROMPT_V1_1`，保留 v1 和合法 `no_update`。诊断沿用完整新会话 WorldContext、药草委托、生产契约 v1.2.1、真实 EngineCapabilities、Shared Validator 和 Godot AtomicPatchApplier。进入模型的只有冻结系统消息与本轮 Godot 导出的上下文，历史候选、冲突标签、参考修复、预期剧情均不在输入中。模型和定价配置单独选择；默认开发 profile 仍为 Flash。没有隐藏修复、非法字段清洗、自动再生成。一次诊断不能支持模型优劣或正式实验模型的结论。

| 项目 | 独立诊断的安排 |
|---|---|
| Profile / API | `deepseek_pro_integration_diagnostic`，development，OpenAI-compatible Chat Completions，`https://api.deepseek.com`，模型 ID `deepseek-v4-pro`。 |
| 官方能力与版本 | 官方当前标示 DeepSeek-V4-Pro-0813，上下文 1M、输出最大 384K。使用公开模型 ID；实际服务版本和 fingerprint 待供应商响应，未验证不可变快照或账户可用性。 |
| 本次实际参数 | `json_object`、`thinking.type=disabled`、`stream=false`、`max_tokens=2048`；temperature、top_p、seed 沿用供应商默认值。不开工具。官方默认启用 thinking，两个开发配置均显式关闭。两模型默认采样实现、缓存、服务端版本和新会话的动作历史可能不同，这是端到端诊断。 |
| 预算 | 输入估算 ≤40,000，输出 ≤2,048；1 个上游请求，含失败发送；重试 0，Layer B 和 RQ2 关闭。后端总限 60 秒、客户端 65 秒，profile 请求超时 90 秒受剩余预算约束。 |
| 每百万 token 美元价 | 峰时未命中输入 1.32、命中 0.044、输出 3.96；谷时分别 0.66、0.022、1.98。工作日 UTC 01–04 和 06–10 为峰时（中国法定假日除外）。预算一律按峰时全未命中计算。usage 按供应商返回记录，峰时估算与实际账单区分。 |
| 金额 | `(40,000 × 1.32 + 2,048 × 3.96) / 1,000,000 = US$0.06091008`。按第三轮归档 S1 离线估算 38,517 tokens，输入余量 1,483，同样输出上限下为 US$0.05895252。新的请求在发送前重算。 |

官方依据（2026-12-04 核对）：[模型、版本与分时定价](https://api-docs.deepseek.com/quick_start/pricing/) · [OpenAI 格式和 Base URL](https://api-docs.deepseek.com/) · [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/) · [JSON Output](https://api-docs.deepseek.com/guides/json_mode/)。

[离线预算和 profile 快照](../../results/phase7/imp701/pro-integration-20261204/preflight/budget.json) · [启动环境与目录保护验证](../../results/phase7/imp701/pro-integration-20261204/preflight/launcher.json)。Python 3.13、3.14 各 685 项通过。专项测试将实际 SDK 传输替换为进程内 MockTransport，核验完整 WorldContext、相同 Prompt 哈希、出站 JSON/模型/参数、占位凭证、合法 no_update、重复请求幂等、第二个请求 429 和非委托检查点拦截。实测预算预留允许 40,000 tokens，40,001 tokens 或超费用限额在分派前拒绝。[本轮 Godot 4.3 药草委托 mock 回归](../../results/phase7/imp701/pro-integration-20261204/preflight/godot-mock/summary.json) 17/17 通过，覆盖 S2、生成内容交互和后续单次保护。真实 Pro 发送 0 次，费用 US$0。

### 仅在研究者明确授权一次后启动

在本机 Mac 的两个 zsh 窗口分别进入仓库根目录。终端一运行下列命令，按隐藏提示输入 key；若已在该终端安全导出则直接继承。启动器为该次授权独占创建 `pro-integration-20261204/live/` 并写日志；重复启动会停止。

```zsh
zsh fyp/tests/imp701/start_pro_diagnostic.zsh --authorized-once
```

确认终端一实际显示 Uvicorn 正监听 `127.0.0.1:8784` 后，在终端二运行：

```zsh
env -u FYP_LLM_API_KEY FYP_G1_SINGLE_CHECKPOINT=1 /Applications/Godot.app/Contents/MacOS/Godot --path . res://Scenes/Debug/imp701_quest_demo.tscn -- --backend=http://127.0.0.1:8784
```

接受艾琳的委托，向米拉取草，再向艾琳交付。等待期间保持 S1。若有效 S2 已提交，按实际变更的对话、实体或其他内容互动，记录可见效果及游戏历史。按同一 request_id 对齐 `live/requests/real/` 与 Godot 的 `user://imp701_quest_<run_id>.jsonl`，归档现场 JSONL 并核对重新导出的 S2 版本和哈希。只有上述环节齐备才申请最终验收。若无变化、解析或验证拒绝、上游错误、超时、引擎失败、交互未证实，保留原始输出、B0（如有）、验证与引擎结果并停止。已发送且无 usage 时记 UNKNOWN。若仍失败，有条件进入 IMP-801 的风险为真实有效生成未贯通、故障归因可能与架构效果混淆、历史保护公平性未判明；须由研究者显式接受缺口并单列基线结果。

## 第四轮 Pro 工程诊断结果（REJECTED_KEEP_S1，已停止付费调用）

研究者完成药草委托后，Godot HUD 显示「本次检查点未产生 S2 提交（REJECTED_KEEP_S1）。权威世界保持 v6，可继续游玩。」按既定停止条件，此后没有任何真实 API 调用。本节全部数据取自 [原始审计](../../results/phase7/imp701/pro-integration-20261204/live/requests/real/f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json)（SHA-256 `1738a00d…6c363`，未改动）、[后端日志](../../results/phase7/imp701/pro-integration-20261204/live/uvicorn.log) 和 [Godot JSONL 副本](../../results/phase7/imp701/pro-integration-20261204/round4-review/imp701_quest_67427bc550f498b2a620e217.jsonl)。

| 项目 | 实测 |
|---|---|
| 请求 | `67427bc550f498b2a620e217_g0_req_world_arcane_quest_001_v6_obs_000004`，`REAL_MODEL_CALL`，G1 1 次发送、重试 0、Layer B 0、RQ2 关闭 |
| 模型 | 请求 `deepseek-v4-pro`，供应商返回 `deepseek-v4-pro`，fingerprint `d400d062347a13495558bb956f2a0a0c`，response_id `3b8f7311-5840-47fe-ab2a-2e6f3c1f4495`，`finish_reason=stop`；不可变快照未确认 |
| 参数 | `json_object`、`thinking.type=disabled`、`max_tokens=2048`，temperature/top_p/seed 用供应商默认；openai SDK 3.63.0 |
| Prompt | `single_agent_baseline` v1.1，渲染哈希 `sha256:041a17c1…07bc9`（与第三轮差异仅来自 request_id 与 observation_id） |
| S1 | v6，`S1_POST_PLAYER_ACTION`，`sha256:c372a0f0…b730`，与第三轮完全相同；observation `obs_000004 quest_completed`（金币 0→3、获得护符、任务 completed） |
| 用量与成本 | 输入 11,740（缓存命中 0）、输出 978、合计 12,718；请求 10,261.48 ms，Godot 等待 10,491 ms，65 次轮询；峰时上限估算 US$0.01936968（预算上限 US$0.06091008） |
| 输出 | `decision=update`，3 条 Operations（更新 `npc_gen_warden` 的 goals、更新 `dialogue_gen_warden_talk` 节点、新建 `we_herb_quest_completed`）与 1 条 Adjustment（`world_flags.we_herb_quest_completed_active=true`）；B0 `sha256:1a1f4202…e96a` 与解析结果一致 |
| 验证 | `input_contract`、`base_snapshot`、`bundle_engine_compatibility` 通过；`patch_processing` FAILED，后续四个确定性阶段因无候选世界而 NOT_EXECUTED，语义层未配置 |
| ConflictRecord | 仅 `CONF-001 STRUCTURAL / CANDIDATE_SCHEMA_INVALID / BLOCKING`，`op_update_dialogue_warden_talk`，路径 `content_definitions.dialogues.dialogue_gen_warden_talk.nodes.__DELETE__`：值 `null` 不是合法 DialogueNode |
| Applier 与权威世界 | `generated_checkpoint.gd:110-112` 在终态不是 `VALIDATED_UPDATE` 时不返回 envelope，`ContentRuntime.applier.apply` 未调用；JSONL 只有预置 v3 提交和 v6 拒绝两条。HUD 读取的 `WorldRegistry.world_version` 为 6。拒绝后的 S1 未独立重导（NOT_RECORDED） |

**拒绝原因与源码。** 模型在对话更新中写入 `"nodes": {"__DELETE__": null, ...}`。补丁语义只在**值**等于 `"__DELETE__"` 时删除成员（`backend/app/services/patch_semantics.py:25-36`，Godot 端 `Scripts/World/patch_semantics.gd:37` 相同），键名为 `__DELETE__` 的成员按普通成员合并，候选因此出现一个值为 `null` 的对话节点，被领域模型拒绝。[离线回放](../../results/phase7/imp701/pro-integration-20261204/round4-review/offline_replay.json) 以相同 S1 和 Shared Validator 重放原始 B0，状态、冲突与 bundle 哈希与存档一致；同一脚本证实键形式保留 `__DELETE__` 节点、值形式才删除。按已声明的契约语义，该拒绝正确。

**未表达的契约语义（U-20）。** PROMPT v1.1 仅有「deletes a key with __DELETE__」一句，BaselineOperation 的 `patch` 是自由对象，Prompt 与 Schema 都没有展示值形式。这是一个通用的表达缺口，适用于所有架构；单个样本不能证明模型输出由该措辞导致。本轮未修改生产 Prompt，记为 U-20（Open），是否在共享语义块补一句通用说明由研究者决定。

### 四轮真实运行对照

四轮的 Prompt、S1 历史、动作顺序、模型和供应商默认采样各不相同，只能做工程层面的故障归类，不构成模型对比实验。第三、四轮 S1 完全相同，但仍是不同模型的单次样本。

| 轮次 | 配置 | 输入 / 输出 tokens | 决策与规模 | 结果 | 阻断层与归因 |
|---|---|---|---|---|---|
| 1 | Flash，v1，拾币 S1 v2 | 9,727 / 73 | no_update | `NO_UPDATE_DECLARED` | 无冲突；合法弃权 |
| 2 | Flash，v1，委托 S1 v6（先取草） | 11,122 / 929 | update，4 op + 2 adj | `REJECTED_KEEP_S1` | `referential_integrity`，2 条 `DANGLING_REFERENCE`（`relationships.player`）；v1 未说明关系键仅限 NPC，v1.1 已补充 |
| 3 | Flash，v1.1，委托 S1 v6 | 11,746 / 623 | update，1 op + 2 adj | `REJECTED_KEEP_S1` | `world_state_integrity`，1 条 `IMMUTABLE_ENTITY_RUNTIME_MODIFIED`（历史 NPC 好感预写为 10）；违反 v1.1 已明示的规则 |
| 4 | Pro，v1.1，委托 S1 v6（与第三轮相同） | 11,740 / 978 | update，3 op + 1 adj | `REJECTED_KEEP_S1` | `patch_processing`，1 条 `CANDIDATE_SCHEMA_INVALID`（`nodes.__DELETE__`）；补丁结构错误，叠加 U-20 表达缺口 |

共同点：三次非空候选都只有一个局部根因，其余内容未见确定性问题；每次都被 Shared Validator 在不同阶段正确拦截，Godot 均保持 S1，没有部分提交。不同点：阻断依次落在引用、历史状态和补丁结构三个层面；第二轮属于 Prompt 表达缺口且已修正，第三轮是明确违规，第四轮兼有模型结构错误与尚未表达的哨兵位置。四轮均无 Validator 误拒、无引擎故障。

### 离线反事实诊断（HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE）

[反事实脚本](../../tests/imp701/run_round4_counterfactual.py) 只删除 `operations[1].patch.nodes.__DELETE__` 一个成员，生产流程不变、模型调用 0 次，结果单独标记为 `HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE`，不计为 LLM 一次生成成功，也不计入 RQ2。真实 Godot 4.3 中重放人工完成委托，导出的上下文与原始 WorldContext 逐字节一致后，AtomicPatchApplier 提交 S2 v7（`sha256:1255c7a7…26c0`），Python 重算哈希与「候选 + 提交规则」推导一致。随后实际对话：greet 只显示「我已经带来了月光草。」、隐藏「药师在哪里？」；thanks_done 与 guide 文本按新节点显示；世界事件在提交后第一次玩家动作时触发一次（v7→v8），guide 选择无状态变化；金币和背包不变，没有二次奖励。3 条 Operations 与 1 条 Adjustment 全部保留，历史 NPC 的 goals 和对话节点修改通过 `world_state_integrity`。

运行记录：`run1` 探针未执行任何检查，`run2` 引擎结果与 `run3` 相同，但 `gameplay` 断言错误地要求无状态变化的选择也递增版本（`world_registry.gd:249` 规定无 delta 不递增），属测试断言问题，二者均不计为通过。断言改正后 `run3` 10/10 通过；本次复核独立重跑 [`run4-independent`](../../results/phase7/imp701/pro-integration-20261204/counterfactual/run4-independent/summary.json) 10/10 通过，S2 哈希与 run3 相同，后端日志只有 `/v1/validate`，没有生成请求。未发现隐藏运行时缺陷。

**Natural Conflict Candidate。** 第四轮独立归档为 [`NCC-IMP701-R4`](../../results/phase7/imp701/pro-integration-20261204/round4-review/natural_conflict_candidate_r4.json)，未标记 Gold Standard，待独立人工审核。冲突范围为单一成员；原始候选未到达引用、引擎兼容、历史状态和功能检查。待审核的内容观察：guide 称火焰之境的门在东边，S1 唯一出口在北缘 `(3,0)`；greet 文本在交付后仍在请求取草；thanks_done 说「拿好这些」但无效果；世界事件无条件、无效果，触发记录附在下一次对话选择中；新旗标无人读取。

### IMP-701 工程审计结论

| 问题 | 结论与依据 |
|---|---|
| A. 必须修复的工程缺陷 | 未发现。拒绝路径不调用 Applier，S1 未改；人工修正候选经真实 Applier 提交、哈希可重算、交互正常。拒绝后未重导 S1 属取证缺口，不影响结果 |
| B. 未表达的必要通用契约语义 | 有一项：`__DELETE__` 必须作为值使用（U-20，Open）。第二轮的关系键语义已在 v1.1 补充 |
| C. Schema 与 EngineCapabilities 实质不一致 | 未发现。第四轮所用操作、字段和运行时根均在已公布能力与历史可变字段内；`patch` 自由对象由领域模型兜底，是已知设计 |
| D. Validator 误拒合法候选 | 未发现。三次拒绝都对应确定性可证的违规，离线回放结果一致 |
| E. 过度严格的状态保护 | 本轮无证据。修正候选修改历史 NPC 的 goals 与对话并通过；第三轮的好感拦截与 v1.1 明示规则一致。跨架构公平性仍属 U-19 |
| F. 剩余问题是否全属正常 LLM 冲突 | 不完全。第三轮属模型违规；第四轮是模型结构错误，但存在 U-20 表达缺口，不能完全归于模型 |
| G. 保留 PARTIAL 进入 IMP-801 | 可有条件进入，前提见验收矩阵后的风险说明 |

## 验收矩阵

| 要求 | 实现与核验 | 状态与证据 |
|---|---|---|
| 完整上下文、自选七域、无答案输入、契约与操作语义、预算不足显式失败 | G1 `PROMPT_V1` / `PROMPT_V1_1`、生产模型、深层评测键筛查；HTTP 检查实际发送的完整上下文与调用数；前两轮真实调用分别读取完整 `S1 v2` / `S1 v6` 上下文并返回合法 `no_update` 与跨三域 4+2 增量提案；`PROMPT_V1_1` 通过 25 词零泄题与 `REAL_LIMITS` 预算核验 | PASS，`test_imp701.py`、`../real-live-20261204/requests/real/`、`../real-quest-manual-20261204/requests/real/`、`../prompt-v1_1-preflight-20261204/verification.json` |
| 原始 B0、严格 JSON、来源、临时 ID 与版本 | 兼容旧输入并写新版；跨域临时循环引用解析保留同名叙述；拒绝重复键、伪造来源与预算不足 | PASS，`test_imp701.py`、`engine-final/requests/mock/`、`../real-quest-manual-20261204/requests/real/` |
| 共享 Validator、五种操作、U-19、无修复 | 公共投影和 staged checks；拒绝越能力、坏引用、历史身份改名；第二轮真实候选精确检出 `CONF-001`/`CONF-002` `DANGLING_REFERENCE` 并拒收；第三轮唯一报告项为历史 NPC 的直接好感写入 | PASS，`u19_synthetic.json`、`../real-quest-manual-20261204/requests/real/`、`../prompt-v1_1-preflight-20261204/verification.json` |
| 幂等、冲突输入、异步 GET、取消与终态竞态 | 四个同输入并发提交只有一次生成；冲突 409 无句柄；无效收据 404；重复取消/完成后取消不改终态 | PASS，`test_concurrent_idempotency_and_bound_result`、`test_cancel_before_completion` |
| 声明无更新、无有效操作、等值写、非法输出、拒绝、上游错误 | 每种终止原因可区分；失败及 no-op 的可提交 envelope 均为空；首轮真实 `no_update` 落入 `NO_UPDATE_DECLARED`，次轮真实悬空引用落入 `REJECTED_KEEP_S1`，Godot 均不提交 S2 并完整保留 S1 | PASS，`test_failure_and_no_change`、`../real-live-20261204/real_raw.json`、`../prompt-v1_1-preflight-20261204/round2_godot_journal_e90ac1c10d55f88fcb39a3a3.jsonl` |
| 真实引擎 + mock 的正常链路、重复响应、两次交互 | 拾币与任务里程碑两套场景：`S1 → G1 (v1 / v1.1) → Validator → CAS/staging → S2 → 实际交互` | PASS，`engine-final/normal_raw.json`、`../prompt-v1_1-preflight-20261204/engine-mock/summary.json`（17/17 PASS） |
| 等待可移动、过期、重置、迟到、回滚、掉线与超时 | 真实引擎检查版本、节点、背包、历史；延迟和断网用例有本地故障注入 | PASS，8 个 mock 情形共 72 个断言。见 `engine-final/summary.json`、`engine-timing/summary.json` |
| 真实引擎 + 真实模型 + 生成内容交互 | 共 4 次真实发送（Flash 3、Pro 1）。v1 拾币合法 no_update；v1 委托悬空引用拒绝；v1.1 委托预写历史好感拒绝；Pro v1.1 委托因 `nodes.__DELETE__` 补丁结构拒绝。三个非空候选分别归档为 Natural Conflict Candidate。 | **PARTIAL**。真实生成、共享验证和拒绝保持 S1 已实测；真实 LLM 产生的有效 S2 与生成内容交互均 NOT_EXECUTED。 |
| 人工修正候选的引擎贯通（诊断，不计生成成功） | 第四轮原始候选删除单一成员后，在相同 S1、Shared Validator、真实 Godot AtomicPatchApplier 下提交 S2 v7 并完成对话交互 | PASS（`HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE`，run3 与 run4-independent），不计入 G1 或 RQ2 |
| 可人工试玩入口与既定交互 | 研究者确认 mock 试玩，并完成第二、三、四轮真实任务里程碑操作。 | mock 交互 PASS；真实委托完成 PASS；真实生成后交互 NOT_EXECUTED。 |
| U-20 公共删除语义澄清（PROMPT v1.2，离线） | 共享语义块追加通用删除规则；v1、v1.1 与 R1–R4 渲染哈希可复现；Python 与 Godot 删除语义 10/10 一致；R4 原始 B0 仍被拒；值形式合法删除通过；估算输入 39,060 / 40,000 | PASS（离线），`../prompt-v1_2-preflight-20261204/verification.json`；真实模型遵守情况 NOT_VERIFIED |
| 回归、证据与问题维护 | Python 3.13/3.14（第四轮复核各 685 PASS；v1.2 后各 686 PASS）、新旧运行时、schema/hash/boundary、integration、生成表检查 | Python/501/生产边界/Prompt v1.1、v1.2 预检 PASS；401 和原游戏含上列现场基线失败；问题表新增 U-20 并通过同步检查；`backend/tests/test_issue_register.py` 的编号范围同步扩展到 U-20 |

**已完成的工程能力。** 完整 WorldContext 导出与哈希；G1 单次调用、预算与严格 JSON；原始 B0 绑定；Shared Validator 分阶段确定性检查与 ConflictRecord；异步任务、幂等、取消和超时；拒绝时保持 S1；AtomicPatchApplier 的 CAS、staging、全有或全无提交；S2 哈希跨语言重算；生成内容（对话、NPC、世界事件、旗标）的实际交互（mock 与人工修正诊断）。

**未完成的真实生成验证。** 尚无一次真实 LLM 原始候选通过验证并在游戏中提交、交互。四次样本不支持稳定性、成功率或模型优劣结论。

**必须解决的阻塞缺陷。** 无已证实的工程阻塞缺陷。U-20 是表达缺口，需研究者决定是否在所有架构共用的语义块中补充，不是代码缺陷。

**可以延期的研究问题。** U-15 长会话输入政策（四轮输入 9,727 / 11,122 / 11,746 / 11,740 tokens）；U-16 弃权计分；U-18 语义引用质量（本轮 Layer B 关闭，未测）；U-19 历史保护的跨架构公平性；U-20 删除哨兵表达；第二、三、四轮 Natural Conflict Candidate 的独立人工审核；DEC-U10 正式模型。以上均保持 Open。

**有条件进入 IMP-801 的风险。** 若以 PARTIAL 进入：G1 基线的有效提交率可能接近零，RQ1 对比可能主要测到结构/契约违规率而非内容质量；故障可能来自契约表达（如 U-20）而非架构，若只对某一架构补充说明会破坏公平性，所以任何契约文本修改都必须进入共用语义块并同时作用于所有架构；历史保护规则必须对各架构一致；模型与快照未冻结（DEC-U10），跨轮结果不可直接合并。须由研究者显式接受这些风险，并把 G1 基线结果单列。

**是否继续单智能体优化。** 建议停止。继续针对单个样本调整 Prompt 或重复付费调用，会把 G1 变成被逐例调优的基线，削弱 RQ1 的公平性；四轮已经覆盖弃权、引用、历史状态和补丁结构四类结果，工程链路两端均已贯通。U-20 若需处理，应作为一次跨架构的契约文本决策，而不是 G1 专项优化。

研究者此前已接受 PARTIAL 并冻结 G1 v1.1；第四轮复核未修改生产 Prompt、未放宽 Validator、未自动修复生产候选、未开始 IMP-801。

## 研究者最终决定（2026-12-04）与 U-20 公共语义澄清

**IMP-701 最终状态：PARTIAL — Accepted for progression to IMP-801。** 研究者接受以下证据：真实模型调用正常；真实非空动态内容生成正常；公共 Validator 正确拦截非法候选；权威 S1 得到保护；mock 完整游戏闭环通过；`HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE` 在真实 Godot 中形成 S2 并可交互；离线独立复现 10/10 通过且 S2 哈希一致。仍未完成的验收项：未经人工修正的真实 LLM 原始候选通过 Validator、形成 S2 并完成玩家交互，尚无实证。IMP-701 不改写为完整 PASS。

**有条件进入 IMP-801。** 研究者明确接受以下风险：G1 正式实验的有效提交率不确定；公共契约说明必须由所有架构一致共享；历史保护策略必须一致；DEC-U10 正式模型未定；原始真实模型端到端成功证据缺失。允许后续正式开展 IMP-801，本轮只做 IMP-701 收尾、删除语义澄清和离线回归，未实施 IMP-801。单智能体专项优化停止：不再进行真实 API 调用、个案特殊规则、自动重试、隐式修复、放宽 Validator 或换模型追求一次成功，也不删除或覆盖历史失败证据。

**U-20 澄清的实现。** 先核对两端实际语义：Python `patch_semantics.py:25-36` 与 Godot `patch_semantics.gd:32-44` 的 `recursive_merge` 只在值等于 `"__DELETE__"` 时删除；`update` / `deactivate` 走该合并（`patch_processor.py:460-464`、`patch_semantics.gd:442-447`）；`create` 直接复制 patch（`:453`、`:434`），删除标记不生效；Runtime Adjustment 的值为删除标记时移除叶子（`:496`、`:464`），不能删除根字段；`null` 写入显式 null；省略字段保持不变；数组整体替换，标记在数组内、或位于此前不存在的对象内时按字面保留。

`backend/app/llm/prompts.py` 中原 `SHARED_CONTRACT_AND_RUNTIME_SEMANTICS` 文本未动，并以 `SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1` 别名保留；新增 `SHARED_PATCH_DELETE_SEMANTICS`，`SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_2` = v1.1 语义块 + 该规则。`backend/app/services/single_agent.py` 注册 `PROMPT_V1_2`（`version="1.2"`），G1 默认仍为冻结的 `PROMPT_V1_1`；IMP-801 各架构统一采用 v1.2 公共语义块时随运行配置记录。渲染后的新增规则全文：

> 4) Deletion: in update/deactivate patches a member is deleted only when its value is "__DELETE__", e.g. {"existing_key": "__DELETE__"} or {"parent": {"existing_key": "__DELETE__"}}; never use it as a key ({"__DELETE__": null} is invalid). Omitting a field keeps it unchanged; null sets an explicit null (nullable fields only); neither deletes. The marker is kept as literal text inside arrays, create patches and objects not already present at that path. A runtime_adjustments value "__DELETE__" removes that leaf (never a RuntimeState root).

生产契约 v1.2.1、Schema、Validator、PatchProcessor、AtomicPatchApplier 均未修改，没有加入任何自动修复。

**离线验证**（[`verification.json`](../../results/phase7/imp701/prompt-v1_2-preflight-20261204/verification.json)，脚本 `fyp/tests/imp701/verify_prompt_v1_2.py` 与 `delete_semantics_parity.gd`，模型调用 0 次）：

| 检查 | 结果 |
|---|---|
| 历史 Prompt 可复现 | v1 重渲染 R1、R2，v1.1 重渲染 R3、R4，哈希均与原始审计一致 |
| 新增内容仅为通用删除规则 | v1.2 系统消息 = v1.1 在公共语义块末尾插入该规则（551 字符），user 模板不变，无场景词 |
| Python 与 Godot 一致 | 值形式、嵌套值形式、键形式、显式 null、省略字段、删除不存在的键、数组内、新对象内、Runtime 删除、Runtime null 共 10 例，Godot 4.3 headless 与 Python 输出一致 |
| 第四轮非法 B0 | 仍为 `CONF-001 CANDIDATE_SCHEMA_INVALID` |
| 值形式合法删除 | 在 R4 S1 上以 `{"relationships": {"<npc>": "__DELETE__"}}` 更新历史 NPC，验证通过且该成员被删除 |
| 输入预算 | R3/R4 上下文估算 38,517 → 39,060 / 40,000 tokens；Flash 上限 US$0.0141756 / 0.01446，Pro 上限 US$0.05966928 / 0.06091008。估算按每字符 1 token，供应商实报约 11,740 |
| 回归 | Python 3.13 / 3.14 各 686 passed（新增 `test_prompt_v1_2_adds_only_the_shared_delete_rule_and_history_reproduces`）；问题表同步检查通过 |

U-20 状态更新为 Unit-tested（未关闭）：真实模型是否遵守该规则未验证。

**Natural Conflict Candidates。** R2、R3、R4 作为独立样本登记于 [`natural_conflict_candidates_index.json`](../../results/phase7/imp701/natural_conflict_candidates_index.json)，定位为 development/diagnostic cases，不是 held-out 正式评价样本，未经人工真值审核不标记 Gold Standard；原始证据永久原样保留，全部潜在结构、功能、语义和意图一致性问题保留待审；人工修正候选不计入 RQ2 修复成功率。

U-15、U-16、U-18、U-19、U-20、DEC-U10 及其他未关闭问题继续保留。

## 第五轮 Pro + PROMPT v1.2 真实诊断结果与功能验证核查（已关闭）

研究者接受本轮 `REJECTED_KEEP_S1`，停止进一步真实 API 调用。本轮**不是**正式实验，不改变 DEC-U10；G1 默认 Prompt 仍为冻结的 v1.1；PROMPT v1.2 保持已注册公共语义版本，不再做单案例 Prompt 调优。`unknown_policy=reject` 不变。

**真实结果。** 审计 `…/live/requests/real/64d81ac7….json`（sha256 `92a1a6d5…4512`）：Prompt v1.2 + deepseek-v4-pro，1 次调用 / 0 重试；结构层全部 PASSED；功能层 `UNKNOWN_INCONCLUSIVE`（`QUEST_FEASIBILITY_UNMODELLED`）→ 拒绝提交；权威世界保持 v6。

**功能验证核查（离线，0 次上游调用）。**

| 假设 | 结论 | 证据 |
|---|---|---|
| H1 BFS 未纳入 S1 已完成药草任务 | **否**（非阻塞工程缺陷） | `_initial.completed` 含 `quest_gen_herb_quest` |
| H2 “前置未见完成”诊断文案 | **是**（诊断归因不准） | `_diagnose` 用 `completed_found` 而非初始 `completed` → **U-21** |
| H3 草药师库存与 `item_key` 无关却标 relevant | **是** | stock=`[item_gen_herb]`，因已完成任务条件仍进入 `_items_that_matter` → **U-22** |
| H4 原始候选无 `item_key` 获取源 | **是** | 无对话给予/掉落；仅物品定义 |
| H5 人工补路径后 FOUND | **是** | 功能 `PASSED` / `FOUND`；不计 LLM/RQ2 成功 |

**反事实。** `HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE`（补 `give_item item_key`，并去掉重复非堆叠 `item_gen_charm` 奖励）→ Shared Validator FOUND；Godot `counterfactual-run2` 形成 S2（v7），可接受并完成新任务，药草完成态与护符保留。首次 Godot 尝试因非堆叠奖励冲突未能交任务，已记入差异。

**样本。** 独立归档为 **NCC-IMP701-R5**（功能可达性不确定候选；development/diagnostic；非 held-out；非 Gold Standard）。须区分：确定性结构错误 / 已证明功能不可行 / 未建模不确定 / 实际引擎可玩性。正式实验分别统计 FOUND、PROVEN_INFEASIBLE、UNKNOWN。

**IMP-701 收尾。** 无阻塞功能初始化缺陷。保持 **PARTIAL — Accepted for progression to IMP-801**。不再进行新的单智能体真实测试；不实施 RQ1/RQ2。

### 第五轮启动配置（已完成试玩，仅作记录）

| 项目 | 配置 |
|---|---|
| Profile / 模型 | `deepseek_pro_integration_diagnostic` / `deepseek-v4-pro` |
| Prompt | 会话环境变量 `FYP_G1_PROMPT_VERSION=1.2` 显式选择 `PROMPT_V1_2`；`PROMPT` 默认与 `llm_profiles.json` 中的 `prompt_version` 仍为 `1.1` |
| 契约与引擎 | WorldContext 完整上下文、契约 v1.2.1、`REAL_RUNTIME_CAPABILITIES`、Shared Validator；不改 Schema / Validator / PatchProcessor / AtomicPatchApplier |
| 采样与限制 | `json_object`、`thinking.type=disabled`、`max_tokens=2048`；上游最多 1 次、重试 0；Layer B 与 RQ2 关闭；费用上限 US$0.06091008 |
| 场景 | `Scenes/Debug/imp701_quest_demo.tscn`，药草委托提交触发单次检查点 |
| 证据目录 | `fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/`（启动器 `mkdir` 单次锁，不覆盖前四轮） |
| 端口 | 后端 `127.0.0.1:8785`（与第四轮 8784 隔离） |

**离线预检**（[`preflight.json`](../../results/phase7/imp701/pro-v1_2-round5-20261204/preflight/preflight.json)，进程内 MockTransport，占位密钥，真实请求 0 次）：出站消息与 `PROMPT_V1_2.render` 逐字节一致，含删除规则与示例 `{"existing_key": "__DELETE__"}` / `{"__DELETE__": null}`；审计 `prompt.version=1.2`，R4 上下文上哈希 `sha256:71761f9f…0016`（同上下文 v1.1 仍为 `sha256:041a17c1…07bc9`）；估算输入 **39,060 / 40,000** tokens（余量 940，未截断）；费用封顶 US$0.06091008；二次检查点 429；启动器无 `--authorized-once` 时退出 2；`live/` 尚不存在。Godot mock 药草委托 17/17 PASS。Python 3.13 / 3.14 各 687 passed。

### 仅在研究者明确授权一次后启动

两个 zsh 窗口进入仓库根目录。终端一：

```zsh
zsh fyp/tests/imp701/start_pro_v1_2_round5.zsh --authorized-once
```

确认 Uvicorn 监听 `127.0.0.1:8785` 后，终端二：

```zsh
env -u FYP_LLM_API_KEY FYP_G1_SINGLE_CHECKPOINT=1 /Applications/Godot.app/Contents/MacOS/Godot --path . res://Scenes/Debug/imp701_quest_demo.tscn -- --backend=http://127.0.0.1:8785
```

流程：接受艾琳委托 → 向米拉取草 → 向艾琳交付 → 等待 G1。成功则与新内容交互并核对 `live/requests/real/` 与 `user://imp701_quest_<run_id>.jsonl`；失败则保留原件并停止，不追加调用。Coding Agent 不发送真实请求。


## 复核索引

- [正常试玩的动作、两个版本和气泡文本](../../results/phase7/imp701/dev-20261204/engine-final/normal_raw.json)
- [六组引擎测试及 Python 独立重算](../../results/phase7/imp701/dev-20261204/engine-final/summary.json)
- [迟到成功与 65 秒超时](../../results/phase7/imp701/dev-20261204/engine-timing/summary.json)
- [首次真实模式运行记录（缺凭证阻断，0 发送）](../../results/phase7/imp701/dev-20261204/authorized-real/summary.json)
- [首次真实模式预算和阻断原因](../../results/phase7/imp701/dev-20261204/authorized-real/requests/real/40df12a65cccc30c5ce3b5885cf75a81f66c1f9f692041c71e7ee807bafff3a3.json)
- [补充验收的原始子进程预检（本机）](../../results/phase7/imp701/real-preflight-20261204/child-native.json) · [沙箱内结果](../../results/phase7/imp701/real-preflight-20261204/child-sandbox.json)
- [历史请求计数与离线单次调用验证](../../results/phase7/imp701/real-preflight-20261204/verification.json) · [专项回归日志](../../results/phase7/imp701/real-preflight-20261204/offline-regression.log)
- [第一轮真实 G1 实机运行汇总（1 次发送，`NO_UPDATE_DECLARED`）](../../results/phase7/imp701/real-live-20261204/summary.json) · [Godot 探针原始记录](../../results/phase7/imp701/real-live-20261204/real_raw.json)
- [第一轮真实 G1 请求审计、原始输出、B0、共享验证报告与实测用量](../../results/phase7/imp701/real-live-20261204/requests/real/a3dd04c2bc4cff4af5b34a103dc3ce8c625678825436e108c269044f792e06bb.json)
- [第一轮真实 G1 服务日志](../../results/phase7/imp701/real-live-20261204/logs/uvicorn.log) · [Godot 运行日志](../../results/phase7/imp701/real-live-20261204/logs/real.log)
- [任务里程碑场景离线引擎预检汇总（16/16 PASS）](../../results/phase7/imp701/quest-preflight-20261204/engine-mock/summary.json) · [Godot 探针原始记录](../../results/phase7/imp701/quest-preflight-20261204/engine-mock/quest_mock_raw.json)
- [任务里程碑场景契约、基线零冲突、U-19 矩阵与预算估算报告](../../results/phase7/imp701/quest-preflight-20261204/preflight_verification.json)
- [第二轮真实人工试玩请求审计（Natural Conflict Candidate，`CONF-001`/`CONF-002` `REJECTED_KEEP_S1`）](../../results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json)
- [第二轮真实人工试玩 Godot JSONL 只读归档副本](../../results/phase7/imp701/prompt-v1_1-preflight-20261204/round2_godot_journal_e90ac1c10d55f88fcb39a3a3.jsonl)
- [Prompt v1.1 差异、零泄题、契约/条件语义与预算离线验证报告](../../results/phase7/imp701/prompt-v1_1-preflight-20261204/verification.json)
- [Prompt v1.1 激活后 Mock Godot 任务里程碑端到端汇总（17/17 PASS）](../../results/phase7/imp701/prompt-v1_1-preflight-20261204/engine-mock/summary.json) · [Mock 请求记录（`prompt.version="1.1"`）](../../results/phase7/imp701/prompt-v1_1-preflight-20261204/engine-mock/requests/mock/c73a012b9c0a75ab3a38f51f06905783cfe6351fd8b3b0b9b543739f0d246bca.json)
- [U-19 合成拒绝样本](../../results/phase7/imp701/dev-20261204/u19_synthetic.json)
- [第四轮 Pro 原始审计（未改动）](../../results/phase7/imp701/pro-integration-20261204/live/requests/real/f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json) · [后端日志](../../results/phase7/imp701/pro-integration-20261204/live/uvicorn.log) · [Godot JSONL 副本](../../results/phase7/imp701/pro-integration-20261204/round4-review/imp701_quest_67427bc550f498b2a620e217.jsonl)
- [第四轮复核索引](../../results/phase7/imp701/pro-integration-20261204/round4-review/evidence_index.json) · [四轮对照数据](../../results/phase7/imp701/pro-integration-20261204/round4-review/four_runs.json) · [渲染消息](../../results/phase7/imp701/pro-integration-20261204/round4-review/rendered_prompt.json)
- [第四轮离线确定性回放](../../results/phase7/imp701/pro-integration-20261204/round4-review/offline_replay.json)（`fyp/tests/imp701/replay_round4_offline.py`）· [Natural Conflict Candidate NCC-IMP701-R4](../../results/phase7/imp701/pro-integration-20261204/round4-review/natural_conflict_candidate_r4.json)
- [人工修正诊断 run3](../../results/phase7/imp701/pro-integration-20261204/counterfactual/run3/summary.json) · [独立重跑 run4-independent](../../results/phase7/imp701/pro-integration-20261204/counterfactual/run4-independent/summary.json)（run1、run2 为探针迭代，不计通过）
- 本轮回归日志：`round4-review/pytest-313-final.log`、`round4-review/pytest-314-final.log`（各 685 passed）
- [PROMPT v1.2 / U-20 离线验证](../../results/phase7/imp701/prompt-v1_2-preflight-20261204/verification.json) · 回归日志 `prompt-v1_2-preflight-20261204/pytest-31{3,4}.log`（各 686 passed）
- [Natural Conflict Candidates 索引（R2、R3、R4，development/diagnostic）](../../results/phase7/imp701/natural_conflict_candidates_index.json)
- [第五轮 Pro + PROMPT v1.2 离线预检](../../results/phase7/imp701/pro-v1_2-round5-20261204/preflight/preflight.json) · [功能诊断](../../results/phase7/imp701/pro-v1_2-round5-20261204/functional-diagnosis/diagnosis.json) · [反事实 run2](../../results/phase7/imp701/pro-v1_2-round5-20261204/counterfactual-run2/summary.json) · [启动器](../../tests/imp701/start_pro_v1_2_round5.zsh)
- [Natural Conflict Candidates 索引（含 NCC-IMP701-R5）](../../results/phase7/imp701/natural_conflict_candidates_index.json)

工作树直接启动场景的 headless 冒烟退出 0，使用已有导入缓存，日志中可见历史退出资源泄漏诊断。最终入口另以 `--case normal` 完整复跑；见 `entry-smoke.log` 和 `play-entry-final/summary.json`。归档日志的本机仓库绝对路径已用 `<repo>` 替代。采样时的请求 ID、哈希、退出码、usage 和验收值按原样保留。
