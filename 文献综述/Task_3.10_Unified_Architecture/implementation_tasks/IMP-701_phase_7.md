# IMP-701 — Single-Agent Baseline (G1) & Thin Vertical Slice E2E Smoke Test

- **Phase**: Phase 7
- **Current Implementation Status**: `PENDING_PREREQUISITES` (FYP repo not inspected in sandbox; verify actual repo first)
- **Prerequisites**: IMP-501, IMP-602
- **Unblocks**: IMP-1001
- **Parallelizable**: `False`
- **Related Master Issues**: General Phase Delivery
- **Required Acceptance Tests**: See 12_acceptance_test_specification.md

## 1. Objective
Implement fair G1 Single-Agent Baseline on shared infrastructure and verify end-to-end Godot->Python->Godot vertical slice.

## 2. Files or Modules to Inspect
- `To Be Located in Repository` (run `IMP-400` first; do not assume raw Arcane Quest structure).
- Reference Contracts: `Task_3.10_Unified_Architecture/contracts/models/*.py` (v1.2.0).

## 3. Required Changes & Contracts to Follow
- Strictly follow Unified Contract `v1.2.0` (`18_system_design_specification.md` and `04_unified_data_contracts.md`).
- Reuse existing FYP repository code wherever compatible; do not duplicate `WorldRegistry`, `Validator`, or `PatchProcessor`.

## 4. Constraints & Explicit Non-Goals
- Do NOT alter confirmed RQ1/RQ2 research design or weaken acceptance tests to close issues.
- Do NOT introduce external graph databases, vector RAG databases, or runtime GDScript code generation.

## 5. Acceptance Criteria & Deliverables
- Code changes committed on a clean feature branch with modified file manifest.
- All linked automated tests executed and passing with captured logs.
- Updated `master_issue_register.json` statuses (`Implemented` / `Unit-tested` / `Integration-tested` / `Closed`) and honest list of any unverified items.
