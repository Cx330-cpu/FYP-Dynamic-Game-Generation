# IMP-901 — RQ2 Layer B Semantic Critic & Two-Stage Scope Enforcement + Intent Gate

- **Phase**: Phase 9
- **Current Implementation Status**: `PENDING_PREREQUISITES` (FYP repo not inspected in sandbox; verify actual repo first)
- **Prerequisites**: IMP-602, IMP-802
- **Unblocks**: IMP-902
- **Parallelizable**: `False`
- **Related Master Issues**: MI-003, MI-004, MI-011, MI-015
- **Required Acceptance Tests**: AT-LLM-001, AT-REP-001

## 1. Objective
Implement real-LLM Layer B Critic (verbatim evidence check, epistemic separation), Pre/Post-Diff ScopeEnforcer (P0-003), and IntentGate (P0-004, P1-003).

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
