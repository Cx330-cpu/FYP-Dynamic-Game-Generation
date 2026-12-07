"""Drive the 701 entry in Godot 4.3 against uvicorn. Real mode is explicit and single-shot."""
from contextlib import nullcontext
import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

from poll_faults import poll_faults

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "imp501"))
from run_imp501 import BACKEND, build_project, load, run_godot, start_backend, validate_artefacts, write_json


CASES = ("normal", "advance", "reset", "rollback", "transient", "disconnect", "late", "deadline")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default="/Applications/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--scenario", choices=("coin_pickup", "quest_milestone"), default="coin_pickup")
    parser.add_argument("--case", action="append", choices=CASES, help="select a mock probe; default runs all")
    args = parser.parse_args()
    if args.real and args.case:
        parser.error("--case applies to mock runs only")
    if args.scenario == "quest_milestone" and args.case:
        parser.error("--case applies to coin_pickup scenario only")
    mode = "real" if args.real else "mock"
    if args.real and os.environ.get("FYP_LLM_REAL_CALLS") != "1":
        parser.error("real run needs explicit researcher authorization and FYP_LLM_REAL_CALLS=1")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    logs = out / "logs"
    logs.mkdir()
    os.environ.update(FYP_G1_MODE=mode, FYP_G1_EVIDENCE_DIR=str(out / "requests"))
    if args.real or args.scenario == "quest_milestone":
        os.environ["FYP_G1_SINGLE_CHECKPOINT"] = "1"
    if not args.real:
        os.environ["FYP_LLM_REAL_CALLS"] = "0"
    probe_stem = "quest_milestone_probe" if args.scenario == "quest_milestone" else "checkpoint_probe"
    with tempfile.TemporaryDirectory(prefix="g1-engine-") as tmp:
        root = Path(tmp)
        project, _ = build_project(root)
        probe = project / f"fyp_probe_imp501/{probe_stem}.gd"
        shutil.copyfile(HERE / probe.name, probe)
        scene = probe.with_suffix(".tscn")
        scene.write_text((probe.parent / "vertical_slice_probe.tscn").read_text().replace("vertical_slice_probe", probe_stem))
        profile = root / "profile"
        profile.mkdir()
        env = dict(os.environ, CFFIXED_USER_HOME=str(profile), XDG_DATA_HOME=str(profile / "data"),
                   XDG_CONFIG_HOME=str(profile / "config"), XDG_CACHE_HOME=str(profile / "cache"))
        summary = {"scenario": args.scenario, "mode": mode}
        for stage in ("cold_import", "warm_import"):
            meta, _ = run_godot(args.godot, project, ["--headless", "--path", str(project), "--import"],
                                logs / (stage + ".log"), env, 180, kill_on_parse_error=False)
            summary[stage] = meta
        server, url, _ = start_backend(logs, str(BACKEND / ".venv/bin/python"))
        ok = True
        run_cases = (
            ["quest_real"] if (args.scenario == "quest_milestone" and args.real)
            else ["quest_mock"] if args.scenario == "quest_milestone"
            else ["real"] if args.real
            else (args.case or CASES)
        )
        try:
            for case in run_cases:
                command = ["--headless", "--path", str(project), "--max-fps", "120", "res://fyp_probe_imp501/" + scene.name,
                           "--", f"--out={out}", f"--name={case}", f"--backend={url}"]
                drops = {"disconnect": 3, "transient": 1}.get(case, 0)
                transport = poll_faults(url, case, out) if drops or case in ("late", "deadline") else nullcontext((url, []))
                with transport as (endpoint, faults):
                    command[-1] = f"--backend={endpoint}"
                    meta, _ = run_godot(args.godot, project, command, logs / (case + ".log"), env, 150)
                meta["dropped_polls"] = len(faults)
                path = out / (case + "_raw.json")
                report = load(path) if path.exists() else {}
                checks = {c["id"]: c["status"] for c in report.get("checks", [])}
                verification = validate_artefacts(report)
                passed = bool(checks) and all(s == "PASS" for s in checks.values()) and not meta["script_errors"] and meta["exit"] == 0
                passed &= len(faults) == drops
                passed &= all(v["status"] == "PASS" for v in verification.values())
                summary[case] = dict(meta, checks=checks, python_revalidation=verification, passed=passed)
                print(case, passed, checks, flush=True)
                ok &= passed
        finally:
            server.terminate()
            server.wait(timeout=10)
            write_json(out / "summary.json", summary)
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
