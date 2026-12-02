#!/usr/bin/env python3
"""
Independent Audit Script 1: Archive Integrity & Inventory Check
Verifies Task_3.8_Research.zip integrity, file counts, sizes, UTF-8 encoding,
and compares actual contents against expected deliverables without modifying the archive.
"""

import hashlib
import json
import os
import sys
import zipfile
from datetime import datetime, timezone


def audit_archive(zip_path: str, output_json: str = None) -> dict:
    report = {
        "audit_timestamp": datetime.now(timezone.utc).isoformat(),
        "archive_path": os.path.abspath(zip_path),
        "exists": os.path.exists(zip_path),
        "archive_size_bytes": 0,
        "archive_sha256": None,
        "zip_integrity_ok": False,
        "corrupt_member": None,
        "counts": {
            "total_entries": 0,
            "directories": 0,
            "files": 0,
            "markdown_reports": 0,
            "json_examples": 0,
            "json_schemas": 0,
            "python_scripts": 0,
            "config_files": 0,
            "other_files": 0,
        },
        "expected_counts": {
            "markdown_reports": 14,
            "json_examples": 20,
            "json_schemas": 7,
            "python_scripts": 6,
            "config_files": 1,
        },
        "count_match": False,
        "encoding_errors": [],
        "json_parse_errors": [],
        "duplicate_entries": [],
        "empty_files": [],
        "files": [],
    }

    if not report["exists"]:
        return report

    report["archive_size_bytes"] = os.path.getsize(zip_path)
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    report["archive_sha256"] = f"sha256:{h.hexdigest()}"

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        report["corrupt_member"] = bad
        report["zip_integrity_ok"] = bad is None

        seen = set()
        for info in zf.infolist():
            report["counts"]["total_entries"] += 1
            if info.filename in seen:
                report["duplicate_entries"].append(info.filename)
            seen.add(info.filename)

            if info.is_dir():
                report["counts"]["directories"] += 1
                continue

            report["counts"]["files"] += 1
            raw = zf.read(info.filename)
            if len(raw) == 0:
                report["empty_files"].append(info.filename)

            try:
                text = raw.decode("utf-8")
                utf8_ok = True
            except UnicodeDecodeError as exc:
                utf8_ok = False
                text = None
                report["encoding_errors"].append({"file": info.filename, "error": str(exc)})

            json_ok = None
            if info.filename.endswith(".json") and text is not None:
                try:
                    json.loads(text)
                    json_ok = True
                except json.JSONDecodeError as exc:
                    json_ok = False
                    report["json_parse_errors"].append({"file": info.filename, "error": str(exc)})

            # Categorize
            if info.filename.endswith(".md"):
                cat = "markdown_reports"
            elif info.filename.endswith(".schema.json"):
                cat = "json_schemas"
            elif info.filename.endswith(".json"):
                cat = "json_examples"
            elif info.filename.endswith(".py"):
                cat = "python_scripts"
            elif os.path.basename(info.filename) == "requirements.txt":
                cat = "config_files"
            else:
                cat = "other_files"
            report["counts"][cat] += 1

            report["files"].append({
                "path": info.filename,
                "category": cat,
                "size_bytes": info.file_size,
                "compressed_bytes": info.compress_size,
                "utf8_valid": utf8_ok,
                "json_valid": json_ok,
                "sha256": hashlib.sha256(raw).hexdigest()[:16],
            })

    report["count_match"] = all(
        report["counts"][k] == v for k, v in report["expected_counts"].items()
    ) and report["counts"]["other_files"] == 0

    if output_json:
        os.makedirs(os.path.dirname(os.path.abspath(output_json)), exist_ok=True)
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    return report


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 audit_archive.py <path_to_Task_3.8_Research.zip> [output_json]")
        sys.exit(2)
    zip_path = sys.argv[1]
    out_json = sys.argv[2] if len(sys.argv) > 2 else None
    rep = audit_archive(zip_path, out_json)
    print(f"=== audit_archive.py ===")
    print(f"Archive: {rep['archive_path']}")
    print(f"Size: {rep['archive_size_bytes']} bytes | SHA-256: {rep['archive_sha256']}")
    print(f"ZIP integrity OK: {rep['zip_integrity_ok']} | Corrupt member: {rep['corrupt_member']}")
    print(f"Counts: {json.dumps(rep['counts'])}")
    print(f"Expected match: {rep['count_match']}")
    print(f"Encoding errors: {len(rep['encoding_errors'])} | JSON errors: {len(rep['json_parse_errors'])} | Empty files: {len(rep['empty_files'])}")
    if not rep["zip_integrity_ok"] or rep["encoding_errors"] or rep["json_parse_errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
