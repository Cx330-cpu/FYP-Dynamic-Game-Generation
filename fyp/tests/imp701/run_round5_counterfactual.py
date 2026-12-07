"""Isolated Round-5 human-corrected counterfactual. No upstream LLM calls."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "imp501"))
from run_imp501 import BACKEND, ROOT, build_project, run_godot, start_backend, validate_artefacts, write_json

SOURCE = ROOT / (
    "fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/"
    "64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json"
)
DIAG = ROOT / "fyp/results/phase7/imp701/pro-v1_2-round5-20261204/functional-diagnosis"
LABEL = "HUMAN_CORRECTED_DIAGNOSTIC_BUNDLE"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--godot", default="/Applications/Godot.app/Contents/MacOS/Godot")
    args = parser.parse_args()
    os.environ.pop("FYP_LLM_API_KEY", None)
    os.environ.update(FYP_LLM_REAL_CALLS="0", FYP_G1_MODE="mock", FYP_G1_SINGLE_CHECKPOINT="1", WEB_CONCURRENCY="1")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()
    os.environ["FYP_G1_EVIDENCE_DIR"] = str(out / "unexpected_generation")

    original = json.loads(SOURCE.read_bytes())
    context = original["world_context"]
    envelope = json.loads((DIAG / "corrected_envelope.json").read_text(encoding="utf-8"))
    diff = json.loads((DIAG / "human_edit_diff.json").read_text(encoding="utf-8"))
    if not envelope.get("overall_valid"):
        write_json(out / "summary.json", {"label": LABEL, "passed": False, "reason": "corrected envelope not overall_valid"})
        return 1
    write_json(out / "corrected_envelope.json", envelope)
    write_json(out / "human_edit_diff.json", diff)

    with tempfile.TemporaryDirectory(prefix="imp701-round5-") as tmp:
        root = Path(tmp)
        project, _ = build_project(root)
        probe = project / "fyp_probe_imp501"
        shutil.copyfile(HERE / "round5_counterfactual.gd", probe / "round5_counterfactual.gd")
        scene = "round5_counterfactual.tscn"
        (probe / scene).write_text(
            (probe / "vertical_slice_probe.tscn").read_text().replace("vertical_slice_probe", "round5_counterfactual")
        )
        write_json(probe / "data/recorded_context.json", context)
        shutil.copyfile(out / "corrected_envelope.json", probe / "data/corrected_envelope.json")
        profile = root / "profile"
        profile.mkdir()
        gd_env = dict(
            os.environ,
            CFFIXED_USER_HOME=str(profile),
            XDG_DATA_HOME=str(profile / "data"),
            XDG_CONFIG_HOME=str(profile / "config"),
            XDG_CACHE_HOME=str(profile / "cache"),
        )
        command = ["--headless", "--path", str(project)]
        for stage in ("cold_import", "warm_import"):
            run_godot(args.godot, project, command + ["--import"], logs / (stage + ".log"), gd_env, 180, kill_on_parse_error=False)
        server, url, _ = start_backend(logs, str(BACKEND / ".venv/bin/python"))
        try:
            meta, _ = run_godot(
                args.godot,
                project,
                command
                + [
                    "--max-fps",
                    "120",
                    "res://fyp_probe_imp501/" + scene,
                    "--",
                    "--out=" + str(out),
                    "--name=counterfactual",
                    "--backend=" + url,
                ],
                logs / "engine.log",
                gd_env,
                180,
            )
        finally:
            server.terminate()
            server.wait(timeout=10)

    raw = json.loads((out / "counterfactual_raw.json").read_bytes())
    checks = {c["id"]: c["status"] for c in raw["checks"]}
    verified = validate_artefacts(raw)
    required = {
        "menu",
        "play",
        "seed",
        "exact_context",
        "herb_completed_s1",
        "herb_reward_s1",
        "commit",
        "s2_hash",
        "herb_preserved_s2",
        "fire_quest_defined",
        "got_key",
        "turn_in_clicked",
        "fire_completed",
        "herb_still_completed",
        "rewards_retained",
    }
    passed = (
        required.issubset(checks)
        and all(checks[k] == "PASS" for k in required)
        and all(x["status"] == "PASS" for x in verified.values())
        and not meta["script_errors"]
        and meta["exit"] == 0
        and not (out / "unexpected_generation").exists()
    )
    write_json(
        out / "summary.json",
        {
            "label": LABEL,
            "ncc_id": "NCC-IMP701-R5",
            "original_request_id": original["request_id"],
            "passed": passed,
            "counts_as_llm_success": False,
            "counts_as_rq2": False,
            "human_edit": diff,
            "checks": checks,
            "python_verification": verified,
            "engine": meta,
            "provider_calls": 0,
        },
    )
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
