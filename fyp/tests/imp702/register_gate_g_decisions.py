"""IMP-702 Gate G: record implementation status and evidence for RD-001..RD-018.

Idempotent. Decision text (previous/current decision, rationale, decision_status) is not touched; only
implementation_status, implementation_note and evidence are updated. "Human-verified" is never used here:
no manual playtest has been executed. Run backend/scripts/render_decision_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTER = ROOT / "fyp" / "docs" / "research_decision_register.json"
R = "fyp/results/phase7/imp702/"
IW, LI, OC, CP = (R + "initial-world/initial_world_results.json", R + "legacy-isolation/legacy_isolation_results.json",
                  R + "orb-objective/orb_objective_results.json", R + "continuous-generation/checkpoint_policy_results.json")
A1, A2, B1 = (R + "human-control-legacy/a1-archived/a1_r5_archived_results.json",
              R + "human-control-legacy/a2-corrected/a2_r5_corrected_results.json",
              R + "human-control-full-adventure/b1_full_adventure_results.json")
MANUAL = "Manual playtest NOT EXECUTED (fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md)."

UPDATES = {
    "RD-001": ("Automated-verified", [IW],
               "goal_world_v1 is the default; Play enters sanctuary_start.tscn; S0 has only reg_sanctuary and is byte-identical "
               "across new games (IW00-IW08, IW15). " + MANUAL),
    "RD-002": ("Automated-verified", [IW, LI, R + "regression/regression_summary.json"],
               "No legacy level is referenced, loaded, registered or exported in goal_world_v1 (IW01-IW05, IW12, IW17); the "
               "files and legacy_arcane_v1 profile are kept and reproduce the original world and historical runners."),
    "RD-003": ("Automated-verified", [OC, B1],
               "Four fixed orb ids; progress from the committed inventory; HUD 宝珠 n/4 (OC01, OC03, OC08)."),
    "RD-004": ("Automated-verified", [B1, CP],
               "Verified with Human Control (replay) and the mock scribe only: three generated regions and four content updates "
               "through the production chain (B00-B15). No real model has generated content in the goal world."),
    "RD-005": ("Automated-verified", [OC, B1],
               "No order, location or channel is coded: the orb probe collects fire, wind, water, earth through dialogue choices; "
               "B1 collects fire, water, wind, earth through encounter loot, a quest reward, a dialogue choice and a world event."),
    "RD-006": ("Automated-verified", [OC, B1],
               "GoalObjective writes one goal_completed commit with __goal__victory at 4/4; text and forged writes cannot win "
               "(OC02, OC04, OC06, OC08, OC12-OC15, B10, B12)."),
    "RD-007": ("Automated-verified", [A1, A2, B1, "backend/app/services/g1_replay.py"],
               "Injected at the model-response boundary (ReplayModelClient over MockProvider); every response passes the "
               "unchanged parser, BaselineProposal, B0, Shared Validator, HTTP, CAS, staging and atomic commit."),
    "RD-008": ("Implemented", [CP, B1, "fyp/docs/phase7/IMP-702_Architecture_Delta.md"],
               "Human Control and G1 (mock) share CheckpointPolicy, WorldContext, Validator, Applier and victory rule. G4 does "
               "not exist yet (IMP-801); G1 has not run against a real model in goal_world_v1."),
    "RD-009": ("Started", ["Scripts/World/session_telemetry.gd", CP],
               "Session telemetry (orbs, generations, deferrals, progression, victory, play time) is recorded; the evaluation "
               "layer itself belongs to IMP-1001/IMP-1002."),
    "RD-010": ("Not Applicable", [], "IMP-701 status not rewritten."),
    "RD-011": ("Implemented", ["fyp/docs/phase7/IMP-702_Implementation_Report.md", "fyp/docs/phase7/IMP-702_Acceptance_Matrix.md"],
               "IMP-702 Gates A-G implemented; automated acceptance recorded; researcher review and manual playtest pending."),
    "RD-012": ("Not Started", [], "No questionnaire or participant work in IMP-702."),
    "RD-013": ("Not Applicable", [], "RQ1/RQ2 designs and the five-layer architecture unchanged."),
    "RD-014": ("Automated-verified", [R + "audit/historical_evidence_hashes_verify.json", R + "documentation-sync/"],
               "495 protected historical files unchanged; Handoff appended at EOF only with prefix SHA-256 verification."),
    "RD-015": ("Pending Review", [OC, "fyp/docs/phase7/IMP-702_Objective_Integrity_Rule_Proposal.md"],
               "Runtime part automated-verified (causal acquisition records, non-removable orbs, duplicates refused, forged "
               "inventory/flag/effect candidates rejected). The Shared Validator rule proposal is not reviewed and not "
               "implemented; orb-definition protection is context-dependent (U-25)."),
    "RD-016": ("Automated-verified", [CP, "Scripts/World/checkpoint_policy.gd"],
               "Trigger eligibility, per-version dedup, concurrency 1, coalescing, dialogue/transition deferral, stale requeue, "
               "failure without retry, progression heuristic and F9 dev-only hotkey (CP00-CP10, IW14, IW18). Pilot calibration "
               "pending."),
    "RD-017": ("Automated-verified", [IW], "Sword only, 0 gold, original HP (IW06)."),
    "RD-018": ("Automated-verified", [OC], "Respawn in the sanctuary at full HP with orbs and world kept; no generation (OC10, OC11)."),
}


def main():
    reg = json.loads(REGISTER.read_text(encoding="utf-8"))
    for d in reg["decisions"]:
        status, evidence, note = UPDATES[d["id"]]
        d["implementation_status"] = status
        d["implementation_note"] = note
        for ev in evidence:
            if ev not in d["evidence"]:
                d["evidence"].append(ev)
    reg["updated_by_task"] = "IMP-702 Gate G (implementation status recorded; no Human-verified entries)"
    reg["updated_at"] = "2026-12-05"
    REGISTER.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("updated", len(UPDATES))


if __name__ == "__main__":
    main()
