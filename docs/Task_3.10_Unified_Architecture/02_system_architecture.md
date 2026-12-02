# File 02 — System Architecture & Views（Task 3.10.2）

## 1. 五层最小充分系统架构

系统严格划分为五层，避免新增外部图数据库、向量数据库、消息队列或常驻 Repair Agent：

- **Layer 1 — Godot Game Runtime**：唯一权威世界状态所有者（维护 S0 / S1 / S2）、固定游戏机制执行器、玩家行为记录器、检查点 HTTP 客户端及双缓冲原子提交器。
- **Layer 2 — Shared Infrastructure**：FastAPI 本地 REST 接口、单一权威 Pydantic v2 契约（`v1.2.0`）、`WorldContextBuilder`、确定性 `DependencyExtractor`、`ModelClient`、`ExecutionBudget`、`PatchProcessor`（纯函数投影与两阶段 `$tmp_*` 解析）与全链路 `ProvenanceLogger`。
- **Layer 3 — RQ1 Coordination**：`LLMManager`（混合影响识别 + 动态 DAG 规划）、`TaskPlanValidator`（入口强校验）、`RuleBasedScheduler`（波次调度 + 上游契约校验 + 最多 1 次重规划）、3 个专业 Agent（`agent_world_combat`, `agent_npc_narrative`, `agent_quest_event`）与 `OutputAggregator`。
- **Layer 4 — RQ2 Validation & Repair**：公共 `SharedValidator`（Layer A 确定性+有限功能可达性 + Layer B 独立语义 Critic）、`ConflictRecordBuilder`、`RepairController`（复用现有 Manager + Scheduler + 3 专业 Agent）、两阶段 `ScopeEnforcer`（应用前 + 应用后状态 Diff）与 `IntentPreservationGate`。
- **Layer 5 — Research Evaluation**：共享底座的 `SingleAgentBaseline`（G1）、`ArchitectureAdapters`（G1/G4/R1/R2/R3 及可选消融）、`ScenarioLoader` + 严格 `GroundTruthIsolator`、`ExperimentRunner`（E0–E3）、离线 `IndependentEvaluationOracle`（Layer C）与 `MetricsCalculator`。

## 2. 架构依赖方向红线

严禁以下逆向或越权依赖：
1. Godot 运行时严禁读取或依赖任何实验数据集与 Ground Truth；
2. 正常 Agent / Manager / Validator 输入严禁接触 Ground Truth；
3. `SharedValidator` 严禁隐式修改候选补丁或世界状态；
4. `Scheduler` 严禁直接写入权威世界 S1/S2；
5. 专业 Agent 严禁直接修改其他 Agent 或引擎内部状态；
6. 严禁多模块各自维护独立权威世界副本；
7. RQ1 重规划（$\le 1$）与 RQ2 修复（$\le 3$）严禁相互递归调用且必须受统一 `ExecutionBudget` 控制。

## 3. 七幅可编辑架构视图（Mermaid）

### 3.1 Overall Component Diagram

```mermaid
flowchart TB
    subgraph L1["Layer 1: Godot 4.3 Game Runtime (Authoritative State Owner)"]
        WR["WorldRegistry & StateExporter"]
        PC["PlayerObservationRecorder & CheckpointController"]
        PA["ContentLoader & AtomicPatchApplier"]
        DR["Domain Runtimes (Region/NPC/Dialogue/Quest/Combat/Event)"]
    end

    subgraph L2["Layer 2: Python Shared Infrastructure"]
        API["FastAPI REST Interface & v1.2 Pydantic Contracts"]
        DEP["WorldContextBuilder & DependencyExtractor"]
        PP["PatchProcessor & CanonicalHasher"]
        MC["ModelClient, ExecutionBudget & ProvenanceLogger"]
    end

    subgraph L3["Layer 3: RQ1 Dependency-aware Coordination"]
        MGR["LLMManager (Impact & DAG Planner)"]
        SCH["TaskPlanValidator & RuleBasedScheduler"]
        AG["3 Specialist Agents (World&Combat / NPC&Narrative / Quest&Event)"]
        AGG["OutputAggregator"]
    end

    subgraph L4["Layer 4: RQ2 Validation & Dependency-aware Repair"]
        VAL["SharedValidator (Layer A Deterministic/Functional + Layer B Semantic)"]
        REP["RepairController, Two-Stage ScopeEnforcer & IntentGate"]
    end

    subgraph L5["Layer 5: Research Evaluation (Offline & Controlled Runners)"]
        EXP["ExperimentRunner, ArchitectureAdapters (G1/G4/R1-R3) & GT Isolator"]
        ORC["IndependentEvaluationOracle (Layer C) & MetricsCalculator"]
    end

    PC -->|"HTTP POST /v1/world/update (WorldContext S1)"| API
    API -->|"Validated ContentUpdateBundle / Reject"| PA
    PA --> WR
    WR --> DR
    API --> DEP
    DEP --> MGR
    MGR --> SCH
    SCH --> AG
    AG --> AGG
    AGG --> VAL
    VAL -->|"Valid"| API
    VAL -->|"Conflicts"| REP
    REP -->|"Reuses Manager/Scheduler/Agents"| MGR
    REP -->|"Revalidated Bundle or Reject"| API
    EXP -->|"Isolated Inputs"| API
    EXP --> ORC
```

### 3.2 Runtime Data Flow Diagram

```mermaid
flowchart LR
    S0["S0 Authoritative World"] -->|"Real Player Action"| S1["S1 Committed World (Godot)"]
    S1 -->|"Export Full WorldSnapshot + PlayerObservation"| CTX["WorldContext (v1.2)"]
    CTX -->|"Deterministic Extract"| DG["ContentDependencyGraph"]
    CTX & DG -->|"Hybrid Reasoning"| IMP["ImpactAnalysis + TaskPlan DAG"]
    IMP -->|"Wave Execution"| OUT["Individual AgentOutputs"]
    OUT -->|"Conflict-checked Merge"| B0["Candidate ContentUpdateBundle (B0)"]
    B0 -->|"Pure Projection S1 + B0"| CW0["Candidate World (Uncommitted)"]
    CW0 -->|"Layer A + Layer B"| VR["ValidationReport + ConflictRecords"]
    VR -->|"Overall Valid"| COMMIT["Godot Preflight -> Staging -> Atomic Commit -> S2"]
    VR -->|"Blocking Conflicts"| RLOOP["RQ2 Bounded Local Repair (<=3 iter, <=1 scope exp)"]
    RLOOP -->|"Repaired & Revalidated"| COMMIT
    RLOOP -->|"Budget Exhausted / Rejected"| KEEP["Reject Candidate & Preserve S1"]
```

### 3.3 RQ1 Coordination Sequence Diagram

```mermaid
sequenceDiagram
    participant G as Godot CheckpointController
    participant API as FastAPI Backend
    participant DEP as DependencyExtractor
    participant MGR as LLMManager
    participant SCH as RuleBasedScheduler
    participant AG as 3 Specialist Agents
    participant AGG as OutputAggregator

    G->>API: POST /v1/world/update (WorldContext S1)
    API->>DEP: Extract explicit ContentDependencyGraph(S1)
    DEP-->>API: ContentDependencyGraph
    API->>MGR: Analyze impact & plan TaskPlan DAG
    MGR-->>API: ImpactAnalysis + TaskPlan (or no_update_needed)
    alt no_update_needed == true
        API-->>G: 200 OK (NO_UPDATE_NEEDED)
    else tasks non-empty
        API->>SCH: validate_task_plan() + execute waves
        loop Each Ready Wave (<=3 parallel)
            SCH->>AG: Execute task with S1 + upstream candidate outputs
            AG-->>SCH: AgentOutput (operations + runtime_adjustments)
            SCH->>SCH: Verify output contract & domain permissions
        end
        opt Task failure & replan_count == 0
            SCH->>MGR: Bounded replan (max 1)
        end
        SCH-->>AGG: Completed AgentOutputs
        AGG->>AGG: Detect write conflicts & resolve $tmp_* two-phase
        AGG-->>API: Candidate ContentUpdateBundle (B0)
    end
```

### 3.4 RQ2 Validation & Local Repair Sequence Diagram

```mermaid
sequenceDiagram
    participant API as Pipeline Controller
    participant VAL as SharedValidator (Layer A + B)
    participant MGR as LLMManager (Scope & Plan)
    participant SCH as RuleBasedScheduler & 3 Agents
    participant SE as Two-Stage ScopeEnforcer & IntentGate

    API->>VAL: validate_candidate_bundle(S1, B0)
    VAL-->>API: ValidationReport (conflicts > 0)
    loop iter = 1..3 (while budget remains)
        API->>MGR: Identify RepairScope (Inspection != Repair) & RepairPlan
        MGR-->>API: RepairScope + RepairPlan
        API->>SCH: validate_repair_plan() & execute repair tasks
        SCH-->>API: RepairPatch
        API->>SE: Stage 1 Pre-check + Stage 2 Post-application Diff + IntentGate
        alt Scope or Intent Violation
            SE-->>API: Violation recorded (consume iteration)
        else Scope & Intent Passed
            API->>VAL: Full Candidate Revalidation(S1, B_repaired)
            alt overall_valid == true
                VAL-->>API: REPAIRED_CANDIDATE_READY
            else conflicts remain
                VAL-->>API: Continue (optional 1 scope expansion within 3 iters)
            end
        end
    end
    Note over API: If still invalid after budget -> REJECTED_KEEP_S1
```

### 3.5 World State Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> S0_PRE_PLAYER_ACTION
    S0_PRE_PLAYER_ACTION --> S1_POST_PLAYER_ACTION: "Godot commits real player action"
    S1_POST_PLAYER_ACTION --> CANDIDATE_UNCOMMITTED: "Python pure-function projection (S1 + Bundle)"
    CANDIDATE_UNCOMMITTED --> CANDIDATE_UNCOMMITTED: "RQ2 local repair iteration (isolated)"
    CANDIDATE_UNCOMMITTED --> S2_COMMITTED: "Validation pass + Godot CAS & Atomic Commit"
    CANDIDATE_UNCOMMITTED --> S1_POST_PLAYER_ACTION: "Validation/Repair/Commit failure -> Discard candidate, preserve S1"
    S2_COMMITTED --> S0_PRE_PLAYER_ACTION: "Next player turn begins (S2 becomes new S0)"
```

### 3.6 Experiment Execution Diagram (E0–E3)

```mermaid
flowchart LR
    DS["Migrated 18 Scenarios (v1.2)"] --> ISO["Strict GT Isolator (extra='forbid' + nested scan)"]
    GT["Physically Isolated Ground Truth (18 files)"] --> ORC["Layer C Offline Oracle & MetricsCalculator"]
    ISO --> E1["E1 RQ1 Runner (G1 vs G4, 36 runs, rq2_repair=false)"]
    ISO --> E2A["E2-A Detection Runner (8x3=24 runs)"]
    ISO --> E2B["E2-B Repair Runner (R1/R2/R3, 7x3=63 runs, global_fallback=false)"]
    E1 & E2A & E2B --> LOG["ExperimentRunRecord + ExecutionTrace"]
    LOG --> ORC
    ORC --> MET["Impact F1 (fixed) + RSR / CVOPR / EVCPR (dual-track) + Paired Stats"]
```

### 3.7 Error and Termination State Diagram

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> PlayerActionCommitted: "Godot commits action (S1)"
    PlayerActionCommitted --> ContextCaptured: "Export WorldContext"
    ContextCaptured --> Generating: "RQ1 / G1 execution"
    Generating --> CandidateGenerated: "Bundle B0 aggregated"
    Generating --> Idle: "NO_UPDATE_NEEDED"
    Generating --> Failed: "API/Timeout/Budget exhausted"
    CandidateGenerated --> Validating: "Layer A + Layer B"
    Validating --> ReadyToCommit: "overall_valid == true"
    Validating --> Repairing: "Conflicts & RQ2 enabled"
    Validating --> Rejected: "Conflicts & RQ2 disabled (E1)"
    Repairing --> ReadyToCommit: "Revalidation pass & IntentGate pass"
    Repairing --> Rejected: "Repair budget exhausted -> Keep S1"
    ReadyToCommit --> Committing: "Godot CAS check (version & hash)"
    Committing --> Committed: "Atomic scene-tree commit (S2)"
    Committing --> Stale: "Godot world_version advanced"
    Committing --> Rejected: "Staging/instantiation rollback -> Keep S1"
    Rejected --> Idle
    Stale --> Idle
    Failed --> Idle
    Committed --> Idle
```
