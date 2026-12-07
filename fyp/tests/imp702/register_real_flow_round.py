"""IMP-702 real-flow round (2026-12-05): the researcher authorised real Single-Agent calls with no cost limit to get
the flow running. Records the adventure per-call overrides (RD-021), the real pilot runs, the arrival-on-exit runtime
fix (U-35) and the open question of real adventure completion (U-36) in both registers.

Idempotent and append-only for earlier text (one marked paragraph per entry). Run
backend/scripts/render_{decision,issue}_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DECISIONS = ROOT / "fyp" / "docs" / "research_decision_register.json"
ISSUES = ROOT / "fyp" / "docs" / "development_issue_register.json"
R = "fyp/results/phase7/imp702/"
SA = R + "single-agent-adventure/"
SMOKES = [SA + "real-smoke-20261205T094829Z/", SA + "real-smoke-20261205T095036Z/", SA + "real-smoke-20261205T095325Z/"]
RERUN = R + "rerun-20261205-real-flow/"
MARK = "Real-flow round 2026-12-05:"
PILOT = ("Three authorised real pilot runs in goal_world_v1 (deepseek_flash_dev, prompt 1.2, automated probe "
         "adventure_real_probe): 23 real calls, 0.03196 USD estimated in total; 2 VALIDATED_UPDATE (first run: opening "
         "region reg_whisper_paths with NPC, dialogue, encounter and quest, later a dialogue update), 17 NO_UPDATE_DECLARED, "
         "2 REJECTED_KEEP_S1 (PATCH_ID_MISMATCH; QUEST_COMPLETION_INFEASIBLE), 1 INVALID_JSON, 1 OUTPUT_TRUNCATED at 2,048 "
         "output tokens. Estimated input 25,954-32,414 tokens (billed 7,327-9,718); output up to 4,756 tokens.")


def append(text: str, addition: str) -> str:
    if MARK in (text or ""):
        return text
    return ((text or "").rstrip() + " " + MARK + " " + addition).strip()


DECISION_UPDATES = {
    "RD-019": dict(
        requires_further_review="Yes - real pilot runs were authorised on 2026-12-05 to get the flow running (RD-021); the "
                                "formal comparison still needs the researcher's choice of profile (DEC-U10 Open), session "
                                "caps and protocol",
        add_impacted_components=["fyp/tests/imp702/run_real_adventure.py", "fyp/tests/imp702/probes/adventure_real_probe.gd"],
        add_evidence=[s + "run_summary.json" for s in SMOKES],
        note=PILOT + " The real chain ran end to end: real call, strict parsing, contract, Shared Validator, CAS and "
             "atomic commit in Godot, generated region present in the game. These are flow pilots, not the formal "
             "comparison."),
}

NEW_DECISIONS = [
    {"id": "RD-021", "label": "Real-flow authorisation and per-call overrides", "date": "2026-12-05",
     "title": "Authorised real Single-Agent adventure runs without a cost limit; adventure per-call overrides",
     "previous_decision": "RD-019: the real adventure was prepared only; per-call limits unchanged (40,000 estimated input, "
                          "2,048 output, 60 s, 0.01446 USD) and every real run awaited authorisation.",
     "current_decision": "The researcher authorised real calls with no cost limit for now, the priority being to get the flow "
                         "running ('暂时不限制调用成本，线下首要的任务是跑通流程'). Adventure sessions may override the "
                         "per-call input, output and wall-clock ceilings (FYP_G1_SESSION_MAX_INPUT_TOKENS, "
                         "FYP_G1_SESSION_MAX_OUTPUT_TOKENS, FYP_G1_SESSION_MAX_WALL_CLOCK_S); the per-call cost ceiling is "
                         "recomputed at the profile pricing, so every call is still bounded before it is sent, and calls and "
                         "retries stay at one and zero. The session call and cost caps remain as a technical safeguard and are "
                         "set generously (runner default: max_calls x per-call ceiling). Pilot setting: 120,000 input, 8,192 "
                         "output, 150 s, 0.04584 USD per call. The one-shot mode, REAL_LIMITS and the IMP-701 runners are "
                         "unchanged; the Shared Validator is unchanged.",
     "rationale": "The first real calls showed the 2,048-token output ceiling truncating a full opening update "
                  "(OUTPUT_TRUNCATED; a later update had 4,756 output tokens) and estimated inputs of 26k-32k tokens that "
                  "would reach the 40k guard after a few updates (U-27).",
     "impacted_components": ["backend/app/services/adventure_session.py", "backend/app/api/world_update.py",
                             "backend/app/services/single_agent.py (development_client profile_update)",
                             "fyp/tests/imp702/start_single_agent_adventure.zsh", "fyp/tests/imp702/run_real_adventure.py"],
     "impacted_documents": ["fyp/docs/phase7/IMP-702_Implementation_Report.md",
                            "fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md"],
     "decision_status": "Approved",
     "implementation_status": "Automated-verified",
     "evidence": ["backend/tests/test_imp702_adventure_session.py"] + [s + "run_summary.json" for s in SMOKES],
     "supersedes": [],
     "requires_further_review": "Yes - pilot settings for getting the flow running; the formal comparison's limits, profile "
                                "(DEC-U10) and protocol are not decided by this entry",
     "implementation_note": PILOT},
]

ISSUE_UPDATES = {
    "U-27": dict(status="Open", add_evidence=[s + "run_summary.json" for s in SMOKES],
                 text=PILOT + " The 2,048 output ceiling truncated 1 of 3 opening responses; adventure sessions can now raise "
                      "the input, output and wall-clock ceilings with a recomputed per-call cost ceiling (RD-021). Not "
                      "closed: context growth over a full real adventure is still unmeasured."),
    "U-29": dict(status="Integration-tested", add_evidence=[s + "run_summary.json" for s in SMOKES],
                 text="Authorised real pilot sessions ran (3 sessions, 7/7/9 calls, no session cap reached): admission, "
                      "per-call ceilings, settlement and the per-session ledger worked with real calls."),
}

NEW_ISSUES = [
    {"id": "U-35", "priority": "P1", "source": "IMP-702 real Single-Agent pilot run 1 (2026-12-05)",
     "problem": "Arriving on a generated exit cell sent the player straight back",
     "detail": "The real model generated reg_whisper_paths with symmetric exits: the sanctuary exit's target_spawn is the "
               "cell of the return exit and the return exit's target_spawn is the sanctuary exit's cell. The contract allows "
               "this. DynamicExit used the exit on any body_entered, including the player being placed on it at arrival, "
               "so every entry bounced back at once (5 of 5 attempts in the pilot; a human player would see the same). The "
               "B1 fixtures never placed a spawn on an exit, so the authored control did not expose it.",
     "main_task": "Keep the arrival guard: a generated exit arms only once the player is not standing on it (checked two "
                  "physics frames after it appears, and on body_exited); content and validation are unchanged",
     "status": "Integration-tested",
     "evidence": ["Scripts/Runtime/dynamic_exit.gd", "fyp/tests/imp702/probes/exit_arrival_probe.gd",
                  "fyp/tests/imp702/fixtures/real_exit_arrival/script.json", SMOKES[0] + "adventure_real_results.json",
                  R + "exit-arrival-prefix-control/README.md", RERUN + "exit-arrival/exit_arrival_results.json"],
     "blocks_imp501": "No.",
     "imp702_progress": "Fixed in the runtime. Deterministic probe exit_arrival replays the archived real opening response "
                        "(ARCHIVED_MODEL_OUTPUT, zero calls): 4/4 with the fix; with the previous dynamic_exit.gd EA01-EA03 "
                        "fail (negative control kept). IMP-501 and the full IMP-702 suite re-run after the change."},
    {"id": "U-36", "priority": "P2", "source": "IMP-702 real Single-Agent pilot runs (2026-12-05)",
     "problem": "A completable real Single-Agent adventure has not been demonstrated",
     "detail": PILOT + " After a failed or truncated opening the model declared no_update at every later manual checkpoint, "
               "so two of three pilots generated no content. The automated probe only explores regions, fights encounters, "
               "picks up loot and requests manual checkpoints; it does not talk to NPCs or accept quests, so it cannot judge "
               "whether real content leads to the four orbs. No orb was obtained in any pilot.",
     "main_task": "Researcher plays an authorised real adventure session in the game window "
                  "(start_single_agent_adventure.zsh); record whether real generation leads to further regions, orbs and "
                  "victory, without changing the Validator or adding fallbacks",
     "status": "Open",
     "evidence": [s + "run_summary.json" for s in SMOKES],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the real-flow round; the launcher now loads the key from .env and accepts the "
                        "per-call overrides."},
]


def update_decisions():
    reg = json.loads(DECISIONS.read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in reg["decisions"]}
    for did, upd in DECISION_UPDATES.items():
        d = by_id[did]
        if "requires_further_review" in upd:
            d["requires_further_review"] = upd["requires_further_review"]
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
    reg["updated_by_task"] = "IMP-702 real-flow round (authorised real Single-Agent pilots, per-call overrides)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "RD-019 pilot results; RD-021 (real-flow authorisation without a cost limit and "
                                        "adventure per-call overrides) added.")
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
    reg["updated_by_task"] = "IMP-702 real-flow round (U-27, U-29 progress; U-35 arrival-on-exit fix; U-36 registered)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "Authorised real Single-Agent pilots (23 calls, 0.03196 USD): U-27 and U-29 progress; "
                                        "U-35 (arrival on a generated exit cell, fixed in DynamicExit, Integration-tested) and "
                                        "U-36 (real adventure completion not yet demonstrated, Open) registered. DEC-U10 unchanged.")
    ISSUES.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    update_decisions()
    update_issues()
    print("decisions", sorted(DECISION_UPDATES), [d["id"] for d in NEW_DECISIONS],
          "issues", sorted(ISSUE_UPDATES), [i["id"] for i in NEW_ISSUES])
