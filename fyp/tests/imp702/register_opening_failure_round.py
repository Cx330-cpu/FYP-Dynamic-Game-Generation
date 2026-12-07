"""IMP-702 opening-failure diagnosis (2026-12-05): registers U-40 (a rejected opening leaves the session with no
playable content) and RD-023 (Prompt 1.3 draft, Proposed - Requires Review, not implemented). No real API call.

The texts name no generated region ID or name (see register_first_victory_round.py). Idempotent and append-only for
earlier text. Run backend/scripts/render_{decision,issue}_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DECISIONS = ROOT / "fyp" / "docs" / "research_decision_register.json"
ISSUES = ROOT / "fyp" / "docs" / "development_issue_register.json"
DIAG = "fyp/results/phase7/imp702/opening-failure-diagnosis/"
PROPOSAL = "fyp/docs/phase7/IMP-702_Prompt_1.3_Proposal.md"
MARK = "Opening failure diagnosis 2026-12-05:"
SUMMARY = ("Across the 10 real adventure openings so far (identical S1 content, capabilities, prompt 1.2, model and "
           "Validator configuration), 3 were committed and 7 were not: 3 contract violations (extra NpcRuntimeState "
           "field, two operations writing the same dialogue path, an invalid exit using __DELETE__ as a key), 4 "
           "candidates without a reachable source for the orbs a quest required (one with flags initialised false but "
           "conditioned on null, one rejected as UNKNOWN), and 1 truncation at the earlier 2,048-token output cap. No "
           "rejection was found to be wrong.")


def append(text, addition):
    if MARK in (text or ""):
        return text
    return ((text or "").rstrip() + " " + MARK + " " + addition).strip()


NEW_DECISIONS = [
    {"id": "RD-023", "label": "Prompt 1.3 draft", "date": "2026-12-05",
     "title": "Draft Prompt 1.3 contract and engine clarifications for the shared semantics block (not implemented)",
     "previous_decision": "RD-022: Prompt 1.2 unchanged; success-oriented Single-Agent trials stop; no mechanism forced.",
     "current_decision": "Proposed only. Seven clarifications (P1-P7) derived from the observed opening failures: the "
                         "exact NpcRuntimeState fields; one write per entity field per proposal; the minimal exit "
                         "object and that its target region must exist; conditions must match initialised flag values; "
                         "items needed by required objectives must have a reachable source (no mechanism prescribed); "
                         "regions are reachable only through exits; all-optional quests complete on acceptance. They "
                         "would go into the shared semantics block so G1 and G4 receive the same text. Prompt files are "
                         "unchanged; 1.1 and 1.2 stay reproducible.",
     "rationale": SUMMARY + " Two of the violated rules are already stated in 1.2; the others are gaps.",
     "impacted_components": [],
     "impacted_documents": [PROPOSAL],
     "decision_status": "Proposed - Requires Review",
     "implementation_status": "Not Started",
     "evidence": [PROPOSAL, DIAG + "opening_failure_diagnosis.md", DIAG + "opening_diagnosis.json"],
     "supersedes": [],
     "requires_further_review": "Yes - researcher decides adoption, which items, and the evaluation (Pilot, DEC-U10)"},
]

NEW_ISSUES = [
    {"id": "U-40", "priority": "P1", "source": "IMP-702 opening failure diagnosis (2026-12-05)",
     "problem": "A rejected opening generation leaves the session with no playable content",
     "detail": "The starting region has no exits and a checkpoint opens only after a committed player action. When the "
               "opening candidate is rejected (or the output is invalid) the world stays S1, the sanctuary offers no "
               "committable action, and no further checkpoint opens: in the 5 researcher-window sessions with a failed "
               "opening, checkpoint_eligible after the opening result was 0 and the researcher closed the window 6-27 s "
               "later. Automated probe runs continued only through manual checkpoints, which the window does not "
               "offer. " + SUMMARY + " The Validator behaved correctly; the gap is in the game flow.",
     "main_task": "Researcher decision: record a failed opening as a stall outcome (NO_KNOWN_PROGRESSION), or allow a "
                  "player-triggered new opening checkpoint inside the sanctuary (not an automatic retry, no fixed "
                  "fallback content, identical for every architecture). Prompt 1.3 (RD-023) may lower the failure rate "
                  "but does not remove the dead end",
     "status": "Open",
     "evidence": [DIAG + "opening_failure_diagnosis.md", DIAG + "opening_diagnosis.json",
                  "fyp/tests/imp702/analyse_opening_failures.py",
                  "Scripts/World/checkpoint_policy.gd (eligibility needs a committed action)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered in the opening failure diagnosis; not changed in this round."},
]


def update_decisions():
    reg = json.loads(DECISIONS.read_text(encoding="utf-8"))
    by_id = {d["id"]: d for d in reg["decisions"]}
    for d in NEW_DECISIONS:
        if d["id"] in by_id:
            by_id[d["id"]].update(d)
        else:
            reg["decisions"].append(d)
    reg["updated_by_task"] = "IMP-702 opening failure diagnosis (RD-023 proposed)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "RD-023 (Prompt 1.3 draft, Proposed - Requires Review, not implemented) added.")
    DECISIONS.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_issues():
    reg = json.loads(ISSUES.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in reg["u_issues"]}
    for issue in NEW_ISSUES:
        if issue["id"] in by_id:
            by_id[issue["id"]].update(issue)
        else:
            reg["u_issues"].append(issue)
    reg["updated_by_task"] = "IMP-702 opening failure diagnosis (U-40 registered)"
    reg["updated_at"] = "2026-12-05"
    reg["notes"] = append(reg["notes"], "U-40 (rejected opening leaves no playable content, P1) registered; RD-023 drafts "
                                        "Prompt 1.3 clarifications. DEC-U10 unchanged.")
    ISSUES.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    update_decisions()
    update_issues()
    print("decisions", [d["id"] for d in NEW_DECISIONS], "issues", [i["id"] for i in NEW_ISSUES])
