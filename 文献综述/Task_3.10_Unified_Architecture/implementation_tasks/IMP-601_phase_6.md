# IMP-601 — Python Unified v1.2 Contracts, PatchProcessor & Canonical Hash Service

- **Phase**: Phase 6
- **Current Implementation Status**: `READY_TO_START` (FYP repo not inspected in sandbox; verify actual repo first)
- **Prerequisites**: IMP-400
- **Unblocks**: IMP-501, IMP-602, IMP-701
- **Parallelizable**: `True`
- **Related Master Issues**: MI-006, MI-007, MI-009, MI-010, MI-017
- **Required Acceptance Tests**: AT-CON-001, AT-CON-002, AT-DEP-001, AT-PAT-001, AT-PAT-002

## 1. Objective
Port contracts/models/*.py (v1.2.0), JSON Schema export, two-phase $tmp_* resolution, recursive merge, and FastAPI endpoints.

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
