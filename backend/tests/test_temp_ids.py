"""Two-phase `$tmp_*` resolution tests (AT-PAT-001 / AT-DEP-001 content-cycle part)."""
from __future__ import annotations

import copy

import pytest

from app.contracts import ContentUpdateBundle
from app.services.patch_processor import PatchStatus, process_bundle
from app.services.temp_ids import resolve_temp_ids

from .conftest import adj, bundle_for, exit_to, npc_patch, op, region_patch


def cd(result):
    return result.candidate_world.model_dump(mode="json", exclude_unset=True)["content_definitions"]


def test_single_temp_id(s1_raw):
    r = process_bundle(s1_raw, bundle_for(s1_raw, [op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave"))]))
    assert r.ok
    assert r.temp_id_map == {"$tmp_cave": "region_gen_cave"}
    assert cd(r)["regions"]["region_gen_cave"]["id"] == "region_gen_cave"
    assert [(t.temp_id, t.stable_id, t.domain, t.op_id, t.source) for t in r.temp_id_registrations] == [
        ("$tmp_cave", "region_gen_cave", "regions", "op_1", "generated")
    ]


def test_bundle_temp_id_map_is_honoured(s1_raw):
    b = bundle_for(s1_raw, [op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave"))], temp_id_map={"$tmp_cave": "reg_cave"})
    r = process_bundle(s1_raw, b)
    assert r.ok and "reg_cave" in cd(r)["regions"]
    assert r.temp_id_registrations[0].source == "bundle_temp_id_map"


def test_multiple_cross_domain_and_forward_references(s1_raw):
    """The NPC (op_1) references a region and dialogue that are created later (forward refs across domains)."""
    ops = [
        op("op_1", "create", "npcs", "$tmp_hermit",
           npc_patch("$tmp_hermit", home_region_id="$tmp_cave", active_dialogue_id="$tmp_hermit_talk", inventory_stock=["$tmp_lamp"]),
           agent_id="agent_npc_narrative"),
        op("op_2", "create", "dialogues", "$tmp_hermit_talk", {
            "id": "$tmp_hermit_talk",
            "speaker_npc_id": "$tmp_hermit",
            "entry_node": "start",
            "nodes": {"start": {"text": "Who goes there?", "choices": [
                {"id": "c1", "text": "Give lamp", "condition": {"predicate": "has_item", "item_id": "$tmp_lamp"},
                 "effects": [{"op": "modify_npc_affinity", "npc_id": "$tmp_hermit", "delta": 5}], "next_node": None}]}},
        }, agent_id="agent_npc_narrative"),
        op("op_3", "create", "items", "$tmp_lamp", {
            "id": "$tmp_lamp", "name": "Lamp", "item_type": "quest_item", "archetype_prefab": "item_generic",
            "description": "A brass lamp.", "value_gold": 3,
        }),
        op("op_4", "create", "regions", "$tmp_cave", region_patch("$tmp_cave", exits={"out": exit_to("reg_hub_oakwatch")})),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops))
    assert r.ok, r.errors
    defs = cd(r)
    hermit = defs["npcs"]["npc_gen_hermit"]
    assert hermit["home_region_id"] == "region_gen_cave"
    assert hermit["active_dialogue_id"] == "dialogue_gen_hermit_talk"
    assert hermit["inventory_stock"] == ["item_gen_lamp"]
    choice = defs["dialogues"]["dialogue_gen_hermit_talk"]["nodes"]["start"]["choices"][0]
    assert choice["condition"]["item_id"] == "item_gen_lamp"
    assert choice["effects"][0]["npc_id"] == "npc_gen_hermit"
    assert len(r.temp_id_registrations) == 4


def test_legal_cycle_between_two_npcs(s1_raw):
    ops = [
        op("op_a", "create", "npcs", "$tmp_npc_a", npc_patch("$tmp_npc_a", relationships={"$tmp_npc_b": {"type": "ally", "affinity": 40}})),
        op("op_b", "create", "npcs", "$tmp_npc_b", npc_patch("$tmp_npc_b", relationships={"$tmp_npc_a": {"type": "rival", "affinity": -10}})),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops))
    assert r.ok, r.errors
    npcs = cd(r)["npcs"]
    assert list(npcs["npc_gen_npc_a"]["relationships"]) == ["npc_gen_npc_b"]
    assert list(npcs["npc_gen_npc_b"]["relationships"]) == ["npc_gen_npc_a"]


def test_legal_cycle_between_two_regions(s1_raw):
    ops = [
        op("op_a", "create", "regions", "$tmp_reg_a", region_patch("$tmp_reg_a", exits={"to_b": exit_to("$tmp_reg_b")})),
        op("op_b", "create", "regions", "$tmp_reg_b", region_patch("$tmp_reg_b", exits={"to_a": exit_to("$tmp_reg_a")})),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops))
    assert r.ok
    regions = cd(r)["regions"]
    assert regions["region_gen_reg_a"]["exits"]["to_b"]["target_region_id"] == "region_gen_reg_b"
    assert regions["region_gen_reg_b"]["exits"]["to_a"]["target_region_id"] == "region_gen_reg_a"


def test_duplicate_temp_id_definition(s1_raw):
    same_domain = [
        op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave")),
        op("op_2", "create", "regions", "$tmp_cave", region_patch("$tmp_cave")),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, same_domain))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["DUPLICATE_CREATE"]
    cross_domain = [
        op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave")),
        op("op_2", "create", "npcs", "$tmp_cave", npc_patch("$tmp_cave")),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, cross_domain))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert "DUPLICATE_TEMP_ID" in r.error_codes()


def test_unresolved_temp_id(s1_raw):
    r = process_bundle(s1_raw, bundle_for(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"home_region_id": "$tmp_nowhere"})]))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["UNRESOLVED_TEMP_ID"]
    assert r.errors[0].op_id == "op_1"


def test_collision_with_existing_permanent_id(s1_raw):
    b = bundle_for(s1_raw, [op("op_1", "create", "regions", "$tmp_xx", region_patch("$tmp_xx"))], temp_id_map={"$tmp_xx": "reg_hub_oakwatch"})
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR and "TEMP_ID_COLLIDES_WITH_EXISTING" in r.error_codes()


def test_two_temp_ids_mapping_to_same_stable_id(s1_raw):
    ops = [
        op("op_1", "create", "regions", "$tmp_xx", region_patch("$tmp_xx")),
        op("op_2", "create", "regions", "$tmp_yy", region_patch("$tmp_yy")),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops, temp_id_map={"$tmp_xx": "reg_same", "$tmp_yy": "reg_same"}))
    assert "DUPLICATE_STABLE_ID" in r.error_codes()
    r = process_bundle(s1_raw, bundle_for(s1_raw, [
        op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave")),
        op("op_2", "create", "regions", "region_gen_cave", region_patch("region_gen_cave")),
    ]))
    assert "DUPLICATE_STABLE_ID" in r.error_codes()


def test_malformed_temp_id_rejected(s1_raw):
    r = process_bundle(s1_raw, bundle_for(s1_raw, [op("op_1", "create", "regions", "$tmp_BAD", region_patch("$tmp_BAD"))]))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR and "INVALID_TEMP_ID" in r.error_codes()


def test_undeclared_temp_id_mapping_rejected(s1_raw):
    """A temp_id_map entry with no create would alias or dangle; it is never silently applied."""
    ops = [op("op_1", "update", "npcs", "npc_smith_talia", {"home_region_id": "$tmp_ghost"})]
    for stable in ("reg_hub_oakwatch", "reg_nowhere"):
        r = process_bundle(s1_raw, bundle_for(s1_raw, ops, temp_id_map={"$tmp_ghost": stable}))
        assert r.status == PatchStatus.REJECTED_PATCH_ERROR
        assert r.error_codes() == ["TEMP_ID_MAPPING_WITHOUT_CREATE", "UNRESOLVED_TEMP_ID"]
        assert r.errors[0].path == "temp_id_map.$tmp_ghost"
    unused = [op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave"))]
    r = process_bundle(s1_raw, bundle_for(s1_raw, unused, temp_id_map={"$tmp_cave": "reg_cave", "$tmp_unused": "reg_unused"}))
    assert r.error_codes() == ["TEMP_ID_MAPPING_WITHOUT_CREATE"]


def test_two_temp_ids_mapping_to_same_stable_id_across_domains(s1_raw):
    ops = [
        op("op_1", "create", "regions", "$tmp_xx", region_patch("$tmp_xx")),
        op("op_2", "create", "npcs", "$tmp_yy", npc_patch("$tmp_yy")),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops, temp_id_map={"$tmp_xx": "shared_id", "$tmp_yy": "shared_id"}))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["DUPLICATE_STABLE_ID"]


def test_mapping_collides_with_existing_entity_in_another_domain(s1_raw):
    b = bundle_for(s1_raw, [op("op_1", "create", "npcs", "$tmp_xx", npc_patch("$tmp_xx"))], temp_id_map={"$tmp_xx": "reg_hub_oakwatch"})
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["TEMP_ID_COLLIDES_WITH_EXISTING"]
    assert "regions" in r.errors[0].message


@pytest.mark.parametrize(
    "temp_id_map,code",
    [
        ({"$tmp_X": "reg_cave"}, "INVALID_TEMP_ID"),
        ({"tmp_cave": "reg_cave"}, "INVALID_TEMP_ID"),
        ({"$tmp_cave": "$tmp_other"}, "INVALID_TEMP_ID_MAPPING"),
        ({"$tmp_cave": ""}, "INVALID_TEMP_ID_MAPPING"),
        ({"$tmp_cave": "reg.cave"}, "INVALID_TEMP_ID_MAPPING"),
        ({"$tmp_cave": "Reg Cave"}, "INVALID_TEMP_ID_MAPPING"),
    ],
    ids=["upper_case_key", "missing_prefix_key", "temp_value", "empty_value", "dot_value", "space_value"],
)
def test_illegal_mapping_format_rejected(s1_raw, temp_id_map, code):
    ops = [op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave"))]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops, temp_id_map=temp_id_map))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert code in r.error_codes()
    assert r.candidate_world is None


@pytest.mark.parametrize(
    "operations,adjustments",
    [
        ([op("op_1", "create", "items", "$tmp_lamp", {"id": "$tmp_lamp", "name": "Lamp", "item_type": "quest_item",
                                                      "archetype_prefab": "item_generic", "description": "A lamp.", "value_gold": 3}),
          op("op_2", "update", "npcs", "npc_smith_talia", {"home_region_id": "$tmp_lamp"})], []),
        ([op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave")),
          op("op_2", "update", "npcs", "$tmp_cave", {"role": "hermit"})], []),
        ([op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave"))],
         [adj("adj_1", "npc_runtime.$tmp_cave", {"region_id": "reg_hub_oakwatch", "position": {"x": 1, "y": 1}})]),
    ],
    ids=["item_in_region_field", "region_as_npc_target", "region_as_npc_runtime_key"],
)
def test_domain_incompatible_temp_reference_rejected(s1_raw, operations, adjustments):
    r = process_bundle(s1_raw, bundle_for(s1_raw, operations, adjustments))
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["TEMP_ID_DOMAIN_MISMATCH"]


def test_dialogue_and_reason_text_mentioning_temp_ids_is_not_rewritten(s1_raw):
    text = "Ask about $tmp_cave near the old well"
    ops = [
        op("op_1", "create", "regions", "$tmp_cave", region_patch("$tmp_cave", description="$tmp_cave")),
        op("op_2", "create", "dialogues", "$tmp_talk", {
            "id": "$tmp_talk", "speaker_npc_id": "npc_smith_talia", "entry_node": "start",
            "nodes": {"start": {"text": text, "choices": []}},
        }),
    ]
    ops[0]["reason"] = "create $tmp_cave"
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops))
    assert r.ok, r.errors
    defs = cd(r)
    assert defs["regions"]["region_gen_cave"]["description"] == "$tmp_cave"
    assert defs["dialogues"]["dialogue_gen_talk"]["nodes"]["start"]["text"] == text
    assert r.resolved_bundle.operations[0].reason == "create $tmp_cave"
    assert [(w.code, w.path) for w in r.warnings] == [("TEMP_ID_IN_NON_ID_FIELD", "patch.description")]


def test_narrative_text_is_not_rewritten(s1_raw):
    ops = [
        op("op_1", "create", "npcs", "$tmp_bard", npc_patch("$tmp_bard", personality="$tmp_bard", goals=["Sing about $tmp_bard"])),
    ]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops))
    assert r.ok
    bard = cd(r)["npcs"]["npc_gen_bard"]
    assert bard["personality"] == "$tmp_bard"
    assert bard["goals"] == ["Sing about $tmp_bard"]
    assert [w.code for w in r.warnings] == ["TEMP_ID_IN_NON_ID_FIELD"]
    assert r.warnings[0].path == "patch.personality"


def test_runtime_adjustment_path_and_value_ids_resolved(s1_raw):
    ops = [op("op_1", "create", "npcs", "$tmp_guard", npc_patch("$tmp_guard"))]
    adjs = [adj("adj_1", "npc_runtime.$tmp_guard", {"region_id": "reg_hub_oakwatch", "position": {"x": 1, "y": 1}})]
    r = process_bundle(s1_raw, bundle_for(s1_raw, ops, adjs))
    assert r.ok, r.errors
    assert "npc_gen_guard" in r.candidate_world.runtime_state.npc_runtime
    assert r.resolved_bundle.runtime_adjustments[0].path == "npc_runtime.npc_gen_guard"


def test_resolution_is_deterministic_and_input_unchanged(s1_raw):
    raw = bundle_for(s1_raw, [
        op("op_a", "create", "regions", "$tmp_reg_a", region_patch("$tmp_reg_a", exits={"to_b": exit_to("$tmp_reg_b")})),
        op("op_b", "create", "regions", "$tmp_reg_b", region_patch("$tmp_reg_b", exits={"to_a": exit_to("$tmp_reg_a")})),
    ])
    bundle = ContentUpdateBundle.model_validate(raw)
    before = copy.deepcopy(bundle.model_dump(mode="json"))
    r1, r2 = resolve_temp_ids(bundle), resolve_temp_ids(bundle)
    assert r1.temp_id_map == r2.temp_id_map
    assert r1.resolved_bundle.model_dump(mode="json") == r2.resolved_bundle.model_dump(mode="json")
    assert bundle.model_dump(mode="json") == before
    assert bundle.operations[0].target_id == "$tmp_reg_a"
    p1 = process_bundle(s1_raw, raw)
    p2 = process_bundle(s1_raw, raw)
    assert p1.candidate_state_hash == p2.candidate_state_hash
