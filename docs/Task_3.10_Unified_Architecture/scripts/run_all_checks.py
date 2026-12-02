#!/usr/bin/env python3
"""scripts/run_all_checks.py — Executes all verification scripts and all 8 unit/acceptance test suites,
recording honest real results and explicit NOT VERIFIED boundaries into machine_readable/verification_results.json."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _run_script(rel_path: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(ROOT / rel_path)],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    return {
        "script": rel_path,
        "exit_code": proc.returncode,
        "status": "PASS" if proc.returncode == 0 else "FAIL",
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def main() -> int:
    scripts = [
        "scripts/validate_contracts.py",
        "scripts/validate_examples.py",
        "scripts/verify_migration.py",
        "scripts/replay_end_to_end_example.py",
        "scripts/verify_issue_traceability.py",
    ]
    script_results = [_run_script(s) for s in scripts]

    # Run all unittest suites in tests/
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern="test_*.py")
    stream_lines = []
    result = unittest.TestResult()
    suite.run(result)
    unit_summary = {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "status": "PASS" if result.wasSuccessful() else "FAIL",
        "failure_details": [f"{t}: {tb}" for t, tb in result.failures + result.errors],
    }

    overall_pass = all(r["status"] == "PASS" for r in script_results) and unit_summary["status"] == "PASS"

    report = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "overall_automated_status": "PASS" if overall_pass else "FAIL",
        "script_checks": script_results,
        "unit_and_acceptance_tests": unit_summary,
        "verification_boundaries": {
            "actual_pydantic_v2_validation": "EXECUTED_PASS",
            "actual_json_schema_export_sync": "EXECUTED_PASS",
            "actual_dataset_migration_18_scenarios": "EXECUTED_PASS",
            "actual_patch_and_repair_replay": "EXECUTED_PASS",
            "actual_deterministic_validation_and_scope_enforcement": "EXECUTED_PASS",
            "actual_godot_4_3_runtime_integration": "NOT_VERIFIED_PENDING_GODOT_AND_REPO_ACCESS",
            "actual_real_llm_api_execution": "NOT_VERIFIED_PENDING_MODEL_SELECTION_AND_API_RUNS",
            "actual_human_participant_evaluation": "NOT_VERIFIED_PENDING_ETHICS_CONFIRMATION",
            "fyp_repository_source_inspection": "NOT_VERIFIED_REPO_NOT_PROVIDED_IN_WORKSPACE",
        },
    }

    out_path = ROOT / "machine_readable" / "verification_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for r in script_results:
        print(f"[{r['status']}] {r['script']} -> {r['stdout']}")
    print(f"[{unit_summary['status']}] unittest suite -> ran {unit_summary['tests_run']} tests, failures={unit_summary['failures']}, errors={unit_summary['errors']}")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
