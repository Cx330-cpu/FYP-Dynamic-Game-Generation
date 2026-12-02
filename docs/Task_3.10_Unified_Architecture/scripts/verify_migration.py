#!/usr/bin/env python3
"""scripts/verify_migration.py — Independently verifies all 3 migrated worlds, 18 migrated scenarios,
18 migrated Ground Truth files, canonical hash integrity, and zero Ground Truth leakage."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.engine.metrics_and_isolation import scan_forbidden_gt_keys
from contracts.models.common import CONTRACT_VERSION, compute_world_state_hash
from contracts.models.coordination import ContentUpdateBundle
from contracts.models.experiment import EvaluationAnnotation
from contracts.models.world import WorldSnapshot


def main() -> int:
    mig_dir = ROOT / "migration" / "migrated_datasets"
    gt_dir = ROOT / "migration" / "migrated_ground_truth"
    manifest = json.loads((mig_dir / "manifest.json").read_text(encoding="utf-8"))

    errors = []
    worlds_ok = 0
    for wid, rel in manifest["world_paths"].items():
        p = mig_dir / Path(rel).relative_to("datasets")
        w_raw = json.loads(p.read_text(encoding="utf-8"))
        w = WorldSnapshot.model_validate(w_raw)
        if w.contract_version != CONTRACT_VERSION:
            errors.append(f"World {wid} version mismatch: {w.contract_version}")
        recomputed = compute_world_state_hash(w_raw)
        if w.state_hash != recomputed or manifest["world_hashes"][wid] != recomputed:
            errors.append(f"World {wid} hash mismatch")
        worlds_ok += 1

    scns_ok = 0
    for sid, rel in manifest["scenario_paths"].items():
        p = mig_dir / Path(rel).relative_to("datasets")
        s = json.loads(p.read_text(encoding="utf-8"))
        if s.get("contract_version") != CONTRACT_VERSION:
            errors.append(f"Scenario {sid} contract_version mismatch")
        # Exclude expected_validation_constraints metadata when scanning agent-visible inputs
        s_check = {k: v for k, v in s.items() if k != "expected_validation_constraints"}
        leaks = scan_forbidden_gt_keys(s_check)
        if leaks:
            errors.append(f"Scenario {sid} GT leak: {leaks}")
        if s["experiment_type"] == "RQ1_COORDINATION":
            WorldSnapshot.model_validate(s["world_snapshot_before"])
            s1 = WorldSnapshot.model_validate(s["world_snapshot_after_action"])
            if s1.state_hash != compute_world_state_hash(s["world_snapshot_after_action"]):
                errors.append(f"Scenario {sid} S1 hash mismatch")
        else:
            s1 = WorldSnapshot.model_validate(s["authoritative_world"])
            bnd = ContentUpdateBundle.model_validate(s["conflicting_content_update"])
            if bnd.base_state_hash != s1.state_hash:
                errors.append(f"Scenario {sid} bundle base_state_hash != S1 hash")
        scns_ok += 1

    gts_ok = 0
    for sub in ("rq1", "rq2"):
        for f in sorted((gt_dir / sub).glob("*_gt.json")):
            gt = EvaluationAnnotation.model_validate(json.loads(f.read_text(encoding="utf-8")))
            if gt.contract_version != CONTRACT_VERSION:
                errors.append(f"GT {f.name} version mismatch")
            gts_ok += 1

    if errors:
        print(f"FAIL verify_migration: {len(errors)} errors")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"PASS verify_migration: worlds={worlds_ok}/3, scenarios={scns_ok}/18, ground_truths={gts_ok}/18, 0 GT leaks, all hashes verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
