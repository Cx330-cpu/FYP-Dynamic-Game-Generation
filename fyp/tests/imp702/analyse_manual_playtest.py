"""Evidence analysis of the IMP-702 researcher manual playtests (B1 and R5-corrected, 2026-12-05).

Read-only over the session directories under fyp/results/phase7/imp702/manual-playtest/. The
IMP-701 quest demo writes its interaction log to Godot user:// rather than the session directory,
so those logs are copied (with SHA-256) into manual-playtest/analysis/quest-logs/ first. Output:
manual-playtest/analysis/manual_playtest_analysis.json. No model call, no game run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PLAYTEST = ROOT / "fyp/results/phase7/imp702/manual-playtest"
USER_DIR = Path.home() / "Library/Application Support/Godot/app_userdata/奥术征途"
B1_DIR = "b1-20261205T063251Z"
R5_DIRS = ("r5-corrected-20261205T063533Z", "r5-corrected-20261205T063907Z")
GOAL_REGIONS = {"reg_sanctuary"}


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def session_txt(directory: Path) -> dict:
    out = {}
    for line in (directory / "session.txt").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        out[key] = value
    return out


def audits(directory: Path) -> list:
    rows = []
    for path in sorted((directory / "backend-audit").rglob("*.json")):
        audit = json.loads(path.read_text(encoding="utf-8"))
        call = audit.get("model_call") or {}
        rows.append({"file": str(path.relative_to(ROOT)), "request_id": audit["request_id"],
                     "termination_status": audit["termination_status"], "model_call_mode": call.get("mode"),
                     "generation_label": (audit.get("generation_source") or {}).get("label")})
    return rows


def analyse_b1(directory: Path) -> dict:
    tele_files = sorted((directory / "telemetry").glob("*.jsonl"))
    events = [e for f in tele_files for e in jsonl(f)]
    by = lambda name: [e for e in events if e["event"] == name]  # noqa: E731
    start, end = by("session_start")[0]["data"], by("session_end")[-1]
    finished = by("generation_finished")
    created_regions = sorted({r for e in finished for r in e["data"].get("changes", {}).get("regions", {}).get("created", [])})
    visits = [{"region_id": e["data"]["region_id"], "first_visit": e["data"]["first_visit"], "t_ms": e["t_ms"],
               "world_version": e["world_version"]} for e in by("region_visit")]
    goal = by("goal_completed")
    backend = audits(directory)
    legacy_visits = [v for v in visits if v["region_id"] not in GOAL_REGIONS | set(created_regions)]
    return {
        "session_dir": str(directory.relative_to(ROOT)),
        "telemetry": [{"file": str(f.relative_to(ROOT)), "sha256": sha256(f)} for f in tele_files],
        "launch": session_txt(directory),
        "environment_profile": start["profile"],
        "g1_mode": start["g1_mode"], "manual_hotkey": start["manual_hotkey"],
        "checkpoints": {"eligible": len(by("checkpoint_eligible")), "deferred": len(by("checkpoint_deferred")),
                        "generations": len(finished),
                        "rows": [{"world_version": e["data"]["base_world_version"], "code": e["data"]["code"],
                                  "reasons": e["data"].get("reasons")} for e in finished]},
        "validated_updates": sum(a["termination_status"] == "VALIDATED_UPDATE" for a in backend),
        "termination_counts": {s: sum(a["termination_status"] == s for a in backend)
                               for s in sorted({a["termination_status"] for a in backend})},
        "dynamic_regions_created": created_regions,
        "region_visits": visits,
        "legacy_region_visits": legacy_visits,
        "orb_acquisitions": [{"item_id": a["item_id"], "action_type": a["action_type"], "target_ids": a["target_ids"],
                              "world_version": a["world_version"]} for a in (goal[0]["data"]["acquisitions"] if goal else [])],
        "final_orbs": end["data"]["orbs"],
        "goal_completed": {"recorded": bool(goal), "world_version": goal[0]["world_version"] if goal else None,
                           "t_ms": goal[0]["t_ms"] if goal else None},
        "victory_screen": "not instrumented in telemetry; shown by the code path after goal_completed and confirmed "
                          "only by the researcher's report of 通关 (screen contents not reported)",
        "deaths_or_resets": len(by("player_respawned")) + len(by("session_reset")),
        "real_api_calls": sum(a["model_call_mode"] == "REAL_MODEL_CALL" for a in backend),
        "model_call_modes": sorted({a["model_call_mode"] for a in backend}),
        "generation_labels": sorted({a["generation_label"] for a in backend if a["generation_label"]}),
        "play_time": {"session_start_to_goal_s": end["data"]["duration_s"],
                      "clock": "SessionTelemetry t_ms is wall-clock time since the session (new game) started",
                      "window_upper_bound": "the next launch (r5-corrected) started 2 min 42 s after the B1 launch"},
        "backend_audits": backend,
    }


def r5_session(directory: Path, copies: Path) -> dict:
    backend = audits(directory)
    run = backend[0]["request_id"].split("_g")[0]
    source = USER_DIR / f"imp701_quest_{run}.jsonl"
    copy = copies / source.name
    if not copy.exists():
        shutil.copy2(source, copy)
    rows = jsonl(copy)
    commit = next(r for r in rows if r["event"] == "engine_result")["data"]
    interactions = []
    quest = {"state": "not_accepted", "completed_objectives": []}
    key_obtained = False
    for r in rows:
        obs = r["data"].get("observation")
        if r["event"] != "generated_content_interaction" or not obs:
            continue
        deltas = obs.get("committed_state_deltas", {})
        interactions.append({"at_ms": r["at_ms"], "action_type": obs["action_type"], "summary": obs["summary"],
                             "world_version_after": obs.get("world_version_after"), "deltas": sorted(deltas)})
        for path, change in deltas.items():
            if path == "runtime_state.quest_runtime.quest_gen_fire_key_quest":
                quest = dict(change["to"])
            elif path == "runtime_state.quest_runtime.quest_gen_fire_key_quest.completed_objectives":
                quest["completed_objectives"] = change["to"]
            elif path == "runtime_state.quest_runtime.quest_gen_fire_key_quest.state":
                quest["state"] = change["to"]
            elif path == "runtime_state.player_state.inventory" and "item_key" in change["to"]:
                key_obtained = True
    return {
        "session_dir": str(directory.relative_to(ROOT)),
        "launch": session_txt(directory),
        "quest_log_source": str(source).replace(str(Path.home()), "~"),
        "quest_log_copy": str(copy.relative_to(ROOT)), "quest_log_sha256": sha256(copy),
        "s2_commit": {"status": commit.get("status"), "source": commit.get("source"),
                      "s2_hash_verified": commit.get("s2_hash_verified"),
                      "base_world_version": commit.get("base_world_version"), "world_version": commit.get("world_version"),
                      "changes": {f"{k}.{op}": v[op] for k, v in commit.get("changes", {}).items() if isinstance(v, dict)
                                  for op in ("created", "updated", "removed") if v.get(op)}},
        "backend_audits": backend,
        "real_api_calls": sum(a["model_call_mode"] == "REAL_MODEL_CALL" for a in backend),
        "post_s2_interactions": interactions,
        "fire_key_quest_final": quest,
        "key_obtained": key_obtained,
        "turned_in": quest.get("state") == "completed",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--output", type=Path, default=PLAYTEST / "analysis/manual_playtest_analysis.json")
    args = ap.parse_args()
    copies = args.output.parent / "quest-logs"
    copies.mkdir(parents=True, exist_ok=True)
    b1 = analyse_b1(PLAYTEST / B1_DIR)
    r5 = [r5_session(PLAYTEST / d, copies) for d in R5_DIRS]
    result = {
        "schema": "imp702.manual_playtest_analysis.v1",
        "kind": "researcher manual playtest (keyboard play in a game window), distinct from the automated teleport probes",
        "researcher_feedback": {
            "b1": "adventure finished with normal manual play; real generated follow-up content; game cleared (通关); "
                  "experience rough but the dynamic adventure runs",
            "r5_corrected": "after the herb quest the HUD showed MOCK_MODEL_CALL 已提交 S2 v7; could not find how to enter "
                            "or complete the follow-up quest; the game appeared to stay in the original prologue",
        },
        "b1": b1,
        "r5_corrected": r5,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"b1": {k: b1[k] for k in ("environment_profile", "validated_updates", "termination_counts",
                                                "dynamic_regions_created", "final_orbs", "goal_completed",
                                                "real_api_calls", "play_time")},
                      "b1_orbs": b1["orb_acquisitions"], "b1_legacy_visits": b1["legacy_region_visits"],
                      "r5": [{k: s[k] for k in ("session_dir", "s2_commit", "fire_key_quest_final", "key_obtained",
                                                "turned_in", "real_api_calls")} for s in r5]},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
