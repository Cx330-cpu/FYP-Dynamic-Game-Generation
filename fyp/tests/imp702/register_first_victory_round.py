"""IMP-702 first real Single-Agent victory review (2026-12-05): the researcher confirmed and accepted the real session
real-20261205T120925Z as the first complete clear of unmodified real LLM content. Records RD-022 and the issue
updates (U-36 closed for its registered question; U-27, U-30, U-32 progress; U-37..U-39 registered) in both registers.
No real API call is made.

The texts deliberately name no generated region ID or name: trace_region_provenance.py searches the repository for
them outside fyp/results and fyp/docs, and this script must not become a hit.

Idempotent and append-only for earlier text (one marked paragraph per entry). Run
backend/scripts/render_{decision,issue}_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DECISIONS = ROOT / "fyp" / "docs" / "research_decision_register.json"
ISSUES = ROOT / "fyp" / "docs" / "development_issue_register.json"
R = "fyp/results/phase7/imp702/"
RUN = R + "single-agent-adventure/real-20261205T120925Z/"
REVIEW = R + "first-real-victory-review/"
REPORT = "fyp/docs/phase7/IMP-702_First_Real_Single_Agent_Victory_Report.md"
EVIDENCE = [REVIEW + "archive_manifest.json", REVIEW + "region_provenance.json", REVIEW + "victory_analysis.json", REPORT]
MARK = "First real victory review 2026-12-05:"
VICTORY = ("Researcher-played real Single-Agent session real-20261205T120925Z (goal_world_v1, deepseek_flash_dev, prompt 1.2, "
           "rule set IMP-702.1, adventure per-call ceilings 120,000 / 8,192 / 150 s): 18 checkpoint openings, 16 upstream "
           "sends (13 with a provider response ID, 3 cancelled in flight), 2 HTTP 422 refusals with no upstream call; "
           "7 VALIDATED_UPDATE, 3 NO_UPDATE_DECLARED, 2 REJECTED_KEEP_S1, 1 INVALID_MODEL_OUTPUT, 3 REQUEST_CANCELLED. "
           "The opening response alone created the five generated regions, the guide NPC and its dialogue, the four-orb "
           "quest and four guardian encounters whose loot tables hold the four orbs; the six later commits added one NPC "
           "with dialogue and three effect-free world events and otherwise adjusted dialogue and descriptions. The player "
           "entered every generated region, obtained the wind, water, fire and earth orbs by picking up guardian loot and "
           "reached goal_completed at 4/4 (v34) 179.7 s after the session started. Measured: 146,862 input (74,112 cached) "
           "and 12,266 output tokens, 0.03699 USD estimated at peak rates; the 3 cancelled calls have UNKNOWN provider usage "
           "(ledger upper bound 0.06344 USD, ledger settled 0.10043 USD). Provider usage reconciliation is "
           "EXTERNAL_VERIFICATION_PENDING.")


def append(text: str, addition: str) -> str:
    if MARK in (text or ""):
        return text
    return ((text or "").rstrip() + " " + MARK + " " + addition).strip()


DECISION_UPDATES = {
    "RD-019": dict(add_evidence=EVIDENCE[:3],
                   note="A researcher-played real session in goal_world_v1 reached victory (RD-022). The formal comparison "
                        "still needs the profile (DEC-U10), session caps and protocol; one session gives no rate."),
    "RD-021": dict(add_evidence=[RUN + "session.txt", REVIEW + "victory_analysis.json"],
                   note="Used for the researcher-played session real-20261205T120925Z (16 sends, no session cap reached). "
                        "The local input estimate reached 43,605 tokens (billed 13,620), above the default 40,000 one-shot "
                        "guard from v24 on, so the raised input ceiling was needed."),
}

NEW_DECISIONS = [
    {"id": "RD-022", "label": "First real Single-Agent victory", "date": "2026-12-05",
     "title": "Accept the first real Single-Agent victory as a development diagnostic case; stop success-oriented "
              "Single-Agent trials",
     "previous_decision": "RD-021: real Single-Agent runs authorised to get the flow running; U-36 Open (no completable "
                          "real adventure demonstrated); IMP-701 PARTIAL - Accepted for progression (RD-010).",
     "current_decision": "The researcher confirmed and accepted real-20261205T120925Z as the project's first complete clear "
                         "of unmodified real LLM-generated content in the four-orb environment. Decisions: (1) the "
                         "Single-Agent architecture has a successful complete-adventure case; (2) success-oriented "
                         "Single-Agent trial-and-error stops, no repeated runs for a better result; (3) the model is not "
                         "forced to use different orb acquisition mechanisms, and no hard-coded rule is added for it; "
                         "(4) generating several regions in one response is not prohibited; (5) the research aims of "
                         "dynamic incremental generation and response to player events are kept; (6) DEC-U10 stays Open "
                         "and the formal model and resource policy are decided after the Pilot; (7) this evidence review "
                         "and the documentation sync are completed before IMP-801 starts. No Single-Agent completion "
                         "rate is inferred from one session and no claim is made that Multi-Agent is better. IMP-701 keeps "
                         "its historical PARTIAL status; the new evidence comes from the new environment.",
     "rationale": VICTORY + " Most of the playable structure came from the opening response; later commits were "
                  "mostly guidance text and effect-free events, and two dialogue-driven checkpoints never reached the model "
                  "(U-37). The case shows that the chain can produce a completable adventure, not how adaptive it is.",
     "impacted_components": [],
     "impacted_documents": [REPORT, "fyp/docs/phase7/IMP-702_Implementation_Report.md",
                            "fyp/docs/phase7/IMP-702_Acceptance_Matrix.md",
                            "fyp/docs/phase7/IMP-702_Human_Output_Control_Report.md",
                            "fyp/docs/phase7/IMP-702_Supervisor_Demonstration.md",
                            "fyp/docs/implementation_roadmap_current.md"],
     "decision_status": "Approved",
     "implementation_status": "Not Applicable",
     "evidence": EVIDENCE + [RUN + "session.txt"],
     "supersedes": [],
     "requires_further_review": "Yes - researcher final review of the victory report; provider usage reconciliation "
                                "EXTERNAL_VERIFICATION_PENDING"},
]

ISSUE_UPDATES = {
    "U-27": dict(status="Open", add_evidence=[REVIEW + "victory_analysis.json"],
                 text="Measured over a full real adventure: billed input per response 7,327 -> 13,620 tokens (v2 -> v29), "
                      "local estimate 25,954 -> 43,605; the estimate passed the default 40,000 one-shot guard from v24 on, "
                      "so the adventure override (120,000) was needed. Not closed: formal limits are undecided."),
    "U-30": dict(status="Open", add_evidence=[REVIEW + "victory_analysis.json"],
                 text="One real victory took 179.7 s from session start; player controls were locked during generations "
                      "for 63.7 s in total (35.5 %). One session, not a play-length estimate for participants."),
    "U-32": dict(status="Open", add_evidence=[REVIEW + "victory_analysis.json"],
                 text="The researcher also played a real Single-Agent session to victory (U-36). The MP items recorded for "
                      "B1 are unchanged; death/respawn and new-game reset were again not played."),
    "U-36": dict(status="Closed", add_evidence=EVIDENCE,
                 text=VICTORY + " Closed for the question registered here: a completable real adventure has been "
                      "demonstrated by researcher play with unmodified real model content. One session; no completion "
                      "rate is inferred. Follow-ups are tracked separately: U-37 (checkpoint observation export), U-38 "
                      "(functional loot modelling), U-39 (session evidence gaps); content diversity is an observation "
                      "(RD-022), not a defect."),
}

NEW_ISSUES = [
    {"id": "U-37", "priority": "P1", "source": "IMP-702 first real Single-Agent victory review (2026-12-05)",
     "problem": "A failed interaction after a committed action makes the checkpoint send a non-matching observation; the "
                "backend refuses it (HTTP 422) and the checkpoint is dropped",
     "detail": "export_world_context uses the last recorded observation. A failed interaction (fail_action) records an "
               "observation with world_version_before == world_version_after and no deltas, without a new world version. "
               "When it follows the committed action that opened a checkpoint, the request carries the failed "
               "observation and /v1/world/update correctly refuses it (422 STALE_WORLD_VERSION, 'checkpoint needs the "
               "committed action matching S1'). HTTP_422 is not a requeue code and the version is already marked served, "
               "so the trigger reasons are discarded. In the real session this happened twice, both after NPC dialogue: "
               "v8 (npc_state; the request carried obs_000007 instead of obs_000006) and v16 (world_event; obs_000015 "
               "instead of obs_000014). No upstream call, no cost, no state change; both actions stay in S1 and the "
               "history, and the next eligible action opened a new generation, but these two dialogue-driven checkpoints "
               "never reached the model as PlayerObservation. Root cause inferred from the request IDs and the code path; "
               "the failed interactions' content is not recorded and the case was not reproduced.",
     "main_task": "Reviewed fix before IMP-801 formal runs: export the observation that produced the committed S1 (or "
                  "requeue the reasons on this refusal) without relaxing the backend check, plus a deterministic probe; the "
                  "rule is shared by every architecture",
     "status": "Open",
     "evidence": [RUN + "telemetry/8962eedf6a37bca90f58734a_g1.jsonl", RUN + "logs/uvicorn.log",
                  REVIEW + "victory_analysis.json",
                  "Scripts/World/world_registry.gd (commit_action record_failure, export_world_context)",
                  "Scripts/World/checkpoint_policy.gd (REQUEUE_CODES, served_versions)",
                  "backend/app/api/world_update.py (STALE_WORLD_VERSION intake check)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the first real victory review; analysis only, not fixed in this round."},
    {"id": "U-38", "priority": "P2", "source": "IMP-702 first real Single-Agent victory review (2026-12-05)",
     "problem": "Functional validation treats the loot of an already defeated encounter as unobtainable",
     "detail": "The functional model grants loot only on the defeat transition of an active, undefeated encounter. Between "
               "a defeat and the pickup, the dropped loot (a pickup node in Godot) is not modelled, so S1 is "
               "PROVEN_INFEASIBLE for any objective that needs it. Real session: at v24 (fire guardian defeated) S1 was "
               "infeasible and the candidate passed under NO_REGRESSION (INFO PRE_EXISTING_IN_S1); at v18 (water guardian "
               "defeated) S1 was PROVEN_INFEASIBLE with the same configuration while the candidate's search hit max_states "
               "(QUEST_FEASIBILITY_BUDGET_EXHAUSTED), which cannot be matched to S1, stays UNKNOWN_INCONCLUSIVE and was "
               "rejected under unknown_policy=reject. The candidate only changed dialogue and an effect-free event. The "
               "player picked up both orbs right afterwards. Conservative (no wrong acceptance) but harmless content in "
               "the defeat-to-pickup window can be rejected.",
     "main_task": "Reviewed functional-model change (pending encounter loot from runtime state) in a later Validator task; "
                  "unknown_policy stays reject; not changed in IMP-702",
     "status": "Open",
     "evidence": [REVIEW + "victory_analysis.json (failed_candidates v18, s1_functional_same_config; commits v24)",
                  RUN + "backend-audit/real/9b31446d0c92465e48d6e522cc877347c18a00c58be24ffc07dacd96bce15536.json",
                  RUN + "backend-audit/real/d7e68b2a85d7793cedf6fa748ea6c6b25c63625f07e8e96c5bb0c948870efb3a.json",
                  "backend/app/services/functional_validation.py (defeat transition grants loot_table)",
                  "backend/app/services/validator.py (BUDGET_EXHAUSTED excluded from the S1 baseline)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the first real victory review; the Validator is unchanged."},
    {"id": "U-39", "priority": "P2", "source": "IMP-702 first real Single-Agent victory review (2026-12-05)",
     "problem": "Session evidence misses the final world snapshot and generation results after goal_completed",
     "detail": "SessionTelemetry closes its file at goal_completed, so a generation that finishes later is kept in memory "
               "only: the in-flight v32 request (cancelled when the last orb was picked up) has a backend "
               "REQUEST_CANCELLED audit but no generation_finished row (18 started, 17 finished in the file). The game "
               "does not export a final snapshot; the last exported S1 is v32 (inside the cancelled request) and v33/v34 "
               "are known from telemetry facts only. STALE_WORLD_REJECTED rows carry no request_id. Read-only dialogue "
               "navigation is not recorded, so dialogue use is a lower bound. The victory evidence is unaffected; later "
               "analysis is limited.",
     "main_task": "Before IMP-801 formal sessions: record late generation results and a final snapshot at session end and "
                  "keep request IDs on stale rows; telemetry only, no gameplay change",
     "status": "Open",
     "evidence": [RUN + "telemetry/8962eedf6a37bca90f58734a_g1.jsonl", REVIEW + "victory_analysis.json (final_state)",
                  "Scripts/World/session_telemetry.gd (close_session)",
                  "Scripts/World/generated_checkpoint.gd (invalidate path returns no request_id)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the first real victory review; not changed in this round."},
]


def update_decisions():
    reg = json.loads(DECISIONS.read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in reg["decisions"]}
    for did, upd in DECISION_UPDATES.items():
        d = by_id[did]
        for ev in upd.get("add_evidence", []):
            if ev not in d["evidence"]:
                d["evidence"].append(ev)
        d["implementation_note"] = append(d.get("implementation_note", ""), upd["note"])
    for d in NEW_DECISIONS:
        if d["id"] in by_id:
            by_id[d["id"]].update(d)
        else:
            reg["decisions"].append(d)
    reg["updated_by_task"] = "IMP-702 first real Single-Agent victory review (RD-022)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "RD-022 (first real Single-Agent victory accepted as a development diagnostic case; "
                                        "success-oriented Single-Agent trials stop) added; RD-019 and RD-021 notes.")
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
    reg["updated_by_task"] = "IMP-702 first real Single-Agent victory review (U-36 closed; U-37..U-39 registered)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "Researcher-played real Single-Agent victory (real-20261205T120925Z): U-36 closed for "
                                        "its registered question; U-27, U-30, U-32 progress; U-37 (checkpoint observation "
                                        "export, P1), U-38 (functional loot modelling, P2) and U-39 (session evidence "
                                        "gaps, P2) registered. DEC-U10 unchanged.")
    ISSUES.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    update_decisions()
    update_issues()
    print("decisions", sorted(DECISION_UPDATES), [d["id"] for d in NEW_DECISIONS],
          "issues", sorted(ISSUE_UPDATES), [i["id"] for i in NEW_ISSUES])
