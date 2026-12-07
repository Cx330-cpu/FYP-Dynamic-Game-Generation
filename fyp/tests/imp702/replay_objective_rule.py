"""Objective Integrity Rule, historical replay (proposal test plan item 2). Offline, no LLM.

    backend/.venv/bin/python fyp/tests/imp702/replay_objective_rule.py

Every archived /v1/world/update audit that carries a B0 bundle (IMP-701 R1-R5 and development
runs, IMP-702 Human Control and manual playtest sessions) is validated twice against its own
archived WorldContext: with the earlier rule set (objective_item_integrity=False) and with
rule set IMP-702.1. The verdict and status must be identical; the only permitted conflict
difference is the new rule added to a candidate that was already rejected. The earlier rule
set must also reproduce each archived verdict. Archived files are read only.
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "backend"))

from app.services.validator import REAL_RUNTIME_CAPABILITIES, ValidationConfig, validate_update  # noqa: E402

SOURCES = ["fyp/results/phase7/imp701", "fyp/results/phase7/imp702"]
OUT = ROOT / "fyp/results/phase7/imp702/objective-rule/historical_replay.json"


def verdict(context, b0, config):
    r = validate_update(copy.deepcopy(context), copy.deepcopy(b0), capability_profile=REAL_RUNTIME_CAPABILITIES, config=config)
    rep = r.validation_report
    blocking = sorted({c.subtype for c in rep.conflicts if c.severity.value == "BLOCKING"}) if rep else []
    return {"overall_valid": r.overall_valid, "failure_class": r.failure_class, "patch_status": r.patch_status,
            "blocking": blocking, "config_fingerprint": r.config_fingerprint}


def main():
    rows, skipped = [], 0
    for base in SOURCES:
        for path in sorted((ROOT / base).rglob("*.json")):
            try:
                audit = json.loads(path.read_bytes())
            except (ValueError, UnicodeDecodeError):
                continue
            if not isinstance(audit, dict) or not isinstance(audit.get("b0"), dict) or not isinstance(audit.get("world_context"), dict):
                continue
            before = verdict(audit["world_context"], audit["b0"], ValidationConfig(objective_item_integrity=False))
            after = verdict(audit["world_context"], audit["b0"], ValidationConfig())
            archived = (audit.get("validation") or {}).get("overall_valid")
            same = all(before[k] == after[k] for k in ("overall_valid", "failure_class", "patch_status"))
            added = sorted(set(after["blocking"]) - set(before["blocking"]))
            rows.append({"audit": str(path.relative_to(ROOT)), "label": (audit.get("generation_source") or {}).get("label")
                         or (audit.get("model_call") or {}).get("mode"), "archived_overall_valid": archived,
                         "earlier_rule_set": before, "rule_set_imp702_1": after, "verdict_unchanged": same,
                         "blocking_added": added, "blocking_removed": sorted(set(before["blocking"]) - set(after["blocking"])),
                         "earlier_matches_archive": archived is None or archived == before["overall_valid"]})
    changed = [r["audit"] for r in rows if not r["verdict_unchanged"] or r["blocking_removed"]
               or set(r["blocking_added"]) - {"OBJECTIVE_ITEM_DEFINITION_IMMUTABLE"}]
    additions = [{"audit": r["audit"], "label": r["label"], "earlier_blocking": r["earlier_rule_set"]["blocking"]}
                 for r in rows if r["blocking_added"]]
    drift = [r["audit"] for r in rows if not r["earlier_matches_archive"]]
    out = {"llm_called": False, "audits": len(rows), "verdict_changes": changed,
           "objective_rule_added_to_already_rejected": additions, "earlier_rule_set_vs_archive_mismatches": drift,
           "fingerprints": sorted({r["earlier_rule_set"]["config_fingerprint"] for r in rows} | {r["rule_set_imp702_1"]["config_fingerprint"] for r in rows}),
           "rows": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("audits", "verdict_changes", "objective_rule_added_to_already_rejected",
                                          "earlier_rule_set_vs_archive_mismatches", "fingerprints")}, ensure_ascii=False, indent=2))
    return 1 if changed or drift else 0


if __name__ == "__main__":
    sys.exit(main())
