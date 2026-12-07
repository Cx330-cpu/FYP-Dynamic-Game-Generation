## 2026-12-05｜IMP-702 开场失败诊断与 Prompt 1.3 草案（U-40、RD-023，未实施）

**范围。** 研究人员在窗口中又运行了 4 局真实冒险，每局只看到空圣殿。本轮只做离线诊断：
- 未调用真实 API，未重跑；
- 未修改原始模型输出或游戏证据；
- 未修改 Prompt、Validator、CAS 或游戏逻辑；
- 未开始 IMP-801，未选择正式模型；
- 未 commit、push 或暂存。

前缀：{prefix_bytes} 字节，SHA-256 `{prefix_sha256}`。

**诊断。** 只读工具 `fyp/tests/imp702/analyse_opening_failures.py` 覆盖全部 10 次真实开场：
- 开场世界、引擎能力、Prompt 1.2、模型、Validator 指纹都相同，不是回归。
- 提交 3 次，其余 7 次中：契约违规 3 次（NpcRuntimeState 多出字段；同一对话路径被两个操作写入；出口对象以 `__DELETE__` 为键），宝珠无可达来源 4 次（其中 1 次为 UNKNOWN），早期 2,048 输出上限下截断 1 次。
- 复核后没有发现错误拒绝。

报告：`fyp/results/phase7/imp702/opening-failure-diagnosis/opening_failure_diagnosis.md`。

**为什么没有内容。** 起始圣殿没有出口，检查点只在玩家动作提交后开启。开场被拒后没有可提交的动作，窗口中失败的 5 局在开场结果之后都没有再开启检查点。

**登记。**
- U-40（P1，Open）：开场失败即无可玩内容。可选处理：把失败开场记为停滞结果；或允许玩家在圣殿内触发新的开场检查点（不是自动重试，不用固定剧情兜底，三种架构相同）。尚未修复。
- RD-023（Proposed - Requires Review，Not Started）：`fyp/docs/phase7/IMP-702_Prompt_1.3_Proposal.md` 列出 P1–P7 七条契约与引擎事实补充，放入共享语义段，不指定剧情、宝珠位置或机制。Prompt 1.1/1.2 保持可复现；是否采用、采用哪些、如何在 Pilot（DEC-U10）中评估，由研究人员决定。

**验证。** pytest 两版本各 744 passed；证据哈希 PASS（495 个文件）；首次通关原始存档 PASS（23 个文件）；冲突搜索 needs_review 为空；暂存区为空。
