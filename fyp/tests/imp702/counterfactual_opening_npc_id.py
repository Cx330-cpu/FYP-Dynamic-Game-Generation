"""Zero-API counterfactual for the real Single-Agent openings (IMP-702 opening failure diagnosis, round 2).

    backend/.venv/bin/python fyp/tests/imp702/counterfactual_opening_npc_id.py [--out DIR]

For every real run whose opening audit holds a parsed proposal (b0), the recorded WorldContext and b0 are
re-validated twice with the current Shared Validator: once unchanged (must reproduce the recorded conflict
subtypes) and once with a single mechanical edit, the extra "npc_id" key removed from npc_runtime values in
runtime_adjustments. The edit only shows which check the candidate would have met next once the schema error is
gone; it is not a repair and is never applied to a game. Inputs are read, copied in memory and never written.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.validator import validate_update  # noqa: E402

RUNS = ROOT / "fyp/results/phase7/imp702/single-agent-adventure"
DEFAULT_OUT = ROOT / "fyp/results/phase7/imp702/opening-failure-diagnosis/round2-20261206"


def opening_audit(run):
    for p in sorted((run / "backend-audit").rglob("*.json")):
        if p.parent.name == "sessions":
            continue
        a = json.loads(p.read_bytes())
        if (a.get("world_context") or {}).get("player_observation", {}).get("action_type") == "opening_completed":
            return p, a
    return None, None


def strip_npc_id(b0):
    out = copy.deepcopy(b0)
    edits = []
    for adj in out.get("runtime_adjustments") or []:
        if str(adj.get("path", "")).startswith("npc_runtime.") and isinstance(adj.get("value"), dict) \
                and "npc_id" in adj["value"]:
            del adj["value"]["npc_id"]
            edits.append(adj.get("adjustment_id"))
    return out, edits


def verdict(context, b0):
    r = validate_update(context, b0)
    rep = r.validation_report
    conflicts = rep.conflicts if rep else []
    return {"overall_valid": r.overall_valid, "config_fingerprint": r.config_fingerprint,
            "functional_status": getattr(rep, "functional_status", None) if rep else None,
            "conflicts": [{"subtype": c.subtype, "severity": str(getattr(c.severity, "value", c.severity)),
                           "involved_entities": list(c.involved_entities), "evidence": c.evidence[:300]}
                          for c in conflicts]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    rows = []
    for run in sorted(d for d in RUNS.glob("real-*") if d.is_dir()):
        path, audit = opening_audit(run)
        if audit is None or not isinstance(audit.get("b0"), dict):
            continue
        context, b0 = audit["world_context"], audit["b0"]
        recorded = sorted({c.get("subtype") for c in ((audit.get("validation") or {}).get("validation_report") or {})
                           .get("conflicts", [])})
        original = verdict(context, b0)
        row = {"run": run.name, "audit": str(path.relative_to(ROOT)), "recorded_subtypes": recorded,
               "original": original,
               "reproduces_recorded": sorted({c["subtype"] for c in original["conflicts"]}) == recorded}
        edited, edits = strip_npc_id(b0)
        if edits:
            row["npc_id_removed_from"] = edits
            row["without_npc_id"] = verdict(context, edited)
        rows.append(row)
    out = {"schema": "imp702_opening_counterfactual_npc_id_v1", "llm_called": False,
           "note": "Counterfactual analysis only; recorded inputs are unchanged and nothing is applied to a game.",
           "runs": rows}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "counterfactual_npc_id.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                         encoding="utf-8")
    for r in rows:
        cf = r.get("without_npc_id")
        print(r["run"], "reproduces" if r["reproduces_recorded"] else "DIFFERS", r["recorded_subtypes"],
              "| without npc_id:", None if cf is None else (cf["overall_valid"], sorted({c["subtype"] for c in cf["conflicts"]})))


if __name__ == "__main__":
    main()
