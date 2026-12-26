# File 10 — Repository Structure & Current-to-Target Mapping（Task 3.10.10）

## 1. 源码访问状态透明声明

本项目正式仓库 `https://github.com/Cx330-cpu/FYP-Dynamic-Game-Generation` 在当前沙箱环境中不可访问且未提供本地副本。遵循**严禁猜测、严禁假设仍为原始 Arcane Quest** 的原则：
- 下表所有当前实现状态统一标记为 **`Not Verified`**；
- Coding Agent 必须以 **`IMP-400`（Repository Inspection & As-is Audit）** 为第一任务，实地核对 Git Commit、分支、`project.godot`、Autoload、已有场景与后端目录后再填写实际映射。

## 2. 推荐目标仓库目录结构（Target Repository Layout）

```text
FYP-Dynamic-Game-Generation/
├── game/                              # Layer 1: Godot 4.3 Project (Arcane Quest base)
│   ├── project.godot                  # Autoloads: WorldRegistry, CheckpointController
│   ├── assets/                        # Reused Arcane Quest art, tilesets, audio
│   ├── core/
│   │   ├── world_registry.gd          # MOD-L1-01 Authoritative S0/S1/S2 registry
│   │   ├── state_exporter.gd          # MOD-L1-01 WorldContext export & canonical hash
│   │   ├── observation_recorder.gd    # MOD-L1-02 PlayerObservation capture
│   │   ├── checkpoint_controller.gd   # MOD-L1-02 Local HTTP client & stale CAS guard
│   │   └── atomic_patch_applier.gd    # MOD-L1-03 Preflight/Staging/Commit/Rollback
│   ├── runtimes/                      # MOD-L1-04 Domain Runtimes (Region/NPC/Dialogue/Quest/Combat/Event)
│   └── tests/                         # Godot GUT / headless integration smoke tests (AT-GOD-001)
├── backend/                           # Layer 2-4: Python FastAPI + Pydantic v2 Backend
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py                    # MOD-L2-01 FastAPI REST endpoints (/v1/world/update, /v1/validate)
│   │   ├── contracts/                 # Ported directly from Task_3.10/contracts/ (v1.2.0)
│   │   ├── infra/                     # MOD-L2-02/03/04 DependencyExtractor, ModelClient, Budget, PatchProcessor
│   │   ├── rq1/                       # MOD-L3-01/02/03 LLMManager, Scheduler, 3 Agents, OutputAggregator
│   │   └── rq2/                       # MOD-L4-01/02 SharedValidator (Layer A+B), RepairController, ScopeEnforcer
│   └── tests/                         # Ported unit & adversarial regression tests (34+ cases)
├── experiments/                       # Layer 5: Research Evaluation (strictly isolated from game/)
│   ├── adapters/                      # MOD-L5-01 G1, G4, R1, R2, R3 (+ optional G2/G3/R3_NO_DEP)
│   ├── runner/                        # MOD-L5-02 ExperimentRunner & GT Isolator
│   ├── evaluation/                    # MOD-L5-03 Layer C Oracle & MetricsCalculator
│   ├── datasets/                      # Ported from Task_3.10/migration/migrated_datasets/ (v1.2.0)
│   ├── ground_truth/                  # Physically isolated (ported from migrated_ground_truth/)
│   └── results/
│       ├── synthetic/                 # Dry-run outputs only
│       └── real/                      # Real LLM experiment outputs only
└── docs/
    └── sds/                           # Frozen Task_3.10 Unified Architecture baseline
```

## 3. Current-to-Target 映射模板（待 `IMP-400` 实地填报）

| 目标模块 | Target Path（建议） | 当前源码状态 | 处置决策（待 `IMP-400` 确认） |
|---|---|---|---|
| Godot 基础移动/战斗/美术/对话插件 | `game/assets/`, `game/runtimes/` | `Not Verified` | 预期 `Reuse As-is` 或 `Adapt Existing` |
| `WorldRegistry` & `StateExporter` | `game/core/world_registry.gd` | `Not Verified` | 待核对是否已有雏形 |
| `AtomicPatchApplier` & `CheckpointController` | `game/core/atomic_patch_applier.gd` | `Not Verified` | 待核对是否已有 HTTP 接口 |
| Python v1.2 契约与确定性引擎 | `backend/app/contracts/` | `Not Verified` | 直接复用 Task 3.10 已验证的 `contracts/` |
| RQ1 协调器与 3 专业 Agent | `backend/app/rq1/` | `Not Verified` | 复用 `scheduler.py` 参考实现并接入真实 LLM |
| RQ2 验证器与有界修复循环 | `backend/app/rq2/` | `Not Verified` | 复用 `validator.py` / `repair_engine.py` 并实现 Layer B Critic |
| 实验运行器与指标计算 | `experiments/` | `Not Verified` | 复用 `metrics_and_isolation.py` 与迁移后 18 场景 |
