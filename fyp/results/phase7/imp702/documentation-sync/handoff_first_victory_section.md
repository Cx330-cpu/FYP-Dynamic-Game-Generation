## 2026-12-05｜IMP-702 首次真实 Single-Agent 通关：证据审查、研究分析与文档同步（RD-022）

**范围。** 研究人员确认并接受真实会话 `real-20261205T120925Z` 为项目首次对未经人工修正的真实 LLM 内容完成的通关。本轮只做离线审查：
- 未调用真实 API，未重跑；
- 未修改原始模型输出或游戏证据；
- 未修改 Prompt、Validator、CAS 或游戏逻辑；
- 未开始 IMP-801，未开展 RQ2，未选择正式模型；
- 未 commit、push 或暂存。

IMP-701 保持 PARTIAL — Accepted for progression to IMP-801；DEC-U10 Open。完整报告：`fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`。

**结论。** 研究人员亲自游玩：
- 进入全部五个生成区域；
- 四颗宝珠都在击败守护者后拾取（风 → 水 → 火 → 土）；
- v34 由确定性目标检查记录 `goal_completed`（4/4），用时 179.7 s。

五个区域都来自开场请求的同一真实响应（provider response ID `e11e0355-f92c-4cac-8c5c-7ed9ee7044f9`）。它们不在请求输入、初始世界、代码、fixture 或回放脚本中，只有序章圣殿是固定区域。外部对账状态为 EXTERNAL_VERIFICATION_PENDING。

这次通关主要来自开场的一次性世界生成。开场之后的 6 次提交新增 1 个 NPC 与对话、3 个无效果事件，并修改了对话和描述，没有改变通关条件。

**数字。**
- 检查点 18 次：7 提交、3 无更新、2 Validator 拒绝、1 无效 JSON、3 取消（正确保护）、2 次 HTTP 422（未发送上游）。
- 上游发送 16 次，13 次有 response ID。
- 已计量 146,862 输入 / 12,266 输出 tokens，0.03699 USD（峰值单价估算）。3 次取消调用的费用 UNKNOWN（账本上界 0.06344 USD），不是最终账单。

**失败候选。**
- v5：多一个 `}` 的无效 JSON。
- v18：功能搜索达到状态上限，判为 UNKNOWN 后拒绝，属于 Validator 已知限制（U-38），不是 NCC。
- v19：运行时调整修改历史 NPC，BLOCKING 拒绝。离线反事实中其余内容有效，适合作为 NCC 开发候选。
- 两个样本都记录为开发诊断样本，不是 Gold Standard，不计入 RQ2（`ncc_dev_samples.json`）。

**登记。**
- RD-022（Approved）：接受成功案例；停止以通关为目标的 Single-Agent 试错；不强制多样机制；不禁止一次生成多个区域；保留动态生成研究目标；DEC-U10 Open；完成本审查后才开始 IMP-801。
- U-36 Closed，仅限其登记问题，不推断成功率。
- U-27、U-30、U-32 记录进展。
- 新增 U-37（P1）：失败交互后检查点导出不匹配的观察，后端 422，原因被丢弃；两次对话驱动的检查点未到达模型；IMP-801 正式运行前修复，不放宽后端检查。
- 新增 U-38（P2）：功能模型不表示“已掉落未拾取”的 loot。
- 新增 U-39（P2）：通关后遥测关闭、无最终快照等证据缺口。

**新增与修改（只读工具与文档）。**
- `fyp/tests/imp702/trace_region_provenance.py`（重写，逐区域来源）。
- `fyp/tests/imp702/analyse_real_victory.py`（新：归档清单与 `--verify`、更新 A–F 分类、失败、并发、计量、多样性、B1 对照）。
- `fyp/tests/imp702/register_first_victory_round.py`（新）。
- `fyp/tests/imp702/conflict_search.py`：当前文档范围加入新报告。
- `backend/tests/test_issue_register.py`：范围扩至 U-39，新增 1 个测试。
- 产物在 `fyp/results/phase7/imp702/first-real-victory-review/`。
- 文档更新：实施报告 §15、验收矩阵（状态数不变：PASS 40、PARTIAL 2）、Human Output Control §8、Supervisor Demonstration §8（英文）、Manual Playtest Guide §8、路线图、Architecture Delta §7、Task 3.9 增补 §5、文档同步报告 §5、两份登记。

**验证。**
- pytest 3.13 / 3.14 各 744 passed。
- 原始运行目录 23 个文件哈希 PASS。
- 历史证据 495 个文件 PASS（变化 0、缺失 0）。
- 两份登记 `--check` 一致。
- 冲突搜索 `needs_review` 为空。

**IMP-801 readiness。** Single-Agent 侧链路与证据工具已就绪。开始前需要：
1. 研究人员完成本审查的最终审核；
2. 决定 U-37 修复时机（建议在 IMP-801 正式运行前）；
3. DEC-U10 / Pilot 方案仍待决定。

**本节追加校验。** 追加前 Handoff 为 {prefix_bytes} 字节，SHA-256 `{prefix_sha256}`，等于实流程轮追加记录的 after_sha256。Gate A、Gate G、反馈轮与实流程轮的前缀均已逐字节复核。追加记录：`fyp/results/phase7/imp702/documentation-sync/handoff_append_first_victory.json`。
