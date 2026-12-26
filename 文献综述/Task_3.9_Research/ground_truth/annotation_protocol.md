# Ground Truth Annotation & Human Review Protocol (Task 3.9)

## 1. Provenance & Status Labelling
All initial annotations in `ground_truth/rq1/` and `ground_truth/rq2/` were drafted with LLM assistance and are explicitly tagged:
`source: "LLM-assisted Draft Annotation — Requires Human Review"`, `reviewer_status: "UNREVIEWED"`.
They **MUST NOT** be reported as human-verified ground truth until audited by the researcher.

## 2. Seven-Step Human Review Procedure
1. **Check World Facts**: Verify S0/S1 entity definitions, inventory, gold, NPC alive flags, and world history.
2. **Check Player Action Legality**: Confirm the action matches `engine_capabilities` and S0→S1 deltas are consistent.
3. **Check Impact / Conflict Labels**:
   - RQ1: Distinguish `must_inspect_entities`, `objectively_invalidated_entities`, `must_modify_entities`, `optionally_modifiable_entities`, and `protected_existing_entities`.
   - RQ2: Verify every `confirmed_conflicts` entry is backed by concrete evidence in `conflicting_content_update`.
4. **Check Evaluation Constraints**: Ensure functional playability and anti-evasion constraints are testable.
5. **Check Multiple Valid Solutions**: Document `allowed_repair_alternatives` and per-alternative denominator exemptions (preventing valid alternatives from being penalized in CVOPR/EVCPR).
6. **Record Disagreements & Uncertainty**: Populate `uncertainty` (`low|medium|high`) and `disagreement` fields honestly.
7. **Freeze Reviewed Version**: Update `annotation_status` to `HUMAN_VERIFIED`, bump `annotation_version`, and record reviewer metadata. If only a single human annotator is available in the FYP, report single-rater limitations transparently—never fabricate a second rater or Cohen's κ.

## 3. Physical Isolation Rule
No script building LLM inputs may read any file under `ground_truth/`. Verified automatically by `scripts/verify_ground_truth_isolation.py`.
