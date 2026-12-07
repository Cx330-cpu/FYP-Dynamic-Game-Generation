# 开发问题清单（Development Issue Register）

> 本文件由 `backend/scripts/render_issue_register.py` 根据 `development_issue_register.json` 自动生成，请勿手工编辑。
> 权威数据源为 JSON 文件。

- 更新任务：IMP-702 G1 playable opening and continuation
- 更新日期：2026-12-06
- 仓库基线：`development` @ `795204c`
- 状态词汇：Open, Addressed in Design, Implemented, Unit-tested, Integration-tested, Closed, Not Verified

Single authoritative development issue register. The Task 3.10 master_issue_register.json is the frozen design baseline and is not modified; this register appends the U-series issues and records implementation evidence for the MI items. Task reports (fyp/docs/phase6/IMP-601_Implementation_Report.md, fyp/docs/phase4/IMP-401_Implementation_Report.md, fyp/docs/phase6/IMP-602_Implementation_Report.md, fyp/docs/phase5/IMP-501_Implementation_Report.md) reference this file and do not keep their own issue lists. Closed: U-12 (IMP-401 round 2, contract v1.2.1), U-13 (IMP-501 real EngineCapabilities + AtomicPatchApplier), U-11 (IMP-501 real Godot S2 commit with recomputable hash; fixture 17 file unchanged as historical evidence). U-10 stays Integration-tested until IMP-1001. U-01 stays Unit-tested. U-14..U-18 stay Open (outside IMP-501). U-19 stays Open after field-level refinement pending fairness check before IMP-701/IMP-801. Open researcher decisions are listed under open_decisions (DEC-U10 stays open). IMP-701 report: fyp/docs/phase7/IMP-701_Implementation_Report.md. Mock gameplay and real-model evidence are tracked separately. IMP-701 Round-2 real quest-milestone run (fyp/results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json, sha256 976d5e91a4b0f8e63de769e778bdf21f79f38841ebc15fd2e4d5fdb929038463) is archived unchanged as a Natural Conflict Candidate (CONF-001/CONF-002 DANGLING_REFERENCE on npcs.*.relationships.player; NOT marked as a reviewed Gold Standard) for future IMP-901/902 and Pilot analysis. 第三轮为独立 Natural Conflict Candidate。研究者接受 IMP-701 PARTIAL，并冻结 G1 v1.1。第三轮分析已审核，三个潜在问题仍待独立人工审核。 Round 4 is an independent Natural Conflict Candidate (CANDIDATE_SCHEMA_INVALID), with no Gold Standard designation. Paid diagnostics stopped after four real sends. See the IMP-701 final matrix; the human-corrected replay is separately labelled and excluded from G1 and RQ2 success. Researcher decision 2026-12-04: IMP-701 final status PARTIAL — Accepted for progression to IMP-801 (not a full PASS; an unmodified real LLM candidate that passes validation, forms S2 and is played has not been demonstrated). Conditional approval to start IMP-801 with explicitly accepted risks: uncertain G1 valid-commit rate, shared contract text for all architectures, identical history protection, DEC-U10 open, missing raw end-to-end success. Single-agent optimisation stopped. R2/R3/R4 are development/diagnostic Natural Conflict Candidates (fyp/results/phase7/imp701/natural_conflict_candidates_index.json), not held-out, no Gold Standard. Round-5 engineering diagnostic prepared 2026-12-05: deepseek_pro_integration_diagnostic + explicit FYP_G1_PROMPT_VERSION=1.2; default PROMPT remains v1.1; evidence dir pro-v1_2-round5-20261204; offline preflight PASS (estimate 39060/40000); live authorization pending; DEC-U10 unchanged; not IMP-801. Round-5 Pro+PROMPT v1.2 real diagnostic closed 2026-12-05: REJECTED_KEEP_S1 via functional UNKNOWN_INCONCLUSIVE under unknown_policy=reject; archived as NCC-IMP701-R5. No BFS init defect for completed S1 quests. U-21 diagnosis attribution; U-22 unmodelled relevance over-inclusion. unknown_policy unchanged. PROMPT v1.2 remains registered shared baseline; G1 default stays v1.1. IMP-701 remains PARTIAL — Accepted for IMP-801. No further single-agent real tests in IMP-701. IMP-702 Gate A 2026-12-05: U-23 (non-stackable duplicate rewards not modelled) registered; U-24..U-30 from the IMP-702 audit (legacy level isolation, orb definition integrity, terminal objective, context budget growth, standalone pickups, real-mode single-call guards, participant session length). U-15..U-22 and DEC-U10 unchanged. Research decisions are recorded in fyp/docs/research_decision_register.json (RD-001..). IMP-702 Gate G 2026-12-05: U-24 and U-26 Integration-tested (Godot probes; not closed pending researcher review and manual playtest); U-25, U-27..U-30 stay Open with measured results; U-31 (Human Control fixtures written by the coding agent) and U-32 (full adventure not played by a human) registered. U-15..U-22 and DEC-U10 unchanged. Feedback round 2026-12-05: U-25 (rule set IMP-702.1) and U-29 (Adventure Session, dry run only) Integration-tested, not closed; U-27 budget plan; U-32 B1 manually cleared, MP items partly covered; U-33 (R5-corrected follow-up guidance) and U-34 (headless game-time HTTP timeouts, fixed in the probe base) registered. DEC-U10 unchanged. Real-flow round 2026-12-05: Authorised real Single-Agent pilots (23 calls, 0.03196 USD): U-27 and U-29 progress; U-35 (arrival on a generated exit cell, fixed in DynamicExit, Integration-tested) and U-36 (real adventure completion not yet demonstrated, Open) registered. DEC-U10 unchanged. First real victory review 2026-12-05: Researcher-played real Single-Agent victory (real-20261205T120925Z): U-36 closed for its registered question; U-27, U-30, U-32 progress; U-37 (checkpoint observation export, P1), U-38 (functional loot modelling, P2) and U-39 (session evidence gaps, P2) registered. DEC-U10 unchanged. Opening failure diagnosis 2026-12-05: U-40 (rejected opening leaves no playable content, P1) registered; RD-023 drafts Prompt 1.3 clarifications. DEC-U10 unchanged. Opening failure analysis round 2 2026-12-06: U-40 extended with round 2 evidence; U-41 (world event effects not modelled, P2) registered. DEC-U10 unchanged.

## U 系列问题

| ID | 优先级 | 问题 | 主任务 | 状态 | 当前进展 |
|---|---|---|---|---|---|
| U-01 | P0 | Candidate world lacks full domain-model validation after patch application (reference apply_bundle_to_candidate returned an unvalidated dict). | IMP-602 | Unit-tested | IMP-601: Implemented + Unit-tested at the PatchProcessor output boundary, including a type-aware normalisation check of the candidate; IMP-602: Shared Validator integrated: raw JSON boundary -> input contracts -> base snapshot CAS -> PatchProcessor -> structural, referential, engine, world-state integrity and functional checks -> optional Layer B semantic -> v1.2.1 ValidationReport. Unit-tested on the IMP-601 fixture, synthetic worlds and the real IMP-401 Godot export |
| U-02 | P0 | Scheduler accepts AgentOutput without the declared produced_outputs. | IMP-801 | Open | IMP-601: Not in scope; scheduler not migrated. |
| U-03 | P0 | Scheduler does not check out.task_id, out.agent_id or write_set permissions. | IMP-801 | Open | IMP-601: Not in scope; scheduler not migrated. |
| U-04 | P0 | ADD_OPERATION with an existing op_id overwrites protected operations. | IMP-901 | Open | IMP-601: Not in scope; repair engine not migrated. Related guard only: PatchProcessor rejects duplicate op_id/adjustment_id inside one bundle (DUPLICATE_OPERATION_ID). |
| U-05 | P1 | Required task changed to optional to evade the intent-preservation gate. | IMP-901 | Open | IMP-601: Not in scope. |
| U-06 | P1 | 10/10 migrated RQ2 scenarios have an original_task_plan that does not validate as TaskPlan. | IMP-1001 | Open | IMP-601: Not in scope; datasets not migrated into backend. |
| U-07 | P1 | Wave scheduling is a sequential for-loop, not real concurrency. | IMP-801 | Open | IMP-601: Not in scope. |
| U-08 | P2 | Machine-specific absolute paths (/Users/...) in migration and traceability scripts. | IMP-601 | Open | IMP-601: Implemented + Unit-tested for the production backend scope |
| U-09 | P1 (to be confirmed with evidence) | Godot regression test fixtures are incompatible with the current Chinese-localised resources. | Before Godot regression testing | Integration-tested | IMP-601: Not in scope; no Godot files touched.; IMP-401: Root cause reproduced and fixed in the regression harness; the full Godot regression now runs on the current tree (56 PASS, 4 FAIL, 0 ERROR) instead of 50 ERROR |
| U-10 | P1 (to be confirmed with evidence) | Experiment run state may contaminate other runs. | IMP-401 / IMP-1001 | Integration-tested | IMP-601: Not in scope. PatchProcessor itself is a pure function with no shared state (inputs never mutated, tested), which IMP-401/IMP-1001 can rely on.; IMP-401: Godot side implemented and runtime-verified: Globals.reset_inventory_for_experiment and WorldRegistry.experiment_reset (logical clock, generation counter); Run A/Reset/Run B and repeated resets give identical hashes; IMP-501: reset_isolation_probe reuses WorldRegistry.experiment_reset between Run A and Run B; all R* checks PASS. Still Integration-tested: formal Experiment Runner (IMP-1001) is out of scope. |
| U-11 | P1 | Expected S2 Fixture Hash Mismatch | IMP-401 / IMP-501 | Closed | IMP-601: Recorded only. The historical fixture is not modified and no backend test or hash vector uses its state_hash as an expected value.; IMP-401: Rechecked in Python and Godot (rounds 1 and 2): both produce the same canonical text and the hash sha256:62bd8081...; the recorded value is still not reproduced. Remains Open until a real S2 commit flow exists.; IMP-501: Real Godot S2 commits via AtomicPatchApplier: every IMP-501 probe re-derives S2 from the Python candidate (candidate + world_version+1 + stage S2 + content_update history event) and recomputes state_hash with production hashing.py; all s2_derivation checks PASS. Fixture 17 file and its recorded hash are unchanged historical evidence of the original mismatch. |
| U-12 | P1 | EngineCapabilities requires non-empty lists the Godot runtime cannot truthfully provide | IMP-401 round 2 (contract v1.2.1, researcher-authorised) | Closed | IMP-401: Round 1: recorded, real WorldContext PARTIAL with exactly four too_short errors. Round 2: production contract v1.2.1 removes min_length=1 from the four fields only (still required, List[str], non-null); the real Godot WorldContext with the real EngineCapabilities validates PASS on Python 3.13 and 3.14. |
| U-13 | P1 | Real EngineCapabilities cannot accept any effective update | IMP-501 (AtomicPatchApplier + capability declaration) | Closed | IMP-602: Recorded; real-capability rejection unit-tested and demonstrated; IMP-501: WorldRegistry.engine_capabilities() now exports real tile themes, NPC/enemy/item prefabs, ConditionExecutor predicates, EffectExecutor ops and AtomicPatchApplier patch ops from the live registries. /v1/validate with REAL_RUNTIME_CAPABILITIES accepts effective updates; capability_admission.json admits every advertised value after a passing Godot probe. |
| U-14 | P2 | ConflictRecord v1.2.1 has no field_path or fingerprint field | Contract revision (researcher decision) | Open | IMP-602: Workaround implemented and unit-tested; contract unchanged |
| U-15 | P2 | No world-history compression strategy for Layer B input | Unassigned (before Pilot) | Open | IMP-602: Full-history input implemented and tested; no compression implemented by design |
| U-16 | P2 | Interpretation of no-op bundles is undecided for metrics | Experiment metrics task / researcher decision | Open | IMP-602: Validator behaviour implemented and unit-tested |
| U-17 | P1 | Fixture S1 required quest is infeasible in the functional model | Dataset review (before Pilot) | Open | IMP-602: Detected and reported as a baseline INFO finding; fixture unchanged |
| U-18 | P2 | Real model semantic findings cited paths that do not resolve | IMP-901 (Layer B semantic critic) / IMP-1002 (Pilot) | Open | IMP-602: Fail-closed handling, prompt v2 and canonicalisation unit-tested. Authorised single prompt-v2 request run by the researcher on 2026-12-04 (1 request, 0 retries, input byte-identical to round 1): all 5 cited paths complete, dot-grammar, rooted and resolvable; evidence check passed; verdict CONFLICTS_FOUND consistent with 1 finding; no UNCERTAIN. No further call was made. |
| U-19 | P2 | Runtime state of immutable historical entities is frozen | IMP-501 (field-level refinement); check before IMP-701 / IMP-801 experiments | Open | IMP-602: Implemented and unit-tested as designed; IMP-501: Field-level refinement landed in backend/app/services/validation_rules.py (HISTORY_MUTABLE_CONTENT_FIELDS, HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_NPC_RUNTIME_FIELDS) with Godot-aligned rules; unit-tested in test_imp501_rules.py. Create/remove of history entities and protected identity fields stay blocked. |
| U-20 | P2 | Prompt does not state that the patch delete sentinel is a value, not a key | Shared contract text for all architectures (SHARED_PATCH_DELETE_SEMANTICS in SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_2); adopted by every architecture in IMP-801 | Unit-tested | IMP-701: Researcher-approved minimal shared clarification (2026-12-04). backend/app/llm/prompts.py keeps SHARED_CONTRACT_AND_RUNTIME_SEMANTICS (= _V1_1) unchanged and adds SHARED_PATCH_DELETE_SEMANTICS; SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_2 = v1.1 block + the delete rule. PROMPT v1.2 is registered in single_agent.PROMPT_VERSIONS; the G1 default stays PROMPT v1.1 (IMP-701 frozen baseline). Offline: R1-R4 renders reproduce their recorded hashes; v1.2 differs from v1.1 only by the inserted rule (551 chars, no scenario tokens); 10 delete cases give identical results in Python and Godot 4.3 PatchSemantics; the R4 B0 is still rejected with CONF-001; a value-form deletion on the R4 S1 validates and removes the member; estimated input 39,060 / 40,000 tokens. Contract v1.2.1, schemas, Validator, PatchProcessor and AtomicPatchApplier unchanged; no automatic repair. |
| U-21 | P2 | Functional _diagnose reports unmet prerequisites using completed_found (goal completions during search) instead of the BFS initial completed set | Clarify or fix functional diagnosis attribution for already-completed prerequisites; keep accept/search semantics stable | Open | IMP-701: Confirmed offline on Round-5 evidence; no production functional logic change in IMP-701 closure. |
| U-22 | P2 | relevant_unmodelled can mark unrelated npc_inventory_stock as outcome-relevant because _items_that_matter still includes items from already-completed quest content | Refine outcome-relevance of unmodelled mechanisms relative to active required goals; keep unknown_policy=reject until then | Open | IMP-701: Registered from Round-5 offline diagnosis; unknown_policy remains reject; no Validator relaxation. |
| U-23 | P2 | Functional validator does not model non-stackable duplicate rewards | Functional-model coverage review before formal experiments (IMP-901/IMP-1001 scope); not changed in IMP-702 | Open | IMP-702: Gate A registration kept. Runtime side re-confirmed in the goal world: a duplicate orb give_item is refused by EffectExecutor and does not raise the count (orb_objective OC05). The functional model is unchanged, so the symbolic/runtime gap for non-stackable duplicate rewards remains. |
| U-24 | P1 | Original fixed levels are reachable and eagerly loaded from the formal start | IMP-702 Gate B (environment profiles; legacy kept for historical reproduction) | Integration-tested | IMP-702: Implemented in Gate B: goal_world_v1 profile (sanctuary only) is the default; the main menu holds the start scene as a string path; sanctuary_start.tscn has no LevelExit; the catalog loads, registers and exports only reg_sanctuary. Godot probes confirm no legacy level is cached at any point (initial_world IW01-IW05, IW12, IW17) and the legacy_arcane_v1 profile still reproduces the original world (legacy_isolation LI00-LI11, IMP-401/501/701 regressions). Not closed: researcher review and manual playtest pending. |
| U-25 | P1 | Shared Validator does not protect objective orb definitions | Objective Integrity Rule proposal (fyp/docs/phase7/IMP-702_Objective_Integrity_Rule_Proposal.md); implement only after researcher review | Integration-tested | IMP-702: Shared Validator unchanged (rule proposal not approved or implemented). Goal-world runtime evidence: inventory, reserved-flag write and reserved-flag effect candidates are rejected (PROTECTED_PATH_WRITE, ENGINE_RESERVED_FLAG_WRITE, ENGINE_RESERVED_FLAG_EFFECT). Making the already-held fire orb stackable was rejected as IMMUTABLE_ENTITY_MODIFIED and deactivating the earth orb as REFERENCE_TO_UNAVAILABLE_ENTITY, because in that state the orbs were referenced by history or dialogue. The protection is therefore context-dependent: the Gate A audit shows the same edits accepted when the orb is unreferenced; rename and impersonation were not exercised in Godot. Victory counts the fixed item ids only. Feedback round 2026-12-05: Implemented as rule set IMP-702.1 (OBJECTIVE_ITEM_DEFINITION_IMMUTABLE) on the researcher's instruction: rename, description, value, stackable, deactivate and removal of any S1 orb are blocked in both the legacy R5 and the goal-world contexts regardless of references; look-alike new items pass. The earlier rule set stays reproducible (fingerprint and verdicts); the historical replay of 67 audits changes no verdict. Not closed: the symbolic/runtime gap for duplicates (U-23) and quality judgement of acquisitions remain. |
| U-26 | P1 | Terminal objective is not an engine-decided fact | IMP-702 Gate C (GoalObjective, victory screen, HUD) | Integration-tested | IMP-702: Implemented in Gate C: GoalObjective derives progress from the committed inventory, records the cause of every orb acquisition in engine-reserved flags, writes one goal_completed commit with __goal__victory and shows the victory screen; HUD shows 宝珠 n/4. Verified: text cannot win (OC02), 3/4 gives no victory (OC08, B10), 4/4 gives exactly one goal_completed (OC12, B12), no generation after victory (OC15). The legacy epilogue is unchanged for historical runs. Evidence path corrected at Gate G: the legacy ending script is Scripts/epilogue_controller.gd (Gate A listed Scripts/epilogue.gd). |
| U-27 | P1 | Full WorldContext input grows over a full adventure towards the 40k input budget | IMP-702 Gate D offline measurement; budget and context-management proposal for IMP-801/IMP-1001 | Open | IMP-702: Measured offline (no real API) on the B1 full adventure: estimated input grows from 25,954 to 36,573 tokens over 10 checkpoints and 4 validated updates, i.e. 0.914 of the 40,000 REAL guard; about 3,528 tokens per validated update, so no further similar update would fit. The constant prompt overhead is 20,737 characters and world_history.recent_events grows from 1 to 19 entries (no cap; see U-15). A four-orb adventure written by a model is likely to need more updates than the minimal B1 script. Any context-management or budget change is a researcher decision. Feedback round 2026-12-05: Offline budget plan (no call): per-call reservation ceiling 0.0144576 USD (40,000 estimated input + 2,048 output at flash peak rates); archived flash calls bill 0.305-0.309 of the estimated input and at most 978 output tokens (<= 0.0042 USD per call). Session options 8/12/16/20 calls with worst case 0.11568/0.17352/0.23136/0.28920 USD. Guard options listed (keep 40k, raise to 60k, or reserve on a calibrated estimate); each change needs the researcher's decision. Real-flow round 2026-12-05: Three authorised real pilot runs in goal_world_v1 (deepseek_flash_dev, prompt 1.2, automated probe adventure_real_probe): 23 real calls, 0.03196 USD estimated in total; 2 VALIDATED_UPDATE (first run: opening region reg_whisper_paths with NPC, dialogue, encounter and quest, later a dialogue update), 17 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1 (PATCH_ID_MISMATCH; QUEST_COMPLETION_INFEASIBLE), 1 INVALID_JSON, 1 OUTPUT_TRUNCATED at 2,048 output tokens. Estimated input 25,954-32,414 tokens (billed 7,327-9,718); output up to 4,756 tokens. The 2,048 output ceiling truncated 1 of 3 opening responses; adventure sessions can now raise the input, output and wall-clock ceilings with a recomputed per-call cost ceiling (RD-021). Not closed: context growth over a full real adventure is still unmeasured. First real victory review 2026-12-05: Measured over a full real adventure: billed input per response 7,327 -> 13,620 tokens (v2 -> v29), local estimate 25,954 -> 43,605; the estimate passed the default 40,000 one-shot guard from v24 on, so the adventure override (120,000) was needed. Not closed: formal limits are undecided. |
| U-28 | P3 | Generated content cannot place standalone pickups or chests | Capability extension only if the researcher wants it (not part of IMP-702) | Open | IMP-702: Unchanged. B1 obtained all four orbs without standalone pickups (encounter loot, quest reward, dialogue choice, world event on an encounter defeat). Capabilities stay honest; no extension. |
| U-29 | P1 | Real-mode single-call guards conflict with a multi-round full adventure | Researcher decision on per-session real-call budget before any real full-adventure run (IMP-801/IMP-1001) | Integration-tested | IMP-702: Unchanged. Mock and replay modes run every eligible checkpoint of a session (CheckpointPolicy); real mode keeps one_shot, max_calls=1 and FYP_G1_SINGLE_CHECKPOINT. No real call was made in IMP-702. Feedback round 2026-12-05: Opt-in Adventure Session (FYP_G1_SESSION_MODE=adventure) implemented: one call per checkpoint under the unchanged per-call limits, explicit session call and worst-case cost caps, a session-count cap, 429 SESSION_BUDGET_EXHAUSTED, a per-session ledger, goal-world only, no replay script, no Pro profile. one_shot stays the default. Verified with real calls disabled (pytest and Godot dry run, calls_sent 0); not closed until an authorised real pilot. Real-flow round 2026-12-05: Authorised real pilot sessions ran (3 sessions, 7/7/9 calls, no session cap reached): admission, per-call ceilings, settlement and the per-session ledger worked with real calls. |
| U-30 | P2 | Full-adventure play length may exceed the approved participant session | Researcher / supervisor check against the ethics scope before any participant study | Open | IMP-702: Unchanged; no participant work. The automated B1 run takes about 94 s of game time with teleporting probe steps, which says nothing about human play length. First real victory review 2026-12-05: One real victory took 179.7 s from session start; player controls were locked during generations for 63.7 s in total (35.5 %). One session, not a play-length estimate for participants. |
| U-31 | P2 | Human Control fixtures were written by the coding agent, not by the researcher | Researcher review of the B1 fixture before it is cited in the dissertation or used as a reference | Open | IMP-702: Registered at Gate G; fixtures are reproducible (author_fixtures.py --check) and hash-pinned (expected_sha256). Feedback round 2026-12-05: Unchanged: the B1 manual clear validates the environment, not the authorship or quality of the agent-written control content. |
| U-32 | P2 | The full four-orb adventure has not been played by a human | Researcher manual playtest (fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md MP-01..MP-12) before IMP-801 acceptance | Open | IMP-702: Registered at Gate G; manual playtest NOT EXECUTED. Feedback round 2026-12-05: B1 was played by the researcher with the keyboard (zero real API): the adventure finished, follow-up content was generated, the game was cleared. Evidence: goal_world_v1, 9 checkpoints, 4 validated updates, 3 generated regions all entered, no legacy region, orbs by pickup / quest / dialogue / combat-triggered event, goal_completed at 4/4 (v25) 90.9 s after the session started. The researcher described the experience as rough. MP items are partly covered (see the Manual Playtest Guide); death/respawn, new-game reset and A1 were not played. First real victory review 2026-12-05: The researcher also played a real Single-Agent session to victory (U-36). The MP items recorded for B1 are unchanged; death/respawn and new-game reset were again not played. |
| U-33 | P2 | R5-corrected follow-up quest is hard to find and complete by normal play | Researcher decision whether to add an optional generic post-S2 HUD hint in Scenes/Debug/imp701_quest_demo.gd (the R5 candidate and its evidence stay unchanged) or to rely on the exact manual steps in the guide | Open | IMP-702: Registered in the feedback round; exact steps added to the Manual Playtest Guide; MP-03 PARTIAL. |
| U-34 | P3 | Headless probes can time out HTTP polls in game time | Keep the IMP-702 probe-only throttle (goal_probe_base.gd) and watch other headless runners | Integration-tested | IMP-702: Fixed in the probe base only: while a checkpoint request is in flight each frame waits 2 ms (at most 500 frames per second), so a 5 s game-time timeout lasts at least 0.6 s. B1 then passed 6 of 6 repeats and the full rerun 96/96. The failed rerun is kept. |
| U-35 | P1 | Arriving on a generated exit cell sent the player straight back | Keep the arrival guard: a generated exit arms only once the player is not standing on it (checked two physics frames after it appears, and on body_exited); content and validation are unchanged | Integration-tested | IMP-702: Fixed in the runtime. Deterministic probe exit_arrival replays the archived real opening response (ARCHIVED_MODEL_OUTPUT, zero calls): 4/4 with the fix; with the previous dynamic_exit.gd EA01-EA03 fail (negative control kept). IMP-501 and the full IMP-702 suite re-run after the change. |
| U-36 | P2 | A completable real Single-Agent adventure has not been demonstrated | Researcher plays an authorised real adventure session in the game window (start_single_agent_adventure.zsh); record whether real generation leads to further regions, orbs and victory, without changing the Validator or adding fallbacks | Closed | IMP-702: Registered in the real-flow round; the launcher now loads the key from .env and accepts the per-call overrides. First real victory review 2026-12-05: Researcher-played real Single-Agent session real-20261205T120925Z (goal_world_v1, deepseek_flash_dev, prompt 1.2, rule set IMP-702.1, adventure per-call ceilings 120,000 / 8,192 / 150 s): 18 checkpoint openings, 16 upstream sends (13 with a provider response ID, 3 cancelled in flight), 2 HTTP 422 refusals with no upstream call; 7 VALIDATED_UPDATE, 3 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1, 1 INVALID_MODEL_OUTPUT, 3 REQUEST_CANCELLED. The opening response alone created the five generated regions, the guide NPC and its dialogue, the four-orb quest and four guardian encounters whose loot tables hold the four orbs; the six later commits added one NPC with dialogue and three effect-free world events and otherwise adjusted dialogue and descriptions. The player entered every generated region, obtained the wind, water, fire and earth orbs by picking up guardian loot and reached goal_completed at 4/4 (v34) 179.7 s after the session started. Measured: 146,862 input (74,112 cached) and 12,266 output tokens, 0.03699 USD estimated at peak rates; the 3 cancelled calls have UNKNOWN provider usage (ledger upper bound 0.06344 USD, ledger settled 0.10043 USD). Provider usage reconciliation is EXTERNAL_VERIFICATION_PENDING. Closed for the question registered here: a completable real adventure has been demonstrated by researcher play with unmodified real model content. One session; no completion rate is inferred. Follow-ups are tracked separately: U-37 (checkpoint observation export), U-38 (functional loot modelling), U-39 (session evidence gaps); content diversity is an observation (RD-022), not a defect. |
| U-37 | P1 | A failed interaction after a committed action makes the checkpoint send a non-matching observation; the backend refuses it (HTTP 422) and the checkpoint is dropped | Verified offline through the actual quest checkpoint and explicit no-delta failure injection; record online results separately. | Integration-tested | IMP-702: Registered in the first real victory review; analysis only, not fixed in this round. 2026-12-06: implemented and replay-verified. Export binds to the committing observation for the current S1 version and hash. |
| U-38 | P2 | Functional validation treats the loot of an already defeated encounter as unobtainable | Reviewed functional-model change (pending encounter loot from runtime state) in a later Validator task; unknown_policy stays reject; not changed in IMP-702 | Open | IMP-702: Registered in the first real victory review; the Validator is unchanged. |
| U-39 | P2 | Session evidence misses the final world snapshot and generation results after goal_completed | Before IMP-801 formal sessions: record late generation results and a final snapshot at session end and keep request IDs on stale rows; telemetry only, no gameplay change | Open | IMP-702: Registered in the first real victory review; not changed in this round. |
| U-40 | P1 | A rejected opening generation leaves the session with no playable content | The normal menu gates control on playable atomic commit. Bounded regeneration and a terminal menu state were replay-verified. Evaluate Prompt 1.3 online separately. | Integration-tested | IMP-702: Registered in the opening failure diagnosis; not changed in this round. Opening failure analysis round 2 2026-12-06: round 2 evidence added; options A/B/C in the report; not changed. 2026-12-06: normal-entry gate, bounded regeneration, and continuation recovery implemented and verified offline. Real efficacy pending. |
| U-41 | P2 | The functional search does not model world event effects, so a triggerable event with effects makes quest feasibility UNKNOWN | Reviewed functional-model change (simulate deterministic world event effects in the search) in a later Validator task with its own RD and regression; unknown_policy stays reject; not changed in IMP-702 | Open | IMP-702: Registered in the opening failure analysis round 2; not changed. |

### U-01: Candidate world lacks full domain-model validation after patch application (reference apply_bundle_to_candidate returned an unvalidated dict).

- 来源：IMP-400_Repository_Audit/08_implementation_gap_analysis.md
- 证据：
  - `backend/app/services/patch_processor.py::_validate_candidate runs WorldSnapshot.model_validate on every projected candidate; failures return REJECTED_CANDIDATE_INVALID with candidate_world=None`
  - `backend/app/services/patch_processor.py::_normalization_issue + backend/app/core/json_compare.py::json_type_aware_diff reject candidates whose values Pydantic would coerce (CANDIDATE_NORMALIZATION_CHANGED)`
  - `backend/tests/test_patch_processor.py::test_structurally_invalid_candidate_is_not_success (width=-123, unknown_property, wrong entity type, missing required field, bad region_type, bad status enum)`
  - `backend/tests/test_runtime_adjustments.py::test_type_incompatible_values_rejected_by_candidate_validation`
  - `backend/tests/test_normalization.py::test_candidate_normalisation_rejected (string->int, int->bool, bool->int, whitespace)`
  - `IMP-602: backend/app/services/validator.py::validate_update / avalidate_update (stage order, NOT_EXECUTED after a failed prerequisite, diagnostic_candidate never committed)`
  - `IMP-602: backend/tests/test_imp602_validator_structural.py (11 tests), test_imp602_rules.py (32), test_imp602_validation_report.py (11), test_imp602_real_world_context.py (4)`
  - `IMP-602: fyp/results/phase6/imp602/demo_a_real_context, demo_b_synthetic (b1..b8 outcomes match expectations)`
  - `IMP-701 Round 2 (Natural Conflict Candidate, not yet reviewed Gold Standard): fyp/results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json — real deepseek-flash proposed 4 ops + 2 adjustments on S1 v6; SharedValidator caught CONF-001/CONF-002 DANGLING_REFERENCE on npcs.*.relationships.player and rejected fail-closed (REJECTED_KEEP_S1)`
  - `fyp/results/phase7/imp701/pro-integration-20261204/round4-review/evidence_index.json — one original candidate blocked by projected DialogueNode schema; no candidate hash. The shared deterministic validator rejected the malformed null node before other checks.`
- 剩余：Integration with Manager/Scheduler, the Godot patch applier and S2 commit (later tasks). Against the real EngineCapabilities every effective change is rejected because allowed_patch_ops is empty (U-13). Closure is a researcher decision.
- 研究人员决定：Researcher decision 2026-12-04 (IMP-602 acceptance review): keep Unit-tested, not Closed. Closure is decided against the original closure condition after the real runtime chain (IMP-501 applier, IMP-701 E2E) and its integration acceptance are complete.

### U-08: Machine-specific absolute paths (/Users/...) in migration and traceability scripts.

- 来源：IMP-400_Repository_Audit/08_implementation_gap_analysis.md
- 证据：
  - `backend/tests/test_portability.py::test_no_machine_specific_absolute_paths scans every backend source, schema, vector and fixture file`
  - `backend/tests/test_portability.py::test_scripts_run_from_unrelated_working_directory and test_app_runs_with_fixtures_copied_elsewhere run scripts from a temporary working directory`
  - `backend/tests/test_portability.py::test_app_imports_without_docs_tree_on_path`
- 剩余：Historical scripts left untouched by researcher decision: docs/Task_3.10_Unified_Architecture/migration/migrate_experiment_datasets.py (TASK39_ROOT) and docs/Task_3.10_Unified_Architecture/scripts/verify_issue_traceability.py (AUDIT_ISSUES_PATH); migration_report.json keeps historical absolute source_path values.

### U-09: Godot regression test fixtures are incompatible with the current Chinese-localised resources.

- 来源：Researcher-confirmed outstanding issue list (IMP-400 acceptance review); not present in the IMP-400 gap analysis files
- 说明：Reproduced with the old harness: it rebuilt the project from the upstream-original tag, which lacks Art/Fonts/chinese_ui.tres and NotoSansSC-Subset.ttf referenced by the localised project.godot, so the cold import and every probe failed (7 PASS, 3 FAIL, 50 ERROR). In addition, five game_probe assertions compared hard-coded English dialogue text with the Chinese dialogue files.
- 证据：
  - `fyp/tests/original_game/run_tests.py --source worktree|<commit>: the project is materialised from git ls-files plus untracked, non-ignored game files (worktree) or git archive of a commit; backend/, fyp/, docs/, the audit folder, .godot and .git are excluded; metadata records source and source_commit`
  - `fyp/tests/original_game/test_scripts/game_probe.gd::authored reads the expected lines and responses from the .dialogue files under test (prologue_dialogue, dialogue_end, incomplete_ending, dialogue_choice, full_ending)`
  - `fyp/results/phase4/godot_regression/baseline_720c252/test_results.json: git archive 720c252, 56 PASS, 4 FAIL, 0 ERROR, 5 NOT IMPLEMENTED, 4 MANUAL REQUIRED, 1 NOT VERIFIED`
  - `fyp/results/phase4/godot_regression/imp401_worktree/test_results.json: worktree with IMP-401 applied, identical case statuses and observations except the parse-checked script count (121 -> 124, the three new Scripts/World files)`
  - `fyp/results/phase4/imp401/godot_regression_results.json summarises both runs and the per-case differences`
  - `IMP-401 round 2: fyp/results/phase4/godot_regression/imp401_worktree/test_results.json rerun after the v1.2.1/boundary changes; every case status equals baseline_720c252 (56 PASS, 4 FAIL, 0 ERROR, 5 NOT IMPLEMENTED, 4 MANUAL REQUIRED, 1 NOT VERIFIED); the round-1 run is kept unchanged in godot_regression/imp401_worktree_round1`
- 剩余：The 4 FAIL cases are pre-existing game findings, not fixture incompatibilities: orphan_imports (3 audio import descriptors without source files), shutdown_leak (resources in use at exit), enemy_animation (slime AnimationPlayer library prefix) and game_probe_log (5 engine diagnostics during play). They are reported, not hidden.

### U-10: Experiment run state may contaminate other runs.

- 来源：Researcher-confirmed outstanding issue list (IMP-400 acceptance review); not present in the IMP-400 gap analysis files
- 说明：Confirmed in the shipped game: Globals.inventory is never reset (player.gd::game_over only changes scene), so after death, menu and Play the previous inventory is kept. Resetting it through the Inventory properties is not possible either: the orb properties share the ORB_TYPE setter, so assigning false would grant the fire orb. The normal death/restart semantics are left unchanged; experiments must call the explicit reset.
- 证据：
  - `Scripts/Helpers/Globals.gd::reset_inventory_for_experiment replaces the Inventory object through a guarded setter (normal assignments are still ignored)`
  - `Scripts/World/world_registry.gd::experiment_reset clears version, history, observations, flags, encounters and pending transactions, bumps the generation counter and installs the deterministic clock (epoch + event_seq seconds)`
  - `fyp/results/phase4/imp401/runtime_reset_verification.json: u10_original_death_keeps_inventory, run_b_starts_clean, run_a_b_baseline_equal, run_a_b_final_equal, repeated_resets_clean (3 resets from a dirty state), repeated_resets_same_hash, signal_connections_stable, delayed_timer_isolated (10 s secret-coin timer across a reset), stale_transition_discarded: all PASS`
  - `fyp/results/phase4/imp401/runtime_reset_verification.json cross_process_determinism: two separate gameplay processes produce identical observations and final state_hash`
  - `IMP-401 round 2 (runtime_reset_verification.json): packed_scene_does_not_overwrite_persistent_state and registry_mirrors_reloaded_scene (re-entering Fire after death restores only scene-lifetime chest/key, keeps inventory and content_definitions); world_registry_probe_results.json: aborted_hook_cancelled, transition_out_of_world_cancelled, spawn_after_reset_creates_baseline, duplicate_commit_rejected; all PASS`
- 剩余：Stays Integration-tested, not Closed: acceptance requires the formal Experiment Runner (IMP-1001) to call WorldRegistry.experiment_reset (and start each run from the same scene) between runs; the Python-side runner is not implemented yet.

### U-11: Expected S2 Fixture Hash Mismatch

- 来源：IMP-601 replay verification (recomputation of the Task 3.10 end-to-end example hashes)
- 说明：The state_hash recorded in 17_expected_s2_world_snapshot.json is not the canonical hash of its own content. Both the backend hash service and the frozen Task 3.10 reference implementation (contracts/models/common.py::compute_world_state_hash) recompute the same different value, so the fixture, not the hash algorithm, is inconsistent. Fixture 16 (CANDIDATE_UNCOMMITTED) is consistent and is reproduced exactly by the PatchProcessor.
- 证据：
  - `fixture`: `docs/Task_3.10_Unified_Architecture/examples/end_to_end_success/17_expected_s2_world_snapshot.json`
  - `fixture_file_sha256`: `c20adab212d769c916c54b371d3060f1f9bfc15b79d89d9120a9d517f7ca4ddc`
  - `fixture_last_commit`: `947a016`
  - `state_stage`: `S2_COMMITTED`
  - `world_version`: `3`
  - `recorded_state_hash`: `sha256:c926ef6bcca91c7cd33348ad4d58aedee81ebcf39dfc50f3d31bad048068592d`
  - `recomputed_state_hash`: `sha256:62bd808191bb0623a080f8e28992a7376a04e9169524e6f8a6325c5b5e5c8434`
  - `recomputed_by`:
    - `backend/app/core/hashing.py::compute_world_state_hash (raw JSON and exclude_unset model dump give the same value)`
    - `docs/Task_3.10_Unified_Architecture/contracts/models/common.py::compute_world_state_hash (run read-only with PYTHONDONTWRITEBYTECODE=1)`
  - `regression_test`: `backend/tests/test_issue_register.py::test_u11_fixture17_hash_evidence_is_current`
  - `godot_recomputed_state_hash`: `sha256:62bd808191bb0623a080f8e28992a7376a04e9169524e6f8a6325c5b5e5c8434`
  - `godot_recomputed_by`: `Scripts/World/canonical_hash.gd (CanonicalHash.parse_json + compute_world_state_hash) in Godot 4.3, fyp/tests/imp401/probes/fixture17_probe.gd`
  - `imp401_recheck`: `fyp/results/phase4/imp401/u11_fixture17_recheck.json`
  - `recomputed_s2_artefact`: `fyp/results/phase4/imp401/u11/expected_s2_world_snapshot_recomputed.SYNTHETIC_FIXTURE.json (SYNTHETIC_FIXTURE, not a Godot S2 commit)`
  - `explained_by_simple_field_change`: `no: world_version - 1, CANDIDATE_UNCOMMITTED, S1 stage, missing stage and history without the last event all fail to reproduce the recorded hash`
  - `imp501_real_s2`:
    - `fyp/results/phase5/imp501/*_results.json python_revalidation s2_derivation:* PASS`
    - `fyp/tests/imp501/run_imp501.py::s2_derivation`
    - `Scripts/World/world_registry.gd::publish_candidate + CanonicalHash.compute_world_state_hash`
- 剩余：None for the acceptance criterion (real Godot S2 commit with recomputable hash). The historical fixture docs/Task_3.10_Unified_Architecture/examples/end_to_end_success/17_expected_s2_world_snapshot.json is deliberately not modified; its recorded state_hash remains inconsistent with its content and must not be used as an expected value.

### U-12: EngineCapabilities requires non-empty lists the Godot runtime cannot truthfully provide

- 来源：IMP-401 Godot WorldContext export validation
- 说明：Unified Contract v1.2.0 EngineCapabilities declares valid_npc_prefabs, allowed_condition_predicates, allowed_effect_ops and allowed_patch_ops with min_length=1. The Arcane Quest runtime has no NPC actor, no Condition/Effect executor and no patch applier, so the truthful export has empty lists and the real WorldContext fails these four rules. WorldSnapshot, PlayerObservation and every other WorldContext field validate. Filling the lists with placeholders was rejected.
- 证据：
  - `Round 1 (kept): fyp/results/phase4/imp401_round1_v1.2.0/python_export_validation_result.json: world_context PARTIAL; capability_gap_errors = engine_capabilities.valid_npc_prefabs, allowed_condition_predicates, allowed_effect_ops, allowed_patch_ops (type too_short); other_errors = []`
  - `backend/app/contracts/world.py::EngineCapabilities v1.2.1: valid_npc_prefabs, allowed_condition_predicates, allowed_effect_ops, allowed_patch_ops are List[str] without min_length; valid_tile_themes, valid_enemy_prefabs, valid_item_prefabs, immutable_paths keep min_length=1`
  - `backend/app/core/version.py: CONTRACT_VERSION = SCHEMA_VERSION = 1.2.1, SUPPORTED_CONTRACT_VERSIONS = (1.2.0, 1.2.1), HASH_SPEC_VERSION = 1.2.0 (contract_version and schema_version are not in the hash basis)`
  - `backend/schemas/engine_capabilities.schema.json and world_context.schema.json: minItems removed for the four fields only; backend/tests/test_schema_export.py::test_production_schemas_equal_task310_reference_plus_v121_revision`
  - `backend/tests/test_contract_v121.py (empty allowed, missing and null rejected, element types kept, other lists still too_short, v1.2.0 documents still valid, label does not change the hash, PatchProcessor accepts both labels and rejects 1.3.0)`
  - `backend/tests/test_godot_export_validator.py::test_v121_empty_unimplemented_capabilities_pass, test_still_required_capability_list_empty_is_partial_with_exact_errors, test_capability_gap_plus_another_error_is_fail`
  - `Round 2: fyp/results/phase4/imp401/actual_world_context.json (contract_version 1.2.1, the four lists empty) and python_export_validation_result.json: world_context PASS, context_consistency PASS, boss_defeat_context PASS, final_context PASS, overall PASS (validator exit 0 on .venv 3.13 and .venv314 3.14)`
  - `Scripts/World/world_registry.gd::engine_capabilities still exports only real tile themes, enemy and item prefabs; world_registry_probe_results.json::capabilities_truthful PASS`
- 剩余：None for U-12. Follow-ups owned by other tasks: IMP-1001 must accept v1.2.0-labelled historical data and migrate it if it writes new records (see the IMP-401 report, section on contract v1.2.1); NPC prefabs, Condition/Effect ops and the PatchApplier remain unimplemented and are declared empty, not faked.

### U-13: Real EngineCapabilities cannot accept any effective update

- 来源：IMP-602 real WorldContext validation (demo_a_real_context/a2_unsupported_candidate.json)
- 说明：The truthful IMP-401 export declares empty allowed_patch_ops, allowed_condition_predicates, allowed_effect_ops and valid_npc_prefabs (v1.2.1 allows empty lists). The shared Validator therefore rejects every effective content operation and runtime adjustment against the real WorldContext (ENGINE_PATCH_OP_UNSUPPORTED / ENGINE_RUNTIME_ADJUSTMENT_UNSUPPORTED / ENGINE_NPC_PREFAB_UNSUPPORTED). Positive-path demos use the labelled SYNTHETIC_TEST_CAPABILITIES profile on the IMP-601 fixture; nothing fills real capabilities by default.
- 证据：
  - `Scripts/World/world_registry.gd::engine_capabilities`
  - `backend/app/api/validate.py POST /v1/validate (deterministic, no LLM)`
  - `fyp/results/phase5/imp501/capability_admission.json status=PASS admitted=33`
  - `fyp/results/phase5/imp501/seven_domain_integration_results.json (seven domains, two content cycles + epilogue)`
  - `backend/tests/test_imp501_validate_api.py`
- 剩余：None for U-13. IMP-701 can validate generated bundles against the real Godot WorldContext.
- 影响范围：Against the real Godot WorldContext no effective update can pass Layer A, so no real end-to-end content update is possible until Godot declares what it can apply. Validator behaviour is correct (fail-closed).
- 后续任务：IMP-501 implements loaders/AtomicPatchApplier and exports the truthful allowed_patch_ops / predicates / effects / prefabs; IMP-701 re-runs real-context validation with those capabilities.
- 是否阻塞 IMP-501：No - IMP-501 is the task that resolves it (IMP-501 prerequisites are IMP-401 and IMP-601).

### U-14: ConflictRecord v1.2.1 has no field_path or fingerprint field

- 来源：IMP-602 ConflictRecord mapping
- 说明：The frozen contract has no field for the located path or a stable conflict identity. The Validator appends '[field_path=...]' to the evidence text and keeps location key, fingerprint and merged diagnostics in the non-contract ValidationResult.conflict_traces. Downstream consumers of the bare ValidationReport cannot read the path structurally.
- 证据：
  - `backend/tests/test_imp602_validation_report.py::test_conflict_report_with_paths_and_provenance`
  - `backend/tests/test_imp602_validation_report.py::test_conflict_identity_is_stable_across_runs_and_op_order`
- 剩余：Decide whether a v1.2.x revision adds field_path / fingerprint to ConflictRecord.
- 影响范围：Consumers of the bare v1.2.1 ValidationReport (Godot, metrics, future repair adapters) cannot read the conflict location or a stable conflict identity structurally; they must parse the '[field_path=...]' suffix of evidence or use the non-contract SharedValidationResult.conflict_traces (location_key, fingerprint, merged_diagnostics). Conflict IDs (CONF-NNN) are already deterministic.
- 后续任务：Researcher decision on a v1.2.x contract revision before IMP-902 (R1/R2/R3 repair adapters need the target path) and IMP-1001 (conflict-level metrics). Until then IMP-701 reads conflict_traces in Python; no change in IMP-501.
- 是否阻塞 IMP-501：No - IMP-501 (Godot applier) consumes accepted bundles, not ConflictRecord paths.

### U-15: No world-history compression strategy for Layer B input

- 来源：IMP-602 semantic validation input design
- 说明：Semantic validation sends the full WorldContext (all recent_events plus compressed_summary) so the model sees complete evidence; nothing is summarised. Input grows with play length (real development run: 6,993 input tokens on the fixture). Deterministic protection of history beyond the window is already tested.
- 证据：
  - `backend/tests/test_imp602_semantic.py::test_semantic_input_contains_full_world_and_no_ground_truth`
  - `backend/tests/test_imp602_rules.py::test_history_beyond_compression_window_is_protected`
  - `backend/tests/test_imp701.py::test_failure_and_no_change (full-context refusal before dispatch, no truncation)`
  - `fyp/results/phase7/imp701/pro-integration-20261204/preflight/budget.json — full third-round input estimate 38,517 of 40,000; G1 v1.1. Pro offline, billed calls 0.`
  - `fyp/results/phase7/imp701/pro-integration-20261204/round4-review/four_runs.json — 38,517 estimated input, 11,740 reported, no truncation, 978 output on the Pro diagnostic.`
- 剩余：Choose a context budget and an evidence-preserving compression policy before long play sessions or the Pilot.
- 影响范围：Layer B input grows with play length and may hit context or cost limits in long sessions; real development runs used 6,392 input tokens (Smoke C, real export) and 6,993 (semantic, fixture). Truncating history without a policy would hide evidence. Layer A protection of history is unaffected.
- 后续任务：IMP-901 (Layer B semantic critic) defines a context budget and an evidence-preserving compression policy, measured before IMP-1002 (Pilot).
- 是否阻塞 IMP-501：No - IMP-501 is Godot-side and makes no LLM calls.

### U-16: Interpretation of no-op bundles is undecided for metrics

- 来源：IMP-602 no-op handling
- 说明：NO_UPDATE_DECLARED and NO_EFFECTIVE_CHANGE are reported valid with candidate-level stages NOT_APPLICABLE and an explicit warning that a no-op does not prove the update intent is satisfied. Whether a no-op answer to a required update counts as task failure is an RQ1/RQ2 metric decision, not a Validator decision.
- 证据：
  - `backend/tests/test_imp602_validator_structural.py::test_legal_no_update`
  - `backend/tests/test_imp602_semantic.py::test_no_update_needs_no_semantic_call`
  - `backend/tests/test_imp701.py::test_failure_and_no_change (declared abstention / no legal operations / equal writes; no engine envelope)`
  - `fyp/results/phase7/imp701/real-live-20261204/requests/real/a3dd04c2bc4cff4af5b34a103dc3ce8c625678825436e108c269044f792e06bb.json (real deepseek-flash NO_UPDATE_DECLARED abstention on prologue coin_pickup; validation_accepted=true, generation_success=false, envelope=null)`
  - `backend/tests/test_imp701.py::test_pro_diagnostic_quest_through_sdk_mock_transport — legal no_update preserved with one simulated SDK request.`
- 剩余：G1 records three distinct no-change outcomes. IMP-1001 still needs a researcher-approved rule for scoring an abstention when the scenario required a change.
- 影响范围：A valid no-op could be scored as success when the task required an update, biasing G1/G4 comparisons if architectures differ in how often they abstain.
- 后续任务：IMP-701 records no-op outcomes as a distinct result class; IMP-1001 (metrics) defines how valid no-ops count for RQ1/RQ2. The Validator keeps reporting them valid with an explicit warning.
- 是否阻塞 IMP-501：No - IMP-501 only applies accepted bundles; a no-op bundle needs no application.

### U-17: Fixture S1 required quest is infeasible in the functional model

- 来源：IMP-602 functional validation of the IMP-601 fixture S1
- 说明：In backend/tests/fixtures/world_context.json, quest_recover_seal objective obj_return_rowan needs seal_delivered_to_rowan, but no condition-reachable effect sets it, so the fully explored model proves the quest infeasible already in S1. The historical fixture is not modified. The Validator reports it as INFO (PRE_EXISTING_IN_S1) and applies the NO_REGRESSION rule so candidates are judged only on regressions.
- 证据：
  - `backend/tests/test_imp602_validation_report.py::test_pre_existing_s1_problems_are_info_not_blocking`
  - `fyp/results/phase6/imp602/real_smoke/smoke_semantic.json (CONF-001 QUEST_COMPLETION_INFEASIBLE, severity INFO)`
- 剩余：Researcher to confirm whether the fixture omits a delivery dialogue effect or the quest is meant to be unfinishable; fix only in a new fixture version.
- 影响范围：Only the IMP-601 synthetic fixture (backend/tests/fixtures/world_context.json) is affected: its required quest is infeasible already in S1, so functional validation on it can only show NO_REGRESSION, never that a candidate keeps the quest completable. The real IMP-401 export is not affected and has not yet been functionally evaluated against an accepted candidate (U-13).
- 后续任务：IMP-1001 dataset audit reviews the fixture and, if confirmed, adds a new fixture version (the historical fixture stays unchanged). Datasets for IMP-701/IMP-1002 must pass an S1 feasibility check first.
- 是否阻塞 IMP-501：No - IMP-501 works on the real Godot world, not on this fixture.

### U-18: Real model semantic findings cited paths that do not resolve

- 来源：IMP-602 real DeepSeek development smoke run (real_smoke/smoke_semantic.json)
- 说明：With prompt semantic_validation v1, deepseek-flash returned a contract-valid INTENT_MISMATCH finding (SEMANTIC_JUDGEMENT, confidence 0.6) citing 'world_flags.kestrel_spared_and_paid' (prefix runtime_state dropped) and 'world_history.recent_events[1]' (bracket index). Evidence checking failed, so the semantic status was UNCERTAIN and overall_valid false (fail-closed). Prompt v2 states the path grammar; bracket indices are canonicalised to dot form; dropped prefixes still fail. An offline replay of the recorded output still gives UNCERTAIN.
- 证据：
  - `backend/tests/test_imp602_semantic.py::test_bracket_index_citation_is_canonicalised_but_dropped_prefix_still_fails`
  - `backend/tests/test_imp602_semantic.py::test_semantic_prompt_states_the_path_grammar`
  - `fyp/results/phase6/imp602/real_smoke/smoke_semantic.json (round 1, prompt v1, UNCERTAIN; unchanged)`
  - `fyp/results/phase6/imp602/real_smoke/offline_replay_semantic_evidence.json (OFFLINE_REPLAY_OF_RECORDED_REAL_OUTPUT)`
  - `fyp/results/phase6/imp602/real_semantic_v2/summary.json, semantic_v2_result.json, usage_ledger.jsonl, logs/real/model_calls.jsonl (prompt v2, REAL_MODEL_CALL)`
  - `fyp/results/phase7/imp701/real-quest-v1_1-manual-20261204/reviewed/review.json — Layer B disabled; round 3 provides no additional semantic-critic evidence.`
- 剩余：Stays Open: one sample shows prompt v2 fixes the citation grammar but does not establish a citation-validity rate. Measure citation validity and basis labelling (OBJECTIVE_FACT vs SEMANTIC_JUDGEMENT) over many cases in IMP-901 / the Pilot. Whether a dead leader of an active encounter is a game rule is a runtime-semantics question for IMP-501 (not pre-designed here).
- 研究人员决定：Researcher decision 2026-12-04 (IMP-602 acceptance review): authorise exactly one additional real request to test prompt v2 only: no automatic retry, profile deepseek_flash_dev, thinking disabled, max 2048 output tokens, identical round-1 input, no Smoke A/B/C, round-1 evidence preserved. Evidence checking is not relaxed. Whatever the result (UNCERTAIN included), no further call is made.
- 提示 v2 真实复核结果：deepseek-flash, finish_reason stop, 7,106 input / 383 output tokens, 1,985 ms, estimated USD 0.0025914 (peak-rate upper bound). Finding GAME_RULE_CONTRADICTION (basis OBJECTIVE_FACT, confidence 0.65, needs_further_verification true): Kestrel killed while enc_ruins_bandits stays active, undefeated and names Kestrel as leader_npc_id. All four factual claims match S1/candidate. The 'rule' is not an explicit v1.2.1 or Validator rule (UNAVAILABLE covers only inactive/removed content), so labelling it OBJECTIVE_FACT overstates it; under the unchanged policy it is a non-blocking WARNING (SUSPECTED_UNCERTAIN) and overall_valid is true. The model did not raise the round-1 intent concern; verdicts are recorded as observed, not graded.
- 是否阻塞 IMP-501：No - Layer B is not used by IMP-501.

### U-19: Runtime state of immutable historical entities is frozen

- 来源：IMP-602 MI-001 implementation (Task 3.10 reference validator resolution)
- 说明：Following the MI-001 resolution, runtime_state.{npc_runtime,quest_runtime,encounter_runtime,faction_affinity}.<id> may not change for any id in immutable_history_ids, recent_events[].immutable_entity_refs or a completed/failed quest. An NPC referenced by a history event therefore can never move, die or change affinity at runtime. This is faithful to the design but may be stricter than the narrative needs.
- 证据：
  - `backend/app/services/validation_rules.py::check_state_integrity / _protected_field_changes / _protected_runtime_changes`
  - `backend/tests/test_imp501_rules.py (mutable fields allowed; protected fields blocked with field_path; append-only exits; npc_runtime position vs alive/affinity)`
  - `backend/tests/test_imp602_rules.py::test_mi001_* still PASS under the refined rule`
  - `fyp/results/phase7/imp701/dev-20261204/u19_synthetic.json (full input, model proposal, bound B0, field-level verdict)`
  - `fyp/results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json (Natural Conflict Candidate, not yet reviewed Gold Standard: real deepseek-flash passed U-19 world_state_integrity on historical npc_gen_warden/npc_gen_herbalist/quest_gen_herb_quest, rejected at referential_integrity CONF-001/CONF-002 because Prompt v1 did not clarify NPC-only relationships keys vs runtime_state.npc_runtime; clarified generically in PROMPT_V1_1 / SHARED_CONTRACT_AND_RUNTIME_SEMANTICS without relaxing Validator or U-19)`
  - `fyp/results/phase7/imp701/real-quest-v1_1-manual-20261204/reviewed/review.json — historical warden had no runtime record; only the direct affinity write to 10 was blocked. No evidence of overprotection in this case.`
  - `fyp/results/phase7/imp701/pro-integration-20261204/counterfactual/run3/summary.json — original failed before world_state_integrity; single-member human correction leaves the historical NPC goals change intact, passes that check and commits S2 in Godot. Sample-specific only.`
- 剩余：Synthetic rejection of content_definitions.regions.reg_prologue.name, mock accepted dialogue changes, and one real rejected candidate (Round 2 Natural Conflict Candidate, rejected at referential_integrity rather than U-19; world_state_integrity PASSED) are recorded. Real accepted S2 commit under Prompt v1.1 and cross-architecture fairness review before IMP-801 remain open. Round 3 independently recorded; real S2 and gameplay interaction remain outstanding. Round 4 did not reach the historical-state check on the raw proposal; conditional IMP-801 work requires retaining identical history rules across architectures.
- 研究人员决定：Researcher decision 2026-12-04 (IMP-602 acceptance review): freezing the whole runtime record of every entity with history is NOT accepted as the final research rule. Irreversible historical facts and real player outcomes are protected; legal runtime changes allowed by game rules must remain possible. Because no complete dynamic-content runtime exists yet: U-19 stays Open; the conservative rule stays in place for now; field-level protection is refined in IMP-501 from the real implementation; before the formal Single-Agent (IMP-701) and RQ1 (IMP-801/802) experiments, check whether the rule blocks legal generation or architecture fairness. IMP-602 does not pre-design NPC/Quest/World Event state-transition rules.
- 影响范围：Legal narrative changes to entities referenced by history (e.g. an NPC named in an event later moving or changing affinity) are rejected, which may suppress legitimate generation equally for every architecture.
- 后续任务：IMP-501 defines which runtime fields are irreversible from the real applier; the Validator rule is then narrowed with tests; re-check against generation logs before IMP-701/IMP-801 formal runs.
- 是否阻塞 IMP-501：No - IMP-501 is where the refinement happens; the conservative rule only over-rejects, it never admits an illegal change.

### U-20: Prompt does not state that the patch delete sentinel is a value, not a key

- 来源：IMP-701 round 4 real deepseek-v4-pro engineering diagnostic (pro-integration-20261204)
- 说明：Patch semantics (backend/app/services/patch_semantics.py:25-36, Scripts/World/patch_semantics.gd:37) delete a member only when its value equals "__DELETE__"; a member whose key is __DELETE__ is merged as an ordinary member. PROMPT v1.1 says only 'deletes a key with __DELETE__', and BaselineOperation.patch is a free object, so neither the prompt nor the schema shows the value form. Round 4 emitted nodes.__DELETE__ = null inside a dialogue update; the Shared Validator correctly rejected it as CANDIDATE_SCHEMA_INVALID at patch_processing. One sample cannot show that the wording caused the output.
- 证据：
  - `fyp/results/phase7/imp701/pro-integration-20261204/live/requests/real/f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json (original, unchanged)`
  - `fyp/results/phase7/imp701/pro-integration-20261204/round4-review/offline_replay.json — archived B0 replay identical to archived verdict; key form keeps __DELETE__ as a node, value form deletes; removing the single member passes all deterministic stages with 3 operations and 1 adjustment kept`
  - `fyp/results/phase7/imp701/pro-integration-20261204/counterfactual/run3/summary.json and run4-independent/summary.json — HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE, same S2 hash sha256:1255c7a7…26c0 in real Godot; not an LLM success and not RQ2`
  - `fyp/results/phase7/imp701/pro-integration-20261204/round4-review/natural_conflict_candidate_r4.json`
  - `fyp/results/phase7/imp701/prompt-v1_2-preflight-20261204/verification.json (fyp/tests/imp701/verify_prompt_v1_2.py, delete_semantics_parity.gd)`
  - `backend/tests/test_imp701.py::test_prompt_v1_2_adds_only_the_shared_delete_rule_and_history_reproduces`
- 剩余：Not closed: real-model compliance with the clarified rule is not verified (no real call was made). All architectures in IMP-801 must use the same shared block; switching the G1 default from v1.1 to v1.2 is an IMP-801 configuration decision recorded with the run.
- 研究人员决定：Researcher decision 2026-12-04 (IMP-701 final acceptance): approve a minimal shared contract clarification for U-20, not a single-agent optimisation; keep PROMPT v1, v1.1 and their shared blocks reproducible; register PROMPT v1.2 as the shared development baseline; no change to contract v1.2.1, schemas, Validator, PatchProcessor or AtomicPatchApplier; no automatic repair.
- 是否阻塞 IMP-501：No.

### U-21: Functional _diagnose reports unmet prerequisites using completed_found (goal completions during search) instead of the BFS initial completed set

- 来源：IMP-701 round 5 real deepseek-v4-pro + PROMPT v1.2 functional diagnosis
- 说明：On Round-5 candidate world, S1 quest_runtime.quest_gen_herb_quest.state=completed is correctly loaded into _initial.completed and used by accept transitions (all(p in st.completed)). _diagnose nevertheless flags "prerequisite 'quest_gen_herb_quest' never completed" because it tests p not in st.completed_found, and completed_found only records goal quests observed completed during search. This is diagnosis-text inaccuracy, not a search/accept logic defect. Acceptance policy and unknown_policy were not changed.
- 证据：
  - `fyp/results/phase7/imp701/pro-v1_2-round5-20261204/functional-diagnosis/diagnosis.json`
  - `fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json`
  - `backend/app/services/functional_validation.py (_initial, _diagnose, completed_found)`
- 剩余：Optional diagnosis wording fix in a later task; do not treat as proof that prerequisites failed in search.
- 是否阻塞 IMP-501：No.

### U-22: relevant_unmodelled can mark unrelated npc_inventory_stock as outcome-relevant because _items_that_matter still includes items from already-completed quest content

- 来源：IMP-701 round 5 real deepseek-v4-pro + PROMPT v1.2 functional diagnosis
- 说明：Round-5 fire-key quest needs item_key, which has no modelled acquisition source. Herbalist inventory_stock is [item_gen_herb] only and cannot produce item_key. Because herb-quest has_item(item_gen_herb) remains in content definitions, item_gen_herb stays in needed; npc_inventory_stock:npc_gen_herbalist is therefore relevant_unmodelled. That prevents PROVEN_INFEASIBLE and yields UNMODELLED/UNKNOWN_INCONCLUSIVE under reject-unknown. Formal experiments must count FOUND, PROVEN_INFEASIBLE and UNKNOWN separately; UNKNOWN must not be equated with proven unplayable.
- 证据：
  - `fyp/results/phase7/imp701/pro-v1_2-round5-20261204/functional-diagnosis/diagnosis.json`
  - `backend/app/services/functional_validation.py (relevant_unmodelled, _items_that_matter)`
- 剩余：Model-coverage / relevance refinement deferred; public validation policy unchanged.
- 是否阻塞 IMP-501：No.

### U-23: Functional validator does not model non-stackable duplicate rewards

- 来源：IMP-701 round 5 human-corrected counterfactual (R5 functional diagnosis)
- 说明：In Round 5 the player already owned the non-stackable item_gen_charm and the new quest rewarded it again. Godot's EffectExecutor refuses a duplicate non-stackable or orb give_item (INVENTORY_LIMIT), so the quest turn-in can fail at runtime, while functional_validation.py applies give_item as min(count+n, 64) and ignores stackable. Symbolic feasibility (FOUND) can therefore differ from runtime executability. The R5 human correction removed that reward by hand.
- 证据：
  - `fyp/results/phase7/imp701/pro-v1_2-round5-20261204/functional-diagnosis/human_edit_diff.json`
  - `backend/app/services/functional_validation.py (give_item effect ignores stackable)`
  - `Scripts/World/effect_executor.gd (INVENTORY_LIMIT for duplicate non-stackable / orb items)`
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json (OC05)`
- 剩余：Decide whether the functional model should treat duplicate non-stackable rewards as unexecutable; requires a reviewed Validator change.
- 是否阻塞 IMP-501：No.

### U-24: Original fixed levels are reachable and eagerly loaded from the formal start

- 来源：fyp/docs/phase7/IMP-702_Gate_A_Audit.md section 4
- 说明：main_menu.tscn holds prologue_start.tscn as an ext_resource, prologue_start.tscn holds Level1-Fireorb.tscn, and so on through the epilogue; WorldCatalog also instantiates all five legacy regions and exports them in every WorldContext. Hiding an exit is not isolation.
- 证据：
  - `Scenes/main_menu.tscn (ext_resource 2_yq7vg)`
  - `Scenes/Levels/prologue_start.tscn (ext_resource 11_g2cbp)`
  - `Scripts/World/world_catalog.gd (const REGIONS)`
  - `fyp/results/phase7/imp702/initial-world/initial_world_results.json`
  - `fyp/results/phase7/imp702/legacy-isolation/legacy_isolation_results.json`
  - `fyp/results/phase7/imp702/regression/regression_summary.json`
- 是否阻塞 IMP-501：No.

### U-25: Shared Validator does not protect objective orb definitions

- 来源：fyp/docs/phase7/IMP-702_Gate_A_Audit.md section 5; fyp/results/phase7/imp702/audit/orb_integrity_audit.json
- 说明：The Shared Validator has no static-content protection. On the archived R5 S1 it accepts (overall_valid=true) a candidate that deactivates item_orb_fire, makes it stackable, renames it, removes item_orb_water, or creates a new item with archetype_prefab=orb named like an orb. By code inspection (content_runtime.gd compat_errors; not run item by item), Godot staging (STATIC_MUTABLE_FIELDS / static items not removable) rejects deactivate, stackable and remove at commit time (S1 is kept, but the rejection happens at the runtime stage, not at validation); rename and impersonation pass both. Inventory writes and reserved flag writes are already blocked (PROTECTED_PATH_WRITE, ENGINE_RESERVED_FLAG_WRITE). The goal objective counts the fixed item ids only, so impersonation cannot complete the goal, but it can mislead players and generators.
- 证据：
  - `fyp/tests/imp702/audit_orb_integrity.py`
  - `fyp/results/phase7/imp702/audit/orb_integrity_audit.json`
  - `Scripts/Runtime/content_runtime.gd (STATIC_MUTABLE_FIELDS)`
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json (OC02, OC04, OC06, OC07, OC09)`
  - `fyp/results/phase7/imp702/orb-objective/backend-audit/`
  - `backend/tests/test_imp702_objective_rule.py`
  - `fyp/results/phase7/imp702/objective-rule/historical_replay.json`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback-2/orb-objective/orb_objective_results.json (OC07, OC09)`
- 剩余：Researcher review of the minimal versioned rule; historical impact check against R1-R5 and fixtures.
- 研究人员决定：Researcher decision 2026-12-05 (RD-015): no closed list of acquisition channels; protected orb identity; any Shared Validator change needs a reviewed minimal rule design first; unknown_policy stays reject.
- 是否阻塞 IMP-501：No.

### U-26: Terminal objective is not an engine-decided fact

- 来源：fyp/docs/phase7/IMP-702_Gate_A_Audit.md section 5
- 说明：Only the legacy epilogue scene reads the four inventory orb flags; there is no engine rule that decides victory from committed state, no single-trigger protection, and the HUD shows no n/4 progress. macro_goal in WorldContext meta still describes the linear legacy campaign.
- 证据：
  - `Scripts/epilogue_controller.gd`
  - `Scripts/UI/player_hud.gd`
  - `Scripts/World/world_registry.gd (DEFAULT_CONFIG.macro_goal)`
  - `fyp/results/phase7/imp702/orb-objective/orb_objective_results.json`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json`
- 是否阻塞 IMP-501：No.

### U-27: Full WorldContext input grows over a full adventure towards the 40k input budget

- 来源：IMP-701 R5 audit budget record; fyp/docs/phase7/IMP-702_Gate_A_Audit.md section 6
- 说明：R5 used 39,036 input characters, conservatively estimated as 39,060 tokens of the 40,000 REAL limit, in the legacy five-region world. The formal world starts smaller, but content definitions and history grow with every committed update. Truncating state or changing the Full WorldContext design needs researcher approval.
- 证据：
  - `fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json (budget)`
  - `backend/app/llm/client.py (estimate_tokens)`
  - `fyp/results/phase7/imp702/continuous-generation/budget_measurement.json`
  - `fyp/tests/imp702/measure_budget.py`
  - `fyp/results/phase7/imp702/single-agent-adventure/budget_plan.json`
  - `fyp/tests/imp702/plan_single_agent_budget.py`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T094829Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095036Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095325Z/run_summary.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
- 是否阻塞 IMP-501：No.

### U-28: Generated content cannot place standalone pickups or chests

- 来源：fyp/docs/phase7/IMP-702_Gate_A_Audit.md section 6
- 说明：ContentRuntime builds generated npc, exit, enemy and loot nodes only; loot appears after an encounter is defeated. A generated map pickup or chest without an encounter is not an implemented capability, so EngineCapabilities do not offer it. Orbs remain obtainable through encounter loot, quest rewards, dialogue effects, world-event effects and NPC shops.
- 证据：
  - `Scripts/Runtime/content_runtime.gd (desired_specs / build_node)`
  - `fyp/results/phase7/imp702/human-control-full-adventure/b1_full_adventure_results.json (B13)`
- 是否阻塞 IMP-501：No.

### U-29: Real-mode single-call guards conflict with a multi-round full adventure

- 来源：fyp/docs/phase7/IMP-702_Gate_A_Audit.md section 6
- 说明：Real-mode G1 uses one_shot (one real send per backend process), max_calls=1 per checkpoint, and FYP_G1_SINGLE_CHECKPOINT for IMP-701 diagnostics. A full adventure needs one budgeted call per checkpoint and a per-session budget. Changing the real-call budget needs researcher approval; the guards stay for independent diagnostics.
- 证据：
  - `backend/app/api/world_update.py (one_shot)`
  - `backend/app/services/single_agent.py (LIMITS, REAL_LIMITS)`
  - `fyp/results/phase7/imp702/continuous-generation/checkpoint_policy_results.json`
  - `backend/tests/test_imp702_adventure_session.py`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback-2/single-agent-adventure/dry-run/adventure_dry_run_results.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T094829Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095036Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095325Z/run_summary.json`
- 是否阻塞 IMP-501：No.

### U-30: Full-adventure play length may exceed the approved participant session

- 来源：IMP-702 task brief section 20; Task 3.9 E3-B; MI-025
- 说明：Task 3.9 E3-B plans about 15 minutes of play per participant with ethics confirmation still pending (MI-025). The four-orb adventure target is 20-30 minutes, to be checked in a pilot. No participant work is done in IMP-702.
- 证据：
  - `docs/Task_3.9_Research/09_human_participant_evaluation.md`
  - `fyp/docs/phase7/IMP-702_Research_Design_Change_Summary.md`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
- 是否阻塞 IMP-501：No.

### U-31: Human Control fixtures were written by the coding agent, not by the researcher

- 来源：IMP-702 Gate E fixture authoring (fyp/tests/imp702/author_fixtures.py)
- 说明：The B1 full-adventure responses and the orb-objective control responses are labelled HUMAN_AUTHORED_CONTROL (each file carries an author_note), but they were written by the coding agent under the IMP-702 brief. They are engineering positive controls, not researcher-designed content, and one authoring attempt was rejected by the unchanged chain (UNRESOLVED_TEMP_ID, preserved under full-adventure-authoring-attempts/attempt-01). Citing B1 as researcher-authored control, or using it as a quality reference, needs the researcher's review or replacement.
- 证据：
  - `fyp/tests/imp702/author_fixtures.py`
  - `fyp/tests/imp702/fixtures/full_adventure/`
  - `fyp/results/phase7/imp702/full-adventure-authoring-attempts/attempt-01/README.md`
- 是否阻塞 IMP-501：No.

### U-32: The full four-orb adventure has not been played by a human

- 来源：IMP-702 Gate F (manual playtest entry provided, not executed)
- 说明：The B1 probe drives real game nodes (enemy hurtboxes, interaction signals, dialogue responses, exits) but teleports the player between targets. Walking through generated layouts, combat difficulty, readability of generated dialogue, HUD and victory-screen presentation, and soft-lock duration during a request are unverified by human play. The launch entry (fyp/tests/imp702/start_playtest.zsh) is checked headless only.
- 证据：
  - `fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md`
  - `fyp/results/phase7/imp702/manual-playtest/README.md`
  - `fyp/results/phase7/imp702/manual-playtest/analysis/manual_playtest_analysis.json`
  - `fyp/results/phase7/imp702/manual-playtest/b1-20261205T063251Z/`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
- 是否阻塞 IMP-501：No.

### U-33: R5-corrected follow-up quest is hard to find and complete by normal play

- 来源：IMP-702 researcher manual playtest of r5-corrected (2026-12-05)
- 说明：After the herb quest the S2 (v7) is committed, but the follow-up has no guidance in the IMP-701 demo HUD. The quest is offered only as an injected choice on Eileen's entry node; the key comes from her dialogue choice 「我去取钥匙。」 under 「还有其他需要帮忙的事吗？」 (repeatable), while the quest text says the key is in 火焰之境, inviting the player to leave through the original one-way prologue exit, after which Eileen cannot be reached. The researcher accepted the quest and got the key in session 1 but did not hand it in; in session 2 they chose 「以后再说。」. No runtime defect was found: the chain is reachable by keyboard.
- 证据：
  - `fyp/results/phase7/imp702/manual-playtest/analysis/manual_playtest_analysis.json`
  - `fyp/results/phase7/imp702/manual-playtest/r5-corrected-20261205T063533Z/`
  - `fyp/results/phase7/imp702/manual-playtest/r5-corrected-20261205T063907Z/`
- 是否阻塞 IMP-501：No.

### U-34: Headless probes can time out HTTP polls in game time

- 来源：IMP-702 feedback-round full Godot rerun
- 说明：Under --fixed-fps 60 headless runs the frame delay is skipped, so game time runs far faster than wall-clock while HTTPRequest timeouts count game time. A 5 s poll timeout expired in about 35 ms when the single backend worker was busy, giving HTTP_TRANSPORT_ERROR (result 13) and failing B03-B15 of the automated B1 probe intermittently (3 of 7 runs). Not a runtime defect: in a game window game time follows wall-clock.
- 证据：
  - `fyp/tests/imp702/probes/goal_probe_base.gd`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback/human-control-full-adventure/`
  - `fyp/results/phase7/imp702/rerun-20261205-feedback-2/runtime-tests/summary.json`
- 是否阻塞 IMP-501：No.

### U-35: Arriving on a generated exit cell sent the player straight back

- 来源：IMP-702 real Single-Agent pilot run 1 (2026-12-05)
- 说明：The real model generated reg_whisper_paths with symmetric exits: the sanctuary exit's target_spawn is the cell of the return exit and the return exit's target_spawn is the sanctuary exit's cell. The contract allows this. DynamicExit used the exit on any body_entered, including the player being placed on it at arrival, so every entry bounced back at once (5 of 5 attempts in the pilot; a human player would see the same). The B1 fixtures never placed a spawn on an exit, so the authored control did not expose it.
- 证据：
  - `Scripts/Runtime/dynamic_exit.gd`
  - `fyp/tests/imp702/probes/exit_arrival_probe.gd`
  - `fyp/tests/imp702/fixtures/real_exit_arrival/script.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T094829Z/adventure_real_results.json`
  - `fyp/results/phase7/imp702/exit-arrival-prefix-control/README.md`
  - `fyp/results/phase7/imp702/rerun-20261205-real-flow/exit-arrival/exit_arrival_results.json`
- 是否阻塞 IMP-501：No.

### U-36: A completable real Single-Agent adventure has not been demonstrated

- 来源：IMP-702 real Single-Agent pilot runs (2026-12-05)
- 说明：Three authorised real pilot runs in goal_world_v1 (deepseek_flash_dev, prompt 1.2, automated probe adventure_real_probe): 23 real calls, 0.03196 USD estimated in total; 2 VALIDATED_UPDATE (first run: opening region reg_whisper_paths with NPC, dialogue, encounter and quest, later a dialogue update), 17 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1 (PATCH_ID_MISMATCH; QUEST_COMPLETION_INFEASIBLE), 1 INVALID_JSON, 1 OUTPUT_TRUNCATED at 2,048 output tokens. Estimated input 25,954-32,414 tokens (billed 7,327-9,718); output up to 4,756 tokens. After a failed or truncated opening the model declared no_update at every later manual checkpoint, so two of three pilots generated no content. The automated probe only explores regions, fights encounters, picks up loot and requests manual checkpoints; it does not talk to NPCs or accept quests, so it cannot judge whether real content leads to the four orbs. No orb was obtained in any pilot.
- 证据：
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T094829Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095036Z/run_summary.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-smoke-20261205T095325Z/run_summary.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/archive_manifest.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/region_provenance.json`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
  - `fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md`
- 是否阻塞 IMP-501：No.

### U-37: A failed interaction after a committed action makes the checkpoint send a non-matching observation; the backend refuses it (HTTP 422) and the checkpoint is dropped

- 来源：IMP-702 first real Single-Agent victory review (2026-12-05)
- 说明：export_world_context uses the last recorded observation. A failed interaction (fail_action) records an observation with world_version_before == world_version_after and no deltas, without a new world version. When it follows the committed action that opened a checkpoint, the request carries the failed observation and /v1/world/update correctly refuses it (422 STALE_WORLD_VERSION, 'checkpoint needs the committed action matching S1'). HTTP_422 is not a requeue code and the version is already marked served, so the trigger reasons are discarded. In the real session this happened twice, both after NPC dialogue: v8 (npc_state; the request carried obs_000007 instead of obs_000006) and v16 (world_event; obs_000015 instead of obs_000014). No upstream call, no cost, no state change; both actions stay in S1 and the history, and the next eligible action opened a new generation, but these two dialogue-driven checkpoints never reached the model as PlayerObservation. Root cause inferred from the request IDs and the code path; the failed interactions' content is not recorded and the case was not reproduced.
- 证据：
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/telemetry/8962eedf6a37bca90f58734a_g1.jsonl`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/logs/uvicorn.log`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json`
  - `Scripts/World/world_registry.gd (commit_action record_failure, export_world_context)`
  - `Scripts/World/checkpoint_policy.gd (REQUEUE_CODES, served_versions)`
  - `backend/app/api/world_update.py (STALE_WORLD_VERSION intake check)`
  - `fyp/results/phase7/imp702/g1-opening-progression/verification.rpwGSq/imp702-final/g1-opening-recovery/g1_opening_recovery_results.json`
- 是否阻塞 IMP-501：No.

### U-38: Functional validation treats the loot of an already defeated encounter as unobtainable

- 来源：IMP-702 first real Single-Agent victory review (2026-12-05)
- 说明：The functional model grants loot only on the defeat transition of an active, undefeated encounter. Between a defeat and the pickup, the dropped loot (a pickup node in Godot) is not modelled, so S1 is PROVEN_INFEASIBLE for any objective that needs it. Real session: at v24 (fire guardian defeated) S1 was infeasible and the candidate passed under NO_REGRESSION (INFO PRE_EXISTING_IN_S1); at v18 (water guardian defeated) S1 was PROVEN_INFEASIBLE with the same configuration while the candidate's search hit max_states (QUEST_FEASIBILITY_BUDGET_EXHAUSTED), which cannot be matched to S1, stays UNKNOWN_INCONCLUSIVE and was rejected under unknown_policy=reject. The candidate only changed dialogue and an effect-free event. The player picked up both orbs right afterwards. Conservative (no wrong acceptance) but harmless content in the defeat-to-pickup window can be rejected.
- 证据：
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json (failed_candidates v18, s1_functional_same_config; commits v24)`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/backend-audit/real/9b31446d0c92465e48d6e522cc877347c18a00c58be24ffc07dacd96bce15536.json`
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/backend-audit/real/d7e68b2a85d7793cedf6fa748ea6c6b25c63625f07e8e96c5bb0c948870efb3a.json`
  - `backend/app/services/functional_validation.py (defeat transition grants loot_table)`
  - `backend/app/services/validator.py (BUDGET_EXHAUSTED excluded from the S1 baseline)`
- 是否阻塞 IMP-501：No.

### U-39: Session evidence misses the final world snapshot and generation results after goal_completed

- 来源：IMP-702 first real Single-Agent victory review (2026-12-05)
- 说明：SessionTelemetry closes its file at goal_completed, so a generation that finishes later is kept in memory only: the in-flight v32 request (cancelled when the last orb was picked up) has a backend REQUEST_CANCELLED audit but no generation_finished row (18 started, 17 finished in the file). The game does not export a final snapshot; the last exported S1 is v32 (inside the cancelled request) and v33/v34 are known from telemetry facts only. STALE_WORLD_REJECTED rows carry no request_id. Read-only dialogue navigation is not recorded, so dialogue use is a lower bound. The victory evidence is unaffected; later analysis is limited.
- 证据：
  - `fyp/results/phase7/imp702/single-agent-adventure/real-20261205T120925Z/telemetry/8962eedf6a37bca90f58734a_g1.jsonl`
  - `fyp/results/phase7/imp702/first-real-victory-review/victory_analysis.json (final_state)`
  - `Scripts/World/session_telemetry.gd (close_session)`
  - `Scripts/World/generated_checkpoint.gd (invalidate path returns no request_id)`
- 是否阻塞 IMP-501：No.

### U-40: A rejected opening generation leaves the session with no playable content

- 来源：IMP-702 opening failure diagnosis (2026-12-05)
- 说明：The starting region has no exits and a checkpoint opens only after a committed player action. When the opening candidate is rejected (or the output is invalid) the world stays S1, the sanctuary offers no committable action, and no further checkpoint opens: in the 5 researcher-window sessions with a failed opening, checkpoint_eligible after the opening result was 0 and the researcher closed the window 6-27 s later. Automated probe runs continued only through manual checkpoints, which the window does not offer. Across the 10 real adventure openings so far (identical S1 content, capabilities, prompt 1.2, model and Validator configuration), 3 were committed and 7 were not: 3 contract violations (extra NpcRuntimeState field, two operations writing the same dialogue path, an invalid exit using __DELETE__ as a key), 4 candidates without a reachable source for the orbs a quest required (one with flags initialised false but conditioned on null, one rejected as UNKNOWN), and 1 truncation at the earlier 2,048-token output cap. No rejection was found to be wrong. The Validator behaved correctly; the gap is in the game flow. Opening failure analysis round 2 2026-12-06: 15 real openings (identical inputs): 3 committed, 1 of the 12 researcher-window openings gave a playable path. Dominant cause: 9 of the 11 rejected proposals created a required four-orb quest without reachable sources for all four orbs in the same proposal (the model's intent and dialogue plan the orbs for later checkpoints, while feasibility is checked on the candidate alone). Independent secondary defects: extra npc_id in NpcRuntimeState (4), exit format or target (2), write conflict (1), world event effects UNKNOWN (3), flag condition vs initial value (1); 7 of 11 had two or more. A zero-API counterfactual removing only npc_id still rejects 3 of 4 for their next defect; no wrong rejection was found. An opening that is committed but opens no exit also stalls (one recorded case). In the five new sessions checkpoint_eligible after the opening was 0 and the window was closed 14-42 s later.
- 证据：
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/opening_failure_diagnosis.md`
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/opening_diagnosis.json`
  - `fyp/tests/imp702/analyse_opening_failures.py`
  - `Scripts/World/checkpoint_policy.gd (eligibility needs a committed action)`
  - `fyp/docs/phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`
  - `fyp/results/phase7/imp702/g1-opening-progression/verification.rpwGSq/imp702-final/g1-opening-exhausted/g1_opening_exhausted_results.json`
  - `fyp/results/phase7/imp702/g1-opening-progression/verification.rpwGSq/imp702-final/g1-opening-e2e/g1_opening_e2e_results.json`
- 是否阻塞 IMP-501：No.

### U-41: The functional search does not model world event effects, so a triggerable event with effects makes quest feasibility UNKNOWN

- 来源：IMP-702 opening failure analysis round 2 (2026-12-06)
- 说明：functional_validation records every active, triggerable world event with effects as an unmodelled mechanism; relevant_unmodelled treats it as outcome-relevant unless every effect is heal_player or trigger_encounter. Effects such as set_flag or modify_npc_affinity therefore yield QUEST_FEASIBILITY_UNMODELLED and, under unknown_policy=reject, rejection: two recorded real openings and one counterfactual. In these three the orbs had no complete source anyway, so no playable candidate was lost, but event-based designs are rejected regardless of content, which pushes generation away from events (RD-022 neither forces nor suppresses mechanisms).
- 证据：
  - `fyp/docs/phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md`
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/round2-20261206/opening_diagnosis.json`
  - `fyp/results/phase7/imp702/opening-failure-diagnosis/round2-20261206/counterfactual_npc_id.json`
  - `backend/app/services/functional_validation.py (world_event_effects, relevant_unmodelled)`
- 是否阻塞 IMP-501：No.

## 未决研究决策

### DEC-U10: Formal experiment model, snapshot and thinking mode

- 状态：Open
- 决定：Researcher decision 2026-12-04 (IMP-602 acceptance review): do not freeze the formal model yet. DeepSeek Flash (deepseek-flash, profile deepseek_flash_dev) stays the development/test model with thinking mode disabled. Formal model, snapshot and thinking mode are chosen after IMP-701 closes the real generation loop and preliminary Pilot data exist. 2026-12-04: DeepSeek V4 Pro is prepared solely for a separate engineering integration diagnostic pending explicit authorization; formal selection remains open.
- 证据：
  - `backend/config/llm_profiles.json (purpose=development)`
  - `fyp/results/phase6/imp602/real_smoke/summary.json (model_snapshot_confirmed=false)`
  - `fyp/results/phase7/imp701/pro-integration-20261204/preflight/budget.json`
  - `fyp/results/phase7/imp701/pro-integration-20261204/round4-review/four_runs.json — independent development diagnostic executed once. Published model alias returned with fingerprint; no formal selection or immutable snapshot confirmation.`
  - `IMP-701 final acceptance 2026-12-04: formal model still not selected; IMP-801 may start with DEC-U10 open as an accepted risk.`
  - `Round-5 Pro+v1.2 session is an extra engineering diagnostic only; DEC-U10 formal model selection remains open (fyp/results/phase7/imp701/pro-v1_2-round5-20261204/preflight/preflight.json).`
  - `Round-5 Pro+v1.2 engineering diagnostic closed as NCC-IMP701-R5; DEC-U10 remains Open (fyp/results/phase7/imp701/pro-v1_2-round5-20261204/).`

## 与 IMP-601 / IMP-401 关联的 MI 条目

| MI | 设计基线状态 | 生产实现状态 | 证据 |
|---|---|---|---|
| MI-006 | Unit-tested (Task 3.10 reference engine) | Unit-tested | Production PatchProcessor rejects overlapping writes with different values across operations and runtime adjustments (REJECTED_WRITE_CONFLICT); runtime-only bundles are not no-ops; formal merge semantics tested. Python data-chain integration script passes. Godot integration not done, so not Integration-tested. |
| MI-007 | Unit-tested | Unit-tested | 22 v1.2.0 contracts migrated with identical field definitions; 22 exported schemas byte-identical to the reference; 27 historical examples and 3 migrated worlds validate against production models. |
| MI-009 | Unit-tested | Unit-tested (contract level) | ContentOperation/RuntimeAdjustment require agent_id and task_id (test_create_and_update_require_patch_and_provenance). IMP-602: the shared Validator rejects a bundle with a missing or empty agent_id/task_id at its raw input boundary as INPUT_ERROR (test_imp602_validator_structural.py::test_bundle_input_errors_are_located, provenance cases). |
| MI-010 | Unit-tested | Unit-tested | test_p1_010_real_llm_semantic_and_field_level_enums and test_p1_010_probe02_add_operation_rejects_null_new_operation ported to backend. |
| MI-013 | Unit-tested | Implemented (state_stage part only) | Candidate projection sets CANDIDATE_UNCOMMITTED and recomputes the hash (replay equals fixture 16). The read_write_overlaps part is implemented in IMP-602 (see master_issues_linked_to_imp602). |
| MI-016 | Addressed in Design | Integration-tested (Godot S2 commit hash parity with Python Shared Validator; exchange boundary; real WorldContext PASS) | Godot CanonicalHash reproduces the production hash: V01-V15 15/15 HASH_PARITY_PASS with native values and with the int64-preserving reader (Godot's built-in JSON.parse fails V11 by precision loss above 2^53; it is a non-production layer and the failure is reported as UNEXPECTED_COMPATIBILITY_FAILURE, not hidden). Boundary vectors (1639): production layers have 0 UNEXPECTED_COMPATIBILITY_FAILURE; the preserving reader gives 1629 HASH_PARITY_PASS and 10 EXPECTED_UNSUPPORTED_INPUT_REJECTION (integers beyond int64, U+0000, NaN/Infinity), exactly the cases Python's app/core/exchange.py marks unsupported; native construction is NOT_VERIFIED for the 6 int64-overflow/NUL cases; float repr cases 1583/1583 PASS. PatchProcessor rejects such candidates (CANDIDATE_NOT_GODOT_EXCHANGEABLE). Real runtime WorldSnapshot/PlayerObservation/WorldContext exports validate (PASS) and their Godot hashes equal the Python recomputation (python_export_validation_result.json). CAS precondition check_candidate_base rejects stale versions and hash mismatches (world_registry_probe_results.json). Stale-patch handling beyond the read-only CAS check (S2 commit) is not implemented. Fixture 17 is not used as a parity target (U-11). IMP-501: every probe S2 re-derives from the validator candidate and recomputes state_hash (fyp/results/phase5/imp501/*_results.json python_revalidation); final WorldContext PASS (seven_domain_integration_results.json artefacts.final_context). |
| MI-017 | Unit-tested | Unit-tested | Legal content cycles (region exits, NPC relationships) resolve via two-phase $tmp_* resolution without cycle rejection (test_temp_ids.py). |

## 与 IMP-602 关联的 MI 条目

| MI | 设计基线状态 | 生产实现状态 | 证据 |
|---|---|---|---|
| MI-001 | Unit-tested (Task 3.10 reference engine) | Unit-tested | Immutable historical entities (immutable_history_ids, event immutable_entity_refs, completed/failed quests) are protected for create (re-creation of an absent id and CREATE_ALREADY_EXISTS), update, remove and every runtime adjustment (IMMUTABLE_ENTITY_MODIFIED / IMMUTABLE_ENTITY_RUNTIME_MODIFIED); direct world_history edits and parent overwrites give IMMUTABLE_HISTORY_VIOLATION. Tests: test_imp602_rules.py::test_mi001_immutable_history_entity_via_create_and_runtime_adjustment, test_history_direct_edit_and_parent_overwrite, test_history_referenced_entity_is_immutable_but_may_be_referenced, test_completed_quest_definition_is_immutable. No Godot integration, so not Integration-tested. |
| MI-002 | Unit-tested (Task 3.10 reference engine) | Unit-tested | S1 invariants are checked on the final candidate, so leaf paths, parent-object overwrites and remove+create cannot revive dead NPCs, un-defeat encounters, reverse quest outcomes/objectives, override committed world flags or player state. Tests: test_imp602_rules.py::test_dead_npc_and_defeated_encounter_cannot_be_reversed, test_mi002_revival_via_parent_object_or_recreate_is_blocked, test_quest_outcome_and_objectives_cannot_be_reversed, test_player_committed_outcomes_protected, test_world_flag_rules. |
| MI-005 | Unit-tested (Task 3.10 reference engine) | Unit-tested (symbolic model) | Functional validation runs an exhaustive lock/key/gold/flag state-space BFS with joint required-goal feasibility, NPC alive/reachable checks and UNKNOWN_INCONCLUSIVE on budget exhaustion; unsupported predicates/effects are UNMODELLED, never PROVEN_INFEASIBLE. It proves symbolic reachability only, not full gameplay playability. Tests: test_imp602_functional.py (20 tests, 12 counterexamples); demos b5 (deadlock BLOCKING), b6 (alternative path valid), b7 (budget UNKNOWN). |
| MI-013 | Unit-tested | Unit-tested | state_stage part done in IMP-601 (CANDIDATE_UNCOMMITTED before hashing). IMP-602 reports read_write_overlaps once per (entity, reader, writer, field) and merges same-root-cause conflicts with merged_diagnostics kept in conflict_traces. Tests: test_imp602_validation_report.py::test_read_write_overlaps_reported_once, test_same_root_cause_is_not_double_counted_but_evidence_kept. |

## 与 IMP-501 关联的 MI 条目

| MI | 设计基线状态 | 生产实现状态 | 证据 |
|---|---|---|---|
| MI-001 | Unit-tested (Task 3.10 reference engine) | Unit-tested (field-level refinement in IMP-501; fairness check still Open as U-19) | Immutable historical entities keep create/remove blocked; mutable content/runtime fields listed in HISTORY_MUTABLE_* may change. Tests: test_imp501_rules.py + existing test_imp602_rules.py MI-001 cases. |
| MI-026 | Not Verified (Task 3.10) | Integration-tested | AtomicPatchApplier six-stage commit with registry backup, node staging, and rollback on injected faults (applier_core A30/A31 PASS). Godot scene-tree publish is all-or-nothing relative to the S2 freeze; Python deepcopy is not used as the commit proof. |
