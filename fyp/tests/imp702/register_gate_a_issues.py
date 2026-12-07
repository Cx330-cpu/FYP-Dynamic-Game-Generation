"""IMP-702 Gate A: append the issues found by the Gate A audit to the development issue register.

Idempotent: issues already present are left untouched. Run backend/scripts/render_issue_register.py afterwards.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTER = ROOT / "fyp" / "docs" / "development_issue_register.json"
AUDIT = "fyp/docs/phase7/IMP-702_Gate_A_Audit.md"

NEW = [
    {"id": "U-23", "priority": "P2", "source": "IMP-701 round 5 human-corrected counterfactual (R5 functional diagnosis)",
     "problem": "Functional validator does not model non-stackable duplicate rewards",
     "detail": "In Round 5 the player already owned the non-stackable item_gen_charm and the new quest rewarded it again. Godot's EffectExecutor refuses a duplicate non-stackable or orb give_item (INVENTORY_LIMIT), so the quest turn-in can fail at runtime, while functional_validation.py applies give_item as min(count+n, 64) and ignores stackable. Symbolic feasibility (FOUND) can therefore differ from runtime executability. The R5 human correction removed that reward by hand.",
     "main_task": "Functional-model coverage review before formal experiments (IMP-901/IMP-1001 scope); not changed in IMP-702",
     "status": "Open",
     "evidence": ["fyp/results/phase7/imp701/pro-v1_2-round5-20261204/functional-diagnosis/human_edit_diff.json",
                  "backend/app/services/functional_validation.py (give_item effect ignores stackable)",
                  "Scripts/World/effect_executor.gd (INVENTORY_LIMIT for duplicate non-stackable / orb items)"],
     "remaining": "Decide whether the functional model should treat duplicate non-stackable rewards as unexecutable; requires a reviewed Validator change.",
     "blocks_imp501": "No.",
     "imp702_progress": "Registered at Gate A (previously unregistered). Shared Validator unchanged."},
    {"id": "U-24", "priority": "P1", "source": AUDIT + " section 4",
     "problem": "Original fixed levels are reachable and eagerly loaded from the formal start",
     "detail": "main_menu.tscn holds prologue_start.tscn as an ext_resource, prologue_start.tscn holds Level1-Fireorb.tscn, and so on through the epilogue; WorldCatalog also instantiates all five legacy regions and exports them in every WorldContext. Hiding an exit is not isolation.",
     "main_task": "IMP-702 Gate B (environment profiles; legacy kept for historical reproduction)",
     "status": "Open",
     "evidence": ["Scenes/main_menu.tscn (ext_resource 2_yq7vg)", "Scenes/Levels/prologue_start.tscn (ext_resource 11_g2cbp)",
                  "Scripts/World/world_catalog.gd (const REGIONS)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Isolation design: goal_world_v1 profile (sanctuary only) vs legacy_arcane_v1 profile."},
    {"id": "U-25", "priority": "P1", "source": AUDIT + " section 5; fyp/results/phase7/imp702/audit/orb_integrity_audit.json",
     "problem": "Shared Validator does not protect objective orb definitions",
     "detail": "The Shared Validator has no static-content protection. On the archived R5 S1 it accepts (overall_valid=true) a candidate that deactivates item_orb_fire, makes it stackable, renames it, removes item_orb_water, or creates a new item with archetype_prefab=orb named like an orb. By code inspection (content_runtime.gd compat_errors; not run item by item), Godot staging (STATIC_MUTABLE_FIELDS / static items not removable) rejects deactivate, stackable and remove at commit time (S1 is kept, but the rejection happens at the runtime stage, not at validation); rename and impersonation pass both. Inventory writes and reserved flag writes are already blocked (PROTECTED_PATH_WRITE, ENGINE_RESERVED_FLAG_WRITE). The goal objective counts the fixed item ids only, so impersonation cannot complete the goal, but it can mislead players and generators.",
     "main_task": "Objective Integrity Rule proposal (fyp/docs/phase7/IMP-702_Objective_Integrity_Rule_Proposal.md); implement only after researcher review",
     "status": "Open",
     "evidence": ["fyp/tests/imp702/audit_orb_integrity.py", "fyp/results/phase7/imp702/audit/orb_integrity_audit.json",
                  "Scripts/Runtime/content_runtime.gd (STATIC_MUTABLE_FIELDS)"],
     "remaining": "Researcher review of the minimal versioned rule; historical impact check against R1-R5 and fixtures.",
     "blocks_imp501": "No.",
     "researcher_decision": "Researcher decision 2026-12-05 (RD-015): no closed list of acquisition channels; protected orb identity; any Shared Validator change needs a reviewed minimal rule design first; unknown_policy stays reject.",
     "imp702_progress": "Proposal submitted at Gate A; Shared Validator unchanged."},
    {"id": "U-26", "priority": "P1", "source": AUDIT + " section 5",
     "problem": "Terminal objective is not an engine-decided fact",
     "detail": "Only the legacy epilogue scene reads the four inventory orb flags; there is no engine rule that decides victory from committed state, no single-trigger protection, and the HUD shows no n/4 progress. macro_goal in WorldContext meta still describes the linear legacy campaign.",
     "main_task": "IMP-702 Gate C (GoalObjective, victory screen, HUD)",
     "status": "Open",
     "evidence": ["Scripts/epilogue.gd", "Scripts/UI/player_hud.gd", "Scripts/World/world_registry.gd (DEFAULT_CONFIG.macro_goal)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Design: victory from committed inventory, recorded goal_completed action and engine-reserved __goal__victory flag."},
    {"id": "U-27", "priority": "P1", "source": "IMP-701 R5 audit budget record; " + AUDIT + " section 6",
     "problem": "Full WorldContext input grows over a full adventure towards the 40k input budget",
     "detail": "R5 used 39,036 input characters, conservatively estimated as 39,060 tokens of the 40,000 REAL limit, in the legacy five-region world. The formal world starts smaller, but content definitions and history grow with every committed update. Truncating state or changing the Full WorldContext design needs researcher approval.",
     "main_task": "IMP-702 Gate D offline measurement; budget and context-management proposal for IMP-801/IMP-1001",
     "status": "Open",
     "evidence": ["fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json (budget)",
                  "backend/app/llm/client.py (estimate_tokens)"],
     "blocks_imp501": "No.",
     "imp702_progress": "To be measured on the full four-orb adventure (no real API)."},
    {"id": "U-28", "priority": "P3", "source": AUDIT + " section 6",
     "problem": "Generated content cannot place standalone pickups or chests",
     "detail": "ContentRuntime builds generated npc, exit, enemy and loot nodes only; loot appears after an encounter is defeated. A generated map pickup or chest without an encounter is not an implemented capability, so EngineCapabilities do not offer it. Orbs remain obtainable through encounter loot, quest rewards, dialogue effects, world-event effects and NPC shops.",
     "main_task": "Capability extension only if the researcher wants it (not part of IMP-702)",
     "status": "Open",
     "evidence": ["Scripts/Runtime/content_runtime.gd (desired_specs / build_node)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Documented; capabilities stay honest; no extension."},
    {"id": "U-29", "priority": "P1", "source": AUDIT + " section 6",
     "problem": "Real-mode single-call guards conflict with a multi-round full adventure",
     "detail": "Real-mode G1 uses one_shot (one real send per backend process), max_calls=1 per checkpoint, and FYP_G1_SINGLE_CHECKPOINT for IMP-701 diagnostics. A full adventure needs one budgeted call per checkpoint and a per-session budget. Changing the real-call budget needs researcher approval; the guards stay for independent diagnostics.",
     "main_task": "Researcher decision on per-session real-call budget before any real full-adventure run (IMP-801/IMP-1001)",
     "status": "Open",
     "evidence": ["backend/app/api/world_update.py (one_shot)", "backend/app/services/single_agent.py (LIMITS, REAL_LIMITS)"],
     "blocks_imp501": "No.",
     "imp702_progress": "Mock and replay modes run multi-round; real mode unchanged."},
    {"id": "U-30", "priority": "P2", "source": "IMP-702 task brief section 20; Task 3.9 E3-B; MI-025",
     "problem": "Full-adventure play length may exceed the approved participant session",
     "detail": "Task 3.9 E3-B plans about 15 minutes of play per participant with ethics confirmation still pending (MI-025). The four-orb adventure target is 20-30 minutes, to be checked in a pilot. No participant work is done in IMP-702.",
     "main_task": "Researcher / supervisor check against the ethics scope before any participant study",
     "status": "Open",
     "evidence": ["docs/Task_3.9_Research/09_human_participant_evaluation.md", "fyp/docs/phase7/IMP-702_Research_Design_Change_Summary.md"],
     "blocks_imp501": "No.",
     "imp702_progress": "Registered; no recruitment; submitted ethics material unchanged."},
]


def main():
    raw = REGISTER.read_text(encoding="utf-8")
    reg = json.loads(raw)
    have = {i["id"] for i in reg["u_issues"]}
    added = [i for i in NEW if i["id"] not in have]
    reg["u_issues"].extend(added)
    reg["updated_by_task"] = "IMP-702 Gate A (U-23..U-30 registered; no real API)"
    reg["updated_at"] = "2026-12-05"
    marker = " IMP-702 Gate A 2026-12-05:"
    if marker not in reg["notes"]:
        reg["notes"] += (marker + " U-23 (non-stackable duplicate rewards not modelled) registered; U-24..U-30 from the IMP-702 audit "
                         "(legacy level isolation, orb definition integrity, terminal objective, context budget growth, standalone "
                         "pickups, real-mode single-call guards, participant session length). U-15..U-22 and DEC-U10 unchanged. "
                         "Research decisions are recorded in fyp/docs/research_decision_register.json (RD-001..).")
    REGISTER.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("added", [i["id"] for i in added])


if __name__ == "__main__":
    main()
