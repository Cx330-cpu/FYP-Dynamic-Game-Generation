"""Builds the IMP-702 Human Output Control A2 raw text from archived R5 evidence (read-only).

    python3 fyp/tests/imp702/build_replay_fixtures.py [--check]

HUMAN_CORRECTED_MODEL_OUTPUT = the archived R5 model output (model_call.parsed_json) with
exactly the two archived human edits of functional-diagnosis/human_edit_diff.json applied.
The result must equal functional-diagnosis/corrected_bundle.json on generation_intent,
operations and runtime_adjustments, otherwise nothing is written. The R5 files are only
read; their SHA-256 values are recorded in derivation.json.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
R5 = ROOT / "fyp/results/phase7/imp701/pro-v1_2-round5-20261204"
AUDIT = R5 / "live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json"
DIAG = R5 / "functional-diagnosis"
OUT = Path(__file__).resolve().parent / "fixtures/r5_corrected"


def sha(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def resolve(doc, path):
    """JSON-pointer-like path where /operations/<op_id> addresses an operation by op_id."""
    parts = path.lstrip("/").split("/")
    cur = doc
    for i, part in enumerate(parts[:-1]):
        if i == 1 and parts[0] == "operations":
            cur = next(o for o in cur if o["op_id"] == part)
        else:
            cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur, parts[-1]


def build():
    audit = json.loads(AUDIT.read_bytes())
    original = audit["model_call"]["parsed_json"]
    assert json.loads(audit["model_call"]["raw_text"]) == original, "raw_text and parsed_json differ"
    diff = json.loads((DIAG / "human_edit_diff.json").read_text(encoding="utf-8"))
    corrected = copy.deepcopy(original)
    for edit in diff["edits"]:
        parent, key = resolve(corrected, edit["path"])
        if edit["op"] == "add" and key == "-":
            assert parent == edit["previous_effects"], edit["path"]
            parent.append(edit["value"])
        elif edit["op"] == "replace":
            assert parent[key] == edit["previous_value"], edit["path"]
            parent[key] = edit["value"]
        else:
            raise SystemExit(f"unsupported edit {edit['op']} {edit['path']}")
    bundle = json.loads((DIAG / "corrected_bundle.json").read_text(encoding="utf-8"))
    for field in ("generation_intent", "operations", "runtime_adjustments"):
        assert corrected[field] == bundle[field], f"{field} differs from corrected_bundle.json"
    text = json.dumps(corrected, ensure_ascii=False, indent=2) + "\n"
    derivation = {
        "label": "HUMAN_CORRECTED_MODEL_OUTPUT",
        "derived_from": {"r5_audit": str(AUDIT.relative_to(ROOT)), "r5_audit_sha256": sha(AUDIT),
                         "pointer": "/model_call/parsed_json",
                         "human_edit_diff": str((DIAG / "human_edit_diff.json").relative_to(ROOT)),
                         "human_edit_diff_sha256": sha(DIAG / "human_edit_diff.json"),
                         "corrected_bundle": str((DIAG / "corrected_bundle.json").relative_to(ROOT)),
                         "corrected_bundle_sha256": sha(DIAG / "corrected_bundle.json")},
        "edits_applied": len(diff["edits"]),
        "equals_corrected_bundle_fields": ["generation_intent", "operations", "runtime_adjustments"],
        "raw_text_sha256": "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "counts_as_llm_success": False, "counts_as_rq2": False,
    }
    return text, derivation


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text, derivation = build()
    raw_path, der_path = OUT / "r5_corrected_raw.json", OUT / "derivation.json"
    der_text = json.dumps(derivation, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        ok = raw_path.read_text(encoding="utf-8") == text and der_path.read_text(encoding="utf-8") == der_text
        print("fixtures up to date" if ok else "fixtures stale")
        return 0 if ok else 1
    OUT.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(text, encoding="utf-8")
    der_path.write_text(der_text, encoding="utf-8")
    print(json.dumps(derivation, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
