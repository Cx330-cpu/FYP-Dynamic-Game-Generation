# Original-game functional tests

These tests exercise the Arcane Quest tree at `upstream-original`. They do not modify the working copy's scenes, scripts, dialogues or assets.

`run_tests.py` copies every file listed by `git ls-tree upstream-original` into a temporary directory, runs Godot there, and writes results to the directory given by `--output`. The probe scripts are copied into that temporary project only, as `res://fyp_probe/`. `project.godot` in the temporary copy has `run/disable_stdout` turned off so the probe can print. The repository `project.godot` is not edited. The runner checks that the temporary `project.godot` still matches the repository after the editor import and before that one-line change.

## Requirements

- Godot 4.3. The runner refuses other versions because `project.godot` sets `config/features` to 4.3.
- Python 3 with the standard library only. No GUT, GdUnit or extra Godot plugins are installed.

## Run

```bash
python3 fyp/tests/original_game/run_tests.py \
  --godot "$HOME/Downloads/Godot.app/Contents/MacOS/Godot" \
  --output fyp/results/phase1-rerun
```

`--output` must be a new directory. The accepted run for this phase is `fyp/results/phase1/`.

The process runs, in order:

1. `godot --version`
2. `godot --headless --import` twice (cold cache, then warm cache)
3. The unmodified main scene for 120 fixed frames, then quit
4. `resource_probe.tscn`, which loads every tracked script, scene, resource and dialogue, checks the five autoloads, and toggles the menu Help button
5. `game_probe.tscn`, which drives the real menu, prologue, Fire, Water, final level, both epilogue branches, death and a second start

Headless Godot is given `--fixed-fps 60`. Scene changes, the ten-second secret-coin timer and the five-second bomb fuse use that simulated clock.

## Results

- `test_results.json` — full machine-readable report
- `test_results.csv` — one row per case
- `test_report.md` — the same rows as a table
- `logs/` — stdout of each Godot process

Status values are only `PASS`, `FAIL`, `ERROR`, `NOT IMPLEMENTED`, `MANUAL REQUIRED`, `NOT VERIFIED` and `SKIPPED`. The runner returns exit code 1 when any case is `FAIL` or `ERROR`. Those statuses are not counted as passes.

## What is intentionally not automated

`test_cases/scope.json` records systems the source does not implement, and play checks that need a person: the full manual route, presentation, the physical mirror puzzle, and collecting all 99 coins. Those steps are in `fyp/docs/phase1/manual_test_checklist.md`.
