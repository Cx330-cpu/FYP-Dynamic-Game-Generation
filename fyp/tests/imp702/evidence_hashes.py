"""Historical-evidence integrity check for IMP-702 (read-only on the protected files).

    python3 fyp/tests/imp702/evidence_hashes.py snapshot   # once, before IMP-702 runs
    python3 fyp/tests/imp702/evidence_hashes.py verify     # at Gate G

Protected set: every file under fyp/results/ except fyp/results/phase7/imp702/, every
file under fyp/docs/phase1..phase6/ (frozen Task 3.x originals and earlier reports),
backend/tests/fixtures/ and the IMP-401 probes (fixture17). The FYP_Complete_Handoff is
append-only and is checked separately by append_handoff.py.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "fyp/results/phase7/imp702/audit"
BEFORE = OUT / "historical_evidence_hashes_before.json"
AFTER = OUT / "historical_evidence_hashes_verify.json"
TREES = ["fyp/results", "fyp/docs/phase1", "fyp/docs/phase2", "fyp/docs/phase4", "fyp/docs/phase5", "fyp/docs/phase6",
         "backend/tests/fixtures", "fyp/tests/imp401/probes"]
EXCLUDE = ("fyp/results/phase7/imp702/",)


def collect():
    out = {}
    for tree in TREES:
        for p in sorted((ROOT / tree).rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.is_file() and not rel.startswith(EXCLUDE) and "__pycache__" not in rel and p.name != ".DS_Store":
                out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def main(mode):
    OUT.mkdir(parents=True, exist_ok=True)
    now = collect()
    if mode == "snapshot":
        if BEFORE.exists():
            print(f"{BEFORE.relative_to(ROOT)} exists; not overwritten")
            return 1
        BEFORE.write_text(json.dumps({"trees": TREES, "excluded": EXCLUDE, "files": now}, indent=1) + "\n", encoding="utf-8")
        print(f"snapshot: {len(now)} files")
        return 0
    before = json.loads(BEFORE.read_text(encoding="utf-8"))["files"]
    changed = sorted(k for k in before if k in now and now[k] != before[k])
    missing = sorted(k for k in before if k not in now)
    added = sorted(k for k in now if k not in before)
    result = {"status": "PASS" if not changed and not missing else "FAIL", "protected_files": len(before),
              "changed": changed, "missing": missing, "added_outside_imp702": added}
    AFTER.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in result.items()}))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "verify"))
