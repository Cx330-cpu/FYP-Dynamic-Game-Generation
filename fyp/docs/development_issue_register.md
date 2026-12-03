# 开发问题清单（Development Issue Register）

> 本文件由 `backend/scripts/render_issue_register.py` 根据 `development_issue_register.json` 自动生成，请勿手工编辑。
> 权威数据源为 JSON 文件。

- 更新任务：IMP-401 (WorldRegistry, observation, export and cross-language hash; round 2: contract v1.2.1, exchange boundary, supplementary checks)
- 更新日期：2026-12-03
- 仓库基线：`development` @ `720c252`
- 状态词汇：Open, Addressed in Design, Implemented, Unit-tested, Integration-tested, Closed, Not Verified

Single authoritative development issue register. The Task 3.10 master_issue_register.json is the frozen design baseline and is not modified; this register appends the U-series issues and records implementation evidence for the MI items. Task reports (fyp/docs/phase6/IMP-601_Implementation_Report.md, fyp/docs/phase4/IMP-401_Implementation_Report.md) reference this file and do not keep their own issue lists. Only U-12 is Closed (IMP-401 round 2, researcher-authorised contract v1.2.1); U-01..U-11 and every MI item stay open at their recorded status.

## U 系列问题

| ID | 优先级 | 问题 | 主任务 | 状态 | 当前进展 |
|---|---|---|---|---|---|
| U-01 | P0 | Candidate world lacks full domain-model validation after patch application (reference apply_bundle_to_candidate returned an unvalidated dict). | IMP-602 | Open | IMP-601: Implemented + Unit-tested at the PatchProcessor output boundary, including a type-aware normalisation check of the candidate |
| U-02 | P0 | Scheduler accepts AgentOutput without the declared produced_outputs. | IMP-801 | Open | IMP-601: Not in scope; scheduler not migrated. |
| U-03 | P0 | Scheduler does not check out.task_id, out.agent_id or write_set permissions. | IMP-801 | Open | IMP-601: Not in scope; scheduler not migrated. |
| U-04 | P0 | ADD_OPERATION with an existing op_id overwrites protected operations. | IMP-901 | Open | IMP-601: Not in scope; repair engine not migrated. Related guard only: PatchProcessor rejects duplicate op_id/adjustment_id inside one bundle (DUPLICATE_OPERATION_ID). |
| U-05 | P1 | Required task changed to optional to evade the intent-preservation gate. | IMP-901 | Open | IMP-601: Not in scope. |
| U-06 | P1 | 10/10 migrated RQ2 scenarios have an original_task_plan that does not validate as TaskPlan. | IMP-1001 | Open | IMP-601: Not in scope; datasets not migrated into backend. |
| U-07 | P1 | Wave scheduling is a sequential for-loop, not real concurrency. | IMP-801 | Open | IMP-601: Not in scope. |
| U-08 | P2 | Machine-specific absolute paths (/Users/...) in migration and traceability scripts. | IMP-601 | Open | IMP-601: Implemented + Unit-tested for the production backend scope |
| U-09 | P1 (to be confirmed with evidence) | Godot regression test fixtures are incompatible with the current Chinese-localised resources. | Before Godot regression testing | Integration-tested | IMP-601: Not in scope; no Godot files touched.; IMP-401: Root cause reproduced and fixed in the regression harness; the full Godot regression now runs on the current tree (56 PASS, 4 FAIL, 0 ERROR) instead of 50 ERROR |
| U-10 | P1 (to be confirmed with evidence) | Experiment run state may contaminate other runs. | IMP-401 / IMP-1001 | Integration-tested | IMP-601: Not in scope. PatchProcessor itself is a pure function with no shared state (inputs never mutated, tested), which IMP-401/IMP-1001 can rely on.; IMP-401: Godot side implemented and runtime-verified: Globals.reset_inventory_for_experiment and WorldRegistry.experiment_reset (logical clock, generation counter); Run A/Reset/Run B and repeated resets give identical hashes |
| U-11 | P1 | Expected S2 Fixture Hash Mismatch | IMP-401 | Open | IMP-601: Recorded only. The historical fixture is not modified and no backend test or hash vector uses its state_hash as an expected value.; IMP-401: Rechecked in Python and Godot (rounds 1 and 2): both produce the same canonical text and the hash sha256:62bd8081...; the recorded value is still not reproduced. Remains Open until a real S2 commit flow exists. |
| U-12 | P1 | EngineCapabilities requires non-empty lists the Godot runtime cannot truthfully provide | IMP-401 round 2 (contract v1.2.1, researcher-authorised) | Closed | IMP-401: Round 1: recorded, real WorldContext PARTIAL with exactly four too_short errors. Round 2: production contract v1.2.1 removes min_length=1 from the four fields only (still required, List[str], non-null); the real Godot WorldContext with the real EngineCapabilities validates PASS on Python 3.13 and 3.14. |

### U-01: Candidate world lacks full domain-model validation after patch application (reference apply_bundle_to_candidate returned an unvalidated dict).

- 来源：IMP-400_Repository_Audit/08_implementation_gap_analysis.md
- 证据：
  - `backend/app/services/patch_processor.py::_validate_candidate runs WorldSnapshot.model_validate on every projected candidate; failures return REJECTED_CANDIDATE_INVALID with candidate_world=None`
  - `backend/app/services/patch_processor.py::_normalization_issue + backend/app/core/json_compare.py::json_type_aware_diff reject candidates whose values Pydantic would coerce (CANDIDATE_NORMALIZATION_CHANGED)`
  - `backend/tests/test_patch_processor.py::test_structurally_invalid_candidate_is_not_success (width=-123, unknown_property, wrong entity type, missing required field, bad region_type, bad status enum)`
  - `backend/tests/test_runtime_adjustments.py::test_type_incompatible_values_rejected_by_candidate_validation`
  - `backend/tests/test_normalization.py::test_candidate_normalisation_rejected (string->int, int->bool, bool->int, whitespace)`
- 剩余：Full Layer A Validator integration and acceptance in IMP-602. The boundary does not replace semantic or cross-domain validation.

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
- 剩余：IMP-401 does not use the recorded fixture-17 state_hash as an expected value. The separately named recomputed artefact is a SYNTHETIC_FIXTURE; acceptance requires a real Godot S2 commit (AtomicPatchApplier, out of IMP-401 scope). Fixtures 16 and 17 are unchanged. Contract v1.2.1 does not affect this: contract_version/schema_version are outside the hash basis.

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

## 与 IMP-601 / IMP-401 关联的 MI 条目

| MI | 设计基线状态 | 生产实现状态 | 证据 |
|---|---|---|---|
| MI-006 | Unit-tested (Task 3.10 reference engine) | Unit-tested | Production PatchProcessor rejects overlapping writes with different values across operations and runtime adjustments (REJECTED_WRITE_CONFLICT); runtime-only bundles are not no-ops; formal merge semantics tested. Python data-chain integration script passes. Godot integration not done, so not Integration-tested. |
| MI-007 | Unit-tested | Unit-tested | 22 v1.2.0 contracts migrated with identical field definitions; 22 exported schemas byte-identical to the reference; 27 historical examples and 3 migrated worlds validate against production models. |
| MI-009 | Unit-tested | Unit-tested (contract level) | ContentOperation/RuntimeAdjustment require agent_id and task_id (test_create_and_update_require_patch_and_provenance). Validator-side enforcement remains IMP-602. |
| MI-010 | Unit-tested | Unit-tested | test_p1_010_real_llm_semantic_and_field_level_enums and test_p1_010_probe02_add_operation_rejects_null_new_operation ported to backend. |
| MI-013 | Unit-tested | Implemented (state_stage part only) | Candidate projection sets CANDIDATE_UNCOMMITTED and recomputes the hash (replay equals fixture 16). The read_write_overlaps part belongs to the IMP-602 Validator. |
| MI-016 | Addressed in Design | Integration-tested (Godot hash parity, exchange boundary and export; real WorldContext PASS under v1.2.1) | Godot CanonicalHash reproduces the production hash: V01-V15 15/15 HASH_PARITY_PASS with native values and with the int64-preserving reader (Godot's built-in JSON.parse fails V11 by precision loss above 2^53; it is a non-production layer and the failure is reported as UNEXPECTED_COMPATIBILITY_FAILURE, not hidden). Boundary vectors (1639): production layers have 0 UNEXPECTED_COMPATIBILITY_FAILURE; the preserving reader gives 1629 HASH_PARITY_PASS and 10 EXPECTED_UNSUPPORTED_INPUT_REJECTION (integers beyond int64, U+0000, NaN/Infinity), exactly the cases Python's app/core/exchange.py marks unsupported; native construction is NOT_VERIFIED for the 6 int64-overflow/NUL cases; float repr cases 1583/1583 PASS. PatchProcessor rejects such candidates (CANDIDATE_NOT_GODOT_EXCHANGEABLE). Real runtime WorldSnapshot/PlayerObservation/WorldContext exports validate (PASS) and their Godot hashes equal the Python recomputation (python_export_validation_result.json). CAS precondition check_candidate_base rejects stale versions and hash mismatches (world_registry_probe_results.json). Stale-patch handling beyond the read-only CAS check (S2 commit) is not implemented. Fixture 17 is not used as a parity target (U-11). |
| MI-017 | Unit-tested | Unit-tested | Legal content cycles (region exits, NPC relationships) resolve via two-phase $tmp_* resolution without cycle rejection (test_temp_ids.py). |
