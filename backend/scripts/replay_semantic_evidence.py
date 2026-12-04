"""
Offline replay of a recorded real semantic-validation output through the current evidence checker.

No model call is made: the recorded raw_text from real_smoke/smoke_semantic.json is re-parsed
with SemanticValidationOutput and each finding is re-checked against the same fixture S1,
candidate and bundle. The result is labelled OFFLINE_REPLAY_OF_RECORDED_REAL_OUTPUT; it is not
a new model judgement and says nothing about how the model would answer the current prompt.

    python backend/scripts/replay_semantic_evidence.py [--run-dir fyp/results/phase6/imp602/real_smoke]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

sys.path.insert(0, str(_bootstrap.BACKEND_ROOT / "tests"))

from conftest import adj, bundle_for  # noqa: E402

from app.contracts import ContentUpdateBundle, WorldContext  # noqa: E402
from app.services.patch_processor import process_bundle  # noqa: E402
from app.services.semantic_validation import SemanticValidationOutput, check_evidence  # noqa: E402

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
DEFAULT_RUN = REPO_ROOT / "fyp" / "results" / "phase6" / "imp602" / "real_smoke"
FIXTURE_CONTEXT = _bootstrap.BACKEND_ROOT / "tests" / "fixtures" / "world_context.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    args = parser.parse_args()
    recorded = json.loads((args.run_dir / "smoke_semantic.json").read_text(encoding="utf-8"))
    call = recorded["semantic"]["call"]
    output = SemanticValidationOutput.model_validate_json(call["raw_text"])
    ctx = json.loads(FIXTURE_CONTEXT.read_text(encoding="utf-8"))
    bundle_raw = bundle_for(ctx["world_snapshot"], adjustments=[adj("adj_1", "npc_runtime.npc_bandit_kestrel.alive", False)],
                            bundle_id="bnd_real_semantic", generation_intent="Kestrel dies off-screen")
    context = WorldContext.model_validate(ctx)
    bundle = ContentUpdateBundle.model_validate(bundle_raw)
    s1 = context.world_snapshot.model_dump(mode="json")
    candidate = process_bundle(context.world_snapshot, bundle).candidate_world
    cand = candidate.model_dump(mode="json") if candidate is not None else None
    checks = [{"index": i, **check_evidence(f, s1, cand, bundle)} for i, f in enumerate(output.findings)]
    doc = {
        "label": "OFFLINE_REPLAY_OF_RECORDED_REAL_OUTPUT",
        "note": "no model call; recorded raw_text re-checked with the current evidence checker",
        "recorded_call_id": call["call_id"],
        "recorded_prompt": call["prompt"],
        "recorded_evidence_checks": recorded["semantic"]["evidence_checks"],
        "replayed_evidence_checks": checks,
        "replayed_semantic_status_rule": "UNCERTAIN" if any(not c["valid"] for c in checks) else "evidence resolves",
    }
    out = args.run_dir / "offline_replay_semantic_evidence.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"replayed": checks, "status_rule": doc["replayed_semantic_status_rule"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
