"""IMP-501 runtime verification: dynamic content runtime and atomic patch application.

    python fyp/tests/imp501/run_imp501.py [--godot PATH] [--output DIR] [--only NAME ...] [--keep-temp]

Builds a disposable Godot project from the current working tree (tracked plus
untracked, non-ignored game files), adds the IMP-501 probes under
res://fyp_probe_imp501/ together with the MANUAL_TEST_BUNDLE inputs of
fyp/tests/imp501/bundles/, starts the real FastAPI service (uvicorn, POST
/v1/validate, deterministic, no LLM) and runs each probe as a separate Godot
process from the main menu. Each probe drives the shipped game (SceneManager,
interaction signals, HurtBox damage, Dialogue Manager balloon) and the real chain
CheckpointClient -> /v1/validate (Python Shared Validator) -> AtomicPatchApplier.

Every snapshot and WorldContext a probe exports is re-validated with the production
Python code (backend/app); every S2 is re-derived from the validator's candidate.
Provenance: GODOT_RUNTIME_EXPORTED (produced by the running game) or
MANUAL_TEST_BUNDLE / SYNTHETIC_ADVERSARIAL_BUNDLE (prepared update inputs).
A probe that did not run is reported as BLOCKED, never as PASS.
"""
import argparse
import collections
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BACKEND = ROOT / "backend"
DEFAULT_OUT = ROOT / "fyp/results/phase5/imp501"
GODOT_TAG = "GODOT_RUNTIME_EXPORTED"

sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "imp401"))
sys.path.insert(0, str(HERE.parent / "original_game"))
sys.path.insert(0, str(BACKEND))
from run_tests import collect_source  # noqa: E402
from run_imp401 import run_godot, write_json, load, sha256_file  # noqa: E402

from app.core.hashing import compute_world_state_hash  # noqa: E402
from app.contracts.world import WorldSnapshot  # noqa: E402
from app.services.godot_export_validation import validate_world_context, validate_world_snapshot  # noqa: E402

PROBES = {
    "applier_core": ("applier_core_probe", 420),
    "vertical_slice": ("vertical_slice_probe", 600),
    "dynamic_region": ("dynamic_region_probe", 600),
    "world_events": ("world_events_probe", 600),
    "seven_domain_integration": ("seven_domain_probe", 900),
    "reset_isolation": ("reset_isolation_probe", 600),
}
STAGE_FOR = {"S1": "S1_POST_PLAYER_ACTION", "S2": "S2_COMMITTED", "S0": "S0_PRE_PLAYER_ACTION"}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_backend(logs, python):
    port = free_port()
    log = (logs / "uvicorn.log").open("wb")
    proc = subprocess.Popen([python, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "info"],
                            cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    url = f"http://127.0.0.1:{port}"
    for _ in range(120):
        try:
            with urllib.request.urlopen(url + "/v1/health", timeout=1) as r:
                return proc, url, json.loads(r.read())
        except Exception:  # noqa: BLE001 - still starting
            time.sleep(0.25)
    proc.kill()
    raise RuntimeError("uvicorn did not start; see logs/uvicorn.log")


def install_probes(project):
    probe_dir = project / "fyp_probe_imp501"
    (probe_dir / "data").mkdir(parents=True, exist_ok=True)
    for gd in (HERE / "probes").glob("*.gd"):
        shutil.copyfile(gd, probe_dir / gd.name)
        scene = (f'[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://fyp_probe_imp501/{gd.name}" id="1"]\n\n'
                 f'[node name="{gd.stem}" type="Node"]\nscript = ExtResource("1")\n')
        (probe_dir / (gd.stem + ".tscn")).write_text(scene, encoding="utf-8")
    for js in (HERE / "bundles").glob("*.json"):
        shutil.copyfile(js, probe_dir / "data" / js.name)


def build_project(tmp):
    project = tmp / "project"
    files, _, _ = collect_source("worktree", project)
    install_probes(project)
    config = project / "project.godot"
    config.write_text(config.read_text(encoding="utf-8").replace("run/disable_stdout=true", "run/disable_stdout=false"), encoding="utf-8")
    return project, files


# --- post-processing ---------------------------------------------------------------------

def s2_derivation(candidate, s2):
    """S2 = validator candidate + world_version 1 + stage S2 + one content_update history event, re-hashed."""
    if not candidate or not s2:
        return {"status": "NOT VERIFIED", "reason": "candidate or S2 missing"}
    expect = copy.deepcopy(candidate)
    expect["world_version"] = candidate["world_version"] + 1
    expect["state_stage"] = "S2_COMMITTED"
    events = s2.get("world_history", {}).get("recent_events", [])
    if not events:
        return {"status": "FAIL", "reason": "S2 has no history"}
    expect.setdefault("world_history", {}).setdefault("recent_events", []).append(events[-1])
    expect["state_hash"] = compute_world_state_hash(expect)
    last = events[-1]
    checks = {
        "event_type_content_update": last.get("type") == "content_update",
        "event_world_version": last.get("world_version") == expect["world_version"],
        "hash_recomputes": compute_world_state_hash(s2) == s2.get("state_hash"),
        "equals_candidate_plus_rule": compute_world_state_hash(expect) == s2.get("state_hash"),
        "model_valid": validate_world_snapshot(s2, "S2_COMMITTED")["status"] == "PASS",
    }
    return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
            "candidate_state_hash": candidate.get("state_hash"), "s2_state_hash": s2.get("state_hash")}


def validate_artefacts(raw):
    """Re-validate every snapshot/context the probe exported, with backend/app."""
    out = {}
    for key, value in sorted((raw.get("artefacts") or {}).items()):
        if not isinstance(value, dict):
            continue
        if key.endswith("_snapshot") and "state_hash" in value:
            stage = value.get("state_stage", "")
            r = validate_world_snapshot(value, stage)
            out[key] = {"kind": "WorldSnapshot", "stage": stage, "status": r["status"], "errors": r.get("errors", [])[:10],
                        "hash_recomputes": compute_world_state_hash(value) == value.get("state_hash"),
                        "model_valid": _model_ok(value)}
        elif key.endswith("_context") and "world_snapshot" in value:
            r = validate_world_context(value)
            out[key] = {"kind": "WorldContext", "status": r["status"], "capability_gap_errors": r.get("capability_gap_errors"),
                        "other_errors": r.get("other_errors")}
    for pair in raw.get("s2_pairs", []):
        out[f"s2_derivation:{pair.get('label')}"] = s2_derivation(pair.get("candidate"), pair.get("s2"))
    return out


ADMISSION_FIELDS = ("valid_tile_themes", "valid_npc_prefabs", "valid_enemy_prefabs", "valid_item_prefabs",
                    "allowed_condition_predicates", "allowed_effect_ops", "allowed_patch_ops")


def capability_admission(out):
    """Every value Godot advertises in EngineCapabilities must have gone through its real
    runtime path (WorldRegistry.capability_usage) in a completed probe whose checks all pass."""
    advertised, evidence, digests = {}, collections.defaultdict(list), set()
    for path in sorted(out.glob("*_results.json")):
        raw = load(path)
        caps = raw.get("engine_capabilities") or {}
        if caps:
            digests.add(hashlib.sha256(json.dumps(caps, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
        for f in ADMISSION_FIELDS:
            advertised.setdefault(f, set()).update(caps.get(f, []))
        passing = raw.get("probe_run", {}).get("status") == "COMPLETED" and raw.get("checks") and all(c["status"] == "PASS" for c in raw["checks"])
        if passing:
            probe_name = raw.get("probe") or path.name.replace("_results.json", "")
            for f, values in (raw.get("capability_usage") or {}).items():
                for v, n in values.items():
                    if n > 0:
                        evidence[(f, v)].append(probe_name)
    entries = []
    for f in ADMISSION_FIELDS:
        for v in sorted(advertised.get(f, ())):
            probes = sorted({p for p in evidence.get((f, v), []) if p})
            entries.append({"field": f, "value": v, "status": "ADMITTED" if probes else "NOT_EXERCISED", "exercised_by": probes})
    not_exercised = [f"{e['field']}:{e['value']}" for e in entries if e["status"] != "ADMITTED"]
    return {"status": "PASS" if entries and not not_exercised and len(digests) == 1 else "FAIL",
            "rule": capability_admission.__doc__.strip().replace("\n    ", " "),
            "capabilities_consistent_across_probes": len(digests) == 1, "admitted": len(entries) - len(not_exercised),
            "not_exercised": not_exercised, "entries": entries,
            "not_gated": {"immutable_paths": "enforced by the Python validator (backend/tests) and the applier projection, not a runtime path",
                          "implemented_player_actions_status": "descriptive string"}}


def _model_ok(value):
    try:
        WorldSnapshot.model_validate(value)
        return True
    except Exception:  # noqa: BLE001
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--godot", default=os.environ.get("GODOT_BIN"))
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--keep-temp", action="store_true")
    ap.add_argument("--project", type=Path, help="reuse an already imported disposable project (development only)")
    ap.add_argument("--backend-python", default=str(BACKEND / ".venv/bin/python"))
    args = ap.parse_args()
    binary = args.godot or shutil.which("godot") or str(Path.home() / "Downloads/Godot.app/Contents/MacOS/Godot")
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    logs = out / "logs"
    logs.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="imp501_"))
    raw_dir = tmp / "raw"
    raw_dir.mkdir()
    runs = {}
    server = None
    try:
        server, url, health = start_backend(logs, args.backend_python)
        print(f"backend {url} {health}", flush=True)
        profile = tmp / "profile"
        profile.mkdir()
        env = dict(os.environ, HOME=str(profile), CFFIXED_USER_HOME=str(profile), XDG_DATA_HOME=str(profile / "data"),
                   XDG_CONFIG_HOME=str(profile / "config"), XDG_CACHE_HOME=str(profile / "cache"))
        if args.project:
            project = args.project
            for gd in [*(ROOT / "Scripts").rglob("*.gd"), *(ROOT / "Scenes").rglob("*.tscn")]:
                shutil.copyfile(gd, project / gd.relative_to(ROOT))
            install_probes(project)
            files = []
        else:
            project, files = build_project(tmp)
            for stage in ("cold_import", "warm_import"):
                meta, _ = run_godot(binary, project, ["--headless", "--path", str(project), "--import"], logs / f"{stage}.log", env, 900,
                                    kill_on_parse_error=False)
                runs[stage] = meta
        version = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
        selected = {k: v for k, v in PROBES.items() if args.only is None or k in args.only}
        for key, (probe, limit) in selected.items():
            if not (HERE / "probes" / f"{probe}.gd").exists():
                runs[key] = {"status": "NOT IMPLEMENTED"}
                continue
            run_out = raw_dir / key
            run_out.mkdir()
            user = [f"--out={run_out}", f"--name={key}", f"--backend={url}"]
            meta, text = run_godot(binary, project, ["--headless", "--path", str(project), "--fixed-fps", "60",
                                                     f"res://fyp_probe_imp501/{probe}.tscn", "--", *user],
                                   logs / f"{key}.log", env, limit)
            meta["completed"] = "FYP_IMP501_DONE" in text
            meta["status"] = "COMPLETED" if meta["completed"] and meta["exit"] == 0 else "BLOCKED"
            runs[key] = meta
            raw_path = run_out / f"{key}_raw.json"
            raw = load(raw_path) if raw_path.exists() else None
            if raw is not None:
                raw["python_revalidation"] = validate_artefacts(raw)
                raw["provenance"] = GODOT_TAG
                raw["probe_run"] = meta
                write_json(out / f"{key}_results.json", raw)
                counts = collections.Counter(c["status"] for c in raw.get("checks", []))
                reval = collections.Counter(v.get("status") for v in raw["python_revalidation"].values())
                meta["checks"] = dict(counts)
                meta["python_revalidation"] = dict(reval)
                fails = [c["id"] for c in raw.get("checks", []) if c["status"] != "PASS"]
                print(f"{key}: {meta['status']} {meta['seconds']}s checks={dict(counts)} reval={dict(reval)} fails={fails} "
                      f"script_errors={len(meta['script_errors'])}", flush=True)
            else:
                print(f"{key}: {meta['status']} exit={meta['exit']} (no raw output) script_errors={meta['script_errors'][:3]}", flush=True)
        manifest_path = out / "artefact_manifest.json"
        previous = load(manifest_path) if manifest_path.exists() and args.only else {}
        merged = dict(previous.get("probe_runs", {}))
        merged.update(runs)
        admission = capability_admission(out)
        write_json(out / "capability_admission.json", admission)
        print(f"capability admission: {admission['status']} admitted={admission['admitted']} not_exercised={admission['not_exercised']}", flush=True)
        artefacts = []
        for path in sorted([*out.glob("*_results.json"), out / "capability_admission.json"]):
            artefacts.append({"path": path.name, "provenance": GODOT_TAG, "sha256": sha256_file(path)})
        manifest = {
            "task": "IMP-501",
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "godot": version,
            "python_runner": sys.version.split()[0],
            "backend": {"url_scheme": "http://127.0.0.1:<ephemeral>", "health": health, "python": args.backend_python.replace(str(ROOT) + "/", "")},
            "source": "worktree",
            "source_head": subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip(),
            "game_files_copied": len(files) or previous.get("game_files_copied"),
            "llm_called": False,
            "bundle_provenance": "MANUAL_TEST_BUNDLE / SYNTHETIC_ADVERSARIAL_BUNDLE (fyp/tests/imp501/bundles, probe-built variants)",
            "probe_runs": merged,
            "artefacts": artefacts,
        }
        write_json(manifest_path, manifest)
        blocked = [k for k, v in runs.items() if not k.endswith("_import") and v.get("status") not in ("COMPLETED", "NOT IMPLEMENTED")]
        failed = [k for k, v in runs.items() if v.get("checks", {}).get("FAIL")]
        admission_failed = args.only is None and admission["status"] != "PASS"
        return 1 if blocked or failed or admission_failed else 0
    finally:
        if server:
            server.terminate()
            try:
                server.wait(10)
            except subprocess.TimeoutExpired:
                server.kill()
        if args.keep_temp:
            print(f"temporary project kept at {tmp}")
        elif not args.project:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
