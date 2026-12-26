# 11 — Design Decision Register

本登记表记录 Task 3.8 中继承的既有约束及本次提出的全部关键设计决策。严禁将本次新提出的建议标记为用户已确认。

| Decision ID | Problem | Alternatives | Recommended Choice | Evidence IDs | Rationale | Risks | Status |
|---|---|---|---|---|---|---|---|
| `DEC-01` | 事务边界与玩家真实行为保护 | A. 允许回滚 S1 至 S0 消除冲突；B. 严格锁定 S1，修复仅针对候选补丁包 | **B. 严格锁定 S1 不可变边界，失败保留 S1** | `EVID-06`, `EVID-18` | 符合 Task 3.6 既定约束与变更传播意图保护原则 | 部分冲突若与 S1 根本矛盾只能拒绝整包 | `Accepted Existing Constraint` |
| `DEC-02` | 游戏内容冲突主分类与 Read-Write 归属 | A. 照搬 MAST 14 类；B. 设 5 主类并将 RW 重叠记为候选证据而非直接冲突 | **B. 5 主类 (`STRUCTURAL`, `WRITE_CONFLICT`, `WORLD_STATE`, `FUNCTIONAL`, `SEMANTIC`) + RW 仅作证据** | `EVID-03`, `EVID-09` | 避免将通用 MAS 故障或无害 RW 重叠误判为冲突 | 隐式语义 RW 依赖若未被 Layer B 检出可能漏报 | `Recommended` |
| `DEC-03` | 冲突记录中的不确定性表达 | A. 使用 LLM 自报置信度分数仲裁；B. 三态 `evidence_status` + 禁止自报置信度仲裁 | **B. 三态证据状态 (`DETERMINISTICALLY_PROVEN`, `CANDIDATE_SEMANTIC`, `SUSPECTED_UNCERTAIN`)** | `EVID-11` | CRT 实证表明 LLM 自报置信度未校准且易被操纵 | `SUSPECTED_UNCERTAIN` 降级为 `ADVISORY` 可能导致少量真实语义冲突未自动修补 | `Recommended` |
| `DEC-04` | 验证三层划分与 Layer B 实验公平性 | A. 仅在 R3 启用语义检测；B. Layer A 确定性共享 + Layer B 独立 Critic（Exp B 中 R1/R2/R3 共享相同冲突报告）+ Layer C 独立 Oracle | **B. 三层严格分离 + Exp A/B/C 解耦** | `EVID-01`, `EVID-10`, `EVID-12`, `EVID-14` | 防止循环验证并区分“检测贡献”与“修复贡献” | 需维护独立评测 Oracle 标注成本 | `Requires User Approval` |
| `DEC-05` | 修复范围识别方法 | A. 仅报错定位；B. 纯 LLM 判断；C. 纯图传播全重跑；D. Hybrid 确定性提取检查范围 + Manager 筛选修复范围 | **D. Hybrid 依赖感知范围识别（检查范围 $\neq$ 修复范围）** | `EVID-05`, `EVID-07`, `EVID-08`, `EVID-16` | 兼顾多跳结构召回与语义克制，避免过度重生有效邻居 | 在小规模世界可能不如纯 LLM (`R2`) 划算，需实验检验 | `Requires Experimental Evaluation` |
| `DEC-06` | 修复范围主粒度 | A. Agent/Task 级；B. Entity 级；C. Operation 级为主 + Field 级辅助 (`runtime_adjustments`) | **C. Operation-level 为主 + Field-level 辅助** | `EVID-01`, `EVID-03`, `EVID-18` | 与 `ContentUpdateBundle` 对齐，避免单任务内“一错毁全部有效操作” | 跨操作强耦合时需由 Manager 协调打包为耦合修复组 | `Recommended` |
| `DEC-07` | 修复执行架构 | A. 复用现有 Manager + 3 专业 Agent + 确定性范围强制；B. 新增独立 Repair Agent；C. 单 LLM 直接出 Diff | **A. Hybrid 确定性引导 + 复用现有 Manager 与 3 专业 Agent（零新增 Agent）** | `EVID-01`, `EVID-18` | 遵循最小必要复杂度，复用 Task 3.7 领域能力 | 多一次 Manager 规划调用，需计入 Token 成本公平比较 | `Requires User Approval` |
| `DEC-08` | 修复作用目标与 Provenance | A. 直接改候选世界快照；B. 作用于候选 `ContentUpdateBundle` 并追加 `repair_history` | **B. 操作级补丁修补 `ContentUpdateBundle` + 纯函数投影 $S_2^{\text{cand}}$** | `EVID-08`, `EVID-18` | 完整保留原始 Agent/Task/Op 来源与审计链，天然隔离 S1 | 补丁合并逻辑需严格校验操作 ID 存在性 | `Recommended` |
| `DEC-09` | 修复后重验策略 | A. 增量缓存局部重验；B. 每轮修复后执行完整候选世界全局确定性重验 | **B. 局部修复 + 完整候选世界全局重验** | `EVID-01`, `EVID-15`, `EVID-18` | 小型 RPG 确定性全局校验耗时毫秒级，消除增量缓存一致性风险 | 若未来世界扩至上万实体需再考虑增量索引 | `Recommended` |
| `DEC-10` | 有效内容保留指标设计 | A. 单一未修改对象比例；B. 分离 EVCPR（既有）与 CVOPR（候选）+ UMR + 防作弊联合指标 JSPS | **B. EVCPR + CVOPR + UMR + JSPS** | `EVID-13`, `EVID-18` | 防止既有无关实体稀释候选保留率，并阻断空补丁/拒收/删任务作弊 | 语义等价但字面改写的内容需 Layer C 人工/语义复核 | `Requires User Approval` |
| `DEC-11` | RQ2 迭代与范围扩大预算 | A. 沿用 RQ1 的 `max=1`；B. 独立设置 `max_iterations=3, max_scope_expansions=1` + 语义指纹振荡终止 | **B. 独立于 RQ1，暂设 `max_iterations=3, max_scope_expansions=1` 待 Pilot 校准** | `EVID-01`, `EVID-04`, `EVID-11`, `EVID-15` | 级联冲突至少需 2 轮收敛；指纹去重可提前终止振荡 | 过高预算会增加延迟，需 Pilot 实测收敛分布 | `Requires Experimental Evaluation` |
| `DEC-12` | RQ2 对照实验组配置 | A. 仅 R1 vs R3；B. R1（全局重生）+ R2（常规局部修复，允许完整语义推理）+ R3（依赖感知局部修复） | **B. 三组同步进入 Pilot，视结果决定是否增补 `R3-NoEnforce` 消融** | `EVID-01`, `EVID-03`, `EVID-13` | 仅对比 R1 无法区分“局部修复”与“依赖感知”的各自贡献 | 3 组增加 Pilot API 成本，已在 72 次小规模方案中控成本 | `Deferred to Task 3.9` |
| `DEC-13` | 有界功能可达性验证深度 | A. 仅地图 DFS；B. BFS 空间可达 + 物品/NPC 可访问 + 引擎动作白名单 + 单层锁钥检查；C. 完整蒙特卡洛游玩仿真 | **B. 有界符号可达性与引擎动作兼容性校验（诚实声明不包含战斗胜率仿真）** | `EVID-15`, `EVID-17` | 平衡本科 FYP 实施成本与 IVIE 暴露的物品不可达盲区 | 无法捕获复杂多步数值死锁或战斗平衡问题 | `Requires Prototype Verification` |
| `DEC-14` | Normalizer 职责红线 | A. 允许 Normalizer 自动修补悬空引用；B. 严格限定仅做无歧义格式规范化与合法默认值填充 | **B. 严格限权 Normalizer，禁止解决游戏语义与引用冲突** | `EVID-14` | 避免公共预处理提前抹平 RQ2 待测冲突 | 无 | `Recommended` |
| `DEC-15` | 真实 LLM + Godot 端到端联调与正式样本量 | 在 Pilot 实测自然冲突率、Token 成本与效应量后确定 | **先完成纯 Python 后端 RQ2 Pilot，再于 Task 3.9/3.10 冻结正式样本量与 Godot 联调** | `EVID-18` | 避免在缺乏先验效应量时拍脑袋承诺大样本实验 | 需严格记录 Pilot 阶段所有调整 | `Deferred to Task 3.9` |
