"""IMP-702 opening-failure analysis, round 2 (2026-12-06): appends the 15-opening evidence to U-40 and RD-023 and
registers U-41 (world event effects are not modelled by the functional search). No real API call.

The texts name no generated region ID or name (see register_first_victory_round.py). Idempotent and append-only for
earlier text. Run backend/scripts/render_{decision,issue}_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DECISIONS = ROOT / "fyp" / "docs" / "research_decision_register.json"
ISSUES = ROOT / "fyp" / "docs" / "development_issue_register.json"
REPORT = "fyp/docs/phase7/IMP-702_Opening_Failure_Analysis_and_Improvement_Report.md"
DIAG = "fyp/results/phase7/imp702/opening-failure-diagnosis/round2-20261206/"
MARK = "Opening failure analysis round 2 2026-12-06:"
SUMMARY = ("15 real openings (identical inputs): 3 committed, 1 of the 12 researcher-window openings gave a playable path. "
           "Dominant cause: 9 of the 11 rejected proposals created a required four-orb quest without reachable sources "
           "for all four orbs in the same proposal (the model's intent and dialogue plan the orbs for later "
           "checkpoints, while feasibility is checked on the candidate alone). Independent secondary defects: extra "
           "npc_id in NpcRuntimeState (4), exit format or target (2), write conflict (1), world event effects "
           "UNKNOWN (3), flag condition vs initial value (1); 7 of 11 had two or more. A zero-API counterfactual "
           "removing only npc_id still rejects 3 of 4 for their next defect; no wrong rejection was found.")


def append(text, addition):
    if MARK in (text or ""):
        return text
    return ((text or "").rstrip() + " " + MARK + " " + addition).strip()


NEW_ISSUES = [
    {"id": "U-41", "priority": "P2", "source": "IMP-702 opening failure analysis round 2 (2026-12-06)",
     "problem": "The functional search does not model world event effects, so a triggerable event with effects makes "
                "quest feasibility UNKNOWN",
     "detail": "functional_validation records every active, triggerable world event with effects as an unmodelled "
               "mechanism; relevant_unmodelled treats it as outcome-relevant unless every effect is heal_player or "
               "trigger_encounter. Effects such as set_flag or modify_npc_affinity therefore yield "
               "QUEST_FEASIBILITY_UNMODELLED and, under unknown_policy=reject, rejection: two recorded real openings "
               "and one counterfactual. In these three the orbs had no complete source anyway, so no playable "
               "candidate was lost, but event-based designs are rejected regardless of content, which pushes "
               "generation away from events (RD-022 neither forces nor suppresses mechanisms).",
     "main_task": "Reviewed functional-model change (simulate deterministic world event effects in the search) in a later "
                  "Validator task with its own RD and regression; unknown_policy stays reject; not changed in IMP-702",
     "status": "Open",
     "evidence": [REPORT, DIAG + "opening_diagnosis.json", DIAG + "counterfactual_npc_id.json",
                  "backend/app/services/functional_validation.py (world_event_effects, relevant_unmodelled)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the opening failure analysis round 2; not changed."},
]


def update_decisions():
    reg = json.loads(DECISIONS.read_text(encoding="utf-8"))
    d = next(x for x in reg["decisions"] if x["id"] == "RD-023")
    d["current_decision"] = append(d["current_decision"], "P8 added: feasibility is checked on the candidate alone and "
                                   "later checkpoints are never assumed; the engine tracks the four-orb goal itself; "
                                   "committed quests cannot be modified. Suggested priority P8 > P1 > P3 > P2 > P4 > "
                                   "P5-P7; P1 could send the adjustable runtime-state schemas. Still not implemented.")
    d["rationale"] = append(d["rationale"], SUMMARY)
    for ref in (REPORT, DIAG + "counterfactual_npc_id.json"):
        if ref not in d["evidence"]:
            d["evidence"].append(ref)
    if REPORT not in d["impacted_documents"]:
        d["impacted_documents"].append(REPORT)
    reg["updated_by_task"] = "IMP-702 opening failure analysis round 2 (RD-023 P8)"
    reg["updated_at"] = "2026-12-06"
    reg["notes"] = append(reg["notes"], "RD-023 extended with P8 (still Proposed - Requires Review, not implemented).")
    DECISIONS.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_issues():
    reg = json.loads(ISSUES.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in reg["u_issues"]}
    u40 = by_id["U-40"]
    u40["detail"] = append(u40["detail"], SUMMARY + " An opening that is committed but opens no exit also stalls (one "
                           "recorded case). In the five new sessions checkpoint_eligible after the opening was 0 and the "
                           "window was closed 14-42 s later.")
    u40["imp702_progress"] = append(u40["imp702_progress"], "round 2 evidence added; options A/B/C in the report; not "
                                    "changed.")
    if REPORT not in u40["evidence"]:
        u40["evidence"].append(REPORT)
    for issue in NEW_ISSUES:
        if issue["id"] in by_id:
            by_id[issue["id"]].update(issue)
        else:
            reg["u_issues"].append(issue)
    reg["updated_by_task"] = "IMP-702 opening failure analysis round 2 (U-41 registered)"
    reg["updated_at"] = "2026-12-06"
    reg["notes"] = append(reg["notes"], "U-40 extended with round 2 evidence; U-41 (world event effects not modelled, "
                                        "P2) registered. DEC-U10 unchanged.")
    ISSUES.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    update_decisions()
    update_issues()
    print("decisions ['RD-023'] issues ['U-40', 'U-41']")
