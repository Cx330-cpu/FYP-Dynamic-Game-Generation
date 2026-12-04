"""IMP-501 rules shared with the Godot runtime: U-19 field-level history protection,
engine-reserved flags and generated-region spatial layouts."""
from __future__ import annotations

import copy

import pytest

from app.services.validation_rules import check_spatial_layouts, layout_plan, protected_flag_key
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, validate_update

from .conftest import adj, bundle_for, npc_patch, op, region_patch
from .imp602_support import fixture_context, rehash


def run(ctx, bundle):
    return validate_update(ctx, bundle, capability_profile=SYNTHETIC_TEST_CAPABILITIES)


def blocking(r):
    return sorted(c.subtype for c in r.validation_report.conflicts if c.severity.value == "BLOCKING")


def paths(r):
    return sorted(t.field_path for t in r.conflict_traces)


@pytest.fixture
def ctx():
    return fixture_context()


@pytest.fixture
def hist(ctx):
    """Maren, the Oakwatch hub, copper ore, Maren's dialogue, the slime encounter and the
    seal event are referenced by history."""
    w = copy.deepcopy(ctx)
    w["world_snapshot"]["world_history"]["immutable_history_ids"] = [
        "npc_scout_maren", "reg_hub_oakwatch", "item_copper_ore", "dlg_maren_watch", "enc_forest_slimes", "evt_ruins_seal_missing"]
    rehash(w)
    return w


def upd(w, dom, eid, patch, adjustments=()):
    return run(w, bundle_for(w["world_snapshot"], [op("o", "update", dom, eid, patch)], list(adjustments)))


# --------------------------------------------------------------------------- U-19 content fields
@pytest.mark.parametrize("dom,eid,patch", [
    ("npcs", "npc_scout_maren", {"active_dialogue_id": "dlg_rowan_intro"}),
    ("npcs", "npc_scout_maren", {"default_position": {"x": 3, "y": 3}}),
    ("npcs", "npc_scout_maren", {"goals": ["guard the east road"]}),
    ("items", "item_copper_ore", {"description": "Copper ore, now sought after.", "value_gold": 9}),
    ("dialogues", "dlg_maren_watch", {"nodes": {"n_watch": {"text": "The road is quiet since you helped.", "choices": []}}}),
    ("encounters", "enc_forest_slimes", {"loot_table": ["item_copper_ore", "item_healing_herb"]}),
    ("regions", "reg_hub_oakwatch", {"description": "The outpost, rebuilt after the raid."}),
])
def test_history_entity_mutable_fields_may_change(hist, dom, eid, patch):
    r = upd(hist, dom, eid, patch)
    assert r.overall_valid is True, (blocking(r), paths(r))


@pytest.mark.parametrize("dom,eid,patch,field", [
    ("npcs", "npc_scout_maren", {"name": "Not Maren"}, "name"),
    ("npcs", "npc_scout_maren", {"personality": "x"}, "personality"),
    ("npcs", "npc_scout_maren", {"faction": "bandits"}, "faction"),
    ("npcs", "npc_scout_maren", {"status": "inactive"}, "status"),
    ("items", "item_copper_ore", {"name": "Gold"}, "name"),
    ("items", "item_copper_ore", {"item_type": "relic"}, "item_type"),
    ("dialogues", "dlg_maren_watch", {"speaker_npc_id": "npc_elder_rowan"}, "speaker_npc_id"),
    ("encounters", "enc_forest_slimes", {"region_id": "reg_hub_oakwatch"}, "region_id"),
    ("regions", "reg_hub_oakwatch", {"name": "Renamed"}, "name"),
    ("regions", "reg_hub_oakwatch", {"spawn_point": {"x": 2, "y": 2}}, "spawn_point"),
])
def test_history_entity_protected_fields_blocked_with_field_path(hist, dom, eid, patch, field):
    r = upd(hist, dom, eid, patch)
    assert "IMMUTABLE_ENTITY_MODIFIED" in blocking(r)
    assert f"content_definitions.{dom}.{eid}.{field}" in paths(r)


def test_history_region_exits_are_append_only(hist):
    exits = copy.deepcopy(hist["world_snapshot"]["content_definitions"]["regions"]["reg_hub_oakwatch"]["exits"])
    added = dict(exits, exit_north={"target_region_id": "reg_sunken_crypt", "entry_coords": {"x": 12, "y": 0}, "target_spawn": {"x": 1, "y": 1}})
    assert upd(hist, "regions", "reg_hub_oakwatch", {"exits": added}).overall_valid is True
    moved = copy.deepcopy(exits)
    moved["exit_east_ruins"]["target_region_id"] = "reg_sunken_crypt"
    r = upd(hist, "regions", "reg_hub_oakwatch", {"exits": moved})
    assert "IMMUTABLE_ENTITY_MODIFIED" in blocking(r)
    assert "content_definitions.regions.reg_hub_oakwatch.exits.exit_east_ruins" in paths(r)


@pytest.mark.parametrize("patch", [{"description": "rewritten"}, {"title": "Another"}])
def test_completed_quest_stays_fully_protected(ctx, patch):
    w = copy.deepcopy(ctx)
    w["world_snapshot"]["runtime_state"]["quest_runtime"]["quest_forge_ore"] = {"state": "completed", "completed_objectives": ["obj_collect_ore"]}
    rehash(w)
    assert "IMMUTABLE_ENTITY_MODIFIED" in blocking(upd(w, "quests", "quest_forge_ore", patch))


def test_history_entity_create_and_remove_still_blocked(hist):
    s1 = hist["world_snapshot"]
    assert run(hist, bundle_for(s1, [op("o", "remove", "dialogues", "dlg_maren_watch")])).overall_valid is False


# --------------------------------------------------------------------------- U-19 runtime fields
def test_history_npc_runtime_position_may_change_alive_and_affinity_not(hist):
    s1 = hist["world_snapshot"]
    moved = run(hist, bundle_for(s1, adjustments=[adj("a1", "npc_runtime.npc_scout_maren.position", {"x": 5, "y": 5})]))
    assert moved.overall_valid is True, blocking(moved)
    for field, value in (("alive", False), ("affinity_to_player", 50)):
        r = run(hist, bundle_for(s1, adjustments=[adj("a1", f"npc_runtime.npc_scout_maren.{field}", value)]))
        assert "IMMUTABLE_ENTITY_RUNTIME_MODIFIED" in blocking(r)
        assert "runtime_state.npc_runtime.npc_scout_maren" in paths(r)


def test_history_encounter_runtime_record_protected(hist):
    r = run(hist, bundle_for(hist["world_snapshot"], adjustments=[adj("a1", "encounter_runtime.enc_forest_slimes.defeated", True)]))
    assert "IMMUTABLE_ENTITY_RUNTIME_MODIFIED" in blocking(r)


# --------------------------------------------------------------------------- engine-reserved flags
@pytest.mark.parametrize("key,reserved", [
    ("__evt__world_event_gen_x", True), ("__loot__enc__item", True), ("obj_chest_1__opened", True),
    ("obj_coin_3__collected", True), ("obj_door__unlocked", True), ("", True),
    ("glade_safe", False), ("obj_notes", False), ("beacon__lit", False),
])
def test_protected_flag_key(key, reserved):
    assert bool(protected_flag_key(key)) is reserved


def test_new_reserved_world_flag_adjustment_blocked(ctx):
    s1 = ctx["world_snapshot"]
    for key in ("__evt__evt_ruins_seal_missing", "obj_chest_1__opened"):
        r = run(ctx, bundle_for(s1, adjustments=[adj("a1", f"world_flags.{key}", True)]))
        assert blocking(r) == ["ENGINE_RESERVED_FLAG_WRITE"], key
        assert r.validation_report.conflicts[0].involved_adjustments == ["a1"]


def _dialogue_with_effect(key):
    return {"id": "dlg_x", "speaker_npc_id": "npc_scout_maren", "status": "active", "entry_node": "n0",
            "nodes": {"n0": {"text": "?", "choices": [{"id": "c", "text": "ok", "next_node": None, "condition": None,
                                                       "effects": [{"op": "set_flag", "key": key, "value": True}]}]}}}


def test_set_flag_effect_on_reserved_key_blocked(ctx):
    s1 = ctx["world_snapshot"]
    bad = run(ctx, bundle_for(s1, [op("o", "create", "dialogues", "dlg_x", _dialogue_with_effect("__evt__fake"))]))
    assert "ENGINE_RESERVED_FLAG_EFFECT" in blocking(bad)
    assert any(p.endswith(".key") for p in paths(bad))
    ok = run(ctx, bundle_for(s1, [op("o", "create", "dialogues", "dlg_x", _dialogue_with_effect("maren_thanked"))]))
    assert ok.overall_valid is True, (blocking(ok), paths(ok))


# --------------------------------------------------------------------------- spatial layout
def gen_region(rid="reg_gen", **layout_overrides):
    layout = {"layout_template": "open_chamber", "walkable_bounds": None, "blocked_zones": [], "corridors": []}
    layout.update(layout_overrides)
    return region_patch(rid, managed_by="llm_generated", grid_size={"width": 10, "height": 8}, spawn_point={"x": 2, "y": 4},
                        exits={"exit_back": {"target_region_id": "reg_hub_oakwatch", "entry_coords": {"x": 0, "y": 4}, "target_spawn": {"x": 12, "y": 9}}},
                        poi_anchors={"poi_far": {"x": 7, "y": 3, "label": "far"}}, spatial_layout=layout)


def _snap(*regions):
    return {"content_definitions": {"regions": {r["id"]: r for r in regions}}}


def test_valid_generated_layout_passes_and_plan_matches_godot_conventions():
    reg = gen_region(blocked_zones=[{"x": 5, "y": 1, "w": 1, "h": 5}], corridors=[{"from": {"x": 4, "y": 3}, "to": {"x": 6, "y": 3}, "width": 1}])
    assert check_spatial_layouts(_snap(reg)) == []
    errors, plan = layout_plan(reg)
    assert errors == [] and (0, 4) not in plan["blocked"] and (0, 3) in plan["blocked"]
    assert (5, 3) not in plan["blocked"] and (5, 2) in plan["blocked"]


def test_unreachable_poi_blocked():
    reg = gen_region(blocked_zones=[{"x": 5, "y": 1, "w": 1, "h": 6}])
    f = check_spatial_layouts(_snap(reg))
    assert [x.subtype for x in f] == ["SPATIAL_LAYOUT_UNREACHABLE"] and "poi poi_far" in f[0].evidence


@pytest.mark.parametrize("layout", [
    {"blocked_zones": [{"x": 8, "y": 1, "w": 5, "h": 1}]},
    {"blocked_zones": [{"x": 1, "y": 1}]},
    {"blocked_zones": [{"x": 1, "y": 1, "w": 1, "h": 1, "script": "res://x.gd"}]},
    {"walkable_bounds": {"x": 0, "y": 0, "w": 0, "h": 4}},
    {"corridors": [{"from": {"x": 1, "y": 1}, "to": {"x": 20, "y": 1}, "width": 1}]},
    {"corridors": [{"from": {"x": 1, "y": 1}, "to": {"x": 2, "y": 1}, "width": 4}]},
    {"blocked_zones": [{"x": 2, "y": 4, "w": 1, "h": 1}]},
])
def test_malformed_layout_blocked(layout):
    f = check_spatial_layouts(_snap(gen_region(**layout)))
    assert [x.subtype for x in f] == ["SPATIAL_LAYOUT_INVALID"], layout


def test_layout_rule_runs_in_validator_and_ignores_developer_regions(ctx):
    s1 = ctx["world_snapshot"]
    bad = gen_region(blocked_zones=[{"x": 5, "y": 1, "w": 1, "h": 6}])
    r = run(ctx, bundle_for(s1, [op("o", "create", "regions", "reg_gen", bad)]))
    assert "SPATIAL_LAYOUT_UNREACHABLE" in blocking(r)
    assert "content_definitions.regions.reg_gen.spatial_layout" in paths(r)
    good = run(ctx, bundle_for(s1, [op("o", "create", "regions", "reg_gen", gen_region())]))
    assert good.overall_valid is True, (blocking(good), paths(good))
    assert check_spatial_layouts(s1) == []
