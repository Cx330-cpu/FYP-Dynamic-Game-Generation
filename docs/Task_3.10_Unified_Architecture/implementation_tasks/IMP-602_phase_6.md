# IMP-602 — Shared Deterministic & Functional Validator (Layer A) + ModelClient/Budget

- **Phase**: Phase 6
- **Current Implementation Status**: `PENDING_PREREQUISITES` (FYP repo not inspected in sandbox; verify actual repo first)
- **Prerequisites**: IMP-601
- **Unblocks**: IMP-701, IMP-801, IMP-901
- **Parallelizable**: `True`
- **Related Master Issues**: MI-001, MI-002, MI-005, MI-013
- **Required Acceptance Tests**: AT-DEP-001, AT-PAT-001, AT-PAT-002, AT-REP-002

## 1. Objective
Implement Layer A validator closing P0-001, P0-002, P0-005, P1-002, P1-005, P2-002 plus unified ModelClient and ExecutionBudget.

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
