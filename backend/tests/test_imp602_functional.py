"""
IMP-602 bounded functional validation counterexamples (SYNTHETIC_VALIDATION_FIXTURE worlds).

These exercise the abstract search model only; runtime executability and playability are
reported NOT_VERIFIED_REQUIRES_GODOT and nothing here claims otherwise.
"""
from __future__ import annotations

from app.services.functional_validation import FunctionalBudget, FunctionalConfig, validate_functional

from .imp602_support import World, eff, exit_, fetch_world, flag_is, gold_gte, has_item


def run(world, **cfg):
    return validate_functional(world.build() if isinstance(world, World) else world, FunctionalConfig(**cfg))


def subtypes(res):
    return {(f.subtype, f.severity.value) for f in res.findings}


def test_legal_reachable_goal_passes():
    res = run(fetch_world())
    assert res.status == "PASSED"
    assert res.goals["q_main"]["outcome"] == "FOUND"
    assert res.levels["actual_runtime_executability"] == "NOT_VERIFIED_REQUIRES_GODOT"


def test_key_locked_behind_its_own_door_is_proven_infeasible():
    w = World()
    w.region("r_vault").link("r_hub", "x_vault", exit_("r_vault", locked=True, lock_item="item_key"))
    w.item("item_key").item("item_relic").npc("npc_giver", "r_hub")
    w.encounter("enc_vault", "r_vault", ["item_key", "item_relic"])
    w.quest("q_main", "npc_giver", {"o": has_item("item_relic")})
    res = run(w)
    assert res.status == "FAILED"
    assert res.goals["q_main"]["outcome"] == "PROVEN_INFEASIBLE"
    assert ("QUEST_COMPLETION_INFEASIBLE", "BLOCKING") in subtypes(res)
    assert "r_vault" in res.goals["q_main"]["diagnosis"]["summary"] or "item_relic" in res.goals["q_main"]["diagnosis"]["summary"]


def test_required_key_missing_everywhere():
    w = World()
    w.region("r_vault").link("r_hub", "x_vault", exit_("r_vault", locked=True, lock_item="item_key"))
    w.item("item_key").item("item_relic").npc("npc_giver", "r_hub").encounter("enc_vault", "r_vault", ["item_relic"])
    w.quest("q_main", "npc_giver", {"o": has_item("item_relic")})
    res = run(w)
    assert res.status == "FAILED"
    assert "item_relic" in res.goals["q_main"]["diagnosis"]["entities"]


def _two_doors_one_key() -> World:
    w = World()
    w.player["inventory"] = {"item_key": 1}
    w.region("r_a").region("r_b")
    w.link("r_hub", "x_a", exit_("r_a", locked=True, lock_item="item_key")).link("r_a", "x_hub", exit_("r_hub"))
    w.link("r_hub", "x_b", exit_("r_b", locked=True, lock_item="item_key")).link("r_b", "x_hub", exit_("r_hub"))
    w.item("item_key").item("item_a").item("item_b").npc("npc_giver", "r_hub")
    w.encounter("enc_a", "r_a", ["item_a"]).encounter("enc_b", "r_b", ["item_b"])
    w.quest("q_main", "npc_giver", {"oa": has_item("item_a"), "ob": has_item("item_b")})
    return w


def test_key_consumption_semantics_are_not_guessed():
    w = _two_doors_one_key()
    assert run(w, lock_key_rule="consume").status == "FAILED"
    assert run(w, lock_key_rule="keep").status == "PASSED"
    both = run(w)  # contract does not fix consumption -> both evaluated -> undecided
    assert both.status == "UNKNOWN_INCONCLUSIVE"
    assert both.goals["q_main"]["outcome"] == "UNMODELLED"
    assert ("QUEST_FEASIBILITY_UNMODELLED", "WARNING") in subtypes(both)


def test_required_goals_competing_for_finite_gold():
    w = World()
    w.player["gold"] = 10
    w.item("item_a").item("item_b").npc("npc_trader", "r_hub", dialogue="dlg_trade").npc("npc_giver", "r_hub")
    w.dialogue("dlg_trade", "npc_trader", [
        {"id": "buy_a", "text": "a", "condition": gold_gte(10), "next_node": None, "effects": [eff("modify_gold", delta=-10), eff("give_item", item_id="item_a", quantity=1)]},
        {"id": "buy_b", "text": "b", "condition": gold_gte(10), "next_node": None, "effects": [eff("modify_gold", delta=-10), eff("give_item", item_id="item_b", quantity=1)]},
    ])
    w.quest("q_a", "npc_giver", {"o": has_item("item_a")}).quest("q_b", "npc_giver", {"o": has_item("item_b")})
    res = run(w)
    assert res.goals["q_a"]["outcome"] == "FOUND" and res.goals["q_b"]["outcome"] == "FOUND"
    assert res.status == "FAILED"
    assert ("REQUIRED_GOALS_JOINTLY_INFEASIBLE", "BLOCKING") in subtypes(res)


def test_required_npc_unreachable():
    w = World()
    w.region("r_island").item("item_relic").npc("npc_giver", "r_island").encounter("enc", "r_hub", ["item_relic"])
    w.quest("q_main", "npc_giver", {"o": has_item("item_relic")})
    res = run(w)
    assert res.status == "FAILED"
    assert "npc_giver" in res.goals["q_main"]["diagnosis"]["entities"]
    assert "unreachable region" in res.goals["q_main"]["diagnosis"]["summary"]


def test_unsatisfiable_prerequisite_cycle():
    w = World().item("item_x").npc("npc_giver", "r_hub").encounter("enc", "r_hub", ["item_x"])
    w.quest("q_a", "npc_giver", {"o": has_item("item_x")}, prereq=["q_b"])
    w.quest("q_b", "npc_giver", {"o": has_item("item_x")}, prereq=["q_a"])
    res = run(w)
    assert res.status == "FAILED"
    assert "prerequisite cycle" in res.goals["q_a"]["diagnosis"]["summary"]


def test_legal_alternative_path_passes():
    w = World()
    w.region("r_vault").region("r_tunnel")
    w.link("r_hub", "x_vault", exit_("r_vault", locked=True, lock_item="item_missing_key"))
    w.link("r_hub", "x_tunnel", exit_("r_tunnel")).link("r_tunnel", "x_vault", exit_("r_vault"))
    w.item("item_relic").npc("npc_giver", "r_hub").encounter("enc", "r_vault", ["item_relic"])
    w.quest("q_main", "npc_giver", {"o": has_item("item_relic")})
    assert run(w).status == "PASSED"


def test_legal_optional_quest_infeasible_is_warning_only():
    w = fetch_world()
    w.item("item_lost").quest("q_side", "npc_giver", {"o": has_item("item_lost")}, optional=True)
    res = run(w)
    assert res.status == "PASSED"
    assert ("QUEST_COMPLETION_INFEASIBLE", "WARNING") in subtypes(res)


def test_legal_quest_failure_path_does_not_make_quest_infeasible():
    w = fetch_world()
    w.npc("npc_tempter", "r_hub", dialogue="dlg_t")
    w.dialogue("dlg_t", "npc_tempter", [{"id": "c", "text": "betray", "condition": None, "next_node": None,
                                         "effects": [eff("set_flag", key="betrayed", value=True)]}])
    w.defs["quests"]["q_main"]["failure_condition"] = flag_is("betrayed", True)
    res = run(w)
    assert res.status == "PASSED"


def test_already_failed_quest_is_not_a_goal():
    w = fetch_world()
    w.item("item_lost").quest("q_old", "npc_giver", {"o": has_item("item_lost")}, state="failed")
    res = run(w)
    assert "q_old" not in res.goals and res.status == "PASSED"


def test_search_budget_exhaustion_is_unknown_not_pass_or_fail():
    w = _two_doors_one_key()
    res = run(w, budget=FunctionalBudget(max_states=2), lock_key_rule="keep")
    assert res.status == "UNKNOWN_INCONCLUSIVE"
    assert res.goals["q_main"]["outcome"] == "BUDGET_EXHAUSTED"
    assert ("QUEST_FEASIBILITY_BUDGET_EXHAUSTED", "WARNING") in subtypes(res)


def test_unsupported_condition_is_unmodelled_not_proven_infeasible():
    w = fetch_world()
    w.defs["quests"]["q_main"]["objectives"]["o_get"]["completion_condition"] = {"predicate": "time_of_day_is", "value": "night"}
    res = run(w)
    assert res.status == "UNKNOWN_INCONCLUSIVE"
    assert any("unsupported_predicate:time_of_day_is" in u for u in res.stats["strict"]["unmodelled_mechanisms"])


def test_unsupported_effect_recorded():
    w = fetch_world()
    w.npc("npc_x", "r_hub", dialogue="dlg_x")
    w.dialogue("dlg_x", "npc_x", [{"id": "c", "text": "x", "condition": None, "next_node": None, "effects": [eff("teleport_player")]}])
    w.item("item_lost").quest("q_main", "npc_giver", {"o": has_item("item_lost")})
    res = run(w)
    assert res.status == "UNKNOWN_INCONCLUSIVE"
    assert "unsupported_effect:teleport_player" in res.stats["strict"]["unmodelled_mechanisms"]


def test_npc_shop_stock_is_unmodelled():
    w = World().item("item_relic").npc("npc_shop", "r_hub", stock=["item_relic"])
    w.quest("q_main", "npc_shop", {"o": has_item("item_relic")})
    res = run(w)
    assert res.status == "UNKNOWN_INCONCLUSIVE"
    assert res.goals["q_main"]["outcome"] == "UNMODELLED"


def test_irrelevant_unmodelled_mechanisms_do_not_block_a_proof():
    """A shop selling only an unused herb and an item that only heals cannot make a goal reachable."""
    w = World().item("item_herb", effects=[eff("heal_player", amount=5)]).item("item_lost")
    w.player["inventory"] = {"item_herb": 1}
    w.npc("npc_shop", "r_hub", stock=["item_herb"]).quest("q_main", "npc_shop", {"o": has_item("item_lost")})
    res = run(w)
    assert res.stats["strict"]["unmodelled_mechanisms"] == ["item_effects:item_herb", "npc_inventory_stock:npc_shop"]
    assert res.stats["relevant_unmodelled"] == []
    assert res.status == "FAILED" and res.goals["q_main"]["outcome"] == "PROVEN_INFEASIBLE"


def test_dialogue_repeat_semantics_evaluated_both_ways():
    w = World().item("item_coin").npc("npc_g", "r_hub", dialogue="dlg").npc("npc_giver", "r_hub")
    w.dialogue("dlg", "npc_g", [{"id": "c", "text": "x", "condition": None, "next_node": None,
                                 "effects": [eff("give_item", item_id="item_coin", quantity=1)]}])
    w.quest("q_main", "npc_giver", {"o": has_item("item_coin", 2)})
    assert run(w, dialogue_repeat_rule="once").status == "FAILED"
    assert run(w, dialogue_repeat_rule="repeatable").status == "PASSED"
    assert run(w).status == "UNKNOWN_INCONCLUSIVE"


def test_player_region_invalid():
    snap = fetch_world().build()
    snap["runtime_state"]["player_state"]["current_region_id"] = "r_nowhere"
    res = validate_functional(snap)
    assert res.status == "FAILED"
    assert ("PLAYER_REGION_INVALID", "BLOCKING") in subtypes(res)


def test_no_goals_is_not_applicable():
    w = World()
    res = run(w)
    assert res.status == "SKIPPED" and res.detail.startswith("NOT_APPLICABLE")


def test_search_is_deterministic():
    a, b = run(_two_doors_one_key()), run(_two_doors_one_key())
    assert a.status == b.status and a.goals == b.goals
    assert [f.fingerprint() for f in a.findings] == [f.fingerprint() for f in b.findings]
