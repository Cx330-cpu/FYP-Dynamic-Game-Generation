"""Run the Arcane Quest baseline in a disposable project with the installed Godot."""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "upstream-original"
RESULTS = ROOT / "fyp/results/phase1"
STATES = ("PASS", "FAIL", "ERROR", "NOT IMPLEMENTED", "MANUAL REQUIRED", "NOT VERIFIED", "SKIPPED")
FIELDS = ("id", "name", "source", "input", "expected", "actual", "status", "evidence", "log")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
DIAGNOSTIC = re.compile(r"^.*(?:SCRIPT ERROR|ERROR:.*)$", re.M)
EXIT_NOISE = re.compile(r"resources still in use at exit|RID allocations of type|RIDs of type|ObjectDB instances leaked")
GAME_IDS = """initial_inventory menu_start spawn_player player_defaults move_input lock_controls weapon_gate
prologue_dialogue dialogue_end switch_door secret_coins exit_fire player_damage enemy_defaults enemy_wander
enemy_damage_death enemy_animation spike_switch key_interaction key_gate coin_pickup bow_reward bow_early bow_shot fire_orb
exit_water water_boss_gate water_boss_reward bomb_reward bomb_cooldown bomb_wall water_orb exit_final
sword_unlock melee_window boss_invincible laser_boss boss_death exit_epilogue incomplete_ending dialogue_choice
credits_transition full_ending player_death restart_reset inventory_limits runtime_dialogue""".split()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode()


# Paths that belong to the research tooling, not to the Godot project.
EXCLUDED_PREFIXES = ("backend/", "fyp/", "docs/", "IMP-400_Repository_Audit/", ".godot/", ".git/", ".cursor/")
EXCLUDED_PARTS = (".venv", "__pycache__", "node_modules")
EXCLUDED_SUFFIXES = (".zip", ".pyc", ".DS_Store")


def is_game_file(name):
    if name.startswith(EXCLUDED_PREFIXES) or name.endswith(EXCLUDED_SUFFIXES):
        return False
    return not any(part.startswith(EXCLUDED_PARTS) for part in name.split("/"))


def collect_source(source, project):
    """Materialise the Godot project into `project` and return (files, label, commit or None).

    worktree: tracked files that still exist plus untracked files not ignored by .gitignore.
    upstream-original or any commit-ish: the exact committed tree, extracted with git archive.
    """
    if source == "worktree":
        tracked = git("ls-files", "-z").rstrip("\0").split("\0")
        untracked = git("ls-files", "-z", "--others", "--exclude-standard").rstrip("\0").split("\0")
        files = sorted({f for f in tracked + untracked if f and (ROOT / f).is_file() and is_game_file(f)})
        for name in files:
            dest = project / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, dest)
        return files, "worktree", None
    commit = git("rev-parse", source + "^{commit}").strip()
    files = sorted(f for f in git("ls-tree", "-r", "-z", "--name-only", commit).rstrip("\0").split("\0")
                   if f and is_game_file(f))
    project.mkdir(parents=True, exist_ok=True)
    archive = subprocess.Popen(["git", "archive", "--format=tar", commit, "--", *files], cwd=ROOT, stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-f", "-", "-C", str(project)], stdin=archive.stdout, check=True)
    if archive.wait() != 0:
        raise RuntimeError(f"git archive {commit} failed")
    return files, source, commit


def row(key, name, source, action, expected, actual, status, evidence, log=""):
    return dict(zip(FIELDS, (key, name, source, action, expected, actual, status, evidence, log)))


def command(args, log, cwd, env, timeout):
    start = dt.datetime.now(dt.timezone.utc)
    try:
        proc = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout)
        output, code = proc.stdout, proc.returncode
    except subprocess.TimeoutExpired as exc:
        output, code = exc.stdout or b"", None
    except OSError as exc:
        output, code = str(exc).encode(), None
    raw = output.decode(errors="replace")
    duration = (dt.datetime.now(dt.timezone.utc) - start).total_seconds()
    log.write_text(f"$ {shlex.join(map(str, args))}\ncwd={cwd}\n{raw}\n"
                   f"[exit={code}, timeout_limit={timeout}s, elapsed={duration:.3f}s]\n")
    return {"command": list(map(str, args)), "exit": code, "seconds": round(duration, 3),
            "timeout": timeout, "log": "logs/" + log.name}, ANSI.sub("", raw)


def import_targets(project, files):
    sources, products, orphan = [], [], []
    for filename in files:
        if not filename.endswith(".import"):
            continue
        source = filename.removesuffix(".import")
        if not (project / source).is_file():
            orphan.append(source)
            continue
        sources.append(source)
        products.extend(re.findall(r'^path(?:\.\w+)?="res://([^"]+)"',
                                   (project / filename).read_text(), re.M))
    return sources, products, orphan


def run(project, output, binary, files, pristine):
    logs = output / "logs"
    logs.mkdir(exist_ok=True)
    cases, commands = [], {}
    # Descriptor integrity is judged on the copied sources before the editor rewrites anything.
    _, _, original_orphans = import_targets(project, files)
    # The editor and the game run in a temporary working directory.
    userdata = project.parent / "profile"
    userdata.mkdir()
    env = dict(os.environ, HOME=str(userdata), CFFIXED_USER_HOME=str(userdata),
               XDG_DATA_HOME=str(userdata / "data"), XDG_CONFIG_HOME=str(userdata / "config"),
               XDG_CACHE_HOME=str(userdata / "cache"))
    # Original-game regression runs in the legacy environment (IMP-702).
    env.setdefault("FYP_WORLD_PROFILE", "legacy_arcane_v1")
    def invoke(key, args, limit=90):
        meta, stdout = command([binary, *args], logs / (key + ".log"), project, env, limit)
        commands[key] = meta
        return meta, stdout

    def functional_errors(stdout):
        return [line for line in DIAGNOSTIC.findall(stdout) if not EXIT_NOISE.search(line)]

    def check_stage(key, title, args, limit, expected):
        meta, stdout = invoke(key, ["--headless", "--path", str(project), *args], limit)
        errors = functional_errors(stdout)
        status = "ERROR" if meta["exit"] != 0 else "FAIL" if errors else "PASS"
        cases.append(row(key, title, "project.godot; addons/*/plugin.cfg", shlex.join(args),
                         expected, f"exit={meta['exit']}, functional_diagnostics={len(errors)}", status,
                         "RUNTIME VERIFIED" if meta["exit"] == 0 else "NOT VERIFIED", meta["log"]))
        return stdout

    version_meta, version = invoke("version", ["--version"], 10)
    valid_version = version_meta["exit"] == 0 and version.strip().startswith("4.3.")
    if not valid_version:
        raise RuntimeError(f"Expected Godot 4.3. See {logs / 'version.log'}")
    cold_meta, cold_out = invoke("cold_import", ["--headless", "--path", str(project), "--import", "--verbose"], 150)
    cold_errors = functional_errors(cold_out)
    cases.append(row("cold_import", "First editor import without cache", "project.godot; addons/*/plugin.cfg",
                     "--import --verbose",
                     "Exit 0. Missing-cache messages on a fresh copy are recorded and judged by the following warm import.",
                     f"exit={cold_meta['exit']}, first_pass_diagnostics={len(cold_errors)}",
                     "ERROR" if cold_meta["exit"] != 0 else "PASS",
                     "RUNTIME VERIFIED" if cold_meta["exit"] == 0 else "NOT VERIFIED", cold_meta["log"]))
    check_stage("warm_import", "Second editor import with generated cache", ["--import", "--verbose"], 150,
                "Exit 0 and no script, parse, or failed-load diagnostics")
    assets, products, orphans = import_targets(project, files)
    missing = [path for path in products if not (project / path).is_file()]
    cases.append(row("products", "Import outputs for available source assets", "*.import",
                     "Check each remap destination after two imports", "Every available source has its cached product",
                     f"{len(assets)} sources, {len(products)} destinations, missing={missing}",
                     "PASS" if assets and len(products) >= len(assets) and not missing else "FAIL",
                     "RUNTIME VERIFIED", commands["warm_import"]["log"]))
    cases.append(row("orphan_imports", "Upstream import descriptor source integrity", "*.import",
                     "Inspect tracked descriptor source filenames", "All source files exist",
                     f"{len(original_orphans)} missing: {original_orphans}", "FAIL" if original_orphans else "PASS",
                     "SOURCE VERIFIED"))
    main_out = check_stage("main_start", "Uninstrumented default headless launch", ["--quit-after", "120", "--fixed-fps", "60"], 45,
                           "Exit 0, menu runs for 120 fixed frames, and no script or load error")
    leak_lines = [line.strip() for line in main_out.splitlines() if EXIT_NOISE.search(line)]
    cases.append(row("shutdown_leak", "Resources reported in use when the default scene quits",
                     "Godot exit cleanup after Scenes/main_menu.tscn", "--quit-after 120",
                     "No resource-leak error at process exit",
                     "; ".join(leak_lines) if leak_lines else "none",
                     "FAIL" if leak_lines else "PASS", "RUNTIME VERIFIED", commands["main_start"]["log"]))
    # Instrumentation is added only after the original default main scene has run.
    config = project / "project.godot"
    config_unchanged = config.read_bytes() == (pristine / "project.godot").read_bytes()
    config.write_text((pristine / "project.godot").read_text().replace("run/disable_stdout=true", "run/disable_stdout=false"))
    probes = project / "fyp_probe"
    shutil.copytree(HERE / "test_scripts", probes)
    groups = {group: ["res://" + f for f in paths] for group, paths in {
        "scripts": [f for f in files if f.endswith(".gd")],
        "content": [f for f in files if f.endswith((".tscn", ".tres", ".dialogue"))],
        "assets": [f for f in assets if not f.endswith(".dialogue")],
    }.items()}
    manifest = json.dumps(groups, indent=2, ensure_ascii=False) + "\n"
    (probes / "resources.json").write_text(manifest)
    (logs / "resource-manifest.json").write_text(manifest)
    for script, ids in [("resource_probe", ["autoload", "scripts", "content", "assets", "menu"]),
                         ("game_probe", GAME_IDS)]:
        scene = f'''[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://fyp_probe/{script}.gd" id="1"]

[node name="Probe" type="Node"]
script = ExtResource("1")
'''
        (probes / (script + ".tscn")).write_text(scene)
        limit = 240 if script == "game_probe" else 90
        meta, stdout = invoke(script, ["--headless", "--path", str(project), "--fixed-fps", "60",
                                       "res://fyp_probe/" + script + ".tscn"], limit)
        seen, issues = set(), []
        for line in stdout.splitlines():
            if not line.startswith("FYP_CASE "):
                continue
            try:
                case = json.loads(line.removeprefix("FYP_CASE "))
                if not all(k in case for k in FIELDS[:7]) or case["id"] not in ids or case["id"] in seen or case["status"] not in STATES:
                    raise ValueError("Unexpected ID, duplicate ID, missing field or unknown status")
                seen.add(case["id"])
                cases.append(dict(case, evidence="RUNTIME VERIFIED" if case["status"] in ("PASS", "FAIL") else "NOT VERIFIED", log=meta["log"]))
            except (ValueError, TypeError) as exc:
                issues.append(f"{exc}: {line}")
        for key in ids:
            if key not in seen:
                cases.append(row(key, key.replace("_", " "), script + ".gd", "Await case observation",
                                 "Case record", "No observation emitted", "ERROR", "NOT VERIFIED", meta["log"]))
        complete = "FYP_DONE" in stdout.splitlines() and meta["exit"] == 0 and not issues and seen == set(ids)
        errors = len(functional_errors(stdout))
        status = "ERROR" if not complete else "FAIL" if errors else "PASS"
        cases.append(row(script + "_log", script + " execution and diagnostics", script + ".gd",
                         "Inspect complete process output including shutdown", "Completed protocol and no engine errors",
                         f"exit={meta['exit']}, cases={len(seen)}/{len(ids)}, diagnostics={errors}, protocol={issues}",
                         status, "RUNTIME VERIFIED" if complete else "NOT VERIFIED", meta["log"]))
    for key, title, status, source, reason in json.loads((HERE / "test_cases/scope.json").read_text()):
        cases.append(row(key, title, source, "Source inspection / coverage disposition", "See scope rationale",
                         reason, status, "SOURCE VERIFIED" if status == "NOT IMPLEMENTED" else "NOT VERIFIED"))
    return cases, commands, version.strip(), config_unchanged


def write_results(output, cases, metadata):
    counts = collections.Counter(c["status"] for c in cases)
    summary = {s: counts[s] for s in STATES}
    report = dict(metadata, summary=summary, total=len(cases), cases=cases)
    (output / "test_results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    with (output / "test_results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(cases)
    lines = ["# 功能测试逐项记录", "", f"Godot `{metadata['godot']}`。共 {len(cases)} 项。", "",
             " | ".join(summary), " | ".join("---" for _ in summary), " | ".join(map(str, summary.values())),
             "", "| ID / Case | Source | Input | Expected | Actual | Status / Evidence | Log |",
             "|---|---|---|---|---|---|---|"]
    for c in cases:
        values = [c["id"] + " · " + c["name"], c["source"], c["input"], c["expected"], c["actual"],
                  c["status"] + " · " + c["evidence"], "[log](" + c["log"] + ")" if c["log"] else "—"]
        lines.append("| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in values) + " |")
    (output / "test_report.md").write_text("\n".join(lines) + "\n")
    print(f"{output}\n{json.dumps(summary)}")
    return 1 if counts["FAIL"] or counts["ERROR"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", default=os.environ.get("GODOT_BIN"))
    parser.add_argument("--output", type=Path, help="New result directory (default: timestamped run under fyp/results)")
    parser.add_argument("--source", default="worktree",
                        help="'worktree' (current files, including untracked non-ignored ones) or a commit-ish such as "
                             "upstream-original or 720c252 (exact committed tree)")
    args = parser.parse_args()
    binary = args.godot or shutil.which("godot") or str(Path.home() / "Downloads/Godot.app/Contents/MacOS/Godot")
    output = args.output or ROOT / "fyp/results" / dt.datetime.now().strftime("run-%Y%m%d-%H%M%S-%f")
    output = output.resolve()
    if (output / "test_results.json").exists() or (output / "logs" / "cold_import.log").exists():
        parser.error("Choose a fresh output directory to preserve previous observations.")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="arcane-baseline-") as tmp:
        project = Path(tmp) / "game"
        pristine = Path(tmp) / "pristine"
        files, label, commit = collect_source(args.source, project)
        digest = hashlib.sha256()
        for name in files:
            digest.update(name.encode() + b"\0" + hashlib.sha256((project / name).read_bytes()).digest())
            dest = pristine / name
            if name == "project.godot" or name.endswith(".import"):
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(project / name, dest)
        cases, commands, version, config_same = run(project, output, binary, files, pristine)
    return write_results(output, cases, {"utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                         "source": label, "source_commit": commit,
                         "head": git("rev-parse", "HEAD").strip(), "upstream": git("rev-parse", BASE + "^{}").strip(),
                         "tree_sha256": digest.hexdigest(), "source_file_count": len(files), "godot": version,
                         "project_config_equal_after_import": config_same, "commands": commands})


if __name__ == "__main__":
    raise SystemExit(main())
