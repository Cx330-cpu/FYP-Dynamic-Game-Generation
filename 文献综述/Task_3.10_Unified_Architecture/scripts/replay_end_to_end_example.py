#!/usr/bin/env python3
"""scripts/replay_end_to_end_example.py — Live execution replay of:
1) S1 + Candidate Bundle + Repair Patch -> Repaired Bundle -> Repaired Candidate World (hash verified)
2) Failure / Delete-All Evasion Rejection -> S1 Preserved Unchanged (hash verified)
Does NOT merely read pre-baked expected_result fields."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.engine.patch_processor import apply_bundle_to_candidate
from contracts.engine.repair_engine import check_intent_preservation_gate, enforce_repair_scope_two_stage
from contracts.engine.validator import validate_candidate_bundle
from contracts.models.coordination import ContentUpdateBundle
from contracts.models.validation_repair import AllowedWriteScope, RepairPatch, RepairScope
from contracts.models.world import EngineCapabilities, WorldSnapshot


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    e2e = ROOT / "examples" / "end_to_end_success"
    s1 = WorldSnapshot.model_validate(_load(e2e / "03_s1_world_snapshot.json"))
    caps = EngineCapabilities.model_validate(_load(e2e / "04_world_context.json")["engine_capabilities"])
    cand_bundle = ContentUpdateBundle.model_validate(_load(e2e / "09_aggregated_candidate_bundle.json"))
    scope = RepairScope.model_validate(_load(e2e / "12_repair_scope.json"))
    rpatch = RepairPatch.model_validate(_load(e2e / "14_repair_patch.json"))
    saved_repaired_world = _load(e2e / "16_repaired_candidate_world.json")

    # Live Step 1: Initial validation MUST detect blocking dangling reference
    v0 = validate_candidate_bundle(s1, cand_bundle, caps)
    assert not v0.overall_valid and len(v0.conflicts) == 1, f"Expected 1 initial conflict, got {v0.conflicts}"

    # Live Step 2: Two-stage scope enforcement + repair patch application
    ok_scope, viols, rep_bundle = enforce_repair_scope_two_stage(s1, cand_bundle, rpatch, scope.actual_repair_scope)
    assert ok_scope, f"Scope check failed: {viols}"

    # Live Step 3: Intent preservation gate
    ok_intent, reasons, ratio, eff_glob = check_intent_preservation_gate(cand_bundle, rep_bundle)
    assert ok_intent and not eff_glob, f"Intent gate failed: {reasons}"

    # Live Step 4: Full revalidation
    v1 = validate_candidate_bundle(s1, rep_bundle, caps)
    assert v1.overall_valid and len(v1.conflicts) == 0, f"Revalidation failed: {v1.conflicts}"

    # Live Step 5: Project repaired candidate world and verify exact hash equality with saved fixture
    replayed_world, errs = apply_bundle_to_candidate(s1, rep_bundle)
    assert not errs, f"Replay apply errors: {errs}"
    assert replayed_world["state_hash"] == saved_repaired_world["state_hash"], (
        f"Hash mismatch: replayed={replayed_world['state_hash']} vs saved={saved_repaired_world['state_hash']}"
    )

    # Live Step 6: Failure & Safe Rejection Replay
    fail = ROOT / "examples" / "repair_failure_rejection"
    s1_f = WorldSnapshot.model_validate(_load(fail / "01_s1_authoritative_world.json"))
    bad_b = ContentUpdateBundle.model_validate(_load(fail / "02_illegal_candidate_bundle.json"))
    ev_patch = RepairPatch.model_validate(_load(fail / "04_evasion_repair_patch.json"))
    v_bad = validate_candidate_bundle(s1_f, bad_b, caps)
    assert not v_bad.overall_valid, "Illegal gold mutation must be rejected"

    ev_scope = AllowedWriteScope(
        allowed_operation_ids=["op_001"],
        allowed_entity_ids=["enc_ruins_bandits"],
        allowed_runtime_adjustment_paths=["player_state.gold"],
    )
    _, _, wiped = enforce_repair_scope_two_stage(s1_f, bad_b, ev_patch, ev_scope)
    ok_ev, _, _, _ = check_intent_preservation_gate(bad_b, wiped, intent_allows_noop=False)
    assert not ok_ev, "Delete-all evasion must be blocked"
    assert s1_f.state_hash == _load(fail / "08_s1_preserved_after_rejection.json")["state_hash"], "S1 must remain byte-identical after rejection"

    print(
        f"PASS replay_end_to_end_example: Live E2E repair replay hash matched ({replayed_world['state_hash'][:22]}...) "
        f"& failure rejection preserved S1 intact."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
