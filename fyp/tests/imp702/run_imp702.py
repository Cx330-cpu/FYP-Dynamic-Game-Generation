"""IMP-702 runtime verification: goal environment, checkpoint policy, Human Output Control.

    python3 fyp/tests/imp702/run_imp702.py [--only NAME ...] [--godot PATH] [--output DIR]

Builds one disposable Godot project from the working tree (fyp/ and backend/ excluded),
installs the IMP-501 probe helpers under res://fyp_probe_imp501/ and the IMP-702 probes and
fixtures under res://fyp_probe_imp702/, then runs each probe as its own Godot process from
the main menu. Every probe gets a fresh uvicorn backend (/v1/validate and
/v1/world/update) whose generation mode is mock (the existing scribe) or replay (Human
Output Control script at the model-response boundary); no upstream model is ever called:
FYP_LLM_API_KEY is removed and FYP_LLM_REAL_CALLS=0.

Evidence goes to fyp/results/phase7/imp702/<subdir>/ (one subdirectory per probe): the
probe report (<name>_results.json, re-validated with backend/app), backend audits
(backend-audit/), session telemetry (telemetry/) and logs/. A probe that did not finish is
BLOCKED, never PASS.
"""
import argparse
import collections
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "imp501"))
from run_imp501 import BACKEND, ROOT, build_project, free_port, run_godot, validate_artefacts, write_json, sha256_file  # noqa: E402

import time  # noqa: E402
import urllib.request  # noqa: E402

OUT_ROOT = ROOT / "fyp/results/phase7/imp702"
GOAL, LEGACY = "goal_world_v1", "legacy_arcane_v1"
FIX = HERE / "fixtures"
PRO = "deepseek_pro_integration_diagnostic"

PROBES = {
    "initial_world": dict(probe="initial_world_probe", profile=GOAL, mode="mock", subdir="initial-world", timeout=420),
    "legacy_isolation": dict(probe="legacy_isolation_probe", profile=LEGACY, mode="mock", subdir="legacy-isolation", timeout=420),
    "orb_objective": dict(probe="orb_objective_probe", profile=GOAL, mode="replay", script=FIX / "orb_objective/script.json",
                          subdir="orb-objective", timeout=600),
    "checkpoint_policy": dict(probe="checkpoint_policy_probe", profile=GOAL, mode="mock", subdir="continuous-generation",
                              timeout=600, extra_args=["--fyp-dev-hotkey=1"]),
    "a1_r5_archived": dict(probe="r5_replay_probe", profile=LEGACY, mode="replay", script=FIX / "r5_archived/script.json",
                           limits=PRO, prompt="1.2", subdir="human-control-legacy/a1-archived", timeout=420,
                           extra_args=["--variant=a1"]),
    "a2_r5_corrected": dict(probe="r5_replay_probe", profile=LEGACY, mode="replay", script=FIX / "r5_corrected/script.json",
                            limits=PRO, prompt="1.2", subdir="human-control-legacy/a2-corrected", timeout=600,
                            extra_args=["--variant=a2"]),
    "b1_full_adventure": dict(probe="full_adventure_probe", profile=GOAL, mode="replay", script=FIX / "full_adventure/script.json",
                              prompt="1.2", subdir="human-control-full-adventure", timeout=900),
    "exit_arrival": dict(probe="exit_arrival_probe", profile=GOAL, mode="replay", script=FIX / "real_exit_arrival/script.json",
                         prompt="1.2", subdir="exit-arrival", timeout=420),
    "agent_status_hud": dict(probe="agent_status_hud_probe", profile=GOAL, mode="replay",
                             script=FIX / "orb_objective/script.json", subdir="agent-status-hud", timeout=420,
                             extra_args=["--fyp-agent-hud=1"]),
    # Real-mode client without FYP_LLM_REAL_CALLS=1 or a key: every call is blocked before sending.
    "adventure_dry_run": dict(probe="adventure_dry_run_probe", profile=GOAL, mode="real", prompt="1.2",
                              subdir="single-agent-adventure/dry-run", timeout=600, extra_args=["--fyp-dev-hotkey=1"],
                              backend_env={"FYP_G1_PROFILE": "deepseek_flash_dev", "FYP_G1_SESSION_MODE": "adventure",
                                           "FYP_G1_SESSION_MAX_CALLS": "2", "FYP_G1_SESSION_MAX_COST_USD": "0.03"}),
}


for variant in ("e2e", "retry", "third_attempt", "exhausted", "rejected", "recovery"):
    PROBES[f"g1_opening_{variant}"] = dict(
        probe="g1_opening_probe", profile=GOAL, mode="replay", prompt="1.2",
        script=FIX / f"g1_opening/{variant}.json", subdir=f"g1-opening-{variant}", timeout=180,
        extra_args=[f"--variant={variant}"], backend_env={
            "FYP_G1_OPENING_GATE": "1",
            "FYP_G1_OPENING_MAX_ATTEMPTS": {"rejected": "1", "third_attempt": "3"}.get(variant, "2"),
        },
    )


PROBES["g1_opening_uncapped"] = {
    **PROBES["g1_opening_third_attempt"], "subdir": "g1-opening-uncapped",
    "extra_args": ["--variant=uncapped"],
    "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_G1_UNCAPPED_OPENING": "1"},
}

PROBES["g1_opening_uncapped_cancel"] = {
    **PROBES["g1_opening_exhausted"], "subdir": "g1-opening-uncapped-cancel",
    "extra_args": ["--variant=uncapped_cancel"],
    "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_G1_UNCAPPED_OPENING": "1"},
}


PROBES["g1_opening_dry_run"] = dict(
    probe="g1_opening_probe", profile=GOAL, mode="real", prompt="1.3",
    subdir="g1-opening-dry-run", timeout=180, extra_args=["--variant=dry_run"],
    backend_env={"FYP_G1_OPENING_GATE": "1", "FYP_G1_SESSION_MODE": "adventure",
                 "FYP_G1_SESSION_MAX_CALLS": "5", "FYP_G1_SESSION_MAX_COST_USD": "0.08"},
)


PROBES["g1_opening_cancel"] = dict(
    probe="g1_opening_probe", profile=GOAL, mode="replay", prompt="1.2",
    script=FIX / "g1_opening/e2e.json", subdir="g1-opening-cancel", timeout=180,
    extra_args=["--variant=cancel"], backend_env={"FYP_G1_OPENING_GATE": "1"},
    backend_app="tests.g1_delayed_reply:app",
)


PROBES["g1_opening_timeout"] = {
    **PROBES["g1_opening_cancel"], "subdir": "g1-opening-timeout", "extra_args": ["--variant=timeout"],
    "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_G1_OPENING_MAX_ATTEMPTS": "1", "FYP_TEST_G1_TIMEOUT": "1"},
}


PROBES["g1_opening_budget"] = {
    **PROBES["g1_opening_cancel"], "subdir": "g1-opening-budget", "extra_args": ["--variant=budget"],
    "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_TEST_G1_BUDGET_REFUSAL": "1"},
}


PROBES["g1_opening_uncapped_continuation"] = {
    **PROBES["g1_opening_cancel"], "subdir": "g1-opening-uncapped-continuation",
    "extra_args": ["--variant=uncapped_continuation"],
    "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_G1_UNCAPPED_ADVENTURE": "1",
                    "FYP_G1_UNCAPPED_OPENING": "1", "FYP_TEST_G1_FOLLOWUP_REFUSAL": "1"},
}


for variant in ("followup_auto_retry", "followup_auto_cancel"):
    PROBES[f"g1_{variant}"] = {
        **PROBES["g1_opening_recovery"], "subdir": "g1-" + variant.replace("_", "-"),
        "script": FIX / "g1_opening/followup_auto_retry.json", "extra_args": [f"--variant={variant}"],
        "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_G1_UNCAPPED_ADVENTURE": "1",
                        "FYP_G1_OPENING_MAX_ATTEMPTS": "2"},
    }


PROBES["g1_generation_freeze"] = {
    **PROBES["g1_opening_cancel"], "subdir": "g1-generation-freeze",
    "extra_args": ["--variant=generation_freeze"],
    "backend_env": {"FYP_G1_OPENING_GATE": "1", "FYP_TEST_G1_DELAY_FOLLOWUP": "1"},
}


for branch in ("key", "rumor"):
    PROBES[f"choice_{branch}"] = dict(
        probe="choice_comparison_probe", profile=GOAL, mode="replay", prompt="1.3",
        script=FIX / "choice_comparison/script.json", subdir=f"choice-{branch}", timeout=180,
        extra_args=[f"--variant={branch}"], backend_env={"FYP_G1_OPENING_GATE": "1"},
    )
    PROBES[f"choice_{branch}_recorded"] = {
        **PROBES[f"choice_{branch}"],
        "script": FIX / f"choice_comparison/{branch}.json",
        "subdir": f"choice-{branch}-recorded",
        "extra_args": [f"--variant={branch}", "--recorded=yes"],
    }


def install_imp702(project):
    probe_dir = project / "fyp_probe_imp702"
    (probe_dir / "data").mkdir(parents=True, exist_ok=True)
    for gd in (HERE / "probes").glob("*.gd"):
        shutil.copyfile(gd, probe_dir / gd.name)
        scene = (f'[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://fyp_probe_imp702/{gd.name}" id="1"]\n\n'
                 f'[node name="{gd.stem}" type="Node"]\nscript = ExtResource("1")\n')
        (probe_dir / (gd.stem + ".tscn")).write_text(scene, encoding="utf-8")
    for js in FIX.rglob("*.json"):
        shutil.copyfile(js, probe_dir / "data" / f"{js.parent.name}__{js.name}")
    r5 = ROOT / "fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json"
    write_json(probe_dir / "data/r5_recorded_context.json", json.loads(r5.read_bytes())["world_context"])
    cf = r5.parents[3] / "counterfactual-run2/counterfactual_raw.json"
    write_json(probe_dir / "data/r5_counterfactual_s2.json", json.loads(cf.read_bytes())["artefacts"]["s2_snapshot"])


def audit_row(path, out):
    audit = json.loads(path.read_bytes())
    source = audit.get("generation_source") or {}
    report = (audit.get("validation") or {}).get("validation_report") or {}
    return {"path": str(path.relative_to(out)), "sha256": sha256_file(path), "request_id": audit.get("request_id", ""),
            "termination_status": audit.get("termination_status"), "generation_source": source.get("label"),
            "replay_decision": source.get("decision"), "replay_step": source.get("step_id"),
            "conflict_subtypes": sorted({c.get("subtype") for c in report.get("conflicts", [])}),
            "model_call_mode": (audit.get("model_call") or {}).get("mode"),
            "model_call_status": (audit.get("model_call") or {}).get("status"),
            "calls_sent": int((audit.get("budget") or {}).get("calls_sent") or 0),
            "input_size": (audit.get("model_call") or {}).get("input_size"),
            "response_chars": len((audit.get("model_call") or {}).get("raw_text") or ""),
            "max_input_tokens": ((audit.get("budget") or {}).get("limits") or {}).get("max_input_tokens"),
            "world_version": ((audit.get("world_context") or {}).get("world_snapshot") or {}).get("world_version")}


def start_backend(logs, python, env_extra, backend_app="app.main:app"):
    port = free_port()
    log = (logs / "uvicorn.log").open("wb")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **env_extra)
    env.pop("FYP_LLM_API_KEY", None)
    proc = subprocess.Popen([python, "-m", "uvicorn", backend_app, "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "info"], cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT, env=env)
    url = f"http://127.0.0.1:{port}"
    for _ in range(160):
        try:
            with urllib.request.urlopen(url + "/v1/health", timeout=1) as r:
                return proc, url, json.loads(r.read())
        except Exception:  # noqa: BLE001 - still starting
            if proc.poll() is not None:
                break
            time.sleep(0.25)
    proc.kill()
    raise RuntimeError(f"uvicorn did not start; see {logs / 'uvicorn.log'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--godot", default=os.environ.get("GODOT_BIN") or "/Applications/Godot.app/Contents/MacOS/Godot")
    ap.add_argument("--output", type=Path, default=OUT_ROOT)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--keep-temp", action="store_true")
    ap.add_argument("--backend-python", default=str(BACKEND / ".venv/bin/python"))
    args = ap.parse_args()
    # The backend runs in backend/; a relative evidence directory would land under backend/.
    args.output = args.output.resolve()
    os.environ.pop("FYP_LLM_API_KEY", None)
    os.environ["FYP_LLM_REAL_CALLS"] = "0"
    selected = {k: v for k, v in PROBES.items() if args.only is None or k in args.only}
    tmp = Path(tempfile.mkdtemp(prefix="imp702_"))
    summary = {"task": "IMP-702", "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "godot": subprocess.run([args.godot, "--version"], capture_output=True, text=True, timeout=30).stdout.strip(),
               "upstream_llm_calls": 0, "probes": {}}
    try:
        project, _ = build_project(tmp)
        install_imp702(project)
        import_logs = args.output / "runtime-tests/logs"
        import_logs.mkdir(parents=True, exist_ok=True)
        profile = tmp / "profile"
        profile.mkdir()
        base_env = dict(os.environ, HOME=str(profile), CFFIXED_USER_HOME=str(profile), XDG_DATA_HOME=str(profile / "data"),
                        XDG_CONFIG_HOME=str(profile / "config"), XDG_CACHE_HOME=str(profile / "cache"))
        for stage in ("cold_import", "warm_import"):
            meta, _ = run_godot(args.godot, project, ["--headless", "--path", str(project), "--import"],
                                import_logs / f"{stage}.log", dict(base_env, FYP_WORLD_PROFILE=GOAL), 900, kill_on_parse_error=False)
            summary["probes"][stage] = {"exit": meta["exit"], "script_errors": meta["script_errors"][:10]}
        for key, spec in selected.items():
            out = args.output / spec["subdir"]
            if out.exists():
                shutil.rmtree(out)
            logs = out / "logs"
            logs.mkdir(parents=True)
            backend_env = {"FYP_G1_MODE": spec["mode"], "FYP_G1_EVIDENCE_DIR": str(out / "backend-audit"),
                           "FYP_LLM_REAL_CALLS": "0", "WEB_CONCURRENCY": "1"}
            if spec.get("script"):
                backend_env["FYP_G1_REPLAY_SCRIPT"] = str(spec["script"])
            if spec.get("limits"):
                backend_env["FYP_G1_REPLAY_LIMITS"] = spec["limits"]
            if spec.get("prompt"):
                backend_env["FYP_G1_PROMPT_VERSION"] = spec["prompt"]
            backend_env.update(spec.get("backend_env", {}))
            server, url, health = start_backend(logs, args.backend_python, backend_env, spec.get("backend_app", "app.main:app"))
            raw_dir = tmp / "raw" / key
            raw_dir.mkdir(parents=True)
            env = dict(base_env, FYP_WORLD_PROFILE=spec["profile"], FYP_TELEMETRY_DIR=str(out / "telemetry"),
                       FYP_G1_SESSION_MODE=spec.get("backend_env", {}).get("FYP_G1_SESSION_MODE", ""))
            for key_name in ("FYP_G1_OPENING_GATE", "FYP_G1_OPENING_MAX_ATTEMPTS", "FYP_G1_UNCAPPED_OPENING",
                             "FYP_G1_SESSION_MAX_CALLS", "FYP_G1_UNCAPPED_ADVENTURE"):
                env[key_name] = backend_env.get(key_name, "")
            if backend_env.get("FYP_G1_OPENING_GATE") == "1":
                env["FYP_G1_MODE"] = spec["mode"]
            user = [f"--out={raw_dir}", f"--name={key}", f"--backend={url}", *spec.get("extra_args", [])]
            try:
                meta, text = run_godot(args.godot, project, ["--headless", "--path", str(project), "--fixed-fps", "60",
                                                             f"res://fyp_probe_imp702/{spec['probe']}.tscn", "--", *user],
                                       logs / "engine.log", env, spec["timeout"])
            finally:
                server.terminate()
                server.wait(timeout=10)
            meta["completed"] = "FYP_IMP501_DONE" in text
            meta["status"] = "COMPLETED" if meta["completed"] and meta["exit"] == 0 else "BLOCKED"
            raw_path = raw_dir / f"{key}_raw.json"
            entry = {"status": meta["status"], "seconds": meta.get("seconds"), "exit": meta["exit"],
                     "script_errors": meta["script_errors"][:10], "backend_mode": spec["mode"], "profile": spec["profile"],
                     "replay_script": str(spec["script"].relative_to(ROOT)) if spec.get("script") else None,
                     "backend_health": health}
            if raw_path.exists():
                raw = json.loads(raw_path.read_bytes())
                raw["python_revalidation"] = validate_artefacts(raw)
                raw["probe_run"] = meta
                raw["provenance"] = "GODOT_RUNTIME_EXPORTED"
                write_json(out / f"{key}_results.json", raw)
                counts = collections.Counter(c["status"] for c in raw.get("checks", []))
                reval = collections.Counter(v.get("status") for v in raw["python_revalidation"].values())
                fails = [c["id"] for c in raw.get("checks", []) if c["status"] != "PASS"]
                entry.update(checks=dict(counts), failed_checks=fails, python_revalidation=dict(reval))
            audits = sorted(p for p in (out / "backend-audit").rglob("*.json") if p.parent.name != "sessions") \
                if (out / "backend-audit").exists() else []
            entry["backend_audits"] = sorted((audit_row(p, out) for p in audits), key=lambda r: r["request_id"])
            entry["session_ledgers"] = [json.loads(p.read_bytes()) for p in sorted((out / "backend-audit").rglob("sessions/*.json"))] \
                if (out / "backend-audit").exists() else []
            entry["upstream_calls"] = sum(r["calls_sent"] for r in entry["backend_audits"] if r["model_call_mode"] == "REAL_MODEL_CALL")
            summary["upstream_llm_calls"] += entry["upstream_calls"]
            write_json(out / "run_summary.json", entry)
            summary["probes"][key] = entry
            print(f"{key}: {entry['status']} checks={entry.get('checks')} fails={entry.get('failed_checks')} "
                  f"reval={entry.get('python_revalidation')} script_errors={len(meta['script_errors'])}", flush=True)
    finally:
        if not args.keep_temp:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print("kept", tmp)
    path = args.output / "runtime-tests" / ("summary.json" if args.only is None else f"summary_{'_'.join(sorted(selected))}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, summary)
    ok = all(v.get("status") == "COMPLETED" and not v.get("failed_checks") for k, v in summary["probes"].items() if k in selected)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
