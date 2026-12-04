"""IMP-602 Layer A rules: referential integrity, engine compatibility, world-state / history integrity."""
from __future__ import annotations

import copy

import pytest

from app.contracts import ContentUpdateBundle, EngineCapabilities
from app.services.validation_rules import check_bundle_capabilities, check_candidate_capabilities, check_references, check_state_integrity
from app.services.validator import REAL_RUNTIME_CAPABILITIES, SYNTHETIC_TEST_CAPABILITIES, StageStatus, validate_update

from .conftest import adj, bundle_for, npc_patch, op, region_patch
from .imp602_support import fixture_context, real_context, rehash


@pytest.fixture
def ctx():
    return fixture_context()


@pytest.fixture
def s1(ctx):
    return ctx["world_snapshot"]


def run(ctx, bundle, **kw):
    kw.setdefault("capability_profile", SYNTHETIC_TEST_CAPABILITIES)
    return validate_update(ctx, bundle, **kw)


def blocking(r):
    return sorted(c.subtype for c in r.validation_report.conflicts if c.severity.value == "BLOCKING")


# --------------------------------------------------------------------------- references
def test_fixture_and_real_s1_have_no_reference_findings(s1):
    assert check_references(s1) == []
    assert check_references(real_context()["world_snapshot"]) == []


def test_legal_object_reference(ctx, s1):
    b = bundle_for(s1, [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite",
                                                                     relationships={"npc_elder_rowan": {"type": "ally", "affinity": 10}}))])
    assert run(ctx, b).overall_valid is True


def test_missing_reference(ctx, s1):
    b = bundle_for(s1, [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite", home_region_id="reg_missing"))])
    r = run(ctx, b)
    assert blocking(r) == ["DANGLING_REFERENCE"]
    assert r.validation_report.conflicts[0].involved_operations == ["o"]
    assert r.conflict_traces[0].field_path == "content_definitions.npcs.npc_x.home_region_id"


def test_wrong_domain_reference(ctx, s1):
    b = bundle_for(s1, [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite", home_region_id="item_iron_blade"))])
    assert blocking(run(ctx, b)) == ["WRONG_DOMAIN_REFERENCE"]


def test_deleting_required_object_breaks_runtime_and_content_references(ctx, s1):
    r = run(ctx, bundle_for(s1, [op("o", "remove", "items", "item_copper_ore")]))
    paths = {t.field_path for t in r.conflict_traces}
    assert "runtime_state.player_state.inventory.item_copper_ore" in paths  # runtime reference
    assert "content_definitions.encounters.enc_forest_slimes.loot_table[0]" in paths  # cross-domain reference
    assert set(blocking(r)) == {"DANGLING_REFERENCE"}


def test_deactivated_required_target(ctx, s1):
    r = run(ctx, bundle_for(s1, [op("o", "deactivate", "regions", "reg_sunken_crypt")]))
    assert "REFERENCE_TO_UNAVAILABLE_ENTITY" in blocking(r)


def test_legal_history_reference_to_missing_entity_is_not_dangling(s1):
    snap = copy.deepcopy(s1)
    snap["world_history"]["recent_events"][0]["region_id"] = "reg_long_gone"
    snap["world_history"]["recent_events"][0]["immutable_entity_refs"] = ["npc_long_dead"]
    assert check_references(snap) == []


def test_legal_cycle_is_not_reported(ctx, s1):
    b = bundle_for(s1, [
        op("o1", "create", "regions", "reg_a", region_patch("reg_a", exits={"x_b": {"target_region_id": "reg_b", "entry_coords": {"x": 0, "y": 0}, "target_spawn": {"x": 1, "y": 1}}})),
        op("o2", "create", "regions", "reg_b", region_patch("reg_b", exits={"x_a": {"target_region_id": "reg_a", "entry_coords": {"x": 0, "y": 0}, "target_spawn": {"x": 1, "y": 1}}})),
    ])
    assert run(ctx, b).overall_valid is True


def test_invalid_runtime_reference(ctx, s1):
    r = run(ctx, bundle_for(s1, adjustments=[adj("a1", "npc_runtime.npc_ghost", {"region_id": "reg_hub_oakwatch", "alive": True})]))
    assert r.overall_valid is False
    assert any("npc_ghost" in c.involved_entities or "npc_ghost" in c.evidence for c in r.validation_report.conflicts)


def test_temp_id_reference_resolved_before_checking(ctx, s1):
    b = bundle_for(s1, [
        op("o1", "create", "regions", "$tmp_reg", region_patch("$tmp_reg")),
        op("o2", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite", home_region_id="$tmp_reg")),
    ], temp_id_map={"$tmp_reg": "reg_new_field"})
    r = run(ctx, b)
    assert r.overall_valid is True, blocking(r)
    assert r.candidate_world.content_definitions.npcs["npc_x"].home_region_id == "reg_new_field"


def test_reference_error_from_multiple_operations_is_attributed(ctx, s1):
    b = bundle_for(s1, [
        op("o1", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite", home_region_id="reg_new")),
        op("o2", "create", "regions", "reg_new", region_patch("reg_new")),
        op("o3", "remove", "regions", "reg_new"),
    ])
    r = run(ctx, b)
    assert r.overall_valid is False


# --------------------------------------------------------------------------- engine compatibility
def test_real_capabilities_accept_empty_lists():
    caps = EngineCapabilities.model_validate(real_context()["engine_capabilities"])
    assert caps.allowed_patch_ops == [] and caps.valid_npc_prefabs == []
    assert check_candidate_capabilities(real_context()["world_snapshot"], caps) == []


def test_real_capabilities_legal_no_update_and_unsupported_operation():
    ctx = real_context()
    s1 = ctx["world_snapshot"]
    ok = validate_update(ctx, bundle_for(s1, [op("n", "noop", "regions", "reg_level1_fireorb")]))
    assert ok.overall_valid is True and ok.capability_profile == REAL_RUNTIME_CAPABILITIES
    bad = validate_update(ctx, bundle_for(s1, [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", home_region_id="reg_level1_fireorb"))]))
    assert set(blocking(bad)) == {"ENGINE_PATCH_OP_UNSUPPORTED", "ENGINE_NPC_PREFAB_UNSUPPORTED"}


def test_runtime_adjustment_rejected_without_engine_patch_applier():
    ctx = real_context()
    r = validate_update(ctx, bundle_for(ctx["world_snapshot"], adjustments=[adj("a1", "world_flags.new_flag", True)]))
    assert "ENGINE_RUNTIME_ADJUSTMENT_UNSUPPORTED" in blocking(r)


@pytest.mark.parametrize("patch,expected", [
    (lambda: npc_patch("npc_x", archetype_prefab="npc_unknown_sprite"), "ENGINE_NPC_PREFAB_UNSUPPORTED"),
])
def test_unsupported_prefab(ctx, s1, patch, expected):
    assert expected in blocking(run(ctx, bundle_for(s1, [op("o", "create", "npcs", "npc_x", patch())])))


def test_unsupported_condition_and_effect(ctx, s1):
    caps = copy.deepcopy(ctx["engine_capabilities"])
    caps["allowed_condition_predicates"] = [p for p in caps["allowed_condition_predicates"] if p != "player_gold_gte"]
    caps["allowed_effect_ops"] = [e for e in caps["allowed_effect_ops"] if e != "modify_gold"]
    findings = check_candidate_capabilities(s1, EngineCapabilities.model_validate(caps))
    kinds = {f.subtype for f in findings}
    assert kinds == {"ENGINE_CONDITION_PREDICATE_UNSUPPORTED", "ENGINE_EFFECT_OP_UNSUPPORTED"}


def test_unsupported_patch_op(ctx, s1):
    caps = EngineCapabilities.model_validate({**ctx["engine_capabilities"], "allowed_patch_ops": ["update"]})
    b = ContentUpdateBundle.model_validate(bundle_for(s1, [op("o", "remove", "items", "item_copper_ore"), op("n", "noop", "items", "item_iron_blade")]))
    assert [f.subtype for f in check_bundle_capabilities(b, caps)] == ["ENGINE_PATCH_OP_UNSUPPORTED"]


def test_synthetic_capabilities_must_be_labelled():
    ctx = real_context()
    caps = EngineCapabilities.model_validate({**ctx["engine_capabilities"], "allowed_patch_ops": ["create"]})
    with pytest.raises(ValueError):
        validate_update(ctx, bundle_for(ctx["world_snapshot"]), capabilities=caps)
    r = validate_update(ctx, bundle_for(ctx["world_snapshot"]), capabilities=caps, capability_profile=SYNTHETIC_TEST_CAPABILITIES)
    assert r.capability_profile == SYNTHETIC_TEST_CAPABILITIES


def test_no_capability_is_filled_in_by_default():
    ctx = real_context()
    r = validate_update(ctx, bundle_for(ctx["world_snapshot"], [op("o", "update", "regions", "reg_level1_fireorb", {"description": "x"})]))
    assert "ENGINE_PATCH_OP_UNSUPPORTED" in blocking(r)
    assert ctx["engine_capabilities"]["allowed_patch_ops"] == []


# --------------------------------------------------------------------------- world-state integrity
def _cand(s1):
    return copy.deepcopy(s1)


def subtypes_of(findings):
    return sorted(f.subtype for f in findings)


def test_history_direct_edit_and_parent_overwrite(s1):
    c = _cand(s1)
    c["world_history"]["recent_events"][0]["summary"] = "rewritten"
    assert subtypes_of(check_state_integrity(s1, c)) == ["IMMUTABLE_HISTORY_VIOLATION"]
    c = _cand(s1)
    c["world_history"] = {"compressed_summary": "", "recent_events": [], "immutable_history_ids": []}
    assert subtypes_of(check_state_integrity(s1, c)) == ["IMMUTABLE_HISTORY_VIOLATION"]


@pytest.mark.parametrize("key,value", [("hp", 1), ("gold", 999), ("inventory", {}), ("current_region_id", "reg_sunken_crypt")])
def test_player_committed_outcomes_protected(s1, key, value):
    c = _cand(s1)
    c["runtime_state"]["player_state"][key] = value
    f = check_state_integrity(s1, c)
    assert subtypes_of(f) == ["PLAYER_OUTCOME_OVERRIDE"]
    assert f[0].field_path == f"runtime_state.player_state.{key}"


def test_protected_paths_also_enforced_by_patch_processor(ctx, s1):
    r = run(ctx, bundle_for(s1, adjustments=[adj("a1", "player_state.hp", 100)]))
    assert "PROTECTED_PATH_WRITE" in blocking(r)


def _dead_world(ctx):
    w = copy.deepcopy(ctx)
    rt = w["world_snapshot"]["runtime_state"]
    rt["npc_runtime"]["npc_bandit_kestrel"]["alive"] = False
    rt["encounter_runtime"]["enc_ruins_bandits"]["defeated"] = True
    rt["quest_runtime"]["quest_forge_ore"] = {"state": "completed", "completed_objectives": ["obj_collect_ore"]}
    return rehash(w)


def test_dead_npc_and_defeated_encounter_cannot_be_reversed(ctx):
    w = _dead_world(ctx)
    s1 = w["world_snapshot"]
    r = run(w, bundle_for(s1, adjustments=[adj("a1", "npc_runtime.npc_bandit_kestrel.alive", True),
                                           adj("a2", "encounter_runtime.enc_ruins_bandits.defeated", False)]))
    assert {"DEAD_NPC_REVIVAL", "DEFEATED_ENCOUNTER_REVERSAL"} <= set(blocking(r))
    traces = {t.field_path: c for t, c in zip(r.conflict_traces, r.validation_report.conflicts)}
    assert traces["runtime_state.npc_runtime.npc_bandit_kestrel.alive"].involved_adjustments == ["a1"]


def test_mi002_revival_via_parent_object_or_recreate_is_blocked(ctx):
    w = _dead_world(ctx)
    s1 = w["world_snapshot"]
    revived = dict(s1["runtime_state"]["npc_runtime"]["npc_bandit_kestrel"], alive=True)
    assert "DEAD_NPC_REVIVAL" in blocking(run(w, bundle_for(s1, adjustments=[adj("a1", "npc_runtime.npc_bandit_kestrel", revived)])))
    recreate = run(w, bundle_for(s1, [op("o1", "remove", "npcs", "npc_bandit_kestrel", None),
                                      op("o2", "create", "npcs", "npc_bandit_kestrel", npc_patch("npc_bandit_kestrel", archetype_prefab="npc_guard_sprite"))]))
    assert recreate.overall_valid is False


def test_quest_outcome_and_objectives_cannot_be_reversed(ctx):
    w = _dead_world(ctx)
    s1 = w["world_snapshot"]
    r = run(w, bundle_for(s1, adjustments=[adj("a1", "quest_runtime.quest_forge_ore", {"state": "in_progress", "completed_objectives": []})]))
    assert {"QUEST_OUTCOME_REVERSAL", "COMPLETED_OBJECTIVE_REVERSAL"} <= set(blocking(r))


def test_completed_quest_definition_is_immutable(ctx):
    w = _dead_world(ctx)
    r = run(w, bundle_for(w["world_snapshot"], [op("o", "update", "quests", "quest_forge_ore", {"description": "rewritten"})]))
    assert "IMMUTABLE_ENTITY_MODIFIED" in blocking(r)


def test_history_referenced_entity_is_immutable_but_may_be_referenced(ctx):
    w = copy.deepcopy(ctx)
    w["world_snapshot"]["world_history"]["immutable_history_ids"] = ["npc_scout_maren"]
    rehash(w)
    s1 = w["world_snapshot"]
    assert "IMMUTABLE_ENTITY_MODIFIED" in blocking(run(w, bundle_for(s1, [op("o", "update", "npcs", "npc_scout_maren", {"personality": "x"})])))
    ok = run(w, bundle_for(s1, [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite",
                                                                            relationships={"npc_scout_maren": {"type": "ally", "affinity": 5}}))]))
    assert ok.overall_valid is True, blocking(ok)


def test_mi001_immutable_history_entity_via_create_and_runtime_adjustment(ctx):
    w = copy.deepcopy(ctx)
    w["world_snapshot"]["world_history"]["immutable_history_ids"] = ["npc_scout_maren", "npc_ghost"]
    w["world_snapshot"]["world_history"]["recent_events"][1]["immutable_entity_refs"] = ["enc_ruins_bandits"]
    rehash(w)
    s1 = w["world_snapshot"]
    existing = run(w, bundle_for(s1, [op("o", "create", "npcs", "npc_scout_maren", npc_patch("npc_scout_maren", archetype_prefab="npc_guard_sprite"))]))
    assert existing.overall_valid is False and "CREATE_ALREADY_EXISTS" in blocking(existing)
    recreated = run(w, bundle_for(s1, [op("o", "create", "npcs", "npc_ghost", npc_patch("npc_ghost", archetype_prefab="npc_guard_sprite"))]))
    assert "IMMUTABLE_ENTITY_MODIFIED" in blocking(recreated)
    rt = run(w, bundle_for(s1, adjustments=[adj("a1", "npc_runtime.npc_scout_maren.alive", False),
                                            adj("a2", "encounter_runtime.enc_ruins_bandits.defeated", True)]))
    assert rt.overall_valid is False
    traces = {t.field_path: c for t, c in zip(rt.conflict_traces, rt.validation_report.conflicts)}
    assert traces["runtime_state.npc_runtime.npc_scout_maren"].subtype == "IMMUTABLE_ENTITY_RUNTIME_MODIFIED"
    assert traces["runtime_state.npc_runtime.npc_scout_maren"].involved_adjustments == ["a1"]
    assert traces["runtime_state.encounter_runtime.enc_ruins_bandits"].subtype == "IMMUTABLE_ENTITY_RUNTIME_MODIFIED"
    other = run(w, bundle_for(s1, adjustments=[adj("a1", "npc_runtime.npc_smith_talia.alive", False)]))
    assert "IMMUTABLE_ENTITY_RUNTIME_MODIFIED" not in blocking(other)


def test_world_flag_rules(ctx, s1):
    assert run(ctx, bundle_for(s1, adjustments=[adj("a1", "world_flags.brand_new", True)])).overall_valid is True
    assert "COMMITTED_WORLD_FLAG_OVERRIDE" in blocking(run(ctx, bundle_for(s1, adjustments=[adj("a1", "world_flags.rowan_briefed", False)])))


def test_legal_new_entity_generation(ctx, s1):
    r = run(ctx, bundle_for(s1, [op("o", "create", "items", "item_new_key", {
        "id": "item_new_key", "name": "Brass Key", "item_type": "key", "archetype_prefab": "item_key_gold",
        "description": "Opens something.", "value_gold": 0, "stackable": False, "effects": []})]))
    assert r.overall_valid is True, blocking(r)


def test_failed_candidate_does_not_pollute_s1(ctx, s1):
    before = copy.deepcopy(s1)
    run(ctx, bundle_for(s1, adjustments=[adj("a1", "world_flags.rowan_briefed", False)]))
    assert s1 == before


def test_history_beyond_compression_window_is_protected(ctx):
    """History is compressed to a summary string plus a bounded recent_events list; >64 events stay protected verbatim."""
    w = copy.deepcopy(ctx)
    events = w["world_snapshot"]["world_history"]["recent_events"]
    template = events[-1]
    for i in range(3, 71):
        e = copy.deepcopy(template)
        e.update(event_seq=i, summary=f"synthetic event {i}")
        events.append(e)
    rehash(w)
    s1 = w["world_snapshot"]
    assert len(s1["world_history"]["recent_events"]) > 64
    c = copy.deepcopy(s1)
    c["world_history"]["recent_events"][5]["summary"] = "tampered"
    assert subtypes_of(check_state_integrity(s1, c)) == ["IMMUTABLE_HISTORY_VIOLATION"]
    assert run(w, bundle_for(s1)).overall_valid is True
