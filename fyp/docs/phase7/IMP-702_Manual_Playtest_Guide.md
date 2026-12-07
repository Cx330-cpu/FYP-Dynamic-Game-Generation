# IMP-702 人工试玩指南（Manual Playtest Guide）

状态（2026-12-05 反馈轮）：**研究人员已人工试玩 b1 一次（键盘通关）与 r5-corrected 两次；r5-archived 未试玩。** §5 按研究人员反馈与会话证据逐项记录：PARTIAL 8、NOT EXECUTED 4，无 PASS。仅凭“已通关”不把任何项目记为 PASS；未覆盖或未反馈的内容保持 PARTIAL / NOT EXECUTED。（Gate G 时的状态为“人工试玩 NOT EXECUTED”。）

会话证据：`fyp/results/phase7/imp702/manual-playtest/{b1-20261205T063251Z,r5-corrected-20261205T063533Z,r5-corrected-20261205T063907Z}/`；分析：`manual-playtest/analysis/manual_playtest_analysis.json`（`python3 fyp/tests/imp702/analyse_manual_playtest.py`）。

自动化等价证据（无人工）：`fyp/results/phase7/imp702/{human-control-legacy,human-control-full-adventure}/`，由 `python3 fyp/tests/imp702/run_imp702.py` 产生。

## 1. 前提

- macOS；Godot 4.3（默认 `/Applications/Godot.app/Contents/MacOS/Godot`，可用 `GODOT_BIN` 覆盖）。
- `backend/.venv`（见 `backend/README.md`）。
- **不需要也不会使用 API Key**：启动器 `unset FYP_LLM_API_KEY`，设 `FYP_LLM_REAL_CALLS=0`，后端为 `replay` 模式（`MOCK_MODEL_CALL`，不联系任何上游模型）。
- 每种模式使用独立端口（默认 8791 / 8792 / 8793，可 `--port N`）与独立证据目录。

## 2. 启动命令（仓库根目录执行）

```zsh
# A1：legacy 世界 + 药草委托，回放 R5 原始真实模型输出（ARCHIVED_MODEL_OUTPUT）
fyp/tests/imp702/start_playtest.zsh r5-archived

# A2：legacy 世界 + 药草委托，回放人工修正后的 R5 输出（HUMAN_CORRECTED_MODEL_OUTPUT）
fyp/tests/imp702/start_playtest.zsh r5-corrected

# B1：正式目标世界（圣殿起点），人工编写的四宝珠完整冒险（HUMAN_AUTHORED_CONTROL）
fyp/tests/imp702/start_playtest.zsh b1
fyp/tests/imp702/start_playtest.zsh b1 --dev-hotkey   # 可选：启用 F9 手动检查点（默认关闭）

# 仅自检（启动后端、刷新导入缓存、无窗口冒烟启动，不打开游戏窗口、不写正式证据目录）
fyp/tests/imp702/start_playtest.zsh b1 --check
```

启动器做的事：启动单 worker 后端（`FYP_G1_MODE=replay`、对应回放脚本、Prompt v1.2；A1/A2 使用 IMP-701 R5 的 Pro 诊断限额）→ 等待 `/v1/health` → 运行 `godot --headless --import` 刷新本地导入缓存（`.godot/`，已被 gitignore）→ 以对应世界配置（`FYP_WORLD_PROFILE`）打开游戏窗口。退出游戏时后端随之停止。

## 3. 证据与重置

- 每次启动新建 `fyp/results/phase7/imp702/manual-playtest/<mode>-<UTC时间>/`：`session.txt`（模式、脚本、端口、完整 Godot 命令）、`backend-audit/replay/*.json`（每次检查点的完整审计：原始文本、B0、ValidationReport、`generation_source`）、`telemetry/*.jsonl`（会话遥测）、`logs/`。
- 重置：在主菜单再次「开始游戏」即开始新会话（世界回到 S0；回放脚本按新会话从第 1 步重新开始，审计中 `script_restarted=true`）；或退出后重新运行启动命令（全新后端与新证据目录）。旧证据目录不会被覆盖。

## 4. 试玩路线

### 4.1 A1 / A2（legacy 药草委托，`imp701_quest_demo.tscn`）

1. 主菜单「开始游戏」→ 原序章。走入开场对话区域并读完对话；HUD 提示药草委托已就绪（slice_v1 种子）。
2. 与「守林人艾琳」对话，选择「接受任务」。
3. 到左上 (2,2) 与「药师米拉」对话，选择「守林人需要一株月光草。」。
4. 回到守林人身边，**站在格 (3,2)**，选择「提交任务：药草委托」。提交即触发唯一一次 G1 检查点（单检查点模式）。

预期：
- A1：HUD 显示「本次检查点未产生 S2 提交（REJECTED_KEEP_S1）」，世界保持 S1，可继续游玩；不出现任何新任务或补救剧情。
- A2：HUD 显示已提交 S2；再次与守林人对话可见「还有其他需要帮忙的事吗？」→「我去取钥匙。」（获得钥匙）→「接受任务：火焰之匙」→「提交任务」；药草委托保持已完成、护符保留。（精确步骤见下。）

**A2（r5-corrected）后续任务的精确步骤**（2026-12-05 研究人员试玩后补充；HUD 在 S2 后不给出引导，U-33）：

1. 完成上面第 1–4 步。HUD 显示「MOCK_MODEL_CALL 已提交 S2 v7」。**此后不要走序章东侧原出口**：原关卡链为单向，离开后无法回到艾琳。
2. 再次与艾琳对话。入口节点「是你啊。药草已经送到……」中选择运行时注入的「接受任务：火焰之匙」。这是接受任务的唯一方式。
3. 再次与艾琳对话，选择「还有其他需要帮忙的事吗？」→「我去取钥匙。」，获得钥匙，任务目标「取得火焰之境中的钥匙」即完成。钥匙由这句对话给出，不在火焰之境；任务文本的说法来自 R5 候选，未修改。不要选「以后再说。」。
4. 再次与艾琳对话，选择「提交任务：火焰之匙」，奖励 5 金币，任务完成。

第 2、3 步顺序可互换（目标按持有钥匙判定，完成后锁存）。「我去取钥匙。」可重复选择，这是 R5 候选内容，不属于运行时缺陷。

**精确复现说明**：自动化证据要求 S1 与 R5 记录的上下文逐字节一致（状态哈希 `sha256:c372a0f0…b730`）。人工模式使用 `script_manual.json`，只要求「提交药草委托」这一动作，不要求哈希一致：若人工路线多出任何已提交动作（例如拾币、受伤、额外移动后的同步），S1 会不同，审计中的 `generation_source.base_state_hash` 将不等于 R5 哈希——该会话是“同一原始文本在不同 S1 上”的展示，**不是** A1/A2 的精确复现样本。

### 4.2 B1（目标世界四宝珠冒险）

圣殿格坐标：出生点 (3,5)；东门 (5,4)，西门 (1,4)（由生成内容加入）。

1. 「开始游戏」→ 圣殿。初始物品：剑，0 金币；HUD 显示「宝珠 0/4」，四个宝珠槽位变暗显示。
2. 走入开场对话，读完圣殿之声的五句开场。开场结束是第一个检查点 → 圣殿出现东门与「圣殿守望者塞拉」。
3. 东门 → 「灰烬荒原」：越过断墙中间的缺口，击败余烬中的尖刺怪，拾取掉落的**火之宝珠**（宝珠 1/4）→ 检查点加入西门与潮汐洞窟。
4. 东门回圣殿 → 西门 → 「潮汐洞窟」：与「渔夫洛恩」对话「接受任务：平息潮汐」→ 击败潮池尖刺怪 → 回渔夫「提交任务」→ **水之宝珠**（2/4）→ 检查点在洞窟东侧加入通往高地的出口。
5. 洞窟东侧出口 (9,4) → 「风语高地」：与「风之隐士伊芙」对话，选择「我愿意倾听风声。」（仅在持有水之宝珠时出现）→ **风之宝珠**（3/4）→ 检查点在山顶加入石灵与「大地苏醒」事件。
6. （可选，持久化检查）回洞窟：已击败的敌人不再出现，任务保持已完成；再返回高地。
7. 击败山顶石灵 → 「大地苏醒」触发 → **土之宝珠**（4/4）→ 引擎判定胜利 → 胜利界面（收集顺序与方式、游玩时长、世界更新次数、生成区域数、最终版本与状态哈希）。

其他：死亡会在圣殿复活（HP 回满，已得宝珠与世界状态保留，死亡被记录）；与顺序不符的检查点得到合法的 no_update。

## 5. 人工检查表（研究者填写）

2026-12-05 研究人员试玩结果。依据为研究人员反馈与会话证据；“已通关”本身不使任何项目成为 PASS。

| ID | 模式 | 检查项 | 结果 | 依据 |
|---|---|---|---|---|
| MP-01 | A1 | 提交药草委托后显示 REJECTED_KEEP_S1，可继续游玩，无补救剧情 | NOT EXECUTED | 未试玩 r5-archived |
| MP-02 | A1 | 审计 `generation_source.label=ARCHIVED_MODEL_OUTPUT`，`base_state_hash` 是否等于 R5 哈希（记录是/否） | NOT EXECUTED | 未试玩 r5-archived |
| MP-03 | A2 | S2 提交后可领取钥匙、接受并完成「火焰之匙」 | PARTIAL | S2 v7 两次均已提交；会话 1 接受并取得钥匙（目标完成），未提交；会话 2 未接受。研究人员找不到后续入口（U-33） |
| MP-04 | A2 | 药草委托保持已完成、护符与金币保留 | PARTIAL | 记录中护符与药草仍在背包、药草委托已完成；研究人员未反馈，金币未核对 |
| MP-05 | B1 | 初始仅圣殿、剑、0 金币、宝珠 0/4；无旧关卡入口 | PARTIAL | `goal_world_v1`，只访问圣殿与生成区域；初始物品与 HUD 未逐项报告 |
| MP-06 | B1 | 开场对话可读、无旧地点名；结束后出现东门与向导 | PARTIAL | 开场完成触发 v2 更新（东门、守望者）；可读性未报告 |
| MP-07 | B1 | 四颗宝珠分别经掉落拾取、任务奖励、对话选择、战斗后事件获得；HUD 计数正确 | PARTIAL | 四种机制由会话记录确认；HUD 计数未报告 |
| MP-08 | B1 | 区域往返：圣殿↔灰烬荒原、圣殿↔潮汐洞窟、潮汐洞窟↔风语高地；状态持久 | PARTIAL | 前两组双向有记录；风语高地→潮汐洞窟未发生；持久性未报告 |
| MP-09 | B1 | 3/4 时无胜利；4/4 后胜利界面出现且信息正确 | PARTIAL | goal_completed 只在 4/4；研究人员确认通关；界面信息未报告 |
| MP-10 | B1 | 生成期间短暂锁定操作、对话中不打断；无明显卡顿或错位（主观记录） | PARTIAL | 研究人员评价“粗糙”，无具体记录 |
| MP-11 | B1 | 死亡后在圣殿复活，宝珠保留 | NOT EXECUTED | 无死亡 |
| MP-12 | 全部 | 新游戏重置后世界回到 S0、回放从第 1 步开始 | NOT EXECUTED | 未在同一启动中重置 |

补全建议（如需提高为 PASS）：MP-01/02 运行 `r5-archived`；MP-03 按 §4.1 精确步骤完成提交；MP-05–MP-10 记录 HUD、开场、往返与胜利界面的实际观察；MP-11 在 B1 中故意死亡一次；MP-12 在同一启动中回主菜单开始新游戏。

## 6. 自动化验证（已执行）

- 三种模式 `--check`：后端健康、导入缓存刷新、无窗口冒烟启动无脚本错误（2026-12-05）。
- 对应自动化探针：`a1_r5_archived` 7/7、`a2_r5_corrected` 10/10、`b1_full_adventure` 16/16 PASS（`fyp/results/phase7/imp702/runtime-tests/summary.json`）。
- 这些不是人工试玩，不替代 §5。
- 反馈轮重跑（`fyp/results/phase7/imp702/rerun-20261205-feedback-2/`）：`a1_r5_archived` 7/7、`a2_r5_corrected` 10/10、`b1_full_adventure` 16/16 PASS。

## 7. 已知问题

- legacy 序章（A1/A2）中玩家受伤时出现原版遗留的 `player.gd:59` ProCam2D shake addon 脚本错误（原游戏序章相机未配置 shake addon）；不影响任务流程。目标世界的圣殿场景已配置 shake addon，不受影响。
- A1/A2 人工模式无法保证与 R5 完全同一 S1（见 §4.1）。
- A2 后续任务缺少引导（U-33）：任务文本称钥匙在火焰之境，实际由艾琳对话给出；序章原出口单向；S2 后 HUD 无提示；取钥匙选项可重复。最小修正（S2 后通用 HUD 提示，仅改 `Scenes/Debug/imp701_quest_demo.gd`）待研究人员决定，未实施。
- B1 体验被研究人员评价为“粗糙”；具体问题尚未逐项记录。

## 8. 真实 Single-Agent 四宝珠冒险（待授权，非本指南的零 API 模式）

`fyp/tests/imp702/start_single_agent_adventure.zsh` 用于研究人员授权后的真实多轮 Single-Agent 冒险（goal_world_v1、Adventure Session）。不带 `--authorize` 时为干跑：清除 API Key、`FYP_LLM_REAL_CALLS=0`，每次调用在发送前被阻断。配置、预算与准确命令见 `IMP-702_Implementation_Report.md` §13.6。截至 2026-12-05 未以授权方式运行。

**更新（实流程轮，2026-12-05，RD-021）。** 研究人员已授权真实调用、暂不限制成本，首要目标是跑通流程。启动器现在会在缺少 shell 变量时读取仓库根目录的 `.env`（已被 gitignore）中的 `FYP_LLM_API_KEY`，Key 只传给后端，不传给 Godot。人工试玩真实冒险（仓库根目录执行）：

```zsh
zsh fyp/tests/imp702/start_single_agent_adventure.zsh --bounded --max-calls 40 --max-cost-usd 1.84 \
  --max-input-tokens 120000 --max-output-tokens 8192 --max-wall-clock-s 150 \
  --profile deepseek_flash_dev --prompt 1.2 --authorize "<研究人员> 2026-12-05"
```

- 每个检查点一次真实调用（不重试），单次上限：估算输入 120,000、输出 8,192、150 s、0.04584 USD。会话上限 40 次调用 / 1.84 USD，只是技术保护（40 × 单次上限），实际花费预计远低于此：三次自动试运行共 23 次调用，合计约 0.032 USD。
- 每次生成需要几秒到几十秒，游戏不会暂停，可以继续行动。生成结果可能是：新内容（HUD 显示新版本）、模型声明不更新、校验拒绝（保持当前世界）或模型输出无效。这些都属于真实结果，不会被自动修补或重试。
- 新游戏会开启新会话，但会话数上限为 1；想重新开始请关闭窗口后重新运行命令。
- 证据写入 `fyp/results/phase7/imp702/single-agent-adventure/real-<UTC>/`。请记录：是否出现新区域，能否进入，宝珠如何获得，能否通关，以及卡住的位置（U-36）。
- 已修复：生成区域的出生点与返回出口重合时，玩家进入后会被立即弹回（U-35）。现在玩家站在出口上到达时不会触发该出口，离开出口格后再走回去才会使用它。

**结果（首次真实通关，2026-12-05，RD-022）。** 研究人员按上面的命令游玩了会话 `real-20261205T120925Z` 并通关：
- 进入全部五个生成区域，四颗宝珠都是击败守护者后拾取掉落（风 → 水 → 火 → 土）；
- v34 `goal_completed`，用时 179.7 s；
- 16 次上游发送，已计量约 0.037 USD，3 次取消调用的费用未知。

证据审查（零真实 API）见 `IMP-702_First_Real_Single_Agent_Victory_Report.md`，产物在 `fyp/results/phase7/imp702/first-real-victory-review/`。按 RD-022，不再为了通关重复运行；之后如需再次运行真实冒险，需研究人员另行授权。

试玩时需要知道的实际行为（来自该会话，本轮未修改）：
- 生成期间玩家移动被锁定（该局累计 63.7 s，U-30），但互动键拾取和敌人行动仍会推进世界状态。此时进行中的生成会被取消，原因重新排队，这是正确保护（该局 3 次）。
- 与 NPC 对话后若有一次失败的互动，紧接着的检查点会被后端拒绝（HTTP 422），这个对话事件不会到达模型（U-37，待修复）。
- 区域描述和 POI 标签目前不在画面上显示，只有对话文本和任务追踪可见。
- 通关后遥测文件关闭，游戏不导出最终快照（U-39）。

## 新冒险开场门控（G1）

从仓库根目录运行。macOS 默认 Godot 4.3 路径为 `/Applications/Godot.app/Contents/MacOS/Godot`，其他安装路径用 `GODOT_BIN`。后端使用 `backend/.venv/bin/python`。

用历史真实输出离线试玩正常入口，模型调用为零：

```zsh
fyp/tests/imp702/start_playtest.zsh g1-opening
```

点击「新冒险」，读完固定序章，等待可玩开场提交。打开圣殿开关后向北进入十字路口，与守卫对话并接受任务，可触发归档中的后续更新。脚本匹配真实玩家动作，原始响应逐字从历史审计读取。回放日志位于启动器打印的独立 `manual-playtest/g1-opening-*` 目录。

以下命令用于验证 dry-run 提示。要进入可玩的冒险，请运行上面的离线回放命令。

```zsh
fyp/tests/imp702/start_single_agent_adventure.zsh --profile deepseek_flash_dev --prompt 1.3 --max-wall-clock-s 150
```

该命令无 `--authorize`，因此发送真实调用前即被拦截。界面会提示「真实模型调用已禁用（试运行）」并结束这次开场。真实试玩默认反复生成，直到可玩开场原子提交或玩家取消。开场和续章的调用次数、费用与用量都写入账本。默认模式没有本地局数、累计调用数、费用或输入 token 预算。服务商的上下文限制、单次响应长度参数及单次请求超时仍然适用。用 `--bounded --max-calls N --max-cost-usd X` 可开启实验预算，`--opening-attempts 1` 可配置单次开场。在线运行仍要求 `--authorize`、显式模型与 Prompt 版本及 API Key。

真实试玩时，续章候选遭遇格式、引用、任务条件或 Godot 运行时校验拒绝后，会自动再生成。收到过期版本结果时，重试使用最新的已提交状态，已拒候选留在原始审计里。模型返回无需更新且仍有已知推进路径时，本次检查点结束。请求发出前会暂停角色移动和交互，自动重试期间保持暂停。生成结束或取消重试后恢复操作。动态门上方显示「前往」和实际目的地区域名。`--bounded` 模式保留单次检查点及手动恢复的做法。
