# 12 — Technical Verification Report

本报告完整记录 Task 3.8 独立 Python 技术原型（PoC）的实际实现范围、测试环境、真实运行结果、开发期捕获并修复的真实缺陷以及 Mock 与真实验证的严格边界。

---

## 1. 技术 PoC 目标与验证边界

- **目标**：在不修改用户既有 FYP 仓库代码、不依赖外部 LLM API 或 Godot 运行时的前提下，以**真实可执行的确定性代码与断言**验证 RQ2 的数据契约、共享确定性验证器、显式依赖分析、写集合权限强制、振荡检测、局部补丁合并、S1 原子保护与有效内容保留指标计算的正确性。
- **Mock vs Real 严格区分**：
  - **Actual Real Execution（真实执行）**：JSON 语法解析、JSON Schema Draft 2020-12 校验（正反例）、规范化 SHA-256 世界状态哈希校验、Layer A 确定性结构/引用/写冲突/`runtime_adjustments`/S1 历史与玩家保护/有界 BFS 空间与任务可达性校验、显式依赖图 BFS 邻域提取、写集合与受保护集合权限拦截、局部补丁合并与 Provenance 追踪、语义指纹振荡检测、有界迭代终止、S1 原子隔离、以及 EVCPR/CVOPR/UMR/JSPS 指标计算。
  - **Mock / Synthetic（模拟/合成）**：`examples/original_agent_outputs.json`、`examples/repair_patch.json`、`examples/repair_execution_trace.json` 中的 Agent 生成与修复提议均为人工构造的合成输入（在 JSON 中明确标注为 `SYNTHETIC_RQ1_OUTPUT` / `SYNTHETIC_EXECUTION_TRACE` / `MOCK_AGENT_EXECUTION_TRACE`）；Layer B 语义 Critic 仅提供接口与 `MOCK_SEMANTIC` 注入钩子。
  - **严正声明**：本 PoC **尚未连接真实 LLM API，也尚未与 Godot 4.3 引擎联调**，所有通过结果仅证明确定性控制面与数据契约正确，**绝不能**解读为证明了 LLM 的真实冲突检测或语义修复能力。

---

## 2. 测试环境与依赖说明

- **操作系统**：macOS (sandbox)
- **Python 版本**：`Python 3.9.6`
- **第三方包状态**：沙盒环境未预装 `jsonschema`、`pydantic`、`pytest`（且无网络访问）。
- **Schema 验证实现**：编写了零外部依赖的纯 Python Draft 2020-12 子集验证器 `scripts/schema_validator.py`（严格检查 `type`, 联合类型, `required`, `additionalProperties`, `properties`, `enum`, `minimum`, `maximum`, `minLength`, `minItems`, `pattern`, `items`），并自动检测本地是否安装 `jsonschema`（若已安装则优先委托 `jsonschema.Draft202012Validator`）。外部复现可选安装 `requirements.txt` 中的 `jsonschema>=4.20.0`。

---

## 3. 实际运行脚本与真实测试结果

全部 4 个独立验证脚本均在 `Task_3.8_Research/` 目录下真实执行，返回退出码 `0`：

| 脚本名称 | 覆盖测试项 | 实际断言数 / 组数 | 运行结果 |
|---|---|---|---|
| `scripts/validate_examples.py` | 20 个 JSON 文件解析、7 个 Schema 正例校验、2 个畸形输入反例拒绝、全文件 SHA-256 状态哈希一致性、Task/Op/Conflict/Repair 交叉引用、依赖图与合法循环、`T23` Ground Truth 隔离 | 7/7 组检查全部通过 | **PASS (exit 0)** |
| `scripts/verify_repair_poc.py` | `T01`–`T20` 与 `T24`（有效候选、结构/写/`runtime_adjustments` 冲突、不可变历史、玩家状态保护、直接修复、依赖检查、保护有效依赖、级联修复、多独立冲突、权限强制、非法/空修复拒绝、`runtime_adjustments` 非 No-op、有界迭代、振荡检测、全局重验、原子保护、失败保留 S1、Provenance 追踪） | 21 项核心用例全部通过 | **PASS (exit 0)** |
| `scripts/verify_preservation_metrics.py` | `T21` 标准保留率、`T22` 分母为零、`candidate_rejected` 强制 CVOPR=0/JSPS=0、空补丁作弊拦截、全局重生成惩罚、删任务 `reward_hacking_flags` 强制 JSPS=0 | 6/6 项测试全部通过 | **PASS (exit 0)** |
| `scripts/verify_boundary_cases.py` | `ADV-01` 合法循环引用容忍、`ADV-02` 同实体无关字段并发写入容忍、`ADV-03` 删除后悬空引用捕获、`ADV-04` 冲突 `runtime_adjustments` 捕获、`ADV-05` 唯一物品重复归属捕获、`ADV-06` 不支持的引擎动作捕获、`ADV-07` 原候选包与 S1 不可变性、`ADV-08` `runtime_adjustment` 篡改玩家状态拦截 | 8/8 项对抗边界测试全部通过 | **PASS (exit 0)** |

---

## 4. 验证过程中实际捕获并修复的两个真实缺陷

在首次运行 `verify_repair_poc.py` 时，真实断言成功暴露了两个隐蔽实现缺陷，经定位后已修复并全量重测通过：
1. **缺陷 1（重复功能冲突记录）**：在 `SCN-010` 中，`quest_explore_crypt` 的两个子目标均指向停用区域 `reg_sunken_crypt`，初版校验器为同一 `(quest, region)` 对生成了两条重复的 `UNREACHABLE_QUEST_TARGET_REGION` 冲突记录。修复方式：按 `(quest_id, target_region_id)` 聚合受影响 `field_paths` 生成单条规范冲突记录。
2. **缺陷 2（振荡指纹被审计元数据污染）**：在运行 `T17` 振荡检测时，初版 `compute_bundle_fingerprint()` 对整个 Bundle 字典求哈希，因每轮修补均向 `repair_history` 追加新记录，导致内容已回退到先前状态的补丁包哈希值不同而未能触发 `OSCILLATION_DETECTED`。修复方式：指纹函数改为仅对语义视图（剔除 `repair_history` 后的 `operations` 与 `runtime_adjustments`）求规范化 SHA-256，修复后 `T17` 准确触发 `OSCILLATION_DETECTED`。

---

## 5. 未运行的测试与已知局限

- **Not Executed（未运行）**：
  1. 真实 LLM API 调用下的 Layer B 语义冲突检测与 `R1/R2/R3` 语义修复对比（待 Phase 2–3 执行）；
  2. Godot 4.3 运行时场景加载与实际玩家操作联调（待 Phase 4 执行）；
  3. 完整 `jsonschema` 第三方库后端验证（因沙盒无 `jsonschema` 与网络，已使用纯 Python Draft 2020-12 子集验证器替代）。
- **已知 PoC 局限**：`repair_engine_poc.py` 中的依赖提取仅覆盖预定义标准引用字段集；复杂多步条件-效果锁链（如 A 钥匙开 B 门拿 C 钥匙开 D 门）的有界前向规划器将在 Phase 1 正式服务中按需扩展。

---

## 6. 可复现验证命令

```bash
cd Task_3.8_Research
python3 scripts/validate_examples.py
python3 scripts/verify_repair_poc.py
python3 scripts/verify_preservation_metrics.py
python3 scripts/verify_boundary_cases.py
```
