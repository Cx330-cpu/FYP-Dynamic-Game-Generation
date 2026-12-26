# IMP-1001 — Experiment Runner (E0-E3), Strict GT Isolator, Metrics & Dataset Audit

- **Phase**: Phase 10
- **Current Implementation Status**: `PENDING_PREREQUISITES` (FYP repo not inspected in sandbox; verify actual repo first)
- **Prerequisites**: IMP-701, IMP-802, IMP-902
- **Unblocks**: IMP-1002
- **Parallelizable**: `False`
- **Related Master Issues**: MI-012, MI-020, MI-021, MI-022, MI-023
- **Required Acceptance Tests**: AT-CON-002, AT-DEP-001, AT-ISO-001, AT-LLM-001, AT-MET-001

## 1. Objective
Integrate migrated 18 scenarios, human-reviewed GT, corrected F1/CVOPR/EVCPR, E1 (RQ2 off) & E2-A/E2-B runners, and cost accounting.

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
