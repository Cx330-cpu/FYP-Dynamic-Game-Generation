# 开发问题清单（Development Issue Register）

> 本文件由 `backend/scripts/render_issue_register.py` 根据 `development_issue_register.json` 自动生成，请勿手工编辑。
> 权威数据源为 JSON 文件。

- 更新任务：IMP-501 (Dynamic Content Runtime & Atomic Patch Application)
- 更新日期：2026-12-04
- 仓库基线：`development` @ `81d185a`
- 状态词汇：Open, Addressed in Design, Implemented, Unit-tested, Integration-tested, Closed, Not Verified

Single authoritative development issue register. The Task 3.10 master_issue_register.json is the frozen design baseline and is not modified; this register appends the U-series issues and records implementation evidence for the MI items. Task reports (fyp/docs/phase6/IMP-601_Implementation_Report.md, fyp/docs/phase4/IMP-401_Implementation_Report.md, fyp/docs/phase6/IMP-602_Implementation_Report.md, fyp/docs/phase5/IMP-501_Implementation_Report.md) reference this file and do not keep their own issue lists. Closed: U-12 (IMP-401 round 2, contract v1.2.1), U-13 (IMP-501 real EngineCapabilities + AtomicPatchApplier), U-11 (IMP-501 real Godot S2 commit with recomputable hash; fixture 17 file unchanged as historical evidence). U-10 stays Integration-tested until IMP-1001. U-01 stays Unit-tested. U-14..U-18 stay Open (outside IMP-501). U-19 stays Open after field-level refinement pending fairness check before IMP-701/IMP-801. Open researcher decisions are listed under open_decisions (DEC-U10 stays open).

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
- 剩余：Define how metrics treat valid no-op results.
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
- 剩余：Fairness/over-rejection check against real generation logs before formal Single-Agent (IMP-701) and RQ1 (IMP-801/802) experiments. Status stays Open until that check.
- 研究人员决定：Researcher decision 2026-12-04 (IMP-602 acceptance review): freezing the whole runtime record of every entity with history is NOT accepted as the final research rule. Irreversible historical facts and real player outcomes are protected; legal runtime changes allowed by game rules must remain possible. Because no complete dynamic-content runtime exists yet: U-19 stays Open; the conservative rule stays in place for now; field-level protection is refined in IMP-501 from the real implementation; before the formal Single-Agent (IMP-701) and RQ1 (IMP-801/802) experiments, check whether the rule blocks legal generation or architecture fairness. IMP-602 does not pre-design NPC/Quest/World Event state-transition rules.
- 影响范围：Legal narrative changes to entities referenced by history (e.g. an NPC named in an event later moving or changing affinity) are rejected, which may suppress legitimate generation equally for every architecture.
- 后续任务：IMP-501 defines which runtime fields are irreversible from the real applier; the Validator rule is then narrowed with tests; re-check against generation logs before IMP-701/IMP-801 formal runs.
- 是否阻塞 IMP-501：No - IMP-501 is where the refinement happens; the conservative rule only over-rejects, it never admits an illegal change.

## 未决研究决策

### DEC-U10: Formal experiment model, snapshot and thinking mode

- 状态：Open
- 决定：Researcher decision 2026-12-04 (IMP-602 acceptance review): do not freeze the formal model yet. DeepSeek Flash (deepseek-flash, profile deepseek_flash_dev) stays the development/test model with thinking mode disabled. Formal model, snapshot and thinking mode are chosen after IMP-701 closes the real generation loop and preliminary Pilot data exist.
- 证据：
  - `backend/config/llm_profiles.json (purpose=development)`
  - `fyp/results/phase6/imp602/real_smoke/summary.json (model_snapshot_confirmed=false)`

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
