"""IMP-702 real Single-Agent adventure smoke run in goal_world_v1 (makes real model calls).

    python3 fyp/tests/imp702/run_real_adventure.py --authorize "NAME YYYY-MM-DD"
        [--rounds 6] [--max-calls 12] [--max-input-tokens 120000] [--max-output-tokens 8192]
        [--max-wall-clock-s 150] [--max-cost-usd X] [--profile deepseek_flash_dev] [--prompt 1.2] [--dry-run]

Builds the disposable IMP-702 Godot project (run_imp702.install_imp702), starts one uvicorn
backend with FYP_G1_MODE=real, FYP_G1_SESSION_MODE=adventure and FYP_LLM_REAL_CALLS=1, and runs
adventure_real_probe headless. FYP_LLM_API_KEY comes from the shell or the gitignored repo-root
.env and is passed to the backend only (never to Godot, never printed; audits are redacted).
Every checkpoint is one SingleAgentBaseline call (no retry) under the per-call overrides of
adventure_session.adventure_per_call_limits; the session caps calls and worst-case cost (default:
max_calls x the per-call ceiling at the profile pricing). Nothing is replayed or
authored: model output that fails validation stays rejected.

Evidence: fyp/results/phase7/imp702/single-agent-adventure/real-smoke-<UTC>/.
"""
import argparse
import collections
import datetime as dt
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_imp702 import GOAL, OUT_ROOT, audit_row, install_imp702  # noqa: E402
from run_imp501 import BACKEND, ROOT, build_project, free_port, run_godot, validate_artefacts, write_json  # noqa: E402


def api_key():
    key = os.environ.get("FYP_LLM_API_KEY", "")
    env_file = ROOT / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.strip().partition("=")
            if sep and name == "FYP_LLM_API_KEY":
                key = value.strip().strip('"').strip("'")
    return key


def per_call_ceiling(profile, overrides):
    code = ("import json, os\nfrom app.services.adventure_session import adventure_per_call_limits\n"
            "from app.services.single_agent import REAL_PROFILE_LIMITS, development_client\n"
            "p = os.environ['FYP_G1_PROFILE']\n"
            "l = adventure_per_call_limits(REAL_PROFILE_LIMITS[p], development_client('real', p).profile.pricing)\n"
            "print(json.dumps(l.model_dump()))")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", FYP_G1_PROFILE=profile, FYP_G1_SESSION_MODE="adventure", **overrides)
    env.pop("FYP_LLM_API_KEY", None)
    out = subprocess.run([str(BACKEND / ".venv/bin/python"), "-B", "-c", code], cwd=BACKEND, env=env,
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def start_backend(logs, env_extra, key):
    port = free_port()
    log = (logs / "uvicorn.log").open("wb")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **env_extra, FYP_LLM_API_KEY=key)
    proc = subprocess.Popen([str(BACKEND / ".venv/bin/python"), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                             "--port", str(port), "--log-level", "info"], cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT, env=env)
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
    ap.add_argument("--authorize", required=True, help='researcher authorisation, e.g. "NAME 2026-12-05"')
    ap.add_argument("--rounds", type=int, default=6, help="checkpoints after the opening the probe tries to reach")
    ap.add_argument("--max-calls", type=int, default=12)
    ap.add_argument("--max-input-tokens", type=int, default=120000)
    ap.add_argument("--max-output-tokens", type=int, default=8192)
    ap.add_argument("--max-wall-clock-s", type=int, default=150)
    ap.add_argument("--max-cost-usd", type=float, default=None)
    ap.add_argument("--profile", default="deepseek_flash_dev")
    ap.add_argument("--prompt", default="1.2")
    ap.add_argument("--godot", default=os.environ.get("GODOT_BIN") or "/Applications/Godot.app/Contents/MacOS/Godot")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--dry-run", action="store_true", help="same chain with real calls blocked before sending (no key, no cost)")
    args = ap.parse_args()
    key = "" if args.dry_run else api_key()
    if not key and not args.dry_run:
        sys.exit("FYP_LLM_API_KEY is not set (shell or repo-root .env)")
    overrides = {"FYP_G1_SESSION_MAX_INPUT_TOKENS": str(args.max_input_tokens),
                 "FYP_G1_SESSION_MAX_OUTPUT_TOKENS": str(args.max_output_tokens),
                 "FYP_G1_SESSION_MAX_WALL_CLOCK_S": str(args.max_wall_clock_s)}
    per_call = per_call_ceiling(args.profile, overrides)
    max_cost = args.max_cost_usd if args.max_cost_usd is not None \
        else math.ceil(args.max_calls * per_call["max_cost"] * 1e5) / 1e5

    kind = "dry-smoke" if args.dry_run else "real-smoke"
    out = OUT_ROOT / "single-agent-adventure" / f"{kind}-{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}"
    logs = out / "logs"
    logs.mkdir(parents=True)
    backend_env = {"FYP_G1_MODE": "real", "FYP_G1_PROFILE": args.profile, "FYP_G1_PROMPT_VERSION": args.prompt,
                   "FYP_G1_SESSION_MODE": "adventure", "FYP_G1_SESSION_MAX_CALLS": str(args.max_calls),
                   "FYP_G1_SESSION_MAX_COST_USD": str(max_cost), "FYP_G1_SESSION_MAX_SESSIONS": "1",
                   **overrides, "FYP_G1_EVIDENCE_DIR": str(out / "backend-audit"), "FYP_LLM_REAL_CALLS": "0" if args.dry_run else "1",
                   "WEB_CONCURRENCY": "1"}
    for name in ("FYP_G1_REPLAY_SCRIPT", "FYP_G1_REPLAY_LIMITS"):
        os.environ.pop(name, None)
    config = {"task": "IMP-702 real Single-Agent adventure smoke run", "kind": kind, "authorised_by": args.authorize,
              "started_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "world_profile": GOAL, "g1_profile": args.profile, "prompt_version": args.prompt, "rounds": args.rounds,
              "session_limits": {"max_sessions": 1, "max_calls": args.max_calls, "max_cost_usd": max_cost},
              "per_call_limits": per_call, "backend_env": {k: v for k, v in backend_env.items() if "KEY" not in k}}
    write_json(out / "run_config.json", config)
    print(json.dumps(config, ensure_ascii=False, indent=1), flush=True)

    tmp = Path(tempfile.mkdtemp(prefix="imp702_real_"))
    summary = dict(config)
    try:
        project, _ = build_project(tmp)
        install_imp702(project)
        profile = tmp / "profile"
        profile.mkdir()
        base_env = dict(os.environ, HOME=str(profile), CFFIXED_USER_HOME=str(profile), XDG_DATA_HOME=str(profile / "data"),
                        XDG_CONFIG_HOME=str(profile / "config"), XDG_CACHE_HOME=str(profile / "cache"))
        base_env.pop("FYP_LLM_API_KEY", None)
        for stage in ("cold_import", "warm_import"):
            run_godot(args.godot, project, ["--headless", "--path", str(project), "--import"], logs / f"{stage}.log",
                      dict(base_env, FYP_WORLD_PROFILE=GOAL), 900, kill_on_parse_error=False)
        server, url, health = start_backend(logs, backend_env, key)
        raw_dir = tmp / "raw"
        raw_dir.mkdir()
        env = dict(base_env, FYP_WORLD_PROFILE=GOAL, FYP_TELEMETRY_DIR=str(out / "telemetry"), FYP_G1_SESSION_MODE="adventure")
        user = [f"--out={raw_dir}", "--name=adventure_real", f"--backend={url}", "--fyp-dev-hotkey=1", f"--rounds={args.rounds}"]
        try:
            meta, text = run_godot(args.godot, project, ["--headless", "--path", str(project), "--fixed-fps", "60",
                                                         "res://fyp_probe_imp702/adventure_real_probe.tscn", "--", *user],
                                   logs / "engine.log", env, args.timeout)
        finally:
            server.terminate()
            server.wait(timeout=30)
        meta["completed"] = "FYP_IMP501_DONE" in text
        summary.update(status="COMPLETED" if meta["completed"] and meta["exit"] == 0 else "BLOCKED", seconds=meta.get("seconds"),
                       exit=meta["exit"], script_errors=meta["script_errors"][:10], backend_health=health)
        raw_path = raw_dir / "adventure_real_raw.json"
        if raw_path.exists():
            raw = json.loads(raw_path.read_bytes())
            raw["python_revalidation"] = validate_artefacts(raw)
            raw["probe_run"] = meta
            raw["provenance"] = "GODOT_RUNTIME_EXPORTED"
            write_json(out / "adventure_real_results.json", raw)
            summary.update(checks=dict(collections.Counter(c["status"] for c in raw.get("checks", []))),
                           failed_checks=[c["id"] for c in raw.get("checks", []) if c["status"] != "PASS"],
                           python_revalidation=dict(collections.Counter(v.get("status") for v in raw["python_revalidation"].values())),
                           probe_summary={k: raw.get(k) for k in ("generations", "committed", "budget_exhausted", "orbs",
                                                                  "goal_achieved", "notes")})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    audit_dir = out / "backend-audit"
    audits = sorted(p for p in audit_dir.rglob("*.json") if p.parent.name != "sessions") if audit_dir.exists() else []
    rows = sorted((audit_row(p, out) for p in audits), key=lambda r: r["request_id"])
    budgets = [(json.loads(p.read_bytes()).get("budget") or {}) for p in audits]
    summary["backend_audits"] = rows
    summary["session_ledgers"] = [json.loads(p.read_bytes()) for p in sorted(audit_dir.rglob("sessions/*.json"))] if audit_dir.exists() else []
    summary["real_calls_sent"] = sum(r["calls_sent"] for r in rows if r["model_call_mode"] == "REAL_MODEL_CALL")
    summary["provider_tokens"] = {"input": sum(int(b.get("input_tokens_used") or 0) for b in budgets),
                                  "output": sum(int(b.get("output_tokens_used") or 0) for b in budgets)}
    summary["cost_usd_estimated"] = round(sum(float(b.get("cost_used") or 0) for b in budgets), 8)
    summary["termination_statuses"] = dict(collections.Counter(r["termination_status"] for r in rows))
    write_json(out / "run_summary.json", summary)
    print(json.dumps({k: summary.get(k) for k in ("status", "checks", "failed_checks", "real_calls_sent", "cost_usd_estimated",
                                                  "termination_statuses", "probe_summary")}, ensure_ascii=False, indent=1))
    print("evidence:", out.relative_to(ROOT))
    return 0 if summary.get("status") == "COMPLETED" else 1


if __name__ == "__main__":
    sys.exit(main())
