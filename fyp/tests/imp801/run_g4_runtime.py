"""Run the Godot G4 development probe against the normal app and scripted model boundary."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "imp702"))
import run_imp702
from tests.g4_fixture import scenarios


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend-python", type=Path, default=Path(sys.executable))
    parser.add_argument("--godot", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    fixture = output / "scripted_model_responses.json"
    fixture.write_text(json.dumps(scenarios(), ensure_ascii=False, indent=2), encoding="utf-8")
    rejected_fixture = output / "scripted_invalid_responses.json"
    rejected = scenarios()
    rejected["opening_completed"]["outputs"]["narrative"]["operations"][0]["domain"] = "items"
    rejected_fixture.write_text(json.dumps(rejected, ensure_ascii=False, indent=2), encoding="utf-8")
    os.environ.update(FYP_GENERATION_ARCHITECTURE="G4", FYP_G4_MODE="mock")
    for name, subdir, script, extra_args in (
        ("g4_runtime", "g4-runtime", fixture, []),
        ("g4_rejected", "g4-rejected", rejected_fixture, ["--variant=rejected"]),
    ):
        run_imp702.PROBES[name] = dict(probe="g4_runtime_probe", profile=run_imp702.GOAL,
                                     mode="mock", subdir=subdir, timeout=180, extra_args=extra_args, backend_env={
                                         "FYP_G4_MOCK_SCRIPT": str(script),
                                         "FYP_G4_EVIDENCE_DIR": str(output / subdir / "backend-audit"),
                                     })
    sys.argv = [sys.argv[0], "--only", "g4_runtime", "g4_rejected", "--output", str(output), "--backend-python",
                str(args.backend_python.absolute())]
    if args.godot:
        sys.argv.extend(["--godot", str(args.godot)])
    code = run_imp702.main()
    if code:
        return code
    raw = json.loads((output / "g4-runtime/g4_runtime_results.json").read_bytes())
    audits = [json.loads(path.read_bytes()) for path in sorted(output.glob("g4-runtime/backend-audit/mock/*.json"))]
    assert sorted(audit["termination_status"] for audit in audits) == [
        "NO_UPDATE_DECLARED", "VALIDATED_UPDATE", "VALIDATED_UPDATE",
    ]
    assert all(call["mode"] == "MOCK_MODEL_CALL" for audit in audits for call in audit["model_calls"])
    opening = next(audit for audit in audits if audit.get("opening_playability"))
    assert opening["plan_attempts"][0]["waves"] == [["narrative", "world"], ["quest"]]
    assert opening["execution_trace"]["total_llm_calls"] == 5
    assert opening["execution_trace"]["termination_status"] == "CANDIDATE_READY"
    assert raw["python_revalidation"] and all(row["status"] == "PASS" for row in raw["python_revalidation"].values())
    rejected_audit, = (json.loads(path.read_bytes()) for path in output.glob("g4-rejected/backend-audit/mock/*.json"))
    assert all(call["mode"] == "MOCK_MODEL_CALL" for call in rejected_audit["model_calls"])
    assert rejected_audit["execution_trace"]["rq1_replan_count"] == 1
    assert rejected_audit["execution_trace"]["termination_status"] == "REJECTED_KEEP_S1"
    assert all(attempt["errors"][-1]["code"] == "DOWNSTREAM_BLOCKED" for attempt in rejected_audit["plan_attempts"])
    assert "b0" not in rejected_audit
    return 0


if __name__ == "__main__":
    sys.exit(main())
