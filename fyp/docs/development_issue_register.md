# 开发问题清单（Development Issue Register）

> 本文件由 `backend/scripts/render_issue_register.py` 根据 `development_issue_register.json` 自动生成，请勿手工编辑。
> 权威数据源为 JSON 文件。

- 更新任务：IMP-601 (final supplementary revision)
- 更新日期：2026-12-03
- 仓库基线：`development` @ `b7e745e`
- 状态词汇：Open, Addressed in Design, Implemented, Unit-tested, Integration-tested, Closed, Not Verified

Single authoritative development issue register. The Task 3.10 master_issue_register.json is the frozen design baseline and is not modified; this register appends the U-series issues and records implementation evidence for the MI items. Task reports (for example fyp/docs/phase6/IMP-601_Implementation_Report.md) reference this file and do not keep their own issue lists. No issue is Closed.

## U 系列问题

| ID | 优先级 | 问题 | 主任务 | 状态 | 当前进展 |
|---|---|---|---|---|---|
| U-01 | P0 | Candidate world lacks full domain-model validation after patch application (reference apply_bundle_to_candidate returned an unvalidated dict). | IMP-602 | Open | Implemented + Unit-tested at the PatchProcessor output boundary, including a type-aware normalisation check of the candidate |
| U-02 | P0 | Scheduler accepts AgentOutput without the declared produced_outputs. | IMP-801 | Open | Not in scope; scheduler not migrated. |
| U-03 | P0 | Scheduler does not check out.task_id, out.agent_id or write_set permissions. | IMP-801 | Open | Not in scope; scheduler not migrated. |
| U-04 | P0 | ADD_OPERATION with an existing op_id overwrites protected operations. | IMP-901 | Open | Not in scope; repair engine not migrated. Related guard only: PatchProcessor rejects duplicate op_id/adjustment_id inside one bundle (DUPLICATE_OPERATION_ID). |
| U-05 | P1 | Required task changed to optional to evade the intent-preservation gate. | IMP-901 | Open | Not in scope. |
| U-06 | P1 | 10/10 migrated RQ2 scenarios have an original_task_plan that does not validate as TaskPlan. | IMP-1001 | Open | Not in scope; datasets not migrated into backend. |
| U-07 | P1 | Wave scheduling is a sequential for-loop, not real concurrency. | IMP-801 | Open | Not in scope. |
| U-08 | P2 | Machine-specific absolute paths (/Users/...) in migration and traceability scripts. | IMP-601 | Open | Implemented + Unit-tested for the production backend scope |
| U-09 | P1 (to be confirmed with evidence) | Godot regression test fixtures are incompatible with the current Chinese-localised resources. | Before Godot regression testing | Not Verified | Not in scope; no Godot files touched. |
| U-10 | P1 (to be confirmed with evidence) | Experiment run state may contaminate other runs. | IMP-401 / IMP-1001 | Open | Not in scope. PatchProcessor itself is a pure function with no shared state (inputs never mutated, tested), which IMP-401/IMP-1001 can rely on. |
| U-11 | P1 | Expected S2 Fixture Hash Mismatch | IMP-401 | Open | Recorded only. The historical fixture is not modified and no backend test or hash vector uses its state_hash as an expected value. |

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
- 剩余：IMP-401 must not use the recorded fixture-17 state_hash as the expected S2 hash for Godot parity. Resolve by producing a new, separately named expected-S2 artefact from a real Godot commit (or an explicitly versioned regenerated fixture), keeping the historical file unchanged.

## 与 IMP-601 关联的 MI 条目

| MI | 设计基线状态 | 生产实现状态 | 证据 |
|---|---|---|---|
| MI-006 | Unit-tested (Task 3.10 reference engine) | Unit-tested | Production PatchProcessor rejects overlapping writes with different values across operations and runtime adjustments (REJECTED_WRITE_CONFLICT); runtime-only bundles are not no-ops; formal merge semantics tested. Python data-chain integration script passes. Godot integration not done, so not Integration-tested. |
| MI-007 | Unit-tested | Unit-tested | 22 v1.2.0 contracts migrated with identical field definitions; 22 exported schemas byte-identical to the reference; 27 historical examples and 3 migrated worlds validate against production models. |
| MI-009 | Unit-tested | Unit-tested (contract level) | ContentOperation/RuntimeAdjustment require agent_id and task_id (test_create_and_update_require_patch_and_provenance). Validator-side enforcement remains IMP-602. |
| MI-010 | Unit-tested | Unit-tested | test_p1_010_real_llm_semantic_and_field_level_enums and test_p1_010_probe02_add_operation_rejects_null_new_operation ported to backend. |
| MI-013 | Unit-tested | Implemented (state_stage part only) | Candidate projection sets CANDIDATE_UNCOMMITTED and recomputes the hash (replay equals fixture 16). The read_write_overlaps part belongs to the IMP-602 Validator. |
| MI-016 | Addressed in Design | Addressed in Design (Python side Unit-tested) | 15 cross-language hash vectors recomputed in Python. Godot parity, WorldContext export and stale-patch handling in Godot are IMP-401 and are NOT VERIFIED. The fixture-17 expected S2 hash is inconsistent (U-11) and must not be used as a parity target. |
| MI-017 | Unit-tested | Unit-tested | Legal content cycles (region exits, NPC relationships) resolve via two-phase $tmp_* resolution without cycle rejection (test_temp_ids.py). |
