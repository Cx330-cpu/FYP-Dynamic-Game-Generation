"""Isolated replay of one specified human edit on IMP-701 round 4. No model access."""
import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "imp501"))
from run_imp501 import BACKEND, ROOT, build_project, run_godot, start_backend, validate_artefacts, write_json
from app.api.validate import build_envelope

SOURCE = ROOT / "fyp/results/phase7/imp701/pro-integration-20261204/live/requests/real/f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json"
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
    bundle = copy.deepcopy(original["b0"])
    op = bundle["operations"][1]
    if op["op_id"] != "op_update_dialogue_warden_talk" or op["patch"]["nodes"]["__DELETE__"] is not None:
        raise ValueError("archived proposal does not contain the reviewed null member")
    del op["patch"]["nodes"]["__DELETE__"]
    provenance = {"label": LABEL, "original_request_id": original["request_id"], "llm_called": False}
    env = build_envelope(context, bundle, provenance)
    write_json(out / "corrected_envelope.json", env)
    if not env["overall_valid"]:
        return 1
    with tempfile.TemporaryDirectory(prefix="imp701-round4-") as tmp:
        root = Path(tmp)
        project, _ = build_project(root)
        probe = project / "fyp_probe_imp501"
        shutil.copyfile(HERE / "round4_counterfactual.gd", probe / "round4_counterfactual.gd")
        scene = "round4_counterfactual.tscn"
        (probe / scene).write_text((probe / "vertical_slice_probe.tscn").read_text().replace("vertical_slice_probe", "round4_counterfactual"))
        write_json(probe / "data/recorded_context.json", context)
        shutil.copyfile(out / "corrected_envelope.json", probe / "data/corrected_envelope.json")
        profile = root / "profile"
        profile.mkdir()
        gd_env = dict(os.environ, CFFIXED_USER_HOME=str(profile), XDG_DATA_HOME=str(profile / "data"),
                      XDG_CONFIG_HOME=str(profile / "config"), XDG_CACHE_HOME=str(profile / "cache"))
        command = ["--headless", "--path", str(project)]
        for stage in ("cold_import", "warm_import"):
            run_godot(args.godot, project, command + ["--import"], logs / (stage + ".log"), gd_env, 180, kill_on_parse_error=False)
        server, url, _ = start_backend(logs, str(BACKEND / ".venv/bin/python"))
        try:
            meta, _ = run_godot(args.godot, project, command + ["--max-fps", "120", "res://fyp_probe_imp501/" + scene,
                "--", "--out=" + str(out), "--name=counterfactual", "--backend=" + url], logs / "engine.log", gd_env, 150)
        finally:
            server.terminate()
            server.wait(timeout=10)
    raw = json.loads((out / "counterfactual_raw.json").read_bytes())
    checks = {c["id"]: c["status"] for c in raw["checks"]}
    verified = validate_artefacts(raw)
    passed = (set(checks) == {"menu", "play", "seed", "exact_context", "commit", "s2_hash", "choices", "thanks", "guide", "gameplay"}
              and set(checks.values()) == {"PASS"} and all(x["status"] == "PASS" for x in verified.values())
              and not meta["script_errors"] and meta["exit"] == 0 and not (out / "unexpected_generation").exists())
    write_json(out / "summary.json", dict(label=LABEL, original_request_id=original["request_id"], passed=passed,
        human_edit={"op": "remove", "path": "/operations/1/patch/nodes/__DELETE__", "previous_value": None},
        checks=checks, python_verification=verified, engine=meta, provider_calls=0, counts_as_rq2=False))
    print(checks, passed)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
