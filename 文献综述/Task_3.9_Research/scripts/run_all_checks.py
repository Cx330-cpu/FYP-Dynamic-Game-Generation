#!/usr/bin/env python3
"""
run_all_checks.py — Executes all runnable Task 3.9 technical verification scripts
and records honest status labels (PASS / FAIL / ERROR / NOT IMPLEMENTED / NOT VERIFIED / BLOCKED).
"""
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent

RUNNABLE_CHECKS = [
    ("validate_dataset", "validate_dataset.py", "Dataset JSON, paths, hashes, world refs & GT schema"),
    ("validate_experiment_configs", "validate_experiment_configs.py", "Experiment config schema, fairness parity & ablation isolation"),
    ("verify_ground_truth_isolation", "verify_ground_truth_isolation.py", "Static GT scan + whitelist builder + adversarial leakage guard"),
    ("verify_scenario_consistency", "verify_scenario_consistency.py", "RQ1 S0->S1 consistency + RQ2 actual deterministic conflict reproduction"),
    ("test_metrics", "test_metrics.py", "16 synthetic unit tests for RQ1/RQ2 metrics & bootstrap CI"),
]

UNRUNNABLE_CHECKS = [
    ("godot_runtime_replay", "BLOCKED", "Godot 4.3 repository/runtime not connected in current workspace; deferred to post-Task 3.10 integration."),
    ("live_llm_pilot_execution", "NOT VERIFIED", "Live LLM API credentials and frozen model snapshot not executed in Task 3.9 design stage."),
    ("natural_conflict_collection", "NOT IMPLEMENTED", "Natural Conflicts require live RQ1 multi-agent runs; all current RQ2 fixtures are explicitly labeled Injected."),
    ("human_gt_review_and_iaa", "NOT VERIFIED", "All 18 Ground Truth files are LLM-assisted Draft Annotations awaiting human researcher review."),
    ("human_playtest_ethics", "BLOCKED", "Ethics approval documents not found in workspace; E3-B requires formal ethics approval confirmation."),
]


def main() -> int:
    results = []
    any_failed = False

    print("=== Task 3.9 Technical Verification Suite ===")
    print(f"Python: {platform.python_version()} | Platform: {platform.platform()}")
    print()

    for check_id, script_name, desc in RUNNABLE_CHECKS:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / script_name)],
            capture_output=True,
            text=True,
        )
        status = "PASS" if proc.returncode == 0 else "FAIL"
        if status != "PASS":
            any_failed = True
        summary_line = (proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else proc.stderr.strip())
        print(f"[{status}] {check_id}: {summary_line}")
        results.append({
            "check_id": check_id,
            "script": f"scripts/{script_name}",
            "description": desc,
            "status": status,
            "exit_code": proc.returncode,
            "output_summary": summary_line,
        })

    print("\n--- Non-Executable / Blocked / Unverified Items (Excluded from Pass Rate) ---")
    for check_id, status, reason in UNRUNNABLE_CHECKS:
        print(f"[{status}] {check_id}: {reason}")
        results.append({
            "check_id": check_id,
            "script": None,
            "description": reason,
            "status": status,
            "exit_code": None,
            "output_summary": reason,
        })

    report = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "runnable_passed": sum(1 for r in results if r["status"] == "PASS"),
        "runnable_total": len(RUNNABLE_CHECKS),
        "unrunnable_count": len(UNRUNNABLE_CHECKS),
        "checks": results,
    }
    out_path = ROOT / "scripts/verification_run_log.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nRunnable checks passed: {report['runnable_passed']}/{report['runnable_total']} (Log saved to scripts/verification_run_log.json)")
    return 1 if any_failed else 0


if __name__ == "__main__":
    sys.exit(main())
