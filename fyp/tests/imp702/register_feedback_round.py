"""IMP-702 researcher-feedback round (2026-12-05): record manual playtest results, the Objective Integrity Rule
(rule set IMP-702.1), the Adventure Session and the prepared Single-Agent comparison in both registers.

Idempotent and append-only for earlier text: progress and notes gain one marked paragraph; earlier fields are kept;
RD-019/RD-020 and U-33/U-34 are added once. Run backend/scripts/render_{decision,issue}_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DECISIONS = ROOT / "fyp" / "docs" / "research_decision_register.json"
ISSUES = ROOT / "fyp" / "docs" / "development_issue_register.json"
R = "fyp/results/phase7/imp702/"
RERUN = R + "rerun-20261205-feedback-2/"
MARK = "Feedback round 2026-12-05:"
ANALYSIS = R + "manual-playtest/analysis/manual_playtest_analysis.json"


def append(text: str, addition: str) -> str:
    if MARK in (text or ""):
        return text
    return ((text or "").rstrip() + " " + MARK + " " + addition).strip()


DECISION_UPDATES = {
    "RD-015": dict(
        implementation_status="Automated-verified",
        requires_further_review="No - rule set IMP-702.1 implemented on the researcher's instruction of 2026-12-05; "
                                "Gold Standard and quality evaluation of acquisitions remain separate (principle 9)",
        add_impacted_components=["backend/app/services/validation_rules.py (check_objective_items)",
                                 "backend/app/services/validator.py (ValidationConfig.objective_item_integrity)"],
        add_evidence=["backend/tests/test_imp702_objective_rule.py",
                      R + "objective-rule/historical_replay.json",
                      R + "objective-rule/orb_integrity_audit_rule_imp702_1.json",
                      RERUN + "orb-objective/orb_objective_results.json"],
        note="The researcher's instruction 'complete the Objective Integrity Rule' implemented the proposal as rule set "
             "IMP-702.1: any change to, or removal of, an S1 item with item_type relic and archetype_prefab orb is a "
             "BLOCKING WORLD_STATE finding OBJECTIVE_ITEM_DEFINITION_IMMUTABLE, identically for every generation source; "
             "new items (including look-alikes) and unrelated item edits are unaffected. ValidationConfig.objective_item_"
             "integrity=False reproduces the earlier rule set and the archived R5 config fingerprint; the replay of 67 "
             "archived audits changes no verdict (2 already-rejected orb probes gain the finding). In Godot the rule now "
             "blocks the stackable and deactivate candidates (orb_objective OC07, OC09). Contract v1.2.1 and "
             "unknown_policy=reject unchanged."),
    "RD-016": dict(
        add_evidence=[RERUN + "single-agent-adventure/dry-run/adventure_dry_run_results.json"],
        note="CheckpointPolicy stops generating for the rest of a session when the backend answers HTTP 429 with a "
             "*BUDGET_EXHAUSTED code (generation_budget_exhausted, then checkpoint_skipped with the reason); play continues "
             "with no hidden content (dry run AD03-AD05). B1 manual play: 9 checkpoints in 90.9 s, 4 validated updates, "
             "5 legal no_update; trigger parameters are still uncalibrated against real-model data."),
    "RD-003": dict(note="B1 researcher manual playtest (keyboard, zero real API): all four orbs obtained by four different "
                        "mechanisms and goal_completed recorded at 4/4 (" + ANALYSIS + "). Status unchanged; MP items "
                        "are recorded individually in the Manual Playtest Guide."),
}

NEW_DECISIONS = [
    {"id": "RD-019", "label": "Single-Agent adventure comparison", "date": "2026-12-05",
     "title": "Same-environment Single-Agent comparison in goal_world_v1 and the Adventure Session",
     "previous_decision": "IMP-701: real G1 ran once per run (one_shot, max_calls=1, FYP_G1_SINGLE_CHECKPOINT) in the "
                          "legacy environment; R5-corrected was a human-corrected control there.",
     "current_decision": "The next Single-Agent comparison is run in goal_world_v1 between the developer-curated scripted "
                         "control (B1, HUMAN_AUTHORED_CONTROL) and real Single-Agent generation, sharing the sanctuary, the "
                         "four-orb goal, the initial player state, EngineCapabilities, Full WorldContext, contract, Shared "
                         "Validator, CheckpointPolicy, AtomicPatchApplier and runtime. A formal multi-round adventure mode "
                         "(FYP_G1_SESSION_MODE=adventure) runs one SingleAgentBaseline call per eligible checkpoint under the "
                         "unchanged per-call limits, with an explicit per-session call cap, a worst-case cost cap (every "
                         "admission reserves one per-call ceiling) and a session-count cap; the policy stops on the first "
                         "429 *BUDGET_EXHAUSTED. The one-shot diagnostic mode stays the default. B1's authored content is "
                         "never given to the model (the prompt is rendered from the world state only).",
     "rationale": "B1 and R5-corrected are in different environments; a controlled comparison needs the same "
                  "environment and rules, and a multi-round adventure needs a bounded session budget instead of the "
                  "single-call guard.",
     "impacted_components": ["backend/app/services/adventure_session.py", "backend/app/api/world_update.py",
                             "Scripts/World/checkpoint_policy.gd", "fyp/tests/imp702/start_single_agent_adventure.zsh",
                             "fyp/tests/imp702/plan_single_agent_budget.py"],
     "impacted_documents": ["fyp/docs/phase7/IMP-702_Implementation_Report.md",
                            "fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md"],
     "decision_status": "Approved",
     "implementation_status": "Automated-verified",
     "evidence": ["backend/tests/test_imp702_adventure_session.py",
                  RERUN + "single-agent-adventure/dry-run/adventure_dry_run_results.json",
                  R + "single-agent-adventure/budget_plan.json"],
     "supersedes": [],
     "requires_further_review": "Yes - the real run needs the researcher's authorisation of profile, prompt version, "
                                "session caps and the 40k input guard option (U-27); DEC-U10 remains Open",
     "implementation_note": "Prepared only: no real call made. Dry run with real calls disabled: two admitted calls "
                            "blocked locally (calls_sent 0), the third refused 429 SESSION_BUDGET_EXHAUSTED, the policy "
                            "stopped, play continued with no content and no orbs (AD00-AD05)."},
    {"id": "RD-020", "label": "B1 vs R5-corrected interpretation", "date": "2026-12-05",
     "title": "Interpretation of the B1 manual clear and the R5-corrected control",
     "previous_decision": "No recorded interpretation of the two manual playtests.",
     "current_decision": "B1 is the complete engineering-feasibility validation of the new four-orb formal environment "
                         "(researcher manual clear, scripted human-authored content). R5-corrected is the human-corrected "
                         "control of a real model output in the old environment. They are not a strictly controlled "
                         "same-environment experiment. B1 has real manual clear feedback; R5-corrected has an observed S2 "
                         "commit, and its follow-up interaction remains pending manual verification (U-33).",
     "rationale": "Keeps environment, content source and evidence type apart when citing either result.",
     "impacted_components": [],
     "impacted_documents": ["fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md",
                            "fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md"],
     "decision_status": "Approved",
     "implementation_status": "Not Applicable",
     "evidence": [ANALYSIS],
     "supersedes": [],
     "requires_further_review": "No"},
]

ISSUE_UPDATES = {
    "U-25": dict(status="Integration-tested",
                 add_evidence=["backend/tests/test_imp702_objective_rule.py", R + "objective-rule/historical_replay.json",
                               RERUN + "orb-objective/orb_objective_results.json (OC07, OC09)"],
                 text="Implemented as rule set IMP-702.1 (OBJECTIVE_ITEM_DEFINITION_IMMUTABLE) on the researcher's "
                      "instruction: rename, description, value, stackable, deactivate and removal of any S1 orb are "
                      "blocked in both the legacy R5 and the goal-world contexts regardless of references; look-alike new "
                      "items pass. The earlier rule set stays reproducible (fingerprint and verdicts); the historical "
                      "replay of 67 audits changes no verdict. Not closed: the symbolic/runtime gap for duplicates (U-23) "
                      "and quality judgement of acquisitions remain."),
    "U-27": dict(status="Open",
                 add_evidence=[R + "single-agent-adventure/budget_plan.json", "fyp/tests/imp702/plan_single_agent_budget.py"],
                 text="Offline budget plan (no call): per-call reservation ceiling 0.0144576 USD (40,000 estimated input + "
                      "2,048 output at flash peak rates); archived flash calls bill 0.305-0.309 of the estimated input and "
                      "at most 978 output tokens (<= 0.0042 USD per call). Session options 8/12/16/20 calls with worst case "
                      "0.11568/0.17352/0.23136/0.28920 USD. Guard options listed (keep 40k, raise to 60k, or reserve on a "
                      "calibrated estimate); each change needs the researcher's decision."),
    "U-29": dict(status="Integration-tested",
                 add_evidence=["backend/tests/test_imp702_adventure_session.py",
                               RERUN + "single-agent-adventure/dry-run/adventure_dry_run_results.json"],
                 text="Opt-in Adventure Session (FYP_G1_SESSION_MODE=adventure) implemented: one call per checkpoint under "
                      "the unchanged per-call limits, explicit session call and worst-case cost caps, a session-count cap, "
                      "429 SESSION_BUDGET_EXHAUSTED, a per-session ledger, goal-world only, no replay script, no Pro profile. "
                      "one_shot stays the default. Verified with real calls disabled (pytest and Godot dry run, calls_sent 0); "
                      "not closed until an authorised real pilot."),
    "U-32": dict(status="Open",
                 add_evidence=[ANALYSIS, R + "manual-playtest/b1-20261205T063251Z/"],
                 text="B1 was played by the researcher with the keyboard (zero real API): the adventure finished, follow-up "
                      "content was generated, the game was cleared. Evidence: goal_world_v1, 9 checkpoints, 4 validated "
                      "updates, 3 generated regions all entered, no legacy region, orbs by pickup / quest / dialogue / "
                      "combat-triggered event, goal_completed at 4/4 (v25) 90.9 s after the session started. The researcher "
                      "described the experience as rough. MP items are partly covered (see the Manual Playtest Guide); "
                      "death/respawn, new-game reset and A1 were not played."),
    "U-31": dict(status="Open", add_evidence=[],
                 text="Unchanged: the B1 manual clear validates the environment, not the authorship or quality of the "
                      "agent-written control content."),
}

NEW_ISSUES = [
    {"id": "U-33", "priority": "P2", "source": "IMP-702 researcher manual playtest of r5-corrected (2026-12-05)",
     "problem": "R5-corrected follow-up quest is hard to find and complete by normal play",
     "detail": "After the herb quest the S2 (v7) is committed, but the follow-up has no guidance in the IMP-701 demo HUD. "
               "The quest is offered only as an injected choice on Eileen's entry node; the key comes from her dialogue "
               "choice 「我去取钥匙。」 under 「还有其他需要帮忙的事吗？」 (repeatable), while the quest text says the key is "
               "in 火焰之境, inviting the player to leave through the original one-way prologue exit, after which Eileen "
               "cannot be reached. The researcher accepted the quest and got the key in session 1 but did not hand it in; "
               "in session 2 they chose 「以后再说。」. No runtime defect was found: the chain is reachable by keyboard.",
     "main_task": "Researcher decision whether to add an optional generic post-S2 HUD hint in Scenes/Debug/imp701_quest_demo.gd "
                  "(the R5 candidate and its evidence stay unchanged) or to rely on the exact manual steps in the guide",
     "status": "Open",
     "evidence": [ANALYSIS, R + "manual-playtest/r5-corrected-20261205T063533Z/",
                  R + "manual-playtest/r5-corrected-20261205T063907Z/"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the feedback round; exact steps added to the Manual Playtest Guide; MP-03 PARTIAL."},
    {"id": "U-34", "priority": "P3", "source": "IMP-702 feedback-round full Godot rerun",
     "problem": "Headless probes can time out HTTP polls in game time",
     "detail": "Under --fixed-fps 60 headless runs the frame delay is skipped, so game time runs far faster than wall-clock "
               "while HTTPRequest timeouts count game time. A 5 s poll timeout expired in about 35 ms when the single "
               "backend worker was busy, giving HTTP_TRANSPORT_ERROR (result 13) and failing B03-B15 of the automated B1 "
               "probe intermittently (3 of 7 runs). Not a runtime defect: in a game window game time follows wall-clock.",
     "main_task": "Keep the IMP-702 probe-only throttle (goal_probe_base.gd) and watch other headless runners",
     "status": "Integration-tested",
     "evidence": ["fyp/tests/imp702/probes/goal_probe_base.gd", R + "rerun-20261205-feedback/human-control-full-adventure/",
                  RERUN + "runtime-tests/summary.json"],
     "blocks_imp501": "No.",
     "imp702_progress": "Fixed in the probe base only: while a checkpoint request is in flight each frame waits 2 ms (at most "
                        "500 frames per second), so a 5 s game-time timeout lasts at least 0.6 s. B1 then passed 6 of 6 "
                        "repeats and the full rerun 96/96. The failed rerun is kept."},
]


def update_decisions():
    reg = json.loads(DECISIONS.read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in reg["decisions"]}
    for did, upd in DECISION_UPDATES.items():
        d = by_id[did]
        for key in ("implementation_status", "requires_further_review"):
            if key in upd:
                d[key] = upd[key]
        for comp in upd.get("add_impacted_components", []):
            if comp not in d["impacted_components"]:
                d["impacted_components"].append(comp)
        for ev in upd.get("add_evidence", []):
            if ev not in d["evidence"]:
                d["evidence"].append(ev)
        d["implementation_note"] = append(d.get("implementation_note", ""), upd["note"])
    for d in NEW_DECISIONS:
        if d["id"] in by_id:
            by_id[d["id"]].update(d)
        else:
            reg["decisions"].append(d)
    reg["updated_by_task"] = "IMP-702 feedback round (manual playtest results, rule set IMP-702.1, Adventure Session; no real API)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "RD-015 Automated-verified (rule set IMP-702.1); RD-016 and RD-003 notes; RD-019 "
                                        "(same-environment Single-Agent comparison, prepared, awaiting authorisation) and "
                                        "RD-020 (B1 vs R5-corrected interpretation) added.")
    DECISIONS.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_issues():
    reg = json.loads(ISSUES.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in reg["u_issues"]}
    for iid, upd in ISSUE_UPDATES.items():
        issue = by_id[iid]
        issue["status"] = upd["status"]
        issue["imp702_progress"] = append(issue.get("imp702_progress", ""), upd["text"])
        for ev in upd["add_evidence"]:
            if ev not in issue["evidence"]:
                issue["evidence"].append(ev)
    for issue in NEW_ISSUES:
        if issue["id"] in by_id:
            by_id[issue["id"]].update(issue)
        else:
            reg["u_issues"].append(issue)
    reg["updated_by_task"] = "IMP-702 feedback round (U-25, U-29 Integration-tested; U-27, U-31, U-32 progress; U-33, U-34 registered; no real API)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "U-25 (rule set IMP-702.1) and U-29 (Adventure Session, dry run only) Integration-tested, "
                                        "not closed; U-27 budget plan; U-32 B1 manually cleared, MP items partly covered; U-33 "
                                        "(R5-corrected follow-up guidance) and U-34 (headless game-time HTTP timeouts, fixed in "
                                        "the probe base) registered. DEC-U10 unchanged.")
    ISSUES.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    update_decisions()
    update_issues()
    print("decisions", sorted(DECISION_UPDATES), [d["id"] for d in NEW_DECISIONS],
          "issues", sorted(ISSUE_UPDATES), [i["id"] for i in NEW_ISSUES])
