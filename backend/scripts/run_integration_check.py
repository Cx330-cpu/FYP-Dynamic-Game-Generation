#!/usr/bin/env python3
"""
Minimal Python data-chain verification for IMP-601 (no Godot, no LLM).

Success chain: S1 + ContentUpdateBundle -> input validation -> base revision/hash CAS ->
$tmp_* resolution -> content patch + runtime adjustments -> isolated candidate ->
full WorldSnapshot validation -> candidate hash -> S1 unchanged.
Failure chains: stale revision, and a protected-path write caught by the built-in
protection without caller-supplied paths; both must yield no candidate and leave S1 unchanged.

    python backend/scripts/run_integration_check.py [--fixtures DIR]
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from app.contracts import ContentUpdateBundle, StateStage, WorldContext, WorldSnapshot
from app.core.hashing import compute_world_state_hash, verify_world_state_hash
from app.services.patch_processor import PatchStatus, process_bundle

DEFAULT_FIXTURES = _bootstrap.BACKEND_ROOT / "tests" / "fixtures"


def _load(fixtures: Path, name: str) -> dict:
    return json.loads((fixtures / name).read_text(encoding="utf-8"))


def run_checks(fixtures: Path = DEFAULT_FIXTURES) -> list:
    steps = []

    def step(name: str, ok: bool, detail: str = "") -> None:
        steps.append({"step": name, "ok": bool(ok), "detail": detail})

    s1_raw = _load(fixtures, "s1_world_snapshot.json")
    bundle_raw = _load(fixtures, "repaired_content_update_bundle.json")
    ctx = WorldContext.model_validate(_load(fixtures, "world_context.json"))
    s1_pristine = copy.deepcopy(s1_raw)

    s1 = WorldSnapshot.model_validate(s1_raw)
    bundle = ContentUpdateBundle.model_validate(bundle_raw)
    step("01 load S1 WorldSnapshot", s1.state_stage == StateStage.S1_POST_PLAYER_ACTION, f"world_version={s1.world_version}")
    step("02 load ContentUpdateBundle", True, f"{len(bundle.operations)} ops, {len(bundle.runtime_adjustments)} runtime adjustments")
    step("03 pydantic input validation", verify_world_state_hash(s1_raw), "S1 state_hash recomputes")
    step("04 base revision matches", bundle.base_world_version == s1.world_version, f"{bundle.base_world_version}")
    step("05 base hash matches", bundle.base_state_hash == s1.state_hash, bundle.base_state_hash)

    result = process_bundle(s1_raw, bundle_raw, protected_paths=ctx.engine_capabilities.immutable_paths)
    step("06 temp IDs resolved", result.temp_id_map == {"$tmp_quest_smuggler_trail": "quest_smuggler_trail"}, json.dumps(result.temp_id_map))
    step("07 content patch applied", result.applied_operation_ids == ["op_001", "op_002", "op_003"], ",".join(result.applied_operation_ids))
    step("08 runtime adjustments applied", result.applied_adjustment_ids == ["adj_001"], ",".join(result.applied_adjustment_ids))
    step("09 isolated candidate produced", result.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID, result.status.value)
    cand = result.candidate_world
    cand_dict = cand.model_dump(mode="json", exclude_unset=True) if cand else {}
    step("10 candidate passes full WorldSnapshot validation",
         cand is not None and WorldSnapshot.model_validate(cand_dict).state_stage == StateStage.CANDIDATE_UNCOMMITTED,
         "state_stage=CANDIDATE_UNCOMMITTED")
    expected = _load(fixtures, "expected_candidate_world.json")
    step("11 candidate hash computed",
         cand is not None and compute_world_state_hash(cand_dict) == result.candidate_state_hash == expected["state_hash"],
         f"{result.candidate_state_hash} (equals Task 3.10 fixture 16)")
    step("12 S1 unchanged", s1_raw == s1_pristine and s1.model_dump(mode="json", exclude_unset=True) == s1_pristine, s1.state_hash)

    stale = dict(bundle_raw, base_world_version=s1_raw["world_version"] - 1)
    r = process_bundle(s1_raw, stale)
    step("F1 stale bundle rejected", r.status == PatchStatus.REJECTED_STALE_WORLD and r.candidate_world is None, ",".join(r.error_codes()))

    fail_s1 = _load(fixtures, "failure_s1_world_snapshot.json")
    fail_pristine = copy.deepcopy(fail_s1)
    r = process_bundle(fail_s1, _load(fixtures, "failure_illegal_bundle.json"))
    step("F2 protected-path bundle rejected (built-in protection, no protected_paths passed)",
         r.status == PatchStatus.REJECTED_PATCH_ERROR and r.candidate_world is None, ",".join(r.error_codes()))
    step("F3 S1 unchanged after failures", s1_raw == s1_pristine and fail_s1 == fail_pristine, "")
    return steps


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    args = parser.parse_args(argv)
    steps = run_checks(args.fixtures)
    for s in steps:
        print(f"[{'PASS' if s['ok'] else 'FAIL'}] {s['step']}" + (f" - {s['detail']}" if s["detail"] else ""))
    failed = [s for s in steps if not s["ok"]]
    print(f"{len(steps) - len(failed)}/{len(steps)} integration steps passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
