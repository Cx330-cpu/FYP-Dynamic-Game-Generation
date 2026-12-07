"""IMP-702 Gate G: record implementation results for U-23..U-30 and register the issues found in Gates B-F.

Idempotent: re-running sets the same values. Historical fields (problem, detail, source, earlier progress) are kept;
results are written to imp702_progress, status and evidence only. Run backend/scripts/render_issue_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTER = ROOT / "fyp" / "docs" / "development_issue_register.json"
R = "fyp/results/phase7/imp702/"

UPDATES = {
    "U-23": dict(status="Open",
                 imp702_progress="Gate A registration kept. Runtime side re-confirmed in the goal world: a duplicate orb give_item is refused by "
                                 "EffectExecutor and does not raise the count (orb_objective OC05). The functional model is unchanged, so the "
                                 "symbolic/runtime gap for non-stackable duplicate rewards remains.",
                 add_evidence=[R + "orb-objective/orb_objective_results.json (OC05)"]),
    "U-24": dict(status="Integration-tested",
                 imp702_progress="Implemented in Gate B: goal_world_v1 profile (sanctuary only) is the default; the main menu holds the start "
                                 "scene as a string path; sanctuary_start.tscn has no LevelExit; the catalog loads, registers and exports only "
                                 "reg_sanctuary. Godot probes confirm no legacy level is cached at any point (initial_world IW01-IW05, IW12, IW17) "
                                 "and the legacy_arcane_v1 profile still reproduces the original world (legacy_isolation LI00-LI11, IMP-401/501/701 "
                                 "regressions). Not closed: researcher review and manual playtest pending.",
                 add_evidence=[R + "initial-world/initial_world_results.json", R + "legacy-isolation/legacy_isolation_results.json",
                               R + "regression/regression_summary.json"]),
    "U-25": dict(status="Open",
                 imp702_progress="Shared Validator unchanged (rule proposal not approved or implemented). Goal-world runtime evidence: "
                                 "inventory, reserved-flag write and reserved-flag effect candidates are rejected (PROTECTED_PATH_WRITE, "
                                 "ENGINE_RESERVED_FLAG_WRITE, ENGINE_RESERVED_FLAG_EFFECT). Making the already-held fire orb stackable was "
                                 "rejected as IMMUTABLE_ENTITY_MODIFIED and deactivating the earth orb as REFERENCE_TO_UNAVAILABLE_ENTITY, "
                                 "because in that state the orbs were referenced by history or dialogue. The protection is therefore "
                                 "context-dependent: the Gate A audit shows the same edits accepted when the orb is unreferenced; rename and "
                                 "impersonation were not exercised in Godot. Victory counts the fixed item ids only.",
                 add_evidence=[R + "orb-objective/orb_objective_results.json (OC02, OC04, OC06, OC07, OC09)",
                               R + "orb-objective/backend-audit/"]),
    "U-26": dict(status="Integration-tested",
                 imp702_progress="Implemented in Gate C: GoalObjective derives progress from the committed inventory, records the cause of "
                                 "every orb acquisition in engine-reserved flags, writes one goal_completed commit with __goal__victory and "
                                 "shows the victory screen; HUD shows 宝珠 n/4. Verified: text cannot win (OC02), 3/4 gives no victory (OC08, "
                                 "B10), 4/4 gives exactly one goal_completed (OC12, B12), no generation after victory (OC15). The legacy "
                                 "epilogue is unchanged for historical runs. Evidence path corrected at Gate G: the legacy ending script "
                                 "is Scripts/epilogue_controller.gd (Gate A listed Scripts/epilogue.gd).",
                 replace_evidence={"Scripts/epilogue.gd": "Scripts/epilogue_controller.gd"},
                 add_evidence=[R + "orb-objective/orb_objective_results.json",
                               R + "human-control-full-adventure/b1_full_adventure_results.json"]),
    "U-27": dict(status="Open",
                 imp702_progress="Measured offline (no real API) on the B1 full adventure: estimated input grows from 25,954 to 36,573 "
                                 "tokens over 10 checkpoints and 4 validated updates, i.e. 0.914 of the 40,000 REAL guard; about 3,528 "
                                 "tokens per validated update, so no further similar update would fit. The constant prompt overhead is "
                                 "20,737 characters and world_history.recent_events grows from 1 to 19 entries (no cap; see U-15). A "
                                 "four-orb adventure written by a model is likely to need more updates than the minimal B1 script. Any "
                                 "context-management or budget change is a researcher decision.",
                 add_evidence=[R + "continuous-generation/budget_measurement.json", "fyp/tests/imp702/measure_budget.py"]),
    "U-28": dict(status="Open",
                 imp702_progress="Unchanged. B1 obtained all four orbs without standalone pickups (encounter loot, quest reward, dialogue "
                                 "choice, world event on an encounter defeat). Capabilities stay honest; no extension.",
                 add_evidence=[R + "human-control-full-adventure/b1_full_adventure_results.json (B13)"]),
    "U-29": dict(status="Open",
                 imp702_progress="Unchanged. Mock and replay modes run every eligible checkpoint of a session (CheckpointPolicy); real "
                                 "mode keeps one_shot, max_calls=1 and FYP_G1_SINGLE_CHECKPOINT. No real call was made in IMP-702.",
                 add_evidence=[R + "continuous-generation/checkpoint_policy_results.json"]),
    "U-30": dict(status="Open",
                 imp702_progress="Unchanged; no participant work. The automated B1 run takes about 94 s of game time with teleporting probe "
                                 "steps, which says nothing about human play length.",
                 add_evidence=[]),
}

NEW = [
    {"id": "U-31", "priority": "P2", "source": "IMP-702 Gate E fixture authoring (fyp/tests/imp702/author_fixtures.py)",
     "problem": "Human Control fixtures were written by the coding agent, not by the researcher",
     "detail": "The B1 full-adventure responses and the orb-objective control responses are labelled HUMAN_AUTHORED_CONTROL (each file "
               "carries an author_note), but they were written by the coding agent under the IMP-702 brief. They are engineering "
               "positive controls, not researcher-designed content, and one authoring attempt was rejected by the unchanged chain "
               "(UNRESOLVED_TEMP_ID, preserved under full-adventure-authoring-attempts/attempt-01). Citing B1 as researcher-authored "
               "control, or using it as a quality reference, needs the researcher's review or replacement.",
     "main_task": "Researcher review of the B1 fixture before it is cited in the dissertation or used as a reference",
     "status": "Open",
     "evidence": ["fyp/tests/imp702/author_fixtures.py", "fyp/tests/imp702/fixtures/full_adventure/",
                  R + "full-adventure-authoring-attempts/attempt-01/README.md"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered at Gate G; fixtures are reproducible (author_fixtures.py --check) and hash-pinned (expected_sha256)."},
    {"id": "U-32", "priority": "P2", "source": "IMP-702 Gate F (manual playtest entry provided, not executed)",
     "problem": "The full four-orb adventure has not been played by a human",
     "detail": "The B1 probe drives real game nodes (enemy hurtboxes, interaction signals, dialogue responses, exits) but teleports "
               "the player between targets. Walking through generated layouts, combat difficulty, readability of generated dialogue, "
               "HUD and victory-screen presentation, and soft-lock duration during a request are unverified by human play. The launch "
               "entry (fyp/tests/imp702/start_playtest.zsh) is checked headless only.",
     "main_task": "Researcher manual playtest (fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md MP-01..MP-12) before IMP-801 acceptance",
     "status": "Open",
     "evidence": ["fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md", R + "manual-playtest/README.md"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered at Gate G; manual playtest NOT EXECUTED."},
]


def main():
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in reg["u_issues"]}
    for iid, upd in UPDATES.items():
        issue = by_id[iid]
        issue["status"] = upd["status"]
        issue["imp702_progress"] = upd["imp702_progress"]
        for old, new in upd.get("replace_evidence", {}).items():
            issue["evidence"] = [new if ev == old else ev for ev in issue["evidence"]]
        for ev in upd["add_evidence"]:
            if ev not in issue["evidence"]:
                issue["evidence"].append(ev)
    for issue in NEW:
        if issue["id"] in by_id:
            by_id[issue["id"]].update(issue)
        else:
            reg["u_issues"].append(issue)
    reg["updated_by_task"] = "IMP-702 Gate G (U-23..U-30 results; U-31, U-32 registered; no real API)"
    reg["updated_at"] = "2026-12-05"
    marker = " IMP-702 Gate G 2026-12-05:"
    if marker not in reg["notes"]:
        reg["notes"] += (marker + " U-24 and U-26 Integration-tested (Godot probes; not closed pending researcher review and manual "
                         "playtest); U-25, U-27..U-30 stay Open with measured results; U-31 (Human Control fixtures written by the "
                         "coding agent) and U-32 (full adventure not played by a human) registered. U-15..U-22 and DEC-U10 unchanged.")
    REGISTER.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("updated", sorted(UPDATES), "registered", [i["id"] for i in NEW])


if __name__ == "__main__":
    main()
