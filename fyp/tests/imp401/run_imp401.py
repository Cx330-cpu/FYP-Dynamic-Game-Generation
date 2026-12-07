"""IMP-401 runtime verification: WorldRegistry, observation, export and cross-language hash.

    python fyp/tests/imp401/run_imp401.py [--godot PATH] [--output DIR] [--keep-temp]

Builds a disposable Godot project from the current working tree (tracked plus
untracked, non-ignored game files), adds the IMP-401 probes under
res://fyp_probe_imp401/, imports it with the installed Godot and runs:

  hash_parity_probe       V01-V15 and the boundary corpus (layers A, B1, B2)
  world_registry_probe    registry rules on the live runtime
  gameplay_e2e_probe      real gameplay from the main menu, run twice in separate processes
  reset_isolation_probe   U-10: death without reset, Run A/Reset/Run B, repeated resets, timers
  fixture17_probe         U-11: Godot recomputation of the historical fixtures 16 and 17

Every artefact is post-processed and validated with the production Python code
(backend/app) and written to fyp/results/phase4/imp401/ with a provenance tag:
GODOT_RUNTIME_EXPORTED (produced by the running Godot game) or SYNTHETIC_FIXTURE
(prepared test input or a value derived from one). A step that did not run is
reported as BLOCKED or NOT VERIFIED, never as PASS.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BACKEND = ROOT / "backend"
DEFAULT_OUT = ROOT / "fyp/results/phase4/imp401"
TASK310_E2E = ROOT / "docs/Task_3.10_Unified_Architecture/examples/end_to_end_success"
FIXTURES_U11 = ("16_repaired_candidate_world.json", "17_expected_s2_world_snapshot.json")
GODOT_TAG, SYNTH_TAG = "GODOT_RUNTIME_EXPORTED", "SYNTHETIC_FIXTURE"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
SCRIPT_ERROR = re.compile(r"^.*(?:SCRIPT ERROR|Parse Error).*$", re.M)

sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "original_game"))
sys.path.insert(0, str(BACKEND))
from run_tests import collect_source  # noqa: E402

from app.core.hashing import canonical_json_bytes, canonicalize_world_state, compute_world_state_hash  # noqa: E402
from app.contracts.world import WorldSnapshot  # noqa: E402
from app.services.godot_export_validation import (  # noqa: E402
    check_transition, validate_player_observation, validate_world_context, validate_world_snapshot,
)

PROBES = {
    "hash_parity": ("hash_parity_probe", 300, "FYP_HASH_DONE"),
    "world_registry": ("world_registry_probe", 300, "FYP_IMP401_DONE"),
    "gameplay_e2e_run1": ("gameplay_e2e_probe", 300, "FYP_IMP401_DONE"),
    "gameplay_e2e_run2": ("gameplay_e2e_probe", 300, "FYP_IMP401_DONE"),
    "reset_isolation": ("reset_isolation_probe", 420, "FYP_IMP401_DONE"),
    "fixture17": ("fixture17_probe", 120, "FYP_IMP401_DONE"),
}


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


GDSCRIPT_PARSE_ERROR = re.compile(rb"SCRIPT ERROR:\S*\s+Parse Error")


def run_godot(binary, project, args, log, env, timeout, kill_on_parse_error=True):
    """Run Godot; a GDScript parse error leaves headless Godot idling, so a probe is killed at once.

    Imports are never killed early: a cold import reports resource parse errors for
    assets that it is about to import.
    """
    # Historical runners reproduce the legacy environment unless a caller chooses a profile (IMP-702).
    env = dict(os.environ if env is None else env)
    env.setdefault("FYP_WORLD_PROFILE", "legacy_arcane_v1")
    start = dt.datetime.now(dt.timezone.utc)
    capture = log.with_suffix(".capture")
    killed = None
    with capture.open("wb") as sink:
        proc = subprocess.Popen([binary, *args], cwd=project, env=env, stdout=sink, stderr=subprocess.STDOUT)
        while proc.poll() is None:
            elapsed = (dt.datetime.now(dt.timezone.utc) - start).total_seconds()
            if elapsed > timeout:
                killed = "timeout"
            elif kill_on_parse_error and GDSCRIPT_PARSE_ERROR.search(capture.read_bytes()):
                killed = "parse_error"
            if killed:
                proc.kill()
                proc.wait()
                break
            time.sleep(0.5)
    raw = capture.read_bytes().decode(errors="replace")
    capture.unlink()
    code = None if killed else proc.returncode
    seconds = (dt.datetime.now(dt.timezone.utc) - start).total_seconds()
    log.write_text(f"$ godot {shlex.join(args)}\n{raw}\n[exit={code}, timeout_limit={timeout}s, elapsed={seconds:.3f}s]\n", encoding="utf-8")
    text = ANSI.sub("", raw)
    return {"exit": code, "killed": killed, "seconds": round(seconds, 3), "timeout": timeout, "log": "logs/" + log.name,
            "script_errors": sorted(set(SCRIPT_ERROR.findall(text)))}, text


def build_project(tmp):
    project = tmp / "project"
    files, _, _ = collect_source("worktree", project)
    probe_dir = project / "fyp_probe_imp401"
    (probe_dir / "data").mkdir(parents=True)
    for gd in (HERE / "probes").glob("*.gd"):
        shutil.copyfile(gd, probe_dir / gd.name)
        scene = (f'[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://fyp_probe_imp401/{gd.name}" id="1"]\n\n'
                 f'[node name="{gd.stem}" type="Node"]\nscript = ExtResource("1")\n')
        (probe_dir / (gd.stem + ".tscn")).write_text(scene, encoding="utf-8")
    for name in ("canonical_hash_vectors.json", "godot_boundary_vectors.json"):
        shutil.copyfile(BACKEND / "test_vectors" / name, probe_dir / "data" / name)
    for name in FIXTURES_U11:
        shutil.copyfile(TASK310_E2E / name, probe_dir / "data" / name)
    config = project / "project.godot"
    config.write_text(config.read_text(encoding="utf-8").replace("run/disable_stdout=true", "run/disable_stdout=false"), encoding="utf-8")
    return project, files


# --- post-processing ---------------------------------------------------------------------

def layer_summary(records):
    out = collections.defaultdict(collections.Counter)
    for r in records:
        out[r["layer"]][r["status"]] += 1
    return {layer: dict(c) for layer, c in sorted(out.items())}


OUTCOMES = ("HASH_PARITY_PASS", "EXPECTED_UNSUPPORTED_INPUT_REJECTION", "UNEXPECTED_COMPATIBILITY_FAILURE", "NOT_VERIFIED")
PRODUCTION_LAYERS = ("A_native", "B2_preserving_reader")


def classify(record, unsupported):
    """Outcome of one Godot result against the production exchange-boundary verdict.

    An expected rejection needs an unsupported input (app.core.exchange) and an explicit
    Godot error without a hash; a hash that differs is always an unexpected failure.
    """
    if record["status"] == "BLOCKED":
        return "NOT_VERIFIED"
    if unsupported:
        explicit = record.get("actual_hash") is None and bool(record.get("actual_error"))
        return "EXPECTED_UNSUPPORTED_INPUT_REJECTION" if explicit else "UNEXPECTED_COMPATIBILITY_FAILURE"
    return "HASH_PARITY_PASS" if record["status"] == "PASS" else "UNEXPECTED_COMPATIBILITY_FAILURE"


def outcome_summary(records):
    out = {}
    for r in records:
        out.setdefault(r["layer"], {k: 0 for k in OUTCOMES})[r["outcome"]] += 1
    return dict(sorted(out.items()))


def production_json_parser_scan():
    """Game code must read exchanged JSON with CanonicalHash.parse_json, never the lossy built-in parser."""
    pattern = re.compile(r"JSON\.parse_string|JSON\.new\(\)")
    hits = {"Scripts": [], "addons": []}
    for top in hits:
        for gd in sorted((ROOT / top).rglob("*.gd")):
            for no, line in enumerate(gd.read_text(encoding="utf-8").splitlines(), 1):
                if pattern.search(line):
                    hits[top].append(f"{gd.relative_to(ROOT)}:{no}: {line.strip()}")
    return {
        "game_scripts_using_builtin_json": hits["Scripts"],
        "addon_uses_not_on_exchange_path": hits["addons"],
        "status": "PASS" if not hits["Scripts"] else "FAIL",
    }


def hash_artefacts(raw, out):
    vectors = {v["id"]: v for v in load(BACKEND / "test_vectors/canonical_hash_vectors.json")["vectors"]}
    corpus = load(BACKEND / "test_vectors/godot_boundary_vectors.json")
    unsupported = {c["id"]: c.get("godot_unsupported", []) for c in corpus["value_cases"] + corpus["world_cases"]}
    for r in raw["original_vectors"]:
        r["outcome"] = classify(r, [])
    for r in raw["boundary_cases"]:
        r["godot_unsupported"] = unsupported.get(r["id"], [])
        r["outcome"] = classify(r, r["godot_unsupported"])
    roundtrip = []
    for item in raw["original_vectors_roundtrip_exports"]:
        vec = vectors[item["id"]]
        try:
            value = json.loads(item["godot_json"])
            digest = compute_world_state_hash(value)
            canon = canonicalize_world_state(value)
            status = "PASS" if digest == vec["expected_sha256"] and canon == vec["expected_canonical"] else "FAIL"
            why = "" if status == "PASS" else "Godot's re-serialisation of the parsed input no longer hashes to the Python value"
        except Exception as exc:  # noqa: BLE001 - recorded, not hidden
            digest, status, why = None, "FAIL", f"{type(exc).__name__}: {exc}"
        roundtrip.append({"id": item["id"], "layer": item["layer"], "python_recomputed_hash": digest,
                          "expected_hash": vec["expected_sha256"], "status": status, "explanation": why})
    parity = {
        "artefact": "godot_hash_parity_results.json",
        "provenance": GODOT_TAG,
        "provenance_detail": "canonical text and SHA-256 computed by CanonicalHash inside the running Godot "
                             f"{raw['godot_version']}; inputs and expected values are the 15 SYNTHETIC_FIXTURE vectors "
                             "of backend/test_vectors/canonical_hash_vectors.json generated by backend/app/core/hashing.py",
        "layers": {
            "A_native": "values constructed natively in Godot from the typed tree (no JSON number parsing)",
            "B1_godot_json_parse": "the exchanged JSON text parsed with Godot's built-in JSON.parse_string",
            "B2_preserving_reader": "the exchanged JSON text parsed with CanonicalHash.parse_json (int64-preserving)",
        },
        "summary": layer_summary(raw["original_vectors"]),
        "outcome_summary": outcome_summary(raw["original_vectors"]),
        "python_roundtrip_summary": layer_summary(roundtrip),
        "elapsed_ms": raw["elapsed_ms"],
        "results": raw["original_vectors"],
        "python_roundtrip_checks": roundtrip,
    }
    write_json(out / "godot_hash_parity_results.json", parity)
    boundary = {
        "artefact": "godot_hash_boundary_results.json",
        "provenance": GODOT_TAG,
        "provenance_detail": "computed inside Godot; inputs and expected values are SYNTHETIC_FIXTURE cases from "
                             "backend/test_vectors/godot_boundary_vectors.json (generated by backend/scripts/generate_godot_boundary_vectors.py)",
        "summary": layer_summary(raw["boundary_cases"]),
        "outcome_summary": outcome_summary(raw["boundary_cases"]),
        "outcome_rules": {
            "HASH_PARITY_PASS": "supported input; Godot canonical text and hash equal the Python values",
            "EXPECTED_UNSUPPORTED_INPUT_REJECTION": "input outside the exchange boundary (backend/app/core/exchange.py) "
                                                    "and Godot rejected it explicitly without producing a hash",
            "UNEXPECTED_COMPATIBILITY_FAILURE": "any hash difference, or a supported input that Godot rejected",
            "NOT_VERIFIED": "the value cannot be constructed natively in Godot (BLOCKED)",
        },
        "production_layers": list(PRODUCTION_LAYERS),
        "unsupported_cases_python_vs_godot_b2": {
            "python_unsupported": sorted(k for k, v in unsupported.items() if v),
            "godot_b2_rejected": sorted(r["id"] for r in raw["boundary_cases"]
                                        if r["layer"] == "B2_preserving_reader" and r.get("actual_hash") is None),
        },
        "production_json_parser_scan": production_json_parser_scan(),
        "float_repr_summary": dict(collections.Counter(r["status"] for r in raw["float_repr_cases"])),
        "non_pass": [r for r in raw["boundary_cases"] if r["status"] != "PASS"],
        "float_repr_non_pass": [r for r in raw["float_repr_cases"] if r["status"] != "PASS"],
        "results": raw["boundary_cases"],
        "float_repr_cases": raw["float_repr_cases"],
    }
    write_json(out / "godot_hash_boundary_results.json", boundary)
    return parity, boundary


def export_validation(out, run1, raw_dir, provenance):
    args = [sys.executable, str(BACKEND / "scripts/validate_godot_export.py")]
    for flag, name in (("--s0", "actual_world_s0.json"), ("--observation", "actual_player_observation.json"),
                       ("--s1", "actual_world_s1.json"), ("--context", "actual_world_context.json")):
        args += [flag, str(out / name)]
    result_path = out / "python_export_validation_result.json"
    args += ["--provenance", provenance, "--out", str(result_path)]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=120)
    report = load(result_path) if result_path.exists() else {"overall_status": "FAIL", "error": proc.stdout + proc.stderr}
    report["validator_exit_code"] = proc.returncode
    report["validator_command"] = "python backend/scripts/validate_godot_export.py --s0 ... --context ... (paths in this directory)"
    transitions = []
    for o in run1.get("observations", []):
        obs = o["observation"]
        if not o.get("s0") or obs["world_version_after"] == obs["world_version_before"]:
            transitions.append({"observation_id": obs["observation_id"], "action_type": obs["action_type"],
                                "observation": validate_player_observation(obs)["status"], "kind": "no-commit observation",
                                "unchanged_version": obs["world_version_after"] == obs["world_version_before"]})
            continue
        t = check_transition(o["s0"], obs, o["s1"])
        transitions.append({"observation_id": obs["observation_id"], "action_type": obs["action_type"],
                            "s0": validate_world_snapshot(o["s0"], "S0_PRE_PLAYER_ACTION")["status"],
                            "s1": validate_world_snapshot(o["s1"], "S1_POST_PLAYER_ACTION")["status"],
                            "observation": validate_player_observation(obs)["status"], "transition": t["status"],
                            "failed_checks": [k for k, v in t["checks"].items() if not v]})
    report["all_runtime_transitions_run1"] = transitions
    extra = {}
    for key in ("boss_defeat_context", "final_context"):
        if run1.get(key):
            r = validate_world_context(run1[key])
            extra[key] = {"status": r["status"], "capability_gap_errors": r.get("capability_gap_errors"), "other_errors": r.get("other_errors")}
    if run1.get("baseline"):
        extra["baseline_snapshot"] = validate_world_snapshot(run1["baseline"], "S0_PRE_PLAYER_ACTION")["status"]
    if run1.get("final_snapshot"):
        extra["final_snapshot"] = validate_world_snapshot(run1["final_snapshot"], "S1_POST_PLAYER_ACTION")["status"]
    report["other_runtime_exports_run1"] = extra
    write_json(result_path, report)
    return report


def reset_artefact(out, reset_raw, run1, run2, probes):
    checks = reset_raw.get("checks", []) if reset_raw else []
    obs1 = [o["observation"] for o in run1.get("observations", [])]
    obs2 = [o["observation"] for o in run2.get("observations", [])]
    cross = {
        "baseline_hash_equal": run1.get("baseline", {}).get("state_hash") == run2.get("baseline", {}).get("state_hash"),
        "final_hash_equal": run1.get("final_snapshot", {}).get("state_hash") == run2.get("final_snapshot", {}).get("state_hash"),
        "observations_equal": obs1 == obs2 and len(obs1) > 0,
        "run1_final": run1.get("final_snapshot", {}).get("state_hash"),
        "run2_final": run2.get("final_snapshot", {}).get("state_hash"),
        "status": "PASS" if obs1 == obs2 and obs1 and run1.get("final_snapshot", {}).get("state_hash") == run2.get("final_snapshot", {}).get("state_hash") else "FAIL",
    }
    statuses = [c["status"] for c in checks] + [cross["status"]]
    doc = {
        "artefact": "runtime_reset_verification.json",
        "provenance": GODOT_TAG,
        "provenance_detail": "reset_isolation_probe and two separate gameplay_e2e_probe processes in the running Godot game",
        "overall_status": ("PASS" if all(s == "PASS" for s in statuses) else "FAIL") if reset_raw else "NOT VERIFIED",
        "in_process_checks": checks,
        "cross_process_determinism": cross,
        "details": {k: v for k, v in (reset_raw or {}).items() if k != "checks"},
        "probe_runs": {k: probes.get(k) for k in ("reset_isolation", "gameplay_e2e_run1", "gameplay_e2e_run2")},
    }
    write_json(out / "runtime_reset_verification.json", doc)
    return doc


def u11_artefact(out, godot_raw):
    entries = {}
    for name in FIXTURES_U11:
        path = TASK310_E2E / name
        raw_bytes = path.read_bytes()
        world = json.loads(raw_bytes)
        model_dump = WorldSnapshot.model_validate(world).model_dump(mode="json", by_alias=True, exclude_unset=True)
        py_canon = canonicalize_world_state(world)
        g = (godot_raw or {}).get("fixtures", {}).get(name, {})
        gp = g.get("preserving_reader", {})
        entries[name] = {
            "file": f"docs/Task_3.10_Unified_Architecture/examples/end_to_end_success/{name}",
            "file_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "world_version": world.get("world_version"),
            "state_stage": world.get("state_stage"),
            "recorded_state_hash": world.get("state_hash"),
            "python_recomputed_raw": compute_world_state_hash(world),
            "python_recomputed_model_dump": compute_world_state_hash(model_dump),
            "python_canonical_sha256_of_text": hashlib.sha256(py_canon.encode("utf-8")).hexdigest(),
            "python_canonical_utf8_bytes": len(py_canon.encode("utf-8")),
            "godot_preserving_reader_hash": gp.get("recomputed_state_hash"),
            "godot_builtin_json_hash": g.get("godot_builtin_json", {}).get("recomputed_state_hash"),
            "godot_file_sha256": g.get("file_sha256"),
            "canonical_text_identical_python_godot": gp.get("canonical_text") == py_canon if gp else None,
            "recorded_equals_recomputed": world.get("state_hash") == compute_world_state_hash(world),
        }
        # Which basis field explains the recorded value? Try the obvious alternatives.
        probes = {}
        for label, mutate in (
            ("world_version_minus_1", lambda w: w.update(world_version=w["world_version"] - 1)),
            ("stage_candidate_uncommitted", lambda w: w.update(state_stage="CANDIDATE_UNCOMMITTED")),
            ("stage_s1", lambda w: w.update(state_stage="S1_POST_PLAYER_ACTION")),
            ("stage_default_missing", lambda w: w.pop("state_stage")),
            ("history_without_last_event", lambda w: w["world_history"]["recent_events"].pop()),
        ):
            w = json.loads(raw_bytes)
            try:
                mutate(w)
                probes[label] = compute_world_state_hash(w) == world.get("state_hash")
            except Exception as exc:  # noqa: BLE001
                probes[label] = f"{type(exc).__name__}: {exc}"
        entries[name]["recorded_hash_explained_by"] = probes
    f17 = entries[FIXTURES_U11[1]]
    recomputed = json.loads((TASK310_E2E / FIXTURES_U11[1]).read_bytes())
    recomputed["state_hash"] = f17["python_recomputed_raw"]
    synth_name = "expected_s2_world_snapshot_recomputed.SYNTHETIC_FIXTURE.json"
    write_json(out / "u11" / synth_name, recomputed)
    doc = {
        "artefact": "u11_fixture17_recheck.json",
        "provenance": SYNTH_TAG,
        "provenance_detail": "the historical Task 3.10 fixtures are SYNTHETIC_FIXTURE documents; the Godot values were computed by "
                             "fixture17_probe in the running engine; no Godot S2 commit exists (AtomicPatchApplier is out of scope)",
        "fixtures": entries,
        "python_godot_agree": all(e["python_recomputed_raw"] == e["godot_preserving_reader_hash"] for e in entries.values()),
        "fixture17_inconsistent": not f17["recorded_equals_recomputed"],
        "recomputed_s2_artefact": {
            "path": f"u11/{synth_name}",
            "provenance": SYNTH_TAG,
            "note": "Copy of fixture 17 with state_hash replaced by the recomputed canonical hash. It is not a Godot S2 commit and "
                    "the historical fixture is unchanged.",
            "state_hash": f17["python_recomputed_raw"],
            "file_sha256": sha256_file(out / "u11" / synth_name),
        },
        "status": "Open (unchanged): the recorded fixture-17 hash still differs from the canonical hash of its content",
    }
    write_json(out / "u11_fixture17_recheck.json", doc)
    return doc


def regression_artefact(out, regression_dirs):
    runs = {}
    for label, path in regression_dirs.items():
        result = path / "test_results.json"
        if not result.exists():
            runs[label] = {"status": "NOT VERIFIED", "reason": f"{path.relative_to(ROOT)} has no test_results.json"}
            continue
        data = load(result)
        runs[label] = {"result_dir": str(path.relative_to(ROOT)), "source": data.get("source"), "source_commit": data.get("source_commit"),
                       "summary": data["summary"], "total": data["total"],
                       "cases": {c["id"]: c["status"] for c in data["cases"]}}
    diff = []
    if all("cases" in r for r in runs.values()) and len(runs) == 2:
        (la, a), (lb, b) = runs.items()
        for key in sorted(set(a["cases"]) | set(b["cases"])):
            if a["cases"].get(key) != b["cases"].get(key):
                diff.append({"id": key, la: a["cases"].get(key), lb: b["cases"].get(key)})
    doc = {"artefact": "godot_regression_results.json", "provenance": GODOT_TAG,
           "provenance_detail": "fyp/tests/original_game/run_tests.py executed with the installed Godot on a disposable copy",
           "runs": runs, "status_differences": diff}
    write_json(out / "godot_regression_results.json", doc)
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--godot", default=os.environ.get("GODOT_BIN"))
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--keep-temp", action="store_true")
    ap.add_argument("--regression-dir", action="append", default=[], metavar="LABEL=DIR",
                    help="run_tests.py result directories to summarise into godot_regression_results.json")
    args = ap.parse_args()
    binary = args.godot or shutil.which("godot") or str(Path.home() / "Downloads/Godot.app/Contents/MacOS/Godot")
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    logs = out / "logs"
    logs.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="imp401_"))
    raw_dir = tmp / "raw"
    raw_dir.mkdir()
    probes = {}
    try:
        project, files = build_project(tmp)
        profile = tmp / "profile"
        profile.mkdir()
        env = dict(os.environ, HOME=str(profile), CFFIXED_USER_HOME=str(profile), XDG_DATA_HOME=str(profile / "data"),
                   XDG_CONFIG_HOME=str(profile / "config"), XDG_CACHE_HOME=str(profile / "cache"))
        version = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
        for stage in ("cold_import", "warm_import"):
            meta, _ = run_godot(binary, project, ["--headless", "--path", str(project), "--import"], logs / f"{stage}.log", env, 900,
                                kill_on_parse_error=False)
            probes[stage] = meta
        for key, (probe, limit, marker) in PROBES.items():
            run_out = raw_dir / key
            run_out.mkdir()
            user = [f"--out={run_out}", f"--name={key}"]
            if key == "gameplay_e2e_run1":
                user.append("--artefacts=1")
            meta, text = run_godot(binary, project, ["--headless", "--path", str(project), "--fixed-fps", "60",
                                                     f"res://fyp_probe_imp401/{probe}.tscn", "--", *user],
                                   logs / f"{key}.log", env, limit)
            meta["completed"] = marker in text
            meta["status"] = "COMPLETED" if meta["completed"] and meta["exit"] == 0 else "BLOCKED"
            probes[key] = meta
            print(f"{key}: {meta['status']} exit={meta['exit']} {meta['seconds']}s script_errors={len(meta['script_errors'])}", flush=True)

        def raw(key, name=None):
            path = raw_dir / key / (name or f"{key}_raw.json")
            return load(path) if path.exists() else None

        hash_raw = raw("hash_parity", "godot_hash_raw_results.json")
        parity, boundary = hash_artefacts(hash_raw, out) if hash_raw else (None, None)
        run1 = raw("gameplay_e2e_run1") or {}
        run2 = raw("gameplay_e2e_run2") or {}
        for name in ("actual_world_s0.json", "actual_player_observation.json", "actual_world_s1.json", "actual_world_context.json"):
            src = raw_dir / "gameplay_e2e_run1" / name
            if src.exists():
                shutil.copyfile(src, out / name)
        validation = export_validation(out, run1, raw_dir, GODOT_TAG) if (out / "actual_world_s1.json").exists() else None
        registry = raw("world_registry")
        if registry:
            write_json(out / "world_registry_probe_results.json", dict(
                artefact="world_registry_probe_results.json", provenance=GODOT_TAG,
                summary=dict(collections.Counter(c["status"] for c in registry["checks"])), **registry))
        write_json(out / "gameplay_e2e_run1_raw.json", dict(provenance=GODOT_TAG, **run1))
        reset = reset_artefact(out, raw("reset_isolation"), run1, run2, probes)
        u11 = u11_artefact(out, raw("fixture17"))
        regression_dirs = {}
        for item in args.regression_dir:
            label, _, path = item.partition("=")
            regression_dirs[label] = (ROOT / path) if not Path(path).is_absolute() else Path(path)
        regression = regression_artefact(out, regression_dirs) if regression_dirs else None

        artefacts = []
        tags = {"actual_world_s0.json": GODOT_TAG, "actual_player_observation.json": GODOT_TAG, "actual_world_s1.json": GODOT_TAG,
                "actual_world_context.json": GODOT_TAG, "godot_hash_parity_results.json": GODOT_TAG,
                "godot_hash_boundary_results.json": GODOT_TAG, "python_export_validation_result.json": GODOT_TAG,
                "runtime_reset_verification.json": GODOT_TAG, "godot_regression_results.json": GODOT_TAG,
                "world_registry_probe_results.json": GODOT_TAG, "gameplay_e2e_run1_raw.json": GODOT_TAG,
                "u11_fixture17_recheck.json": SYNTH_TAG, "u11/expected_s2_world_snapshot_recomputed.SYNTHETIC_FIXTURE.json": SYNTH_TAG}
        for name, tag in tags.items():
            path = out / name
            artefacts.append({"path": name, "provenance": tag, "present": path.exists(),
                              "sha256": sha256_file(path) if path.exists() else None,
                              "status": "PRESENT" if path.exists() else "NOT VERIFIED"})
        manifest = {
            "task": "IMP-401",
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "godot": version,
            "python": sys.version.split()[0],
            "source": "worktree",
            "source_head": subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip(),
            "game_files_copied": len(files),
            "provenance_vocabulary": {GODOT_TAG: "produced by the Godot runtime (game code executing in the engine)",
                                      SYNTH_TAG: "prepared test input, or a value derived from one, not produced by gameplay"},
            "probe_runs": probes,
            "artefacts": artefacts,
            "headline": {
                "hash_parity": parity["summary"] if parity else "NOT VERIFIED",
                "hash_boundary": boundary["summary"] if boundary else "NOT VERIFIED",
                "hash_boundary_outcomes": boundary["outcome_summary"] if boundary else "NOT VERIFIED",
                "gameplay_checks_run1": dict(collections.Counter(c["status"] for c in run1.get("checks", []))),
                "export_validation": validation.get("summary") if validation else "NOT VERIFIED",
                "export_validation_overall": validation.get("overall_status") if validation else "NOT VERIFIED",
                "reset": reset["overall_status"],
                "u11_python_godot_agree": u11["python_godot_agree"],
                "registry_probe": dict(collections.Counter(c["status"] for c in registry["checks"])) if registry else "NOT VERIFIED",
                "regression": {k: v.get("summary", v.get("status")) for k, v in regression["runs"].items()} if regression else "NOT RUN",
            },
        }
        write_json(out / "artefact_manifest.json", manifest)
        print(json.dumps(manifest["headline"], ensure_ascii=False, indent=1))
        blocked = [k for k, v in probes.items() if not k.endswith("_import") and v.get("status") != "COMPLETED"]
        return 1 if blocked else 0
    finally:
        if args.keep_temp:
            print(f"temporary project kept at {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
