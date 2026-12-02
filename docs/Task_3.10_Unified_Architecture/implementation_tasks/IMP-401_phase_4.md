# IMP-401 — Godot Core WorldRegistry, StateExporter & Canonical Hash

- **Phase**: Phase 4
- **Current Implementation Status**: `PENDING_REPO_INSPECTION` (FYP repo not inspected in sandbox; verify actual repo first)
- **Prerequisites**: IMP-400
- **Unblocks**: IMP-501
- **Parallelizable**: `True`
- **Related Master Issues**: MI-016
- **Required Acceptance Tests**: AT-CON-002, AT-GOD-001

## 1. Objective
Implement Godot WorldRegistry for 7 domains, S0/S1 export, and cross-language hash test vectors.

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
