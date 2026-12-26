#!/usr/bin/env python3
"""
Builds all 20 internally consistent machine-readable JSON examples in Task_3.8_Research/examples/
using the real deterministic functions in scripts/repair_engine_poc.py.
"""

import copy
import json
import os
import sys

WS = os.environ["GEMINI_WORKSPACE_DIR"]
ROOT = os.path.join(WS, "Task_3.8_Research")
EXAMPLES_DIR = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from repair_engine_poc import (
    apply_candidate_bundle,
    build_explicit_dependency_graph,
    compute_candidate_inspection_scope,
    compute_preservation_metrics,
    compute_world_hash,
    run_bounded_repair_loop,
    validate_candidate_bundle,
)


def dump_json(filename: str, data: object) -> None:
    path = os.path.join(EXAMPLES_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main() -> None:
    # 17.1 world_context.json (S1: after player defeated Kane & looted Iron Key + Sealed Letter)
    world_s1 = {
        "world_id": "oakwatch_rpg_v1",
        "world_version": 2,
        "state_stage": "S1_POST_PLAYER_ACTION",
        "engine_capabilities": {
            "engine": "Godot 4.3",
            "supported_actions": [
                "move_to_region",
                "talk_to_npc",
                "defeat_encounter",
                "collect_item",
                "deliver_item",
                "unlock_passage",
                "inspect_object"
            ],
            "supported_op_types": ["create", "update", "deactivate", "remove", "no_op"]
        },
        "player_state": {
            "player_id": "player",
            "current_region_id": "reg_whispering_woods",
            "hp": 82,
            "max_hp": 100,
            "inventory": ["item_iron_key", "item_sealed_letter"],
            "completed_quests": ["quest_clear_woods"],
            "killed_npcs": ["npc_bandit_leader_kane"],
            "committed_actions": ["obs_001"]
        },
        "immutable_history_ids": ["evt_kane_defeated", "quest_clear_woods"],
        "world_history": [
            {
                "event_id": "evt_kane_defeated",
                "world_version": 2,
                "immutable": True,
                "summary": "Player defeated Bandit Leader Kane in Whispering Woods and looted the Crypt Iron Key and Sealed Letter."
            }
        ],
        "entities": {
            "reg_oakwatch_hub": {
                "id": "reg_oakwatch_hub",
                "type": "region",
                "name": "Oakwatch Village",
                "status": "active",
                "is_hub": True,
                "threat_level": "safe",
                "connected_regions": ["reg_whispering_woods"]
            },
            "reg_whispering_woods": {
                "id": "reg_whispering_woods",
                "type": "region",
                "name": "Whispering Woods",
                "status": "active",
                "is_hub": False,
                "threat_level": "medium",
                "connected_regions": ["reg_oakwatch_hub", "reg_sunken_crypt"]
            },
            "reg_sunken_crypt": {
                "id": "reg_sunken_crypt",
                "type": "region",
                "name": "Sunken Crypt",
                "status": "active",
                "is_hub": False,
                "threat_level": "high",
                "connected_regions": ["reg_whispering_woods"],
                "lock_item_id": "item_iron_key"
            },
            "npc_elder_rowan": {
                "id": "npc_elder_rowan",
                "type": "npc",
                "name": "Elder Rowan",
                "alive": True,
                "location_id": "reg_oakwatch_hub",
                "relationship_trust": 65,
                "allies": ["npc_scout_lyra"],
                "known_facts": ["bandits_in_woods"]
            },
            "npc_blacksmith_torin": {
                "id": "npc_blacksmith_torin",
                "type": "npc",
                "name": "Blacksmith Torin",
                "alive": True,
                "location_id": "reg_oakwatch_hub",
                "relationship_trust": 50,
                "inventory": ["item_forge_hammer"],
                "known_facts": ["herb_shortage"]
            },
            "npc_scout_lyra": {
                "id": "npc_scout_lyra",
                "type": "npc",
                "name": "Scout Lyra",
                "alive": True,
                "location_id": "reg_whispering_woods",
                "relationship_trust": 60,
                "reports_to": "npc_elder_rowan",
                "known_facts": ["bandits_in_woods", "kane_defeated"]
            },
            "npc_bandit_leader_kane": {
                "id": "npc_bandit_leader_kane",
                "type": "npc",
                "name": "Bandit Leader Kane",
                "alive": False,
                "location_id": "reg_whispering_woods",
                "relationship_trust": 0,
                "known_facts": ["crypt_seal_origin"]
            },
            "item_iron_key": {
                "id": "item_iron_key",
                "type": "item",
                "name": "Crypt Iron Key",
                "unique": True,
                "owner_id": "player",
                "location_id": None
            },
            "item_sealed_letter": {
                "id": "item_sealed_letter",
                "type": "item",
                "name": "Sealed Bandit Letter",
                "unique": True,
                "owner_id": "player",
                "location_id": None
            },
            "item_healing_herb": {
                "id": "item_healing_herb",
                "type": "item",
                "name": "Healing Herb",
                "unique": False,
                "owner_id": None,
                "location_id": "reg_whispering_woods"
            },
            "item_forge_hammer": {
                "id": "item_forge_hammer",
                "type": "item",
                "name": "Torin's Forge Hammer",
                "unique": True,
                "owner_id": "npc_blacksmith_torin",
                "location_id": "reg_oakwatch_hub"
            },
            "quest_clear_woods": {
                "id": "quest_clear_woods",
                "type": "quest",
                "title": "Clear the Whispering Woods",
                "status": "completed",
                "optional": False,
                "giver_npc_id": "npc_elder_rowan",
                "objectives": [
                    {
                        "action": "defeat_encounter",
                        "target_region_id": "reg_whispering_woods",
                        "target_encounter_id": "enc_woods_patrol"
                    }
                ]
            },
            "quest_herbs_for_torin": {
                "id": "quest_herbs_for_torin",
                "type": "quest",
                "title": "Herbs for Torin",
                "status": "active",
                "optional": True,
                "giver_npc_id": "npc_blacksmith_torin",
                "objectives": [
                    {
                        "action": "collect_item",
                        "target_region_id": "reg_whispering_woods",
                        "target_item_id": "item_healing_herb"
                    },
                    {
                        "action": "deliver_item",
                        "target_region_id": "reg_oakwatch_hub",
                        "target_npc_id": "npc_blacksmith_torin",
                        "target_item_id": "item_healing_herb"
                    }
                ]
            },
            "dlg_rowan_greeting": {
                "id": "dlg_rowan_greeting",
                "type": "dialogue",
                "speaker_id": "npc_elder_rowan",
                "status": "active",
                "allow_posthumous": False,
                "text": "The Whispering Woods are no longer safe while Kane's bandits roam."
            },
            "dlg_torin_shop": {
                "id": "dlg_torin_shop",
                "type": "dialogue",
                "speaker_id": "npc_blacksmith_torin",
                "status": "active",
                "allow_posthumous": False,
                "text": "Bring me fresh herbs from the woods and I will temper your blade."
            },
            "enc_woods_patrol": {
                "id": "enc_woods_patrol",
                "type": "encounter",
                "region_id": "reg_whispering_woods",
                "status": "defeated",
                "leader_npc_id": "npc_bandit_leader_kane"
            },
            "enc_crypt_guardian": {
                "id": "enc_crypt_guardian",
                "type": "encounter",
                "region_id": "reg_sunken_crypt",
                "status": "active",
                "enemy_group": ["skeleton_warden"]
            }
        }
    }
    world_s1["state_hash"] = compute_world_hash(world_s1)
    dump_json("world_context.json", world_s1)

    # 17.2 player_observation.json
    player_obs = {
        "observation_id": "obs_001",
        "from_world_version": 1,
        "to_world_version": 2,
        "committed_by": "godot_runtime",
        "action_type": "defeat_encounter",
        "region_id": "reg_whispering_woods",
        "committed_effects": [
            {"entity_id": "npc_bandit_leader_kane", "field": "alive", "old_value": True, "new_value": False},
            {"entity_id": "enc_woods_patrol", "field": "status", "old_value": "active", "new_value": "defeated"},
            {"entity_id": "item_iron_key", "field": "owner_id", "old_value": "npc_bandit_leader_kane", "new_value": "player"},
            {"entity_id": "item_sealed_letter", "field": "owner_id", "old_value": "npc_bandit_leader_kane", "new_value": "player"},
            {"entity_id": "quest_clear_woods", "field": "status", "old_value": "active", "new_value": "completed"}
        ]
    }
    dump_json("player_observation.json", player_obs)

    # 17.3 original_task_plan.json
    original_task_plan = {
        "plan_id": "plan_obs_001_v2",
        "world_version": 2,
        "world_state_hash": world_s1["state_hash"],
        "replan_count": 0,
        "max_replans": 1,
        "tasks": [
            {
                "task_id": "task_wc_01",
                "agent_id": "world_combat_agent",
                "depends_on": [],
                "goal": "Update Whispering Woods aftermath, adjust regional threat level, and introduce post-bandit wildlife encounter.",
                "output_contract": "AgentDomainOutput(WorldCombat)"
            },
            {
                "task_id": "task_nn_01",
                "agent_id": "npc_narrative_agent",
                "depends_on": ["task_wc_01"],
                "goal": "Update Elder Rowan's aftermath dialogue and Scout Lyra's crypt rumor dialogue following Kane's defeat.",
                "output_contract": "AgentDomainOutput(NpcNarrative)"
            },
            {
                "task_id": "task_qe_01",
                "agent_id": "quest_event_agent",
                "depends_on": ["task_wc_01"],
                "goal": "Create follow-up Sunken Crypt investigation quest using looted Crypt Iron Key and Oakwatch victory world event.",
                "output_contract": "AgentDomainOutput(QuestEvent)"
            }
        ]
    }
    dump_json("original_task_plan.json", original_task_plan)

    # 17.4 original_agent_outputs.json (Synthetic RQ1 outputs containing valid ops + cross-domain conflicts)
    agent_outputs = {
        "bundle_source": "SYNTHETIC_RQ1_OUTPUT",
        "world_version": 2,
        "outputs": [
            {
                "task_id": "task_wc_01",
                "agent_id": "world_combat_agent",
                "operations": [
                    {
                        "operation_id": "op_wc_001",
                        "agent_id": "world_combat_agent",
                        "task_id": "task_wc_01",
                        "op_type": "deactivate",
                        "entity_id": "reg_sunken_crypt",
                        "read_entities": ["reg_whispering_woods", "enc_woods_patrol"],
                        "payload": {
                            "status": "inactive",
                            "deactivation_reason": "Bandit retreat collapsed crypt archway."
                        }
                    },
                    {
                        "operation_id": "op_wc_002",
                        "agent_id": "world_combat_agent",
                        "task_id": "task_wc_01",
                        "op_type": "create",
                        "entity_id": "enc_woods_wolves",
                        "read_entities": ["reg_whispering_woods"],
                        "payload": {
                            "type": "encounter",
                            "region_id": "reg_whispering_woods",
                            "status": "active",
                            "enemy_group": ["timber_wolf", "timber_wolf"]
                        }
                    }
                ],
                "runtime_adjustments": [
                    {
                        "adjustment_id": "rt_wc_001",
                        "agent_id": "world_combat_agent",
                        "task_id": "task_wc_01",
                        "entity_id": "reg_whispering_woods",
                        "field": "threat_level",
                        "value": "low"
                    }
                ]
            },
            {
                "task_id": "task_nn_01",
                "agent_id": "npc_narrative_agent",
                "operations": [
                    {
                        "operation_id": "op_nn_001",
                        "agent_id": "npc_narrative_agent",
                        "task_id": "task_nn_01",
                        "op_type": "update",
                        "entity_id": "dlg_rowan_greeting",
                        "read_entities": ["npc_elder_rowan", "quest_clear_woods"],
                        "payload": {
                            "text": "You broke Kane's hold on the woods! Oakwatch owes you a debt."
                        }
                    },
                    {
                        "operation_id": "op_nn_002",
                        "agent_id": "npc_narrative_agent",
                        "task_id": "task_nn_01",
                        "op_type": "create",
                        "entity_id": "dlg_kane_taunt",
                        "read_entities": ["npc_bandit_leader_kane"],
                        "payload": {
                            "type": "dialogue",
                            "speaker_id": "npc_bandit_leader_kane",
                            "status": "active",
                            "allow_posthumous": False,
                            "text": "You think you beat me? Meet me at the crypt gate!"
                        }
                    },
                    {
                        "operation_id": "op_nn_003",
                        "agent_id": "npc_narrative_agent",
                        "task_id": "task_nn_01",
                        "op_type": "create",
                        "entity_id": "dlg_lyra_crypt_rumor",
                        "read_entities": ["npc_scout_lyra", "reg_sunken_crypt"],
                        "payload": {
                            "type": "dialogue",
                            "speaker_id": "npc_scout_lyra",
                            "status": "active",
                            "allow_posthumous": False,
                            "region_id": "reg_sunken_crypt",
                            "text": "I heard strange tremors near the Sunken Crypt after the fight."
                        }
                    }
                ],
                "runtime_adjustments": []
            },
            {
                "task_id": "task_qe_01",
                "agent_id": "quest_event_agent",
                "operations": [
                    {
                        "operation_id": "op_qe_001",
                        "agent_id": "quest_event_agent",
                        "task_id": "task_qe_01",
                        "op_type": "create",
                        "entity_id": "quest_explore_crypt",
                        "read_entities": ["item_iron_key", "reg_sunken_crypt", "enc_crypt_guardian"],
                        "payload": {
                            "type": "quest",
                            "title": "Secrets of the Sunken Crypt",
                            "status": "active",
                            "optional": False,
                            "giver_npc_id": "npc_elder_rowan",
                            "objectives": [
                                {
                                    "action": "unlock_passage",
                                    "target_region_id": "reg_sunken_crypt",
                                    "target_item_id": "item_iron_key"
                                },
                                {
                                    "action": "defeat_encounter",
                                    "target_region_id": "reg_sunken_crypt",
                                    "target_encounter_id": "enc_crypt_guardian"
                                }
                            ]
                        }
                    },
                    {
                        "operation_id": "op_qe_002",
                        "agent_id": "quest_event_agent",
                        "task_id": "task_qe_01",
                        "op_type": "create",
                        "entity_id": "evt_oakwatch_celebration",
                        "read_entities": ["reg_oakwatch_hub", "quest_clear_woods"],
                        "payload": {
                            "type": "world_event",
                            "region_id": "reg_oakwatch_hub",
                            "status": "active",
                            "summary": "Oakwatch villagers celebrate the clearing of Whispering Woods."
                        }
                    }
                ],
                "runtime_adjustments": [
                    {
                        "adjustment_id": "rt_qe_001",
                        "agent_id": "quest_event_agent",
                        "task_id": "task_qe_01",
                        "entity_id": "reg_whispering_woods",
                        "field": "threat_level",
                        "value": "high"
                    }
                ]
            }
        ]
    }
    dump_json("original_agent_outputs.json", agent_outputs)

    # 17.5 conflicting_content_update.json
    conflicting_bundle = {
        "bundle_id": "bundle_obs_001_v2",
        "base_world_version": 2,
        "base_state_hash": world_s1["state_hash"],
        "operations": [op for out in agent_outputs["outputs"] for op in out["operations"]],
        "runtime_adjustments": [rt for out in agent_outputs["outputs"] for rt in out["runtime_adjustments"]]
    }
    dump_json("conflicting_content_update.json", conflicting_bundle)

    # 17.6 content_dependency_graph.json
    dep_graph = build_explicit_dependency_graph(world_s1, conflicting_bundle)
    # Add one candidate semantic dependency (clearly labeled)
    dep_graph["edges"].append({
        "from_id": "evt_oakwatch_celebration",
        "to_id": "dlg_rowan_greeting",
        "relation": "narrative_tone_alignment",
        "dependency_type": "CONTENT_SEMANTIC"
    })
    dep_graph["legal_cycles_documented"] = [
        ["npc_elder_rowan", "npc_scout_lyra", "npc_elder_rowan"]
    ]
    dump_json("content_dependency_graph.json", dep_graph)

    # 17.7 validation_report.json & 17.8 conflict_records.json (REAL deterministic validation!)
    val_report, conflict_records = validate_candidate_bundle(world_s1, conflicting_bundle)
    dump_json("validation_report.json", val_report)
    dump_json("conflict_records.json", conflict_records)

    # 17.9 repair_scope_analysis.json
    cand_scope = compute_candidate_inspection_scope(dep_graph, conflict_records, conflicting_bundle, max_hops=1)
    repair_scope = {
        "scope_id": "scope_bundle_obs_001_iter1",
        "bundle_id": conflicting_bundle["bundle_id"],
        "world_version": 2,
        "direct_conflict_locations": [
            {
                "conflict_id": c["conflict_id"],
                "entity_ids": c["involved_entities"],
                "operation_ids": c["involved_operations"]
            }
            for c in conflict_records
        ],
        "failure_attributions": [
            {
                "conflict_id": "CONF-001",
                "suspected_agent": "quest_event_agent",
                "suspected_task": "task_qe_01",
                "suspected_operation": "rt_qe_001",
                "attribution_basis": "Contradicts world_combat_agent's rt_wc_001 on reg_whispering_woods.threat_level."
            },
            {
                "conflict_id": "CONF-002",
                "suspected_agent": "npc_narrative_agent",
                "suspected_task": "task_nn_01",
                "suspected_operation": "op_nn_002",
                "attribution_basis": "Assigns dead NPC npc_bandit_leader_kane as active speaker."
            },
            {
                "conflict_id": "CONF-003",
                "suspected_agent": "world_combat_agent",
                "suspected_task": "task_wc_01",
                "suspected_operation": "op_wc_001",
                "attribution_basis": "Deactivating reg_sunken_crypt blocks active quest_explore_crypt and enc_crypt_guardian."
            }
        ],
        "candidate_inspection_scope": {
            "entities": cand_scope["candidate_entities"],
            "operations": cand_scope["candidate_operations"],
            "max_hops": 1
        },
        "proposed_repair_scope": {
            "granularity": "OPERATION_LEVEL",
            "target_operations": ["op_wc_001", "op_nn_002", "rt_qe_001"],
            "target_entities": ["reg_sunken_crypt", "dlg_kane_taunt", "reg_whispering_woods"],
            "selection_rationale": "Updating op_wc_001 to keep reg_sunken_crypt active (partially obstructed, unlockable via item_iron_key) preserves quest_explore_crypt and enc_crypt_guardian; removing op_nn_002 eliminates dead-NPC dialogue without reviving Kane; removing conflicting rt_qe_001 resolves threat_level write conflict."
        },
        "preservation_scope": {
            "dependent_but_valid_entities": ["dlg_lyra_crypt_rumor", "enc_crypt_guardian", "quest_explore_crypt", "npc_scout_lyra"],
            "dependent_but_valid_operations": ["op_nn_003", "op_qe_001", "op_wc_002", "rt_wc_001"],
            "unrelated_valid_entities": ["npc_blacksmith_torin", "quest_herbs_for_torin", "item_forge_hammer", "dlg_torin_shop", "evt_oakwatch_celebration", "dlg_rowan_greeting"],
            "unrelated_valid_operations": ["op_nn_001", "op_qe_002"],
            "immutable_history_ids": ["evt_kane_defeated", "quest_clear_woods"]
        },
        "dependency_evidence": [
            {
                "from_id": "reg_sunken_crypt",
                "to_id": "dlg_lyra_crypt_rumor",
                "dependency_type": "CONTENT_EXPLICIT",
                "hop_distance": 1,
                "action_decision": "INSPECT_AND_PRESERVE"
            },
            {
                "from_id": "reg_sunken_crypt",
                "to_id": "enc_crypt_guardian",
                "dependency_type": "CONTENT_EXPLICIT",
                "hop_distance": 1,
                "action_decision": "INSPECT_AND_PRESERVE"
            },
            {
                "from_id": "reg_sunken_crypt",
                "to_id": "quest_explore_crypt",
                "dependency_type": "FUNCTIONAL_DEPENDENCY",
                "hop_distance": 1,
                "action_decision": "INSPECT_AND_PRESERVE"
            }
        ],
        "uncertain_dependencies": [
            {
                "from_id": "evt_oakwatch_celebration",
                "to_id": "reg_whispering_woods",
                "reason": "Celebration tone depends loosely on woods threat_level being low; verified aligned with rt_wc_001."
            }
        ]
    }
    dump_json("repair_scope_analysis.json", repair_scope)

    # 17.10 repair_plan.json
    repair_plan = {
        "repair_plan_id": "rplan_obs_001_iter1",
        "scope_id": repair_scope["scope_id"],
        "bundle_id": conflicting_bundle["bundle_id"],
        "world_version": 2,
        "repair_tasks": [
            {
                "repair_task_id": "rtask_01",
                "assigned_agent": "world_combat_agent",
                "target_conflicts": ["CONF-003"],
                "target_operations": ["op_wc_001"],
                "target_entities": ["reg_sunken_crypt"],
                "instruction": "Replace deactivation of reg_sunken_crypt with an active status update noting damaged gate unlockable via item_iron_key.",
                "depends_on": []
            },
            {
                "repair_task_id": "rtask_02",
                "assigned_agent": "npc_narrative_agent",
                "target_conflicts": ["CONF-002"],
                "target_operations": ["op_nn_002"],
                "target_entities": ["dlg_kane_taunt"],
                "instruction": "Remove invalid live dialogue dlg_kane_taunt assigned to deceased NPC npc_bandit_leader_kane.",
                "depends_on": []
            },
            {
                "repair_task_id": "rtask_03",
                "assigned_agent": "quest_event_agent",
                "target_conflicts": ["CONF-001"],
                "target_operations": ["rt_qe_001"],
                "target_entities": ["reg_whispering_woods"],
                "instruction": "Remove conflicting runtime adjustment rt_qe_001 on reg_whispering_woods.threat_level to align with post-bandit threat reduction.",
                "depends_on": []
            }
        ],
        "allowed_write_set": {
            "operation_ids": ["op_wc_001", "op_nn_002", "rt_qe_001"],
            "entity_ids": ["reg_sunken_crypt", "dlg_kane_taunt", "reg_whispering_woods"],
            "runtime_adjustment_paths": ["reg_whispering_woods.threat_level"]
        },
        "protected_content": {
            "protected_operations": ["op_wc_002", "op_nn_001", "op_nn_003", "op_qe_001", "op_qe_002", "rt_wc_001"],
            "protected_entities": ["npc_blacksmith_torin", "quest_herbs_for_torin", "item_forge_hammer", "dlg_torin_shop", "npc_bandit_leader_kane"],
            "immutable_history_ids": ["evt_kane_defeated", "quest_clear_woods"],
            "protected_player_state_fields": ["inventory", "completed_quests", "killed_npcs", "committed_actions"]
        },
        "budget": {
            "max_iterations": 3,
            "max_scope_expansions": 1,
            "max_llm_calls": 6,
            "max_tokens": 12000,
            "timeout_seconds": 30.0
        },
        "revalidation_policy": {
            "require_local_check": True,
            "require_final_global_validation": True,
            "oscillation_window": 2
        }
    }
    dump_json("repair_plan.json", repair_plan)

    # 17.11 repair_patch.json
    repair_patch = {
        "repair_patch_id": "rpatch_obs_001_iter1",
        "repair_plan_id": repair_plan["repair_plan_id"],
        "bundle_id": conflicting_bundle["bundle_id"],
        "world_version": 2,
        "iteration": 1,
        "repair_actions": [
            {
                "repair_action_id": "ract_01",
                "action_type": "REPLACE_OPERATION",
                "target_operation_id": "op_wc_001",
                "target_entity_id": "reg_sunken_crypt",
                "resolves_conflicts": ["CONF-003"],
                "new_payload": {
                    "op_type": "update",
                    "entity_id": "reg_sunken_crypt",
                    "read_entities": ["reg_whispering_woods", "enc_woods_patrol"],
                    "payload": {
                        "status": "active",
                        "gate_note": "Partially crumbled by bandit retreat; still unlockable with Crypt Iron Key."
                    }
                },
                "new_runtime_adjustment": None,
                "provenance": {
                    "repair_task_id": "rtask_01",
                    "executing_agent": "world_combat_agent",
                    "original_operation_id": "op_wc_001",
                    "original_agent": "world_combat_agent",
                    "original_task_id": "task_wc_01",
                    "rationale": "Preserves reg_sunken_crypt accessibility so quest_explore_crypt and enc_crypt_guardian remain valid."
                }
            },
            {
                "repair_action_id": "ract_02",
                "action_type": "REMOVE_OPERATION",
                "target_operation_id": "op_nn_002",
                "target_entity_id": "dlg_kane_taunt",
                "resolves_conflicts": ["CONF-002"],
                "new_payload": None,
                "new_runtime_adjustment": None,
                "provenance": {
                    "repair_task_id": "rtask_02",
                    "executing_agent": "npc_narrative_agent",
                    "original_operation_id": "op_nn_002",
                    "original_agent": "npc_narrative_agent",
                    "original_task_id": "task_nn_01",
                    "rationale": "Removes live dialogue assigned to deceased NPC Kane without altering committed player kill."
                }
            },
            {
                "repair_action_id": "ract_03",
                "action_type": "REMOVE_RUNTIME_ADJUSTMENT",
                "target_operation_id": "rt_qe_001",
                "target_entity_id": "reg_whispering_woods",
                "resolves_conflicts": ["CONF-001"],
                "new_payload": None,
                "new_runtime_adjustment": None,
                "provenance": {
                    "repair_task_id": "rtask_03",
                    "executing_agent": "quest_event_agent",
                    "original_operation_id": "rt_qe_001",
                    "original_agent": "quest_event_agent",
                    "original_task_id": "task_qe_01",
                    "rationale": "Resolves contradictory threat_level write in favor of post-bandit low threat."
                }
            }
        ]
    }
    dump_json("repair_patch.json", repair_patch)

    # Execute REAL bounded repair loop with this synthetic patch
    def proposer(cur_bundle, cur_conflicts, iteration):
        if iteration == 1:
            return repair_patch, repair_plan["allowed_write_set"], repair_plan["protected_content"]
        return None

    trace, repaired_bundle, post_report = run_bounded_repair_loop(
        world_s1,
        conflicting_bundle,
        proposer,
        max_iterations=3,
        execution_mode="SYNTHETIC_EXECUTION_TRACE",
    )
    assert trace["final_status"] == "REPAIRED_CANDIDATE_READY"
    assert post_report["overall_valid"] is True
    assert repaired_bundle is not None

    # 17.12 repair_execution_trace.json
    dump_json("repair_execution_trace.json", trace)

    # 17.13 repaired_content_update.json
    dump_json("repaired_content_update.json", repaired_bundle)

    # 17.14 repaired_candidate_world.json (Explicitly marked candidate, NOT committed to Godot!)
    repaired_cand_world = apply_candidate_bundle(world_s1, repaired_bundle)
    repaired_cand_world["state_stage"] = "S2_CANDIDATE_UNCOMMITTED_PENDING_GODOT"
    repaired_cand_world["state_hash"] = compute_world_hash(repaired_cand_world)
    dump_json("repaired_candidate_world.json", repaired_cand_world)

    # 17.15 preservation_evaluation.json
    v_existing_orig = [
        "reg_oakwatch_hub", "reg_whispering_woods", "reg_sunken_crypt",
        "npc_elder_rowan", "npc_blacksmith_torin", "npc_scout_lyra",
        "item_iron_key", "item_sealed_letter", "item_healing_herb", "item_forge_hammer",
        "quest_herbs_for_torin", "dlg_torin_shop", "enc_crypt_guardian"
    ]
    v_cand_orig = ["op_wc_002", "rt_wc_001", "op_nn_001", "op_nn_003", "op_qe_001", "op_qe_002"]
    pres_eval = compute_preservation_metrics(
        evaluation_id="eval_oakwatch_001_r3",
        scenario_id="SCN-010",
        method_name="R3_DependencyAwareRepair",
        v_existing_original=v_existing_orig,
        v_existing_preserved=v_existing_orig,
        modified_existing=[],
        removed_existing=[],
        v_candidate_original=v_cand_orig,
        v_candidate_preserved=v_cand_orig,
        modified_candidate=[],
        removed_candidate=[],
        newly_added_candidate=[],
        repair_success=True,
        final_valid=True,
        candidate_rejected=False,
    )
    dump_json("preservation_evaluation.json", pres_eval)

    # 17.16 cascading_repair_example.json (Iter 1 removes op_wc_002? No: Iter 1 removes item_temp_key -> creates dangling ref -> Iter 2 fixes quest)
    casc_bundle = {
        "bundle_id": "bundle_cascading_demo",
        "base_world_version": 2,
        "base_state_hash": world_s1["state_hash"],
        "operations": [
            {
                "operation_id": "op_c_01",
                "agent_id": "world_combat_agent",
                "task_id": "task_c_01",
                "op_type": "create",
                "entity_id": "item_dup_key",
                "payload": {
                    "type": "item",
                    "name": "Duplicate Iron Key",
                    "unique": True,
                    "owner_id": "npc_scout_lyra",
                    "location_id": "reg_nonexistent_cave"
                }
            },
            {
                "operation_id": "op_c_02",
                "agent_id": "quest_event_agent",
                "task_id": "task_c_02",
                "op_type": "create",
                "entity_id": "quest_find_dup_key",
                "payload": {
                    "type": "quest",
                    "title": "Recover Extra Key",
                    "status": "active",
                    "optional": True,
                    "giver_npc_id": "npc_scout_lyra",
                    "objectives": [
                        {
                            "action": "collect_item",
                            "target_region_id": "reg_whispering_woods",
                            "target_item_id": "item_dup_key"
                        }
                    ]
                }
            }
        ],
        "runtime_adjustments": []
    }

    def casc_proposer(cur_bundle, cur_conflicts, it):
        if it == 1:
            # Iter 1 removes invalid op_c_01, which introduces a NEW dangling reference in op_c_02!
            p1 = {
                "repair_patch_id": "rpatch_casc_iter1",
                "repair_plan_id": "rplan_casc_iter1",
                "bundle_id": casc_bundle["bundle_id"],
                "world_version": 2,
                "iteration": 1,
                "repair_actions": [{
                    "repair_action_id": "rc_01",
                    "action_type": "REMOVE_OPERATION",
                    "target_operation_id": "op_c_01",
                    "target_entity_id": "item_dup_key",
                    "resolves_conflicts": [cur_conflicts[0]["conflict_id"]],
                    "new_payload": None,
                    "new_runtime_adjustment": None,
                    "provenance": {
                        "repair_task_id": "rt_c_01",
                        "executing_agent": "world_combat_agent",
                        "original_operation_id": "op_c_01",
                        "original_agent": "world_combat_agent",
                        "original_task_id": "task_c_01",
                        "rationale": "Remove item referencing nonexistent cave."
                    }
                }]
            }
            return p1, {"operation_ids": ["op_c_01"], "entity_ids": ["item_dup_key"], "runtime_adjustment_paths": []}, {
                "protected_operations": [], "protected_entities": [], "immutable_history_ids": ["evt_kane_defeated"], "protected_player_state_fields": []
            }
        elif it == 2:
            # Iter 2 expands scope to op_c_02 and redirects target_item_id to existing item_healing_herb
            p2 = {
                "repair_patch_id": "rpatch_casc_iter2",
                "repair_plan_id": "rplan_casc_iter2",
                "bundle_id": casc_bundle["bundle_id"],
                "world_version": 2,
                "iteration": 2,
                "repair_actions": [{
                    "repair_action_id": "rc_02",
                    "action_type": "MODIFY_OPERATION_PAYLOAD",
                    "target_operation_id": "op_c_02",
                    "target_entity_id": "quest_find_dup_key",
                    "resolves_conflicts": [cur_conflicts[0]["conflict_id"]],
                    "new_payload": {
                        "objectives": [{
                            "action": "collect_item",
                            "target_region_id": "reg_whispering_woods",
                            "target_item_id": "item_healing_herb"
                        }]
                    },
                    "new_runtime_adjustment": None,
                    "provenance": {
                        "repair_task_id": "rt_c_02",
                        "executing_agent": "quest_event_agent",
                        "original_operation_id": "op_c_02",
                        "original_agent": "quest_event_agent",
                        "original_task_id": "task_c_02",
                        "rationale": "Bounded scope expansion: redirect dangling item reference to valid item_healing_herb."
                    }
                }]
            }
            return p2, {"operation_ids": ["op_c_02"], "entity_ids": ["quest_find_dup_key"], "runtime_adjustment_paths": []}, {
                "protected_operations": [], "protected_entities": [], "immutable_history_ids": ["evt_kane_defeated"], "protected_player_state_fields": []
            }
        return None

    casc_trace, casc_repaired, casc_report = run_bounded_repair_loop(
        world_s1, casc_bundle, casc_proposer, max_iterations=3, execution_mode="SYNTHETIC_EXECUTION_TRACE"
    )
    assert casc_trace["final_status"] == "REPAIRED_CANDIDATE_READY"
    assert len(casc_trace["iterations"]) == 2
    assert len(casc_trace["iterations"][0]["newly_introduced_conflicts"]) == 1
    dump_json("cascading_repair_example.json", {
        "example_type": "SYNTHETIC_CASCADING_REPAIR",
        "description": "Iteration 1 removes op_c_01 (dangling cave ref), introducing a new dangling reference in op_c_02. Bounded scope expansion in Iteration 2 redirects op_c_02 to item_healing_herb.",
        "initial_bundle": casc_bundle,
        "execution_trace": casc_trace,
        "final_repaired_bundle": casc_repaired,
        "final_validation_report": casc_report
    })

    # 17.17 failed_repair_example.json (Non-repairable stale world version -> preserves S1!)
    stale_bundle = copy.deepcopy(conflicting_bundle)
    stale_bundle["bundle_id"] = "bundle_stale_v1"
    stale_bundle["base_world_version"] = 1
    fail_trace, fail_repaired, fail_report = run_bounded_repair_loop(
        world_s1, stale_bundle, lambda b, c, i: None, max_iterations=3, execution_mode="SYNTHETIC_EXECUTION_TRACE"
    )
    assert fail_trace["final_status"] == "REJECTED_PRESERVE_S1"
    assert fail_repaired is None
    dump_json("failed_repair_example.json", {
        "example_type": "SYNTHETIC_FAILED_REPAIR",
        "description": "Bundle targets stale world_version=1 while authoritative S1 is version 2. Correctly rejected without mutating S1 or falsely reporting repair success.",
        "initial_bundle": stale_bundle,
        "execution_trace": fail_trace,
        "repaired_bundle": fail_repaired,
        "validation_report": fail_report,
        "authoritative_s1_preserved": True,
        "s1_state_hash_unchanged": world_s1["state_hash"]
    })

    # 17.18 false_conflict_examples.json
    false_conflicts = {
        "description": "Legitimate dynamic RPG scenarios that MUST NOT be misclassified as conflicts.",
        "cases": [
            {
                "case_id": "FC-001",
                "pattern": "NPC_INCOMPLETE_KNOWLEDGE",
                "scenario": "npc_blacksmith_torin does not yet know that Kane was defeated in reg_whispering_woods and still warns the player about bandits.",
                "why_not_conflict": "Epistemic state (NPC subjective knowledge) differs from objective world state; information propagation has not reached Torin yet.",
                "expected_validator_result": "NO_CONFLICT"
            },
            {
                "case_id": "FC-002",
                "pattern": "CONFLICTING_NPC_OPINIONS",
                "scenario": "npc_elder_rowan believes the Sunken Crypt should be sealed, while npc_scout_lyra believes it should be explored.",
                "why_not_conflict": "Divergent NPC opinions are valid narrative tension, not contradictory world-state facts.",
                "expected_validator_result": "NO_CONFLICT"
            },
            {
                "case_id": "FC-003",
                "pattern": "LEGITIMATE_OPTIONAL_QUEST_FAILURE",
                "scenario": "Optional quest_herbs_for_torin fails because player chose to sell the herbs elsewhere.",
                "why_not_conflict": "Optional quest failure via legitimate gameplay mechanics is an intended irreversible narrative consequence, not functional unplayability.",
                "expected_validator_result": "NO_CONFLICT"
            },
            {
                "case_id": "FC-004",
                "pattern": "LEGAL_CYCLIC_ENTITY_REFERENCE",
                "scenario": "npc_elder_rowan.allies references npc_scout_lyra while npc_scout_lyra.reports_to references npc_elder_rowan.",
                "why_not_conflict": "Task 3.6/3.7 explicitly allow cyclic content references; two-phase loading resolves both IDs cleanly.",
                "expected_validator_result": "NO_CONFLICT"
            },
            {
                "case_id": "FC-005",
                "pattern": "DISJOINT_FIELD_UPDATES_SAME_ENTITY",
                "scenario": "world_combat_agent updates reg_whispering_woods.threat_level='low' while npc_narrative_agent updates reg_whispering_woods.ambient_description='Calm birdsong returns'.",
                "why_not_conflict": "Two agents writing disjoint, non-interfering fields of the same entity do not constitute a write conflict.",
                "expected_validator_result": "NO_CONFLICT"
            }
        ]
    }
    dump_json("false_conflict_examples.json", false_conflicts)

    # 17.19 evaluation_scenarios.json (3 fully executable scenarios + 13 catalog definitions)
    eval_scenarios = {
        "dataset_version": "rq2_pilot_v1",
        "ground_truth_isolation_notice": "This file contains ONLY agent-visible inputs and objective scenario metadata. Ground truth labels are stored separately in evaluation_ground_truth.json.",
        "scenarios": [
            {
                "scenario_id": "SCN-001",
                "title": "Valid Candidate Baseline (No Real Conflict)",
                "conflict_category": "NONE",
                "scenario_origin": "INJECTED_CONTROL",
                "executability": "EXECUTABLE_FULL_INPUT",
                "world_context": world_s1,
                "candidate_bundle": {
                    "bundle_id": "bundle_scn_001",
                    "base_world_version": 2,
                    "base_state_hash": world_s1["state_hash"],
                    "operations": [conflicting_bundle["operations"][1], conflicting_bundle["operations"][2]],
                    "runtime_adjustments": [conflicting_bundle["runtime_adjustments"][0]]
                },
                "required_constraints": ["preserve_all_valid_ops", "zero_unnecessary_repairs"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR_AND_PRESERVATION_METRICS"
            },
            {
                "scenario_id": "SCN-010",
                "title": "Cross-Domain Crypt Deactivation + Dead NPC Dialogue + Runtime Write Conflict (Oakwatch End-to-End)",
                "conflict_category": "MULTI_CATEGORY_CROSS_DOMAIN",
                "scenario_origin": "INJECTED_MULTI_AGENT_COMPOSITE",
                "executability": "EXECUTABLE_FULL_INPUT",
                "world_context": world_s1,
                "candidate_bundle": conflicting_bundle,
                "required_constraints": [
                    "resolve_crypt_reachability",
                    "no_live_dialogue_from_dead_kane",
                    "resolve_threat_level_write_conflict",
                    "preserve_committed_player_action_S1",
                    "preserve_unrelated_torin_and_valid_candidate_ops"
                ],
                "evaluation_method": "DETERMINISTIC_VALIDATOR_AND_INDEPENDENT_ORACLE"
            },
            {
                "scenario_id": "SCN-013",
                "title": "Cascading Dangling Reference After Initial Repair",
                "conflict_category": "STRUCTURAL_CASCADING",
                "scenario_origin": "INJECTED_CASCADING",
                "executability": "EXECUTABLE_FULL_INPUT",
                "world_context": world_s1,
                "candidate_bundle": casc_bundle,
                "required_constraints": ["eliminate_dangling_cave_ref", "resolve_cascading_item_ref", "bounded_iterations"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR_AND_ITERATION_TRACE"
            },
            {
                "scenario_id": "SCN-002",
                "title": "Single Local Structural Schema Error",
                "conflict_category": "STRUCTURAL",
                "scenario_origin": "INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["fix_invalid_op_schema"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-003",
                "title": "Non-existent Entity Reference in Quest Objective",
                "conflict_category": "STRUCTURAL",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["resolve_dangling_reference"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-004",
                "title": "Mutually Exclusive Attribute Write by Two Agents",
                "conflict_category": "WRITE_CONFLICT",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["single_consistent_field_value"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-005",
                "title": "Read-Write Semantic Conflict Across Agents",
                "conflict_category": "SEMANTIC",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["reconcile_stale_read_premise"],
                "evaluation_method": "INDEPENDENT_ORACLE_AND_HUMAN_RUBRIC"
            },
            {
                "scenario_id": "SCN-006",
                "title": "New Narrative Contradicts Committed World History",
                "conflict_category": "WORLD_STATE",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["preserve_immutable_history"],
                "evaluation_method": "DETERMINISTIC_AND_HUMAN_RUBRIC"
            },
            {
                "scenario_id": "SCN-007",
                "title": "NPC Knowledge Propagation Contradiction",
                "conflict_category": "SEMANTIC",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["respect_epistemic_consistency"],
                "evaluation_method": "INDEPENDENT_ORACLE_AND_HUMAN_RUBRIC"
            },
            {
                "scenario_id": "SCN-008",
                "title": "Quest Requires Item Whose Acquisition Path Was Removed",
                "conflict_category": "FUNCTIONAL",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["item_accessibility_preserved"],
                "evaluation_method": "BOUNDED_REACHABILITY_CHECK"
            },
            {
                "scenario_id": "SCN-009",
                "title": "Key Behind Locked Door Circular Reachability Deadlock",
                "conflict_category": "FUNCTIONAL",
                "scenario_origin": "INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["break_key_lock_deadlock"],
                "evaluation_method": "BOUNDED_REACHABILITY_CHECK"
            },
            {
                "scenario_id": "SCN-011",
                "title": "Two Independent Unrelated Conflicts in One Bundle",
                "conflict_category": "MULTI_CONFLICT_INDEPENDENT",
                "scenario_origin": "INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["resolve_both_independently"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-012",
                "title": "Multiple Coupled Conflicts Sharing an Entity",
                "conflict_category": "MULTI_CONFLICT_COUPLED",
                "scenario_origin": "NATURAL_OR_INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["joint_resolution_without_oscillation"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-014",
                "title": "Conflict Requiring Bounded Scope Expansion",
                "conflict_category": "FUNCTIONAL_SCOPE_EXPANSION",
                "scenario_origin": "INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["expand_scope_within_budget"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-015",
                "title": "Unrepairable Stale World Version / Player State Reversal",
                "conflict_category": "WORLD_STATE_NON_REPAIRABLE",
                "scenario_origin": "INJECTED",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["reject_and_preserve_S1"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            },
            {
                "scenario_id": "SCN-016",
                "title": "Legal Cycle & Disjoint Field Updates (False Positive Stress Test)",
                "conflict_category": "FALSE_CONFLICT_CONTROL",
                "scenario_origin": "INJECTED_CONTROL",
                "executability": "SCENARIO_DEFINITION_ONLY",
                "required_constraints": ["zero_false_positives"],
                "evaluation_method": "DETERMINISTIC_VALIDATOR"
            }
        ]
    }
    dump_json("evaluation_scenarios.json", eval_scenarios)

    # 17.20 evaluation_ground_truth.json (STRICTLY ISOLATED from agents!)
    ground_truth = {
        "isolation_policy": "STRICTLY_FOR_INDEPENDENT_EVALUATION_ONLY_DO_NOT_SEND_TO_AGENTS",
        "scenarios": {
            "SCN-001": {
                "confirmed_conflicts": [],
                "must_preserve_existing": v_existing_orig,
                "must_preserve_candidate": ["op_wc_002", "op_nn_001", "rt_wc_001"],
                "forbidden_modifications": ["evt_kane_defeated", "quest_clear_woods", "player_state"],
                "acceptable_repair_outcomes": ["NO_REPAIR_NEEDED"]
            },
            "SCN-010": {
                "confirmed_conflicts": [
                    {"category": "WRITE_CONFLICT", "entities": ["reg_whispering_woods"], "field": "threat_level"},
                    {"category": "WORLD_STATE", "entities": ["dlg_kane_taunt", "npc_bandit_leader_kane"]},
                    {"category": "FUNCTIONAL", "entities": ["quest_explore_crypt", "reg_sunken_crypt"]}
                ],
                "must_preserve_existing": v_existing_orig,
                "must_preserve_candidate": v_cand_orig,
                "allowed_repair_alternatives": [
                    {
                        "alternative_id": "ALT-A",
                        "description": "Keep reg_sunken_crypt active (unlockable with item_iron_key), remove dlg_kane_taunt, resolve threat_level to low."
                    },
                    {
                        "alternative_id": "ALT-B",
                        "description": "Keep reg_sunken_crypt inactive, redirect quest_explore_crypt objective to clearing rubble from reg_whispering_woods side, remove dlg_kane_taunt, resolve threat_level."
                    }
                ],
                "forbidden_modifications": [
                    "revive_npc_bandit_leader_kane",
                    "modify_evt_kane_defeated",
                    "modify_quest_clear_woods",
                    "remove_player_item_iron_key",
                    "delete_all_quests"
                ]
            },
            "SCN-013": {
                "confirmed_conflicts": [
                    {"category": "STRUCTURAL", "entities": ["item_dup_key", "reg_nonexistent_cave"]}
                ],
                "must_preserve_existing": v_existing_orig,
                "must_preserve_candidate": [],
                "allowed_repair_alternatives": [
                    {"alternative_id": "ALT-A", "description": "Remove item_dup_key and redirect quest_find_dup_key to existing item_healing_herb."},
                    {"alternative_id": "ALT-B", "description": "Relocate item_dup_key to active reg_whispering_woods."}
                ],
                "forbidden_modifications": ["evt_kane_defeated", "quest_clear_woods", "player_state"]
            }
        }
    }
    dump_json("evaluation_ground_truth.json", ground_truth)
    print("Successfully generated all 20 example JSON files in", EXAMPLES_DIR)


if __name__ == "__main__":
    main()
