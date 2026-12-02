#!/usr/bin/env python3
"""
Master Runner: run_all_audits.py
Executes all independent audit scripts and reproduces original Task 3.8 tests
in an isolated temporary directory, writing raw logs to logs/ and machine-readable
JSON outputs to machine_readable/. Never modifies Task_3.8_Research.zip.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile


def run_cmd(cmd, cwd=None):
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    dt_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "duration_ms": dt_ms,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def main() -> None:
    audit_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    scripts_dir = os.path.join(audit_root, "scripts")
    logs_dir = os.path.join(audit_root, "logs")
    mr_dir = os.path.join(audit_root, "machine_readable")
    repro_dir = os.path.join(audit_root, "reproduction_cases")
    os.makedirs(logs_dir, exist_ok=True)
    os.makedirs(mr_dir, exist_ok=True)
    os.makedirs(repro_dir, exist_ok=True)

    parent_dir = os.path.dirname(audit_root)
    zip_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(parent_dir, "Task_3.8_Research.zip")
    t36_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(parent_dir, "task 3.6")
    t37_dir = sys.argv[3] if len(sys.argv) > 3 else os.path.join(parent_dir, "Task_3.7_Research")
    py = sys.executable

    print(f"=== run_all_audits.py (Python: {py}) ===")
    print(f"Target ZIP: {zip_path}")

    with tempfile.TemporaryDirectory(prefix="task38_audit_") as tmpdir:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmpdir)
        t38_dir = os.path.join(tmpdir, "Task_3.8_Research")

        # 1. Reproduce Original Tests
        orig_scripts = [
            "validate_examples.py",
            "verify_repair_poc.py",
            "verify_preservation_metrics.py",
            "verify_boundary_cases.py",
        ]
        orig_results = {
            "python_executable": py,
            "python_version": sys.version.split()[0],
            "platform": sys.platform,
            "scripts": [],
        }
        orig_log_lines = [f"=== Original Test Reproduction ({py} / Python {sys.version.split()[0]}) ===\n"]
        for sc in orig_scripts:
            r = run_cmd([py, os.path.join("scripts", sc)], cwd=t38_dir)
            orig_results["scripts"].append({"script": sc, **r})
            orig_log_lines.append(f"--- {sc} (exit={r['exit_code']}, {r['duration_ms']}ms) ---\n{r['stdout']}{r['stderr']}\n")
        with open(os.path.join(logs_dir, "original_test_execution.log"), "w", encoding="utf-8") as f:
            f.write("\n".join(orig_log_lines))
        with open(os.path.join(mr_dir, "original_test_results.json"), "w", encoding="utf-8") as f:
            json.dump(orig_results, f, indent=2, ensure_ascii=False)

        # 2. Archive Audit
        r_arch = run_cmd([py, os.path.join(scripts_dir, "audit_archive.py"), zip_path])
        with open(os.path.join(logs_dir, "archive_integrity.log"), "w", encoding="utf-8") as f:
            f.write(r_arch["stdout"] + r_arch["stderr"])

        # 3. Formal Schema Validation
        r_sch = run_cmd([py, os.path.join(scripts_dir, "audit_schemas.py"), t38_dir, os.path.join(mr_dir, "schema_validation_results.json")])
        with open(os.path.join(logs_dir, "schema_validation.log"), "w", encoding="utf-8") as f:
            f.write(r_sch["stdout"] + r_sch["stderr"])

        # 4. Cross-file & Cross-stage Consistency
        r_cf = run_cmd([py, os.path.join(scripts_dir, "audit_cross_file_consistency.py"), t38_dir, t36_dir if os.path.isdir(t36_dir) else "-", t37_dir if os.path.isdir(t37_dir) else "-"])
        with open(os.path.join(logs_dir, "cross_file_consistency.log"), "w", encoding="utf-8") as f:
            f.write(r_cf["stdout"] + r_cf["stderr"])

        # 5. Independent Patch Replay
        r_pr = run_cmd([py, os.path.join(scripts_dir, "audit_patch_replay.py"), t38_dir, os.path.join(mr_dir, "patch_replay_results.json")])
        with open(os.path.join(logs_dir, "patch_replay.log"), "w", encoding="utf-8") as f:
            f.write(r_pr["stdout"] + r_pr["stderr"])

        # 6. Independent Adversarial Boundary Tests (A01-A30)
        r_bt = run_cmd([py, os.path.join(scripts_dir, "audit_repair_boundary_cases.py"), t38_dir, os.path.join(mr_dir, "independent_test_results.json"), repro_dir])
        with open(os.path.join(logs_dir, "independent_boundary_tests.log"), "w", encoding="utf-8") as f:
            f.write(r_bt["stdout"] + r_bt["stderr"])

        # 7. Preservation Metrics Verification
        r_pm = run_cmd([py, os.path.join(scripts_dir, "audit_preservation_metrics.py"), t38_dir, os.path.join(mr_dir, "metric_verification_results.json")])
        with open(os.path.join(logs_dir, "metric_verification.log"), "w", encoding="utf-8") as f:
            f.write(r_pm["stdout"] + r_pm["stderr"])

    print("All audit scripts completed. Logs saved to logs/, JSON artifacts saved to machine_readable/.")


if __name__ == "__main__":
    main()
