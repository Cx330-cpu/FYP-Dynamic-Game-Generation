# 研究决策登记表（Research Decision Register）

> 本文件由 `backend/scripts/render_decision_register.py` 根据 `research_decision_register.json` 自动生成，请勿手工编辑。
> 权威数据源为 JSON 文件。

- 更新任务：IMP-702 G1 playable opening and continuation
- 更新日期：2026-12-06
- 编号规则：RD-NNN. New namespace so that no frozen ID is reused: DD-01..DD-16 (Task 3.7), DEC-01..DEC-15 (Task 3.8), ED-01..ED-13 (Task 3.9), DEC-U01..DEC-U15 (Task 3.10, DEC-U10 still Open in the development issue register). Entries are append-only; a changed decision gets a new RD entry that supersedes the old one.

Frozen Task 3.x registers stay unchanged and remain the historical record of the original design. This register records research decisions taken after Task 3.10 v1.2.0 was frozen. implementation_status is updated by the implementing task from real evidence only; Human-verified requires a researcher playtest. Feedback round 2026-12-05: RD-015 Automated-verified (rule set IMP-702.1); RD-016 and RD-003 notes; RD-019 (same-environment Single-Agent comparison, prepared, awaiting authorisation) and RD-020 (B1 vs R5-corrected interpretation) added. Real-flow round 2026-12-05: RD-019 pilot results; RD-021 (real-flow authorisation without a cost limit and adventure per-call overrides) added. First real victory review 2026-12-05: RD-022 (first real Single-Agent victory accepted as a development diagnostic case; success-oriented Single-Agent trials stop) added; RD-019 and RD-021 notes. Opening failure diagnosis 2026-12-05: RD-023 (Prompt 1.3 draft, Proposed - Requires Review, not implemented) added. Opening failure analysis round 2 2026-12-06: RD-023 extended with P8 (still Proposed - Requires Review, not implemented). Implementation round 2026-12-06: RD-023 adopted for G1 and RD-024 records the opening gate, attempt accounting and offline verification.

## 总览

| ID | 标签 | 标题 | 决策状态 | 实现状态 | 需要进一步审核 |
|---|---|---|---|---|---|
| RD-001 | Decision A | Fixed Initial World | Approved | Automated-verified | No |
| RD-002 | Decision B | Original Level Removal from the Formal Runtime | Approved | Automated-verified | No |
| RD-003 | Decision C | Fixed Terminal Objective: four elemental orbs | Approved | Automated-verified | No |
| RD-004 | Decision D | Dynamic Intermediate Adventure | Approved | Automated-verified | No |
| RD-005 | Decision E | Non-linear Orb Acquisition | Approved | Automated-verified | No |
| RD-006 | Decision F | Deterministic Victory | Approved | Automated-verified | No |
| RD-007 | Decision G | Human Output Control | Approved | Automated-verified | No |
| RD-008 | Decision H | Common Experimental Environment | Approved | Implemented | No |
| RD-009 | Decision I | Evaluation Extension: full four-orb adventure layer | Approved | Started | Yes - sample size, session length and statistics remain unchanged until researcher review |
| RD-010 | Decision J | IMP-701 Final Status | Approved | Not Applicable | No |
| RD-011 | Decision K | IMP-702 Introduction | Approved | Implemented | No |
| RD-012 | Decision L | Questionnaire and Participant Evaluation | Approved | Not Started | Yes - session length vs approved ethics scope (see U-30, MI-025) |
| RD-013 | Decision M | Research Scope Preservation | Approved | Not Applicable | No |
| RD-014 | Decision N | Historical Evidence Protection | Approved | Automated-verified | No |
| RD-015 | Orb integrity | Objective orb integrity without a closed acquisition-channel list | Approved | Automated-verified | No - rule set IMP-702.1 implemented on the researcher's instruction of 2026-12-05; Gold Standard and quality evaluation of acquisitions remain separate (principle 9) |
| RD-016 | Checkpoint policy | Unified key-player-action generation checkpoints | Approved | Automated-verified | Yes - trigger parameters to be checked with pilot data |
| RD-017 | Start kit | Initial player equipment | Approved | Automated-verified | No |
| RD-018 | Death policy | Respawn in the sanctuary | Approved | Automated-verified | No |
| RD-019 | Single-Agent adventure comparison | Same-environment Single-Agent comparison in goal_world_v1 and the Adventure Session | Approved | Automated-verified | Yes - real pilot runs were authorised on 2026-12-05 to get the flow running (RD-021); the formal comparison still needs the researcher's choice of profile (DEC-U10 Open), session caps and protocol |
| RD-020 | B1 vs R5-corrected interpretation | Interpretation of the B1 manual clear and the R5-corrected control | Approved | Not Applicable | No |
| RD-021 | Real-flow authorisation and per-call overrides | Authorised real Single-Agent adventure runs without a cost limit; adventure per-call overrides | Approved | Automated-verified | Yes - pilot settings for getting the flow running; the formal comparison's limits, profile (DEC-U10) and protocol are not decided by this entry |
| RD-022 | First real Single-Agent victory | Accept the first real Single-Agent victory as a development diagnostic case; stop success-oriented Single-Agent trials | Approved | Not Applicable | Yes - researcher final review of the victory report; provider usage reconciliation EXTERNAL_VERIFICATION_PENDING |
| RD-023 | Prompt 1.3 | G1 Prompt 1.3 shared semantics and typed content output | Approved | Automated-verified | Yes - online efficacy and formal experiment budget (DEC-U10) |
| RD-024 | G1 opening gate | Gate control on a playable G1 opening and bound regeneration | Approved | Automated-verified | Yes - evaluate with the authorised pilot protocol; report first and accumulated outcomes separately |

## RD-001: Fixed Initial World

- 日期：2026-12-05
- 原决策：Task 3.2 scheme B: fixed base world and art; the research world contained every original Arcane Quest region (WorldCatalog registered reg_prologue, reg_level1_fireorb, reg_level2_waterorb, reg_level_final, reg_epilogue).
- 当前决策：The formal game keeps only the current prologue sanctuary map as the single fixed initial region (formal region id reg_sanctuary, scene Scenes/Levels/sanctuary_start.tscn derived from the prologue map). Fixed: map, spawn, HP, start kit, gold, base combat/interaction, minimal background and opening, the four-orb objective.
- 原因：A minimal common start makes Human Control, G1, future G4 and the repair mechanism start from one reproducible S0 and keeps all later content attributable to the generation architecture.
- 影响组件：
  - `Scripts/World/world_profiles.gd`
  - `Scripts/World/world_catalog.gd`
  - `Scripts/World/world_registry.gd`
  - `Scenes/Levels/sanctuary_start.tscn`
  - `Dialogues/sanctuary_opening.dialogue`
  - `Scripts/main_menu.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
  - `fyp/docs/phase7/addenda/Task_3.2-3.6_Game_Design_Addendum.md`
  - `fyp/docs/phase7/IMP-702_Architecture_Delta.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：goal_world_v1 is the default; Play enters sanctuary_start.tscn; S0 has only reg_sanctuary and is byte-identical across new games (IW00-IW08, IW15). Manual playtest NOT EXECUTED (fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md).
- 证据：
  - `fyp/docs/phase7/IMP-702_Gate_A_Audit.md#3`
  - `fyp/results/phase7/imp702/initial-world/initial_world_results.json`
- 取代：无
- 需要进一步审核：No

## RD-002: Original Level Removal from the Formal Runtime

- 日期：2026-12-05
- 原决策：Original fixed levels (Level1-Fireorb, Level2-Waterorb, LevelFinal, epilogue) were part of the research world and reachable through hard-wired LevelExit PackedScenes.
- 当前决策：The original later levels are removed from the formal runtime: not catalogued, not exported in WorldContext, not reachable, not loaded (no PackedScene reference chain from the formal main menu or sanctuary). They stay in the repository unchanged as the legacy_arcane_v1 environment profile for historical reproduction (IMP-401/501/701, R1-R5); reusable assets and mechanics are kept.
- 原因：Hiding an exit is not isolation: prologue_start.tscn references Level1-Fireorb.tscn as an ext_resource and so loads the whole chain. Keeping the files in place preserves every historical scene path, object id and state hash.
- 影响组件：
  - `Scenes/main_menu.tscn`
  - `Scripts/main_menu.gd`
  - `Scripts/World/world_profiles.gd`
  - `fyp/tests/imp401/run_imp401.py`
  - `fyp/tests/original_game/run_tests.py`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Gate_A_Audit.md`
  - `fyp/docs/phase7/IMP-702_Implementation_Report.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：No legacy level is referenced, loaded, registered or exported in goal_world_v1 (IW01-IW05, IW12, IW17); the files and legacy_arcane_v1 profile are kept and reproduce the original world and historical runners.
- 证据：
  - `fyp/docs/phase7/IMP-702_Gate_A_Audit.md#4`
  - `fyp/results/phase7/imp702/initial-world/initial_world_results.json`
  - `fyp/results/phase7/imp702/legacy-isolation/legacy_isolation_results.json`
  - `fyp/results/phase7/imp702/regression/regression_summary.json`
- 取代：无
- 需要进一步审核：No

## RD-003: Fixed Terminal Objective: four elemental orbs

- 日期：2026-12-05
- 原决策：macro_goal text: collect four ancient orbs in the dungeons, defeat the final boss and return to the sanctuary (original linear campaign).
- 当前决策：The single terminal objective is: collect the Fire, Water, Wind and Earth orbs (fixed item ids item_orb_fire, item_orb_water, item_orb_wind, item_orb_earth) and save the world. Orb identity is a fixed game rule; no final boss and no return-to-sanctuary precondition is added.
- 原因：A common, objective end point improves comparability of full-adventure sessions without fixing the route.
- 影响组件：
  - `Scripts/World/world_profiles.gd (macro_goal)`
  - `Scripts/World/goal_objective.gd`
  - `Scripts/UI/player_hud.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Four fixed orb ids; progress from the committed inventory; HUD 宝珠 n/4 (OC01, OC03, OC08). Feedback round 2026-12-05: B1 researcher manual playtest (keyboard, zero real API): all four orbs obtained by four different mechanisms and goal_completed recorded at 4/4 (fyp/results/phase7/imp702/manual-playtest/analysis/manual_playtest_analysis.json). Status unchanged; MP items are recorded individually in the Manual Playtest Guide.
- 证据：
  - `Scripts/World/world_catalog.gd ITEMS (four orb ItemDefinitions already exist)`
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
- 取代：无
- 需要进一步审核：No

## RD-004: Dynamic Intermediate Adventure

- 日期：2026-12-05
- 原决策：Original fixed dungeons plus generated hub extensions (IMP-501 slices, IMP-701 herb quest diagnostic).
- 当前决策：All later maps, region connections, NPCs, dialogues, quests, items, encounters, world events, story and orb acquisition opportunities are decided by the generation architecture through the existing seven-domain contract, Shared Validator and AtomicPatchApplier. No fixed dungeon templates, no hidden preset story, no executable scripts from the model.
- 原因：Keeps the research object (dependency-aware generation) responsible for the whole adventure.
- 影响组件：
  - `Scripts/Runtime/region_builder.gd (reused)`
  - `Scripts/Runtime/content_runtime.gd (reused)`
  - `Scripts/World/checkpoint_policy.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
  - `fyp/docs/phase7/IMP-702_Architecture_Delta.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Verified with Human Control (replay) and the mock scribe only: three generated regions and four content updates through the production chain (B00-B15). No real model has generated content in the goal world.
- 证据：
  - `fyp/docs/phase7/IMP-702_Gate_A_Audit.md#6`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
  - `fyp/results/phase7/imp702/continuous-generation/checkpoint_policy_results.json`
- 取代：无
- 需要进一步审核：No

## RD-005: Non-linear Orb Acquisition

- 日期：2026-12-05
- 原决策：Orb placement fixed by level (Fire in Level1, Water in Level2, Wind and Earth in LevelFinal); prologue dialogue pointed to the Fire Realm.
- 当前决策：Orb location, holder, acquisition mechanism, prerequisites and collection order are not fixed. The opening states the goal without locations or order. The objective UI shows four independent slots and n/4, never an ordered chapter list.
- 原因：Prevents the four-orb objective from degrading into a linear level sequence.
- 影响组件：
  - `Dialogues/sanctuary_opening.dialogue`
  - `Scripts/UI/player_hud.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：No order, location or channel is coded: the orb probe collects fire, wind, water, earth through dialogue choices; B1 collects fire, water, wind, earth through encounter loot, a quest reward, a dialogue choice and a world event.
- 证据：
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
- 取代：无
- 需要进一步审核：No

## RD-006: Deterministic Victory

- 日期：2026-12-05
- 原决策：Epilogue scene checked the four inventory orb flags after the fixed final level.
- 当前决策：Victory is decided by the engine from the authoritative committed player inventory: four distinct objective orbs present. The engine records one goal_completed action and the engine-reserved flag __goal__victory (prevents a second trigger) and shows the victory screen. No LLM call is needed to end the game; text cannot declare victory.
- 原因：Terminal-objective completion must be an objective engine fact, identical for every architecture.
- 影响组件：
  - `Scripts/World/goal_objective.gd`
  - `Scenes/UI/victory_screen.tscn`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：GoalObjective writes one goal_completed commit with __goal__victory at 4/4; text and forged writes cannot win (OC02, OC04, OC06, OC08, OC12-OC15, B10, B12).
- 证据：
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
- 取代：无
- 需要进一步审核：No

## RD-007: Human Output Control

- 日期：2026-12-05
- 原决策：Human-corrected R4/R5 candidates were applied as envelopes (applier.apply) in diagnostic probes.
- 当前决策：Human-authored and archived outputs are injected at the model response boundary through a test-only replay provider (FYP_G1_MODE=replay) and pass the identical chain: raw text -> strict JSON -> BaselineProposal -> B0 -> Shared Validator -> HTTP -> CAS -> staging -> atomic commit -> S2 -> real player interaction. Labels: ARCHIVED_MODEL_OUTPUT, HUMAN_CORRECTED_MODEL_OUTPUT, HUMAN_AUTHORED_CONTROL, REAL_MODEL_OUTPUT. Human Control is an engineering positive control, not an RQ1/RQ2 model baseline; its zero API cost is never compared with model cost.
- 原因：Separates runtime-architecture capability from model generation quality.
- 影响组件：
  - `backend/app/llm/providers/replay.py`
  - `backend/app/services/g1_replay.py`
  - `backend/app/services/single_agent.py`
  - `backend/app/api/world_update.py`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Injected at the model-response boundary (ReplayModelClient over MockProvider); every response passes the unchanged parser, BaselineProposal, B0, Shared Validator, HTTP, CAS, staging and atomic commit.
- 证据：
  - `fyp/results/phase7/imp702/human-control-legacy/a1-archived/a1_r5_archived_results.json`
  - `fyp/results/phase7/imp702/human-control-legacy/a2-corrected/a2_r5_corrected_results.json`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
  - `backend/app/services/g1_replay.py`
- 取代：无
- 需要进一步审核：No

## RD-008: Common Experimental Environment

- 日期：2026-12-05
- 原决策：Task 3.9/3.10 defined a shared validator, contract and budget policy for G1/G4; the game world was the original Arcane Quest world.
- 当前决策：Human Control, G1, future G4 and the repair mechanism share the same initial world, terminal objective (in WorldContext meta.macro_goal), EngineCapabilities, contract v1.2.1, Shared Validator, unknown_policy=reject, history protection, AtomicPatchApplier, runtime, checkpoint rules and victory rule. No source gets special execution rights.
- 原因：Fairness of the future RQ1 comparison.
- 影响组件：
  - `Scripts/World/world_profiles.gd`
  - `Scripts/World/checkpoint_policy.gd`
- 影响文档：
  - `fyp/docs/phase7/addenda/Task_3.7_Coordination_Environment_Addendum.md`
  - `fyp/docs/phase7/addenda/Task_3.9_Experiment_Addendum.md`
- 决策状态：Approved
- 实现状态：Implemented
- 实现说明：Human Control and G1 (mock) share CheckpointPolicy, WorldContext, Validator, Applier and victory rule. G4 does not exist yet (IMP-801); G1 has not run against a real model in goal_world_v1.
- 证据：
  - `fyp/results/phase7/imp702/continuous-generation/checkpoint_policy_results.json`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
  - `fyp/docs/phase7/IMP-702_Architecture_Delta.md`
- 取代：无
- 需要进一步审核：No

## RD-009: Evaluation Extension: full four-orb adventure layer

- 日期：2026-12-05
- 原决策：Task 3.9: frozen-S1 controlled experiments (RQ1/RQ2) plus E3 integrated gameplay and exploratory participant evaluation.
- 当前决策：Keep the frozen-S1 controlled experiments (natural-resource and compute-matched comparisons unchanged). Add a full-adventure system-evaluation layer from the common initial world (orbs collected, victory, time, generation count, update success, consistency, playability, task completion, stalls, failures, cost). Diverging world states across architectures are acknowledged; full-adventure results never replace the frozen-S1 comparison and are not attributed to dependency-aware coordination alone.
- 原因：Adds ecological validity without changing the controlled design.
- 影响组件：
  - `Scripts/World/session_telemetry.gd`
- 影响文档：
  - `fyp/docs/phase7/addenda/Task_3.9_Experiment_Addendum.md`
- 决策状态：Approved
- 实现状态：Started
- 实现说明：Session telemetry (orbs, generations, deferrals, progression, victory, play time) is recorded; the evaluation layer itself belongs to IMP-1001/IMP-1002.
- 证据：
  - `Scripts/World/session_telemetry.gd`
  - `fyp/results/phase7/imp702/continuous-generation/checkpoint_policy_results.json`
- 取代：无
- 需要进一步审核：Yes - sample size, session length and statistics remain unchanged until researcher review

## RD-010: IMP-701 Final Status

- 日期：2026-12-05
- 原决策：Researcher decision 2026-12-04: IMP-701 PARTIAL - Accepted for progression to IMP-801.
- 当前决策：Unchanged: PARTIAL - Accepted for progression. Single-agent prompt optimisation and further real single-agent tests stopped. Five real rounds, R4/R5 human diagnostics and NCC-IMP701-R2..R5 are kept unchanged (development/diagnostic, not held-out, no Gold Standard).
- 原因：No unmodified real LLM candidate has formed an S2 and been played.
- 影响组件：无
- 影响文档：
  - `fyp/docs/phase7/IMP-701_Implementation_Report.md (unchanged)`
  - `fyp/docs/implementation_roadmap_current.md`
- 决策状态：Approved
- 实现状态：Not Applicable
- 实现说明：IMP-701 status not rewritten.
- 证据：
  - `fyp/results/phase7/imp701/natural_conflict_candidates_index.json`
- 取代：无
- 需要进一步审核：No

## RD-011: IMP-702 Introduction

- 日期：2026-12-05
- 原决策：Roadmap went IMP-701 -> IMP-801.
- 当前决策：New task IMP-702 Goal-oriented Dynamic Game Environment & Controlled Runtime Demonstration between IMP-701 and IMP-801 (the ID was unused). IMP-801 starts after IMP-702 and researcher review.
- 原因：The comparison environment must exist before the multi-agent architecture is integrated.
- 影响组件：无
- 影响文档：
  - `fyp/docs/implementation_roadmap_current.md`
  - `fyp/docs/FYP_Complete_Handoff.md`
- 决策状态：Approved
- 实现状态：Implemented
- 实现说明：IMP-702 Gates A-G implemented; automated acceptance recorded; researcher review and manual playtest pending.
- 证据：
  - `fyp/docs/phase7/IMP-702_Gate_A_Audit.md`
  - `fyp/docs/phase7/IMP-702_Implementation_Report.md`
  - `fyp/docs/phase7/IMP-702_Acceptance_Matrix.md`
- 取代：无
- 需要进一步审核：No

## RD-012: Questionnaire and Participant Evaluation

- 日期：2026-12-05
- 原决策：Task 3.9 E3-B: N=6-10, about 15 minutes of play plus questionnaire, requires ethics confirmation (MI-025 Open).
- 当前决策：The common end point is used to make participant experience comparisons more interpretable; it does not make experience conditions identical. Non-finishing and stalled sessions are results and their players also complete the questionnaire. A 20-30 minute full adventure is a design target to be checked in a pilot, not a hard-coded requirement. No recruitment, no participant study and no change to submitted ethics material in IMP-702.
- 原因：Avoids survivorship bias and respects ethics scope.
- 影响组件：
  - `Scripts/World/session_telemetry.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Research_Design_Change_Summary.md`
  - `fyp/docs/phase7/addenda/Task_3.9_Experiment_Addendum.md`
- 决策状态：Approved
- 实现状态：Not Started
- 实现说明：No questionnaire or participant work in IMP-702.
- 证据：无
- 取代：无
- 需要进一步审核：Yes - session length vs approved ethics scope (see U-30, MI-025)

## RD-013: Research Scope Preservation

- 日期：2026-12-05
- 原决策：RQ1/RQ2 and the Task 3.7/3.8 coordination and repair designs.
- 当前决策：Unchanged. The environment change refines the experimental game carrier only: no change to RQ1/RQ2, LLM Manager, explicit dependency graph, dynamic Task DAG, three specialist agents, rule-based scheduler, single controlled replan, repair method, contract v1.2.1 or Task 3.10 v1.2.0 five-layer architecture.
- 原因：Research continuity.
- 影响组件：无
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Architecture_Delta.md`
- 决策状态：Approved
- 实现状态：Not Applicable
- 实现说明：RQ1/RQ2 designs and the five-layer architecture unchanged.
- 证据：无
- 取代：无
- 需要进一步审核：No

## RD-014: Historical Evidence Protection

- 日期：2026-12-05
- 原决策：Append-only handoff; frozen Task 3.x trees; immutable fyp/results evidence.
- 当前决策：Earlier experiments, prompts (v1, v1.1, v1.2 and their rendered hashes), architecture versions, NCC samples and decision history are never overwritten. Historical documents keep their wording; current documents carry version, date and superseded markers.
- 原因：Research integrity.
- 影响组件：无
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Documentation_Synchronisation_Report.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：495 protected historical files unchanged; Handoff appended at EOF only with prefix SHA-256 verification.
- 证据：
  - `fyp/results/phase7/imp702/audit/historical_evidence_hashes_verify.json`
  - `fyp/results/phase7/imp702/documentation-sync/`
- 取代：无
- 需要进一步审核：No

## RD-015: Objective orb integrity without a closed acquisition-channel list

- 日期：2026-12-05
- 原决策：No objective-specific rule; orbs were ordinary FLAG_ITEMS (non-removable in EffectExecutor).
- 当前决策：Researcher decision 2026-12-05 (overrides the closed-channel option): (1) the four orbs have fixed, unique, protected identities; (2) they may be obtained through any mechanism the real EngineCapabilities support (map pickup, chest, enemy loot, NPC dialogue/interaction, quest reward, legal world-event effect, ...); (3) every acquisition is executed by the real runtime with a traceable causal source; (4) candidates may not write inventory, orb collection records, goal or victory state; (5) obtained orbs and their history are protected; (6) duplicates never increase the unique count; (7) acquisition must fit runtime capability and the existing functional rules; (8) a non-empty event trigger is not a sufficient legitimacy criterion; (9) too-easy or implausible acquisition is a semantic / quality / experience evaluation issue, not a hard-coded channel restriction; (10) any new objective integrity rule applies identically to Human Control, G1, G4 and RQ2. A Shared Validator change is only made after a reviewed, versioned minimal rule design.
- 原因：Preserve generation autonomy while protecting the terminal objective.
- 影响组件：
  - `Scripts/World/goal_objective.gd (causal acquisition record __goal__orb__<id>)`
  - `backend/app/services/validation_rules.py (only if the proposal is approved)`
  - `backend/app/services/validation_rules.py (check_objective_items)`
  - `backend/app/services/validator.py (ValidationConfig.objective_item_integrity)`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Objective_Integrity_Rule_Proposal.md`
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Runtime part automated-verified (causal acquisition records, non-removable orbs, duplicates refused, forged inventory/flag/effect candidates rejected). The Shared Validator rule proposal is not reviewed and not implemented; orb-definition protection is context-dependent (U-25). Feedback round 2026-12-05: The researcher's instruction 'complete the Objective Integrity Rule' implemented the proposal as rule set IMP-702.1: any change to, or removal of, an S1 item with item_type relic and archetype_prefab orb is a BLOCKING WORLD_STATE finding OBJECTIVE_ITEM_DEFINITION_IMMUTABLE, identically for every generation source; new items (including look-alikes) and unrelated item edits are unaffected. ValidationConfig.objective_item_integrity=False reproduces the earlier rule set and the archived R5 config fingerprint; the replay of 67 archived audits changes no verdict (2 already-rejected orb probes gain the finding). In Godot the rule now blocks the stackable and deactivate candidates (orb_objective OC07, OC09). Contract v1.2.1 and unknown_policy=reject unchanged.
- 证据：
  - `fyp/results/phase7/imp702/audit/orb_integrity_audit.json`
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`
  - `fyp/docs/phase7/IMP-702_Objective_Integrity_Rule_Proposal.md`
  - `backend/tests/test_imp702_objective_rule.py`
  - `fyp/results/phase7/imp702/objective-rule/historical_replay.json`
  - `fyp/results/phase7/imp702/objective-rule/orb_integrity_audit_rule_imp702_1.json`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback-2/orb-objective/orb_objective_results.json`
- 取代：无
- 需要进一步审核：No - rule set IMP-702.1 implemented on the researcher's instruction of 2026-12-05; Gold Standard and quality evaluation of acquisitions remain separate (principle 9)

## RD-016: Unified key-player-action generation checkpoints

- 日期：2026-12-05
- 原决策：IMP-701: one manual or quest_completed checkpoint per run (single-call guard for real mode).
- 当前决策：When to generate is decided by one deterministic checkpoint mechanism; what to generate stays entirely with the architecture (Full WorldContext + PlayerObservation). Known trigger scope: opening completed, quest accepted / objective progressed / completed, meaningful (state-changing) dialogue choice, NPC relation change, enemy defeated, item obtained, first entry into a region, any objective orb obtained, other runtime-supported actions with real game semantics. Not triggering by default: plain movement and attacks, menu/UI actions, meaningless repeats. No event-type routing of content, domains or agents. no_update stays legal. One request per committed transaction (deduplicated by world_version), no competing concurrent requests, newer actions never silently dropped and stale candidates never committed (CAS). Deferrals are logged with reasons. Failures and no_update are never masked by hidden story, retries or orb grants. The manual hotkey exists for development, Human Control, debugging and supervisor demonstration only and is disabled by default in formal participant runs. Victory needs no further generation. No unapproved cooldown or frequency.
- 原因：Comparable, reproducible triggering across all architectures without content routing.
- 影响组件：
  - `Scripts/World/checkpoint_policy.gd`
  - `Scripts/World/generated_checkpoint.gd (reused)`
- 影响文档：
  - `fyp/docs/phase7/addenda/Task_3.2-3.6_Game_Design_Addendum.md (Task 3.5 increment)`
  - `fyp/docs/phase7/addenda/Task_3.7_Coordination_Environment_Addendum.md`
  - `fyp/docs/phase7/addenda/Task_3.9_Experiment_Addendum.md`
  - `fyp/docs/phase7/IMP-702_Architecture_Delta.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Trigger eligibility, per-version dedup, concurrency 1, coalescing, dialogue/transition deferral, stale requeue, failure without retry, progression heuristic and F9 dev-only hotkey (CP00-CP10, IW14, IW18). Pilot calibration pending. Feedback round 2026-12-05: CheckpointPolicy stops generating for the rest of a session when the backend answers HTTP 429 with a *BUDGET_EXHAUSTED code (generation_budget_exhausted, then checkpoint_skipped with the reason); play continues with no hidden content (dry run AD03-AD05). B1 manual play: 9 checkpoints in 90.9 s, 4 validated updates, 5 legal no_update; trigger parameters are still uncalibrated against real-model data.
- 证据：
  - `fyp/results/phase7/imp702/continuous-generation/checkpoint_policy_results.json`
  - `Scripts/World/checkpoint_policy.gd`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback-2/single-agent-adventure/dry-run/adventure_dry_run_results.json`
- 取代：无
- 需要进一步审核：Yes - trigger parameters to be checked with pilot data

## RD-017: Initial player equipment

- 日期：2026-12-05
- 原决策：Original game: no weapon at start; sword from a LevelFinal chest.
- 当前决策：The fixed initial world gives the basic sword only, 0 gold and the original HP. Bow and bombs may be obtained through generated content.
- 原因：Combat encounters require the sword (combat_manager.has_sword); the chest that granted it belonged to a removed level.
- 影响组件：
  - `Scripts/World/world_profiles.gd (start_inventory)`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Sword only, 0 gold, original HP (IW06).
- 证据：
  - `Scripts/Entities/Characters/Player/combat_manager.gd`
  - `fyp/results/phase7/imp702/initial-world/initial_world_results.json`
- 取代：无
- 需要进一步审核：No

## RD-018: Respawn in the sanctuary

- 日期：2026-12-05
- 原决策：Original game: death returns to the main menu (inventory kept, no reset).
- 当前决策：In the formal environment the player respawns in the sanctuary with HP restored; world state and orbs are kept; the death is recorded (player_damaged to 0 HP, then a player_respawned action).
- 原因：Keeps a 20-30 minute adventure from being erased by one death while keeping the death in the record.
- 影响组件：
  - `Scripts/Entities/Characters/Player/player.gd`
  - `Scripts/World/world_registry.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Game_Environment_Specification.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Respawn in the sanctuary at full HP with orbs and world kept; no generation (OC10, OC11).
- 证据：
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`
- 取代：无
- 需要进一步审核：No

## RD-019: Same-environment Single-Agent comparison in goal_world_v1 and the Adventure Session

- 日期：2026-12-05
- 原决策：IMP-701: real G1 ran once per run (one_shot, max_calls=1, FYP_G1_SINGLE_CHECKPOINT) in the legacy environment; R5-corrected was a human-corrected control there.
- 当前决策：The next Single-Agent comparison is run in goal_world_v1 between the developer-curated scripted control (B1, HUMAN_AUTHORED_CONTROL) and real Single-Agent generation, sharing the sanctuary, the four-orb goal, the initial player state, EngineCapabilities, Full WorldContext, contract, Shared Validator, CheckpointPolicy, AtomicPatchApplier and runtime. A formal multi-round adventure mode (FYP_G1_SESSION_MODE=adventure) runs one SingleAgentBaseline call per eligible checkpoint under the unchanged per-call limits, with an explicit per-session call cap, a worst-case cost cap (every admission reserves one per-call ceiling) and a session-count cap; the policy stops on the first 429 *BUDGET_EXHAUSTED. The one-shot diagnostic mode stays the default. B1's authored content is never given to the model (the prompt is rendered from the world state only).
- 原因：B1 and R5-corrected are in different environments; a controlled comparison needs the same environment and rules, and a multi-round adventure needs a bounded session budget instead of the single-call guard.
- 影响组件：
  - `backend/app/services/adventure_session.py`
  - `backend/app/api/world_update.py`
  - `Scripts/World/checkpoint_policy.gd`
  - `fyp/tests/imp702/start_single_agent_adventure.zsh`
  - `fyp/tests/imp702/plan_single_agent_budget.py`
  - `fyp/tests/imp702/run_real_adventure.py`
  - `fyp/tests/imp702/probes/adventure_real_probe.gd`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Implementation_Report.md`
  - `fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Prepared only: no real call made. Dry run with real calls disabled: two admitted calls blocked locally (calls_sent 0), the third refused 429 SESSION_BUDGET_EXHAUSTED, the policy stopped, play continued with no content and no orbs (AD00-AD05). Real-flow round 2026-12-05: Three authorised real pilot runs in goal_world_v1 (deepseek_flash_dev, prompt 1.2, automated probe adventure_real_probe): 23 real calls, 0.03196 USD estimated in total; 2 VALIDATED_UPDATE (first run: opening region reg_whisper_paths with NPC, dialogue, encounter and quest, later a dialogue update), 17 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1 (PATCH_ID_MISMATCH; QUEST_COMPLETION_INFEASIBLE), 1 INVALID_JSON, 1 OUTPUT_TRUNCATED at 2,048 output tokens. Estimated input 25,954-32,414 tokens (billed 7,327-9,718); output up to 4,756 tokens. The real chain ran end to end: real call, strict parsing, contract, Shared Validator, CAS and atomic commit in Godot, generated region present in the game. These are flow pilots, not the formal comparison. First real victory review 2026-12-05: A researcher-played real session in goal_world_v1 reached victory (RD-022). The formal comparison still needs the profile (DEC-U10), session caps and protocol; one session gives no rate.
- 证据：
  - `backend/tests/test_imp702_adventure_session.py`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback-2/single-agent-adventure/dry-run/adventure_dry_run_results.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/budget_plan.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T094829Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095036Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095325Z/run_summary.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/archive_manifest.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/region_provenance.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
- 取代：无
- 需要进一步审核：Yes - real pilot runs were authorised on 2026-12-05 to get the flow running (RD-021); the formal comparison still needs the researcher's choice of profile (DEC-U10 Open), session caps and protocol

## RD-020: Interpretation of the B1 manual clear and the R5-corrected control

- 日期：2026-12-05
- 原决策：No recorded interpretation of the two manual playtests.
- 当前决策：B1 is the complete engineering-feasibility validation of the new four-orb formal environment (researcher manual clear, scripted human-authored content). R5-corrected is the human-corrected control of a real model output in the old environment. They are not a strictly controlled same-environment experiment. B1 has real manual clear feedback; R5-corrected has an observed S2 commit, and its follow-up interaction remains pending manual verification (U-33).
- 原因：Keeps environment, content source and evidence type apart when citing either result.
- 影响组件：无
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md`
  - `fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md`
- 决策状态：Approved
- 实现状态：Not Applicable
- 证据：
  - `fyp/results/phase7/imp702/manual-playtest/analysis/manual_playtest_analysis.json`
- 取代：无
- 需要进一步审核：No

## RD-021: Authorised real Single-Agent adventure runs without a cost limit; adventure per-call overrides

- 日期：2026-12-05
- 原决策：RD-019: the real adventure was prepared only; per-call limits unchanged (40,000 estimated input, 2,048 output, 60 s, 0.01446 USD) and every real run awaited authorisation.
- 当前决策：The researcher authorised real calls with no cost limit for now, the priority being to get the flow running ('暂时不限制调用成本，线下首要的任务是跑通流程'). Adventure sessions may override the per-call input, output and wall-clock ceilings (FYP_G1_SESSION_MAX_INPUT_TOKENS, FYP_G1_SESSION_MAX_OUTPUT_TOKENS, FYP_G1_SESSION_MAX_WALL_CLOCK_S); the per-call cost ceiling is recomputed at the profile pricing, so every call is still bounded before it is sent, and calls and retries stay at one and zero. The session call and cost caps remain as a technical safeguard and are set generously (runner default: max_calls x per-call ceiling). Pilot setting: 120,000 input, 8,192 output, 150 s, 0.04584 USD per call. The one-shot mode, REAL_LIMITS and the IMP-701 runners are unchanged; the Shared Validator is unchanged.
- 原因：The first real calls showed the 2,048-token output ceiling truncating a full opening update (OUTPUT_TRUNCATED; a later update had 4,756 output tokens) and estimated inputs of 26k-32k tokens that would reach the 40k guard after a few updates (U-27).
- 影响组件：
  - `backend/app/services/adventure_session.py`
  - `backend/app/api/world_update.py`
  - `backend/app/services/single_agent.py (development_client profile_update)`
  - `fyp/tests/imp702/start_single_agent_adventure.zsh`
  - `fyp/tests/imp702/run_real_adventure.py`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Implementation_Report.md`
  - `fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Three authorised real pilot runs in goal_world_v1 (deepseek_flash_dev, prompt 1.2, automated probe adventure_real_probe): 23 real calls, 0.03196 USD estimated in total; 2 VALIDATED_UPDATE (first run: opening region reg_whisper_paths with NPC, dialogue, encounter and quest, later a dialogue update), 17 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1 (PATCH_ID_MISMATCH; QUEST_COMPLETION_INFEASIBLE), 1 INVALID_JSON, 1 OUTPUT_TRUNCATED at 2,048 output tokens. Estimated input 25,954-32,414 tokens (billed 7,327-9,718); output up to 4,756 tokens. First real victory review 2026-12-05: Used for the researcher-played session real-20261205T120925Z (16 sends, no session cap reached). The local input estimate reached 43,605 tokens (billed 13,620), above the default 40,000 one-shot guard from v24 on, so the raised input ceiling was needed.
- 证据：
  - `backend/tests/test_imp702_adventure_session.py`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T094829Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095036Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095325Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/session.txt`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
- 取代：无
- 需要进一步审核：Yes - pilot settings for getting the flow running; the formal comparison's limits, profile (DEC-U10) and protocol are not decided by this entry

## RD-022: Accept the first real Single-Agent victory as a development diagnostic case; stop success-oriented Single-Agent trials

- 日期：2026-12-05
- 原决策：RD-021: real Single-Agent runs authorised to get the flow running; U-36 Open (no completable real adventure demonstrated); IMP-701 PARTIAL - Accepted for progression (RD-010).
- 当前决策：The researcher confirmed and accepted real-20261205T120925Z as the project's first complete clear of unmodified real LLM-generated content in the four-orb environment. Decisions: (1) the Single-Agent architecture has a successful complete-adventure case; (2) success-oriented Single-Agent trial-and-error stops, no repeated runs for a better result; (3) the model is not forced to use different orb acquisition mechanisms, and no hard-coded rule is added for it; (4) generating several regions in one response is not prohibited; (5) the research aims of dynamic incremental generation and response to player events are kept; (6) DEC-U10 stays Open and the formal model and resource policy are decided after the Pilot; (7) this evidence review and the documentation sync are completed before IMP-801 starts. No Single-Agent completion rate is inferred from one session and no claim is made that Multi-Agent is better. IMP-701 keeps its historical PARTIAL status; the new evidence comes from the new environment.
- 原因：Researcher-played real Single-Agent session real-20261205T120925Z (goal_world_v1, deepseek_flash_dev, prompt 1.2, rule set IMP-702.1, adventure per-call ceilings 120,000 / 8,192 / 150 s): 18 checkpoint openings, 16 upstream sends (13 with a provider response ID, 3 cancelled in flight), 2 HTTP 422 refusals with no upstream call; 7 VALIDATED_UPDATE, 3 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1, 1 INVALID_MODEL_OUTPUT, 3 REQUEST_CANCELLED. The opening response alone created the five generated regions, the guide NPC and its dialogue, the four-orb quest and four guardian encounters whose loot tables hold the four orbs; the six later commits added one NPC with dialogue and three effect-free world events and otherwise adjusted dialogue and descriptions. The player entered every generated region, obtained the wind, water, fire and earth orbs by picking up guardian loot and reached goal_completed at 4/4 (v34) 179.7 s after the session started. Measured: 146,862 input (74,112 cached) and 12,266 output tokens, 0.03699 USD estimated at peak rates; the 3 cancelled calls have UNKNOWN provider usage (ledger upper bound 0.06344 USD, ledger settled 0.10043 USD). Provider usage reconciliation is EXTERNAL_VERIFICATION_PENDING. Most of the playable structure came from the opening response; later commits were mostly guidance text and effect-free events, and two dialogue-driven checkpoints never reached the model (U-37). The case shows that the chain can produce a completable adventure, not how adaptive it is.
- 影响组件：无
- 影响文档：
  - `fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`
  - `fyp/docs/phase7/IMP-702_Implementation_Report.md`
  - `fyp/docs/phase7/IMP-702_Acceptance_Matrix.md`
  - `fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md`
  - `fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md`
  - `fyp/docs/implementation_roadmap_current.md`
- 决策状态：Approved
- 实现状态：Not Applicable
- 证据：
  - `fyp/results/phase7/imp702/first-real-victory-review/archive_manifest.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/region_provenance.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
  - `fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/session.txt`
- 取代：无
- 需要进一步审核：Yes - researcher final review of the victory report; provider usage reconciliation EXTERNAL_VERIFICATION_PENDING

## RD-023: G1 Prompt 1.3 shared semantics and typed content output

- 日期：2026-12-05
- 原决策：RD-022: Prompt 1.2 unchanged; success-oriented Single-Agent trials stop; no mechanism forced.
- 当前决策：Adopt P1, P3, P8 and one write per path in the versioned shared semantics. G1 1.3 uses typed region, exit and NPC operations that lower into standard B0 with audit mapping. Historical prompts keep their version bindings.
- 原因：Across the 10 real adventure openings so far (identical S1 content, capabilities, prompt 1.2, model and Validator configuration), 3 were committed and 7 were not: 3 contract violations (extra NpcRuntimeState field, two operations writing the same dialogue path, an invalid exit using __DELETE__ as a key), 4 candidates without a reachable source for the orbs a quest required (one with flags initialised false but conditioned on null, one rejected as UNKNOWN), and 1 truncation at the earlier 2,048-token output cap. No rejection was found to be wrong. Two of the violated rules are already stated in 1.2; the others are gaps. Opening failure analysis round 2 2026-12-06: 15 real openings (identical inputs): 3 committed, 1 of the 12 researcher-window openings gave a playable path. Dominant cause: 9 of the 11 rejected proposals created a required four-orb quest without reachable sources for all four orbs in the same proposal (the model's intent and dialogue plan the orbs for later checkpoints, while feasibility is checked on the candidate alone). Independent secondary defects: extra npc_id in NpcRuntimeState (4), exit format or target (2), write conflict (1), world event effects UNKNOWN (3), flag condition vs initial value (1); 7 of 11 had two or more. A zero-API counterfactual removing only npc_id still rejects 3 of 4 for their next defect; no wrong rejection was found.
- 影响组件：
  - `backend/app/llm/prompts.py`
  - `backend/app/contracts/baseline.py`
  - `backend/app/services/single_agent.py`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Prompt_1.3_Proposal.md`
  - `fyp/docs/phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Verified with offline typed conversion and archived Prompt 1.2 regression. Provider adherence and the formal experiment configuration await DEC-U10.
- 证据：
  - `fyp/docs/phase7/IMP-702_Prompt_1.3_Proposal.md`
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/opening_failure_diagnosis.md`
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/opening_diagnosis.json`
  - `fyp/docs/phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/round2-20261206/counterfactual_npc_id.json`
  - `backend/tests/test_g1_opening.py`
- 取代：无
- 需要进一步审核：Yes - online efficacy and formal experiment budget (DEC-U10)

## RD-024: Gate control on a playable G1 opening and bound regeneration

- 日期：2026-12-06
- 原决策：RD-016 serves genuine committed-action checkpoints; RD-022 stops success-oriented online trial-and-error.
- 当前决策：The opening must have a witnessed executable path from the actual spawn and commit atomically before control. Real playtests regenerate until the first playable commit or cancellation, with accounting-only admission for both opening and continuation. Explicit bounded mode permits single-attempt experiments. Every attempt counts and is reported separately. A later generation failure retains progress and recovery uses the latest matching S1.
- 原因：Real diagnostic archives include both rejected openings and validator-accepted dead ends. A versioned gate and per-attempt accounting give separate first-attempt and cumulative outcomes.
- 影响组件：
  - `Godot main menu, checkpoint policy and atomic applier`
  - `G1 job service and session budget`
- 影响文档：
  - `fyp/docs/phase7/IMP-702_Implementation_Report.md`
  - `fyp/docs/implementation_roadmap_current.md`
- 决策状态：Approved
- 实现状态：Automated-verified
- 实现说明：Verified through normal gameplay with archived responses and explicit fault injection. Zero real API calls in the implementation round.
- 证据：
  - `fyp/results/phase7/imp702/g1-opening-progression/verification.rpwGSq/imp702-final/runtime-tests/summary.json`
  - `fyp/results/phase7/imp702/g1-opening-progression/repeat.8qVQfY/g1-opening-third_attempt/g1_opening_third_attempt_results.json`
  - `fyp/results/phase7/imp702/g1-opening-progression/uncapped.9isQno/g1-opening-uncapped/g1_opening_uncapped_results.json`
  - `fyp/results/phase7/imp702/g1-opening-progression/uncapped-continuation.VnHnUU/g1-opening-uncapped-continuation/g1_opening_uncapped_continuation_results.json`
- 取代：无
- 需要进一步审核：Yes - evaluate with the authorised pilot protocol; report first and accumulated outcomes separately
