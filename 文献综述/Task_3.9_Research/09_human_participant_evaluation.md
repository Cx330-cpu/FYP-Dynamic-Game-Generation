# File 09 — Human Participant Evaluation Protocol (Task 3.9.7b: E3-B)

> **伦理审批状态强制声明**：当前工作区未检索到正式 `Research Ethics Checklist`、`Participant Information Sheet (PIS)` 或 `Participant Consent Form`。因此本协议所有涉及真人试玩的内容均标记为 **`Requires Ethics Approval Confirmation`**，在研究人员核对并确认正式伦理批准范围前**不得**招募参与者或采集真人数据。

## 1. 研究定位与最小充分方案
- **定位**：真人试玩仅作为**轻量级探索性辅助评价**，用于检验自动化指标无法覆盖的体验维度（玩家是否感受到世界响应其行为、生成内容是否易懂、剧情与任务是否连贯、更新等待延迟是否影响流畅度、是否存在自动化 Oracle 漏检的体验缺陷）。
- **明确边界**：本科 FYP 阶段的少量成年参与者（建议 $N=6\text{–}10$ 名成年志愿者）**不承担**统计证明 RQ1 或 RQ2 算法优越性的主要任务。
- **推荐研究设计**：**Single-condition Exploratory Playtest（单条件完整系统 `G4+R3` 探索性试玩）+ 简短后测问卷 + 10 分钟结构化观察与追问**。
  - *为何不优先推荐组内双条件对比（Within-subject）*：在 $N<12$ 的本科 FYP 条件下，双条件对比极易受学习效应、顺序效应、两次游玩生成内容不同带来的高方差及双倍时长疲劳干扰，难以得出可靠显著性结论；若伦理审批与开发时间充裕且确实希望对比 `G1+R2` 与 `G4+R3`，则必须采用 **AB/BA 平衡顺序（Counterbalanced）** 且仅作定性与描述性比较。

## 2. 问卷设计（批判性选型与中英双语草案）
依据 `EV-10`（Law et al., 2018），**不盲目采用心理测量结构不稳定的 GEQ**。本问卷保持精简（8 题 5 点 Likert 量表 + 2 题开放问答，填写耗时约 3–5 分钟），并明确区分题项来源（绝不宣称施测了完整标准化量表）：

| 题号 | 维度 | 来源标注 | 英文原题（面向参与者） | 中文解释（供研究人员） |
|---|---|---|---|---|
| Q1 | Perceived Responsiveness | **本项目自定义** | The game world meaningfully reacted to my choices and actions. | 感知响应性：游戏世界对我的选择与行为做出了有意义的回应 |
| Q2 | Perceived Responsiveness | **本项目自定义** | NPCs, quests, or events reflected what I had done earlier in the session. | 历史一致性感知：NPC、任务或事件反映了我在本局早些时候的行为 |
| Q3 | Narrative Coherence | **本项目自定义** | The newly generated dialogues and quest descriptions made logical sense within the story. | 叙事连贯性：新生成的对话与任务描述在剧情逻辑上自洽 |
| Q4 | Goal Clarity | 参考 PXI Clarity of Goals 改编（`EV-11`） | It was clear to me what objectives I could pursue next. | 目标清晰度：我清楚接下来可以推进哪些目标 |
| Q5 | Perceived Playability | 参考 PXI Ease of Control / Functional 改编（`EV-11`） | I was able to interact with quests, NPCs, and areas without encountering broken logic or dead ends. | 感知可玩性：我能正常与任务、NPC 和区域交互，未遇到逻辑损坏或死路 |
| Q6 | Update Waiting Experience | **本项目自定义** | The waiting time during dynamic content updates did not disrupt my gameplay flow. | 更新等待体验：动态内容更新时的等待时间未打断游玩节奏 |
| Q7 | Overall Experience | **本项目自定义** | Overall, the dynamic world updates improved my experience compared to a static script. | 整体体验：总体而言动态更新提升了体验 |
| Q8 | Trust / Anomaly Check | **本项目自定义** | I noticed contradictions or strange changes in the world that broke immersion. *(Reverse-scored)* | 异常反向题：我注意到破坏沉浸感的矛盾或怪异改动（反向计分） |
| OQ1 | Open Feedback | **本项目自定义** | Which moment felt most responsive or surprising? | 开放题 1：哪个瞬间最让你感到世界有响应或惊喜？ |
| OQ2 | Anomaly Report | **本项目自定义** | Did you encounter any confusing text, broken quest, or frustrating wait? Please describe. | 开放题 2：是否遇到令人困惑的文本、损坏的任务或令人烦躁的等待？ |

*量表锚点*：`1 = Strongly Disagree`, `2 = Disagree`, `3 = Neutral`, `4 = Agree`, `5 = Strongly Agree`。

## 3. 试玩流程、操作说明与观察记录模板
1. **研究人员操作流程**（总时长约 25–30 分钟/人）：
   - (0–3 min) 提供 PIS 与同意书，确认成年自愿参与及随时无理由退出权；分配匿名编号（如 `P01`）。
   - (3–5 min) 简短操作说明（仅介绍按键与基础玩法，**不暗示**研究假设或期待正面评价，防止 Experimenter Influence）。
   - (5–20 min) 参与者自由试玩 15 分钟（覆盖至少 3–4 次动态更新检查点）；研究人员记录静默观察表，不主动干预选择。
   - (20–25 min) 参与者填写匿名问卷；(25–30 min) 简短半结构化追问并致谢结束。
2. **结构化观察记录字段（匿名 JSON/CSV）**：`participant_pseudonym`、`session_date`、`play_duration_min`、`checkpoints_triggered`、`observed_wait_latency_ms_list`、`observed_bugs_or_deadends`、`verbalized_confusion_notes`、`gameplay_experience_level (novice|intermediate|frequent)`。

## 4. 伦理与数据最小化管理规范
- **Consent & Withdrawal**：书面/电子知情同意，参与者可在数据匿名化汇总前随时要求撤回并删除数据。
- **Data Minimisation**：**不采集**姓名、学号、联系方式、音视频录制（除非原伦理文件明确批准）或其他与研究无关的敏感信息；实验分析表仅保留匿名伪码 `P01..P10`。
- **Storage & Retention**：匿名问卷与日志加密存储于学校/个人受控设备，仅研究人员与导师可访问，按大学伦理规定期限保存并于毕业考核后销毁；论文仅报告汇总统计与去标识化引语。
- **分析方法**：定量题项仅报告中位数、IQR 与分布（不做夸大推论检验）；开放题与观察记录采用主题归类（Thematic Grouping）并与自动化日志交叉核对（Triangulation）。
