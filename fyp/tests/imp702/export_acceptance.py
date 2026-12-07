"""Export fyp/docs/phase7/IMP-702_Acceptance_Matrix.md to fyp/results/phase7/imp702/acceptance/acceptance_matrix.json.

The Markdown table is the source; every evidence path it cites (backticked, before any space or parenthesis)
is checked for existence, with R/ expanded to fyp/results/phase7/imp702/.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MATRIX = ROOT / "fyp/docs/phase7/IMP-702_Acceptance_Matrix.md"
OUT = ROOT / "fyp/results/phase7/imp702/acceptance/acceptance_matrix.json"
STATUSES = {"PASS", "PARTIAL", "FAIL", "NOT EXECUTED", "NOT APPLICABLE"}


def paths(cell):
    found = []
    for ref in re.findall(r"`([^`]+)`", cell):
        ref = ref.split(" ")[0].split("（")[0].replace("R/", "fyp/results/phase7/imp702/", 1)
        if "*" in ref:
            ref = ref.split("*")[0]
        found.append(ref)
    return found


def main():
    rows, manual, missing = [], [], []
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (AC-\d\d) \| (.+?) \| (PASS|PARTIAL|FAIL|NOT EXECUTED|NOT APPLICABLE) \| (.+?) \| (.+?) \|$", line)
        if m:
            ac, item, status, basis, evidence = m.groups()
            ev = paths(evidence)
            missing += [(ac, p) for p in ev if not (ROOT / p).exists()]
            rows.append({"id": ac, "item": item, "status": status, "basis": basis, "evidence": ev})
        m = re.match(r"\| (MP-\d\d) \| (PASS|PARTIAL|FAIL|NOT EXECUTED) \| (.+?) \|$", line)
        if m:
            manual.append({"id": m.group(1), "status": m.group(2), "basis": m.group(3)})
    assert [r["id"] for r in rows] == [f"AC-{n:02d}" for n in range(1, 43)], "matrix must list AC-01..AC-42 once each"
    assert [r["id"] for r in manual] == [f"MP-{n:02d}" for n in range(1, 13)], "matrix must list MP-01..MP-12 once each"
    counts = Counter(r["status"] for r in rows)
    out = {"task": "IMP-702", "date": "2026-12-05", "source": str(MATRIX.relative_to(ROOT)), "upstream_llm_calls": 0,
           "counts": {s: counts.get(s, 0) for s in sorted(STATUSES)},
           "manual_playtest": {"kind": "researcher manual playtest 2026-12-05 (keyboard, zero real API)",
                               "counts": dict(sorted(Counter(r["status"] for r in manual).items())), "items": manual},
           "missing_evidence_paths": missing, "criteria": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["counts"]), "missing:", missing)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
