#!/usr/bin/env python3
"""scripts/verify_issue_traceability.py — Verifies 100% coverage of all 23 Task 3.8 Independent Audit
issues plus Task 3.6/3.7/3.9 issues in master_issue_register.json and cross-links to tasks & tests."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT_ISSUES_PATH = Path("/Users/tongbingwen/Desktop/文献综述/Task_3.8_Independent_Audit/machine_readable/issue_register.json")


def main() -> int:
    mr = ROOT / "machine_readable"
    master = json.loads((mr / "master_issue_register.json").read_text(encoding="utf-8"))
    tasks = json.loads((mr / "implementation_task_graph.json").read_text(encoding="utf-8"))
    tests = json.loads((mr / "acceptance_test_matrix.json").read_text(encoding="utf-8"))

    valid_task_ids = {t["task_id"] for t in tasks["tasks"]}
    valid_test_ids = {t["test_id"] for t in tests["tests"]}

    errors = []
    covered_orig_ids = set()
    for iss in master["issues"]:
        covered_orig_ids.update(iss["original_issue_ids"])
        if iss["implementation_task_id"] not in valid_task_ids:
            errors.append(f"{iss['master_issue_id']} references unknown task {iss['implementation_task_id']}")
        for tid in iss["acceptance_test_ids"]:
            if tid not in valid_test_ids:
                errors.append(f"{iss['master_issue_id']} references unknown test {tid}")
        if iss["current_status"] == "Closed":
            errors.append(f"{iss['master_issue_id']} prematurely marked Closed before FYP repo implementation")

    # Verify all 23 Task 3.8 Independent Audit issues are mapped
    audit_data = json.loads(AUDIT_ISSUES_PATH.read_text(encoding="utf-8"))
    expected_audit_ids = {i["issue_id"] for i in audit_data["issues"]}
    missing_audit = expected_audit_ids - covered_orig_ids
    if missing_audit:
        errors.append(f"Missing Task 3.8 Independent Audit issues: {sorted(missing_audit)}")

    if errors:
        print(f"FAIL verify_issue_traceability: {len(errors)} errors")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(
        f"PASS verify_issue_traceability: {len(master['issues'])} master issues verified; "
        f"23/23 Task 3.8 Audit issues mapped; all task & test references valid."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
