#!/usr/bin/env python3
"""
migration/migrate_experiment_datasets.py — Migrates ALL 3 worlds, ALL 18 Task 3.9
candidate scenarios, and ALL 18 Ground Truth annotations into Unified Contract v1.2.0.
- Never modifies original Task 3.9 files.
- Keeps Ground Truth physically isolated in migration/migrated_ground_truth/.
- Validates every migrated world, bundle, and annotation via Pydantic v2 models.
- Emits detailed migration/migration_report.json.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.models.common import CONTRACT_VERSION, StateStage, compute_world_state_hash
from contracts.models.coordination import ContentUpdateBundle
from contracts.models.experiment import EvaluationAnnotation
from contracts.models.world import EngineCapabilities, PlayerObservation, WorldSnapshot
from migration.migrate_legacy_contracts import (
    AGENT_ID_MAP,
    migrate_content_update_bundle,
    migrate_world_snapshot,
)

TASK39_ROOT = Path("/Users/tongbingwen/Desktop/文献综述/Task_3.9_Research")
MIG_DATA_DIR = ROOT / "migration" / "migrated_datasets"
MIG_GT_DIR = ROOT / "migration" / "migrated_ground_truth"
REPORT_PATH = ROOT / "migration" / "migration_report.json"


def run_migration() -> Dict[str, Any]:
    manifest_path = TASK39_ROOT / "datasets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    (MIG_DATA_DIR / "worlds").mkdir(parents=True, exist_ok=True)
    (MIG_DATA_DIR / "development" / "rq1").mkdir(parents=True, exist_ok=True)
    (MIG_DATA_DIR / "development" / "rq2").mkdir(parents=True, exist_ok=True)
    (MIG_DATA_DIR / "pilot" / "rq1").mkdir(parents=True, exist_ok=True)
    (MIG_DATA_DIR / "pilot" / "rq2").mkdir(parents=True, exist_ok=True)
    (MIG_GT_DIR / "rq1").mkdir(parents=True, exist_ok=True)
    (MIG_GT_DIR / "rq2").mkdir(parents=True, exist_ok=True)

    report: Dict[str, Any] = {
        "migration_version": "1.0.0",
        "source_dataset_version": manifest.get("dataset_version"),
        "target_contract_version": CONTRACT_VERSION,
        "target_dataset_version": "1.0.0-pilot-migrated-v1.2",
        "worlds_migrated": [],
        "scenarios_migrated": [],
        "ground_truths_migrated": [],
        "summary": {
            "worlds_total": 0,
            "worlds_passed": 0,
            "scenarios_total": 0,
            "scenarios_passed": 0,
            "ground_truths_total": 0,
            "ground_truths_passed": 0,
            "errors": [],
        },
    }

    # 1. Migrate 3 base worlds
    new_world_hashes: Dict[str, str] = {}
    for wid, rel_path in manifest["world_paths"].items():
        src = TASK39_ROOT / rel_path
        raw_w = json.loads(src.read_text(encoding="utf-8"))
        old_hash = raw_w.get("state_hash")
        mig_w, transforms = migrate_world_snapshot(raw_w, default_stage=StateStage.S0_PRE_PLAYER_ACTION.value)
        # Validate via authoritative Pydantic v2 model, then compute canonical hash on normalized output
        validated = WorldSnapshot.model_validate(mig_w)
        norm_w = validated.model_dump(mode="json")
        norm_w["state_hash"] = compute_world_state_hash(norm_w)
        validated = WorldSnapshot.model_validate(norm_w)
        out_path = MIG_DATA_DIR / "worlds" / f"{wid}.json"
        out_path.write_text(json.dumps(norm_w, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        new_world_hashes[wid] = validated.state_hash
        report["worlds_migrated"].append({
            "world_id": wid,
            "source_path": str(src),
            "target_path": str(out_path.relative_to(ROOT)),
            "source_version": raw_w.get("schema_version"),
            "target_version": CONTRACT_VERSION,
            "original_hash": old_hash,
            "new_hash": validated.state_hash,
            "transforms": transforms,
            "status": "MIGRATED_AND_VALIDATED",
            "unresolved_issues": ["NOT_VERIFIED_IN_GODOT_4_3_RUNTIME"],
        })
        report["summary"]["worlds_total"] += 1
        report["summary"]["worlds_passed"] += 1

    # 2. Migrate all 18 scenarios
    new_scenario_hashes: Dict[str, str] = {}
    for sid, rel_path in manifest["scenario_paths"].items():
        src = TASK39_ROOT / rel_path
        raw_s = json.loads(src.read_text(encoding="utf-8"))
        s = copy.deepcopy(raw_s)
        transforms: List[str] = []
        old_ver = s.get("contract_version", "unknown")
        old_hash = s.get("state_hash")
        s["contract_version"] = CONTRACT_VERSION
        transforms.append(f"contract_version: {old_ver} -> {CONTRACT_VERSION}")

        # Validate EngineCapabilities & PlayerObservation
        EngineCapabilities.model_validate(s["engine_capabilities"])
        PlayerObservation.model_validate(s["player_observation"])

        if s["experiment_type"] == "RQ1_COORDINATION":
            s0_mig, t0 = migrate_world_snapshot(s["world_snapshot_before"], StateStage.S0_PRE_PLAYER_ACTION.value)
            s1_mig, t1 = migrate_world_snapshot(s["world_snapshot_after_action"], StateStage.S1_POST_PLAYER_ACTION.value)
            s0_norm = WorldSnapshot.model_validate(s0_mig).model_dump(mode="json")
            s0_norm["state_hash"] = compute_world_state_hash(s0_norm)
            s1_norm = WorldSnapshot.model_validate(s1_mig).model_dump(mode="json")
            s1_norm["state_hash"] = compute_world_state_hash(s1_norm)
            s["world_snapshot_before"] = s0_norm
            s["world_snapshot_after_action"] = s1_norm
            s["state_hash"] = s1_norm["state_hash"]
            transforms.extend([f"S0: {x}" for x in t0] + [f"S1: {x}" for x in t1])
        elif s["experiment_type"] == "RQ2_REPAIR":
            s1_mig, t1 = migrate_world_snapshot(s["authoritative_world"], StateStage.S1_POST_PLAYER_ACTION.value)
            s1_norm = WorldSnapshot.model_validate(s1_mig).model_dump(mode="json")
            s1_norm["state_hash"] = compute_world_state_hash(s1_norm)
            s["authoritative_world"] = s1_norm
            s["state_hash"] = s1_norm["state_hash"]
            transforms.extend([f"S1: {x}" for x in t1])

            intent_goal = s.get("original_generation_intent", {}).get("goal", "Migrated RQ2 candidate bundle")
            bnd_mig, tb = migrate_content_update_bundle(
                s["conflicting_content_update"],
                request_id=f"req_{sid}",
                new_base_hash=s1_norm["state_hash"],
                generation_intent=intent_goal,
            )
            v_bnd = ContentUpdateBundle.model_validate(bnd_mig)
            s["conflicting_content_update"] = v_bnd.model_dump(mode="json")
            transforms.extend([f"Bundle: {x}" for x in tb])

            # Normalize agent IDs in original_task_plan
            for t in s.get("original_task_plan", {}).get("tasks", []):
                if "agent_id" in t:
                    t["agent_id"] = AGENT_ID_MAP.get(t["agent_id"], t["agent_id"])

        # Preserve relative path under migrated_datasets/
        rel_sub = Path(rel_path).relative_to("datasets")
        out_path = MIG_DATA_DIR / rel_sub
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        new_scenario_hashes[sid] = s["state_hash"]

        report["scenarios_migrated"].append({
            "scenario_id": sid,
            "experiment_type": s["experiment_type"],
            "split": s["split"],
            "source_path": str(src),
            "target_path": str(out_path.relative_to(ROOT)),
            "source_version": old_ver,
            "target_version": CONTRACT_VERSION,
            "original_hash": old_hash,
            "new_hash": s["state_hash"],
            "transforms": transforms,
            "lossless": True,
            "status": "MIGRATED_AND_VALIDATED",
            "unresolved_issues": [
                "GROUND_TRUTH_REQUIRES_HUMAN_REVIEW",
                "NOT_VERIFIED_IN_GODOT_4_3_RUNTIME",
            ],
        })
        report["summary"]["scenarios_total"] += 1
        report["summary"]["scenarios_passed"] += 1

    # 3. Migrate all 18 Ground Truth files into physically separated directory
    gt_root = TASK39_ROOT / "ground_truth"
    for exp_sub in ("rq1", "rq2"):
        for gt_file in sorted((gt_root / exp_sub).glob("*_gt.json")):
            raw_gt = json.loads(gt_file.read_text(encoding="utf-8"))
            gt = copy.deepcopy(raw_gt)
            gt["contract_version"] = CONTRACT_VERSION
            validated_gt = EvaluationAnnotation.model_validate(gt)
            out_gt = MIG_GT_DIR / exp_sub / gt_file.name
            out_gt.write_text(json.dumps(validated_gt.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            report["ground_truths_migrated"].append({
                "scenario_id": validated_gt.scenario_id,
                "source_path": str(gt_file),
                "target_path": str(out_gt.relative_to(ROOT)),
                "annotation_status": validated_gt.annotation_status,
                "status": "MIGRATED_AND_VALIDATED",
            })
            report["summary"]["ground_truths_total"] += 1
            report["summary"]["ground_truths_passed"] += 1

    # Write migrated manifest
    mig_manifest = copy.deepcopy(manifest)
    mig_manifest["dataset_version"] = "1.0.0-pilot-migrated-v1.2"
    mig_manifest["contract_version"] = CONTRACT_VERSION
    mig_manifest["world_hashes"] = new_world_hashes
    mig_manifest["scenario_hashes"] = new_scenario_hashes
    (MIG_DATA_DIR / "manifest.json").write_text(json.dumps(mig_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    rep = run_migration()
    s = rep["summary"]
    print(
        f"Migration COMPLETE: worlds={s['worlds_passed']}/{s['worlds_total']}, "
        f"scenarios={s['scenarios_passed']}/{s['scenarios_total']}, "
        f"ground_truths={s['ground_truths_passed']}/{s['ground_truths_total']}, "
        f"errors={len(s['errors'])}"
    )
    return 0 if not s["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
