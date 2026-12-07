"""EOF-only append to fyp/docs/FYP_Complete_Handoff.md with prefix verification.

    python fyp/tests/imp702/append_handoff.py SECTION.md --record OUT.json

Before: prefix byte length and SHA-256. After: the first N bytes are byte-identical to the
saved prefix and the file ends with the section. The section's placeholders
{prefix_bytes} and {prefix_sha256} are filled with the measured values.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HANDOFF = ROOT / "fyp" / "docs" / "FYP_Complete_Handoff.md"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("section", type=Path)
    ap.add_argument("--record", type=Path, required=True)
    args = ap.parse_args()
    prefix = HANDOFF.read_bytes()
    digest = hashlib.sha256(prefix).hexdigest()
    text = args.section.read_text(encoding="utf-8")
    text = text.replace("{prefix_bytes}", f"{len(prefix):,}").replace("{prefix_sha256}", digest)
    addition = ("\n" if not prefix.endswith(b"\n") else "") + "\n" + text.rstrip("\n") + "\n"
    with HANDOFF.open("ab") as f:
        f.write(addition.encode("utf-8"))
    after = HANDOFF.read_bytes()
    ok = after[:len(prefix)] == prefix and hashlib.sha256(after[:len(prefix)]).hexdigest() == digest \
        and after.endswith(addition.encode("utf-8"))
    record = {"handoff": str(HANDOFF.relative_to(ROOT)), "prefix_bytes": len(prefix), "prefix_sha256": digest,
              "after_bytes": len(after), "after_sha256": hashlib.sha256(after).hexdigest(),
              "appended_bytes": len(after) - len(prefix), "prefix_byte_identical": ok,
              "section": str(args.section.relative_to(ROOT)) if args.section.is_absolute() else str(args.section)}
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
