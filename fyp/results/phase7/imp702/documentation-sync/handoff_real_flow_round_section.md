## 2026-12-05｜IMP-702 实流程轮：真实 Single-Agent 冒险试运行、出口到达缺陷修复（U-35）与单次上限覆盖（RD-021）

**授权与范围。** 研究人员指示“暂时不限制调用成本，线下首要的任务是跑通流程”，据此第一次在 goal_world_v1 中运行真实多轮 Single-Agent 冒险（deepseek_flash_dev、Prompt v1.2、Adventure Session）。这些运行是跑通流程的试运行，不是正式比较。RD-019 的正式方案仍待审核，DEC-U10 仍 Open。IMP-801 未开始；未 commit、push 或暂存。IMP-702 状态不变：PARTIAL。

**结论。** 真实链路已端到端跑通：真实调用、严格解析、契约、Shared Validator、CAS 原子提交，新区域出现在游戏中并可进入。尚未证明真实模型能生成一局可通关的四宝珠冒险（U-36，Open）。

**真实试运行（`fyp/results/phase7/imp702/single-agent-adventure/real-smoke-*`）。**
- 三次运行共 23 次真实调用，估算成本约 0.032 USD。
- 结果分布：2 次 VALIDATED_UPDATE，17 次 NO_UPDATE，2 次 REJECTED_KEEP_S1（PATCH_ID_MISMATCH、QUEST_COMPLETION_INFEASIBLE），1 次 INVALID_JSON，1 次 OUTPUT_TRUNCATED（输出达到 2,048）。
- 第一次运行的开场更新生成了区域「低语回廊」（reg_whisper_paths），含 NPC、对话、遭遇与任务。
- 开场失败后，模型在后续人工检查点都声明不更新。没有获得任何宝珠。
- 所有失败均保持 S1，没有重试、修补或兜底。

**修复与新增。**
- U-35（P1，Integration-tested）：真实模型生成了对称出口，出生点就是返回出口的格子，契约允许这种写法。修复前，玩家进入区域会立即被弹回。
  - 修复：`Scripts/Runtime/dynamic_exit.gd` 改为玩家不站在出口上时才启用该出口；到达出口格不触发，离开后再走回才会使用。内容与校验不变。
  - 确定性探针 `exit_arrival` 回放第一次试运行的真实开场输出（ARCHIVED_MODEL_OUTPUT，零调用），结果 4/4；负对照（修复前代码）EA01–EA03 FAIL。
- RD-021：冒险会话可覆盖单次输入、输出与时长上限（`FYP_G1_SESSION_MAX_{INPUT_TOKENS,OUTPUT_TOKENS,WALL_CLOCK_S}`），单次成本上限按 profile 价格重算，调用 1 次、重试 0 不变。
  - 试运行设置：120,000 / 8,192 / 150 s，单次 0.04584 USD。
  - one_shot、REAL_LIMITS、IMP-701 均不变。
- 启动器：授权运行时从 gitignored `.env` 读取 Key，只传后端；新增三个上限参数。
- 新增 `run_real_adventure.py` 与 `adventure_real_probe.gd`，用于授权的自动试运行。

**验证。**
- pytest 3.13 / 3.14 各 743 passed。
- IMP-702 探针 9 个，100/100。
- 历史回归与反馈轮一致：IMP-501 132/132、能力准入 33/33；IMP-701 coin 8/8、quest_milestone PASS；IMP-401 一致；原游戏 56 PASS / 4 FAIL，为同样四项（`fyp/results/phase7/imp702/rerun-20261205-real-flow/regression/regression_summary.json`）。
- 两份登记已更新（RD-019 备注、RD-021；U-27、U-29 进展；U-35、U-36）。实施报告新增 §14，Manual Playtest Guide §8 给出真实人工试玩命令。

**下一步（研究人员）。**
1. 在窗口中试玩真实冒险：`zsh fyp/tests/imp702/start_single_agent_adventure.zsh --max-calls 40 --max-cost-usd 1.84 --max-input-tokens 120000 --max-output-tokens 8192 --max-wall-clock-s 150 --profile deepseek_flash_dev --prompt 1.2 --authorize "<姓名> 2026-12-05"`
2. 记录区域、宝珠、通关与卡住的位置（U-36）。
3. 决定正式比较的 profile、上限与协议。

**本节追加校验。** 追加前 Handoff 为 {prefix_bytes} 字节，SHA-256 `{prefix_sha256}`，等于反馈轮追加记录的 after_sha256。Gate A、Gate G 与反馈轮的前缀均已逐字节复核。追加记录：`fyp/results/phase7/imp702/documentation-sync/handoff_append_real_flow_round.json`。
