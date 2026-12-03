"""PatchProcessor tests (AT-PAT-001): operation semantics, CAS, isolation, write conflicts and the U-01 candidate boundary."""
from __future__ import annotations

import copy

import pytest

from app.contracts import ContentUpdateBundle, StateStage, WorldSnapshot
from app.core.hashing import compute_world_state_hash, verify_world_state_hash
from app.services.patch_processor import PatchStatus, process_bundle
from app.services.patch_semantics import DELETE_SENTINEL, recursive_merge
from app.services.temp_ids import resolve_temp_ids

from .conftest import adj, bundle_for, exit_to, load_fixture, npc_patch, op, region_patch


def run(s1_raw, operations=(), adjustments=(), **kw):
    return process_bundle(s1_raw, bundle_for(s1_raw, operations, adjustments), **kw)


def entity(result, domain, eid):
    return result.candidate_world.model_dump(mode="json", exclude_unset=True)["content_definitions"][domain].get(eid)


# --- migrated from Task 3.10 tests/test_patch_semantics.py ---

def test_recursive_merge_array_replace_and_delete_sentinel():
    base = {"a": {"x": 1, "y": 2}, "tags": ["old1", "old2"], "opt": "keep"}
    patch = {"a": {"y": 20, "z": 30}, "tags": ["new1"], "opt": DELETE_SENTINEL}
    merged = recursive_merge(base, patch)
    assert merged["a"] == {"x": 1, "y": 20, "z": 30}
    assert merged["tags"] == ["new1"]
    assert "opt" not in merged
    assert base == {"a": {"x": 1, "y": 2}, "tags": ["old1", "old2"], "opt": "keep"}


def test_two_phase_temp_id_supports_legal_object_cycle(s1_raw):
    b = ContentUpdateBundle.model_validate(bundle_for(s1_raw, [
        op("op_a", "create", "regions", "$tmp_reg_a", region_patch("$tmp_reg_a", exits={"to_b": exit_to("$tmp_reg_b")})),
        op("op_b", "create", "regions", "$tmp_reg_b", region_patch("$tmp_reg_b", exits={"to_a": exit_to("$tmp_reg_a")})),
    ]))
    res = resolve_temp_ids(b)
    assert res.errors == []
    ops = res.resolved_bundle.operations
    assert ops[0].patch["exits"]["to_b"]["target_region_id"] == res.temp_id_map["$tmp_reg_b"]
    assert ops[1].patch["exits"]["to_a"]["target_region_id"] == res.temp_id_map["$tmp_reg_a"]


def test_runtime_only_update_not_misclassified_as_noop(s1_raw):
    bundle = ContentUpdateBundle.model_validate(bundle_for(s1_raw, [], [adj("adj_1", "world_flags.storm_started", True)]))
    assert not bundle.is_effective_noop()
    r = process_bundle(s1_raw, bundle)
    assert r.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID
    assert r.candidate_world.runtime_state.world_flags["storm_started"] is True
    assert [c.path for c in r.changed_paths] == ["runtime_state.world_flags.storm_started"]


def test_candidate_projection_updates_state_stage_and_hash_without_mutating_s1(s1):
    s1_before = copy.deepcopy(s1.model_dump(mode="json"))
    bundle = ContentUpdateBundle.model_validate(load_fixture("repaired_content_update_bundle.json"))
    bundle_before = copy.deepcopy(bundle.model_dump(mode="json"))
    r = process_bundle(s1, bundle)
    assert r.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID
    assert r.candidate_world.state_stage == StateStage.CANDIDATE_UNCOMMITTED
    assert r.candidate_state_hash != s1.state_hash
    assert s1.model_dump(mode="json") == s1_before
    assert bundle.model_dump(mode="json") == bundle_before


# --- replay of the Task 3.10 end-to-end example ---

def test_replay_reproduces_reference_candidate_world(s1_raw):
    expected = load_fixture("expected_candidate_world.json")
    r = process_bundle(s1_raw, load_fixture("repaired_content_update_bundle.json"))
    assert r.ok
    assert r.candidate_state_hash == expected["state_hash"]
    assert r.candidate_world.model_dump(mode="json", exclude_unset=True) == expected
    assert verify_world_state_hash(r.candidate_world.model_dump(mode="json", exclude_unset=True))
    assert r.applied_operation_ids == ["op_001", "op_002", "op_003"]
    assert r.applied_adjustment_ids == ["adj_001"]


# --- operation verbs ---

def test_create(s1_raw):
    r = run(s1_raw, [op("op_1", "create", "regions", "reg_new", region_patch("reg_new"))])
    assert r.ok
    assert entity(r, "regions", "reg_new")["name"] == "Test Region"


def test_create_without_id_in_patch_sets_id(s1_raw):
    p = region_patch("reg_new")
    del p["id"]
    r = run(s1_raw, [op("op_1", "create", "regions", "reg_new", p)])
    assert r.ok and entity(r, "regions", "reg_new")["id"] == "reg_new"


def test_update_recursive_merge_and_array_replacement(s1_raw):
    r = run(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"goals": ["new goal"], "default_position": {"x": 5}})])
    assert r.ok
    talia = entity(r, "npcs", "npc_smith_talia")
    assert talia["goals"] == ["new goal"]
    assert talia["default_position"] == {"x": 5, "y": s1_raw["content_definitions"]["npcs"]["npc_smith_talia"]["default_position"]["y"]}
    assert talia["name"] == s1_raw["content_definitions"]["npcs"]["npc_smith_talia"]["name"]


def test_null_semantics_keep_explicit_null_and_delete_removes_key(s1_raw):
    r = run(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"active_dialogue_id": None, "goals": DELETE_SENTINEL})])
    assert r.ok
    talia = entity(r, "npcs", "npc_smith_talia")
    assert "active_dialogue_id" in talia and talia["active_dialogue_id"] is None
    assert "goals" not in talia
    assert r.candidate_world.content_definitions.npcs["npc_smith_talia"].goals == []


def test_deleting_required_field_is_rejected_by_candidate_validation(s1_raw):
    r = run(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"name": DELETE_SENTINEL})])
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID
    assert r.candidate_world is None


def test_deactivate(s1_raw):
    r = run(s1_raw, [op("op_1", "deactivate", "encounters", "enc_forest_slimes")])
    assert r.ok and entity(r, "encounters", "enc_forest_slimes")["status"] == "inactive"


def test_remove(s1_raw):
    r = run(s1_raw, [op("op_1", "remove", "items", "item_copper_ore")])
    assert r.ok and entity(r, "items", "item_copper_ore") is None
    assert any(c.path.startswith("content_definitions.items.item_copper_ore") for c in r.changed_paths)


def test_declared_noop_bundle(s1_raw):
    r = run(s1_raw, [op("op_1", "noop", "regions", "reg_hub_oakwatch")])
    assert r.status == PatchStatus.NO_UPDATE_DECLARED
    assert r.candidate_world is None and r.candidate_state_hash is None
    assert run(s1_raw).status == PatchStatus.NO_UPDATE_DECLARED


def test_operations_without_effective_change(s1_raw):
    current = s1_raw["content_definitions"]["npcs"]["npc_smith_talia"]["name"]
    r = run(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"name": current})])
    assert r.status == PatchStatus.NO_EFFECTIVE_CHANGE
    assert r.candidate_world is None
    assert r.applied_operation_ids == ["op_1"]


@pytest.mark.parametrize(
    "verb,code",
    [("update", "UPDATE_TARGET_MISSING"), ("deactivate", "DEACTIVATE_TARGET_MISSING"), ("remove", "REMOVE_TARGET_MISSING")],
)
def test_missing_target(s1_raw, verb, code):
    patch = {"name": "x"} if verb == "update" else {}
    r = run(s1_raw, [op("op_1", verb, "npcs", "npc_does_not_exist", patch)])
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == [code]
    assert r.candidate_world is None


def test_create_existing_id_rejected(s1_raw):
    r = run(s1_raw, [op("op_1", "create", "regions", "reg_hub_oakwatch", region_patch("reg_hub_oakwatch"))])
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR and r.error_codes() == ["CREATE_ALREADY_EXISTS"]


def test_duplicate_create_and_duplicate_op_id_rejected(s1_raw):
    r = run(s1_raw, [
        op("op_1", "create", "regions", "reg_new", region_patch("reg_new")),
        op("op_2", "create", "regions", "reg_new", region_patch("reg_new")),
    ])
    assert "DUPLICATE_CREATE" in r.error_codes()
    r = run(s1_raw, [
        op("op_1", "update", "npcs", "npc_smith_talia", {"role": "a"}),
        op("op_1", "update", "npcs", "npc_scout_maren", {"role": "b"}),
    ])
    assert "DUPLICATE_OPERATION_ID" in r.error_codes()


def test_patch_id_mismatch_rejected(s1_raw):
    r = run(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"id": "npc_other"})])
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR and r.error_codes() == ["PATCH_ID_MISMATCH"]


def test_invalid_operation_rejected_as_invalid_input(s1_raw):
    b = bundle_for(s1_raw, [op("op_1", "explode", "npcs", "npc_smith_talia", {"role": "x"})])
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT
    assert r.error_codes() == ["INVALID_CONTENT_UPDATE_BUNDLE"]


# --- base snapshot checks ---

def test_stale_revision_rejected(s1_raw):
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.x", True)], base_world_version=s1_raw["world_version"] - 1)
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_STALE_WORLD
    assert r.error_codes() == ["STALE_WORLD_VERSION"]
    assert r.candidate_world is None


def test_hash_mismatch_rejected(s1_raw):
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.x", True)], base_state_hash="sha256:" + "0" * 64)
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_STALE_WORLD and r.error_codes() == ["BASE_HASH_MISMATCH"]


def test_tampered_s1_rejected(s1_raw):
    s1_raw["runtime_state"]["player_state"]["gold"] += 100
    r = run(s1_raw, [], [adj("adj_1", "world_flags.x", True)])
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT and r.error_codes() == ["S1_HASH_INVALID"]


def test_non_s1_base_and_wrong_contract_version_rejected(s1_raw):
    s0 = load_fixture("s0_world_snapshot.json")
    r = run(s0, [], [adj("adj_1", "world_flags.x", True)])
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT and "BASE_STAGE_INVALID" in r.error_codes()
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.x", True)], contract_version="1.1.0")
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT and r.error_codes() == ["CONTRACT_VERSION_UNSUPPORTED"]


def test_invalid_snapshot_input_rejected(s1_raw):
    s1_raw["unknown_property"] = True
    r = run(s1_raw, [], [adj("adj_1", "world_flags.x", True)])
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT and r.error_codes() == ["INVALID_WORLD_SNAPSHOT"]


# --- U-01: full WorldSnapshot validation at the output boundary ---

@pytest.mark.parametrize(
    "operation",
    [
        op("op_1", "update", "regions", "reg_hub_oakwatch", {"grid_size": {"width": -123}}),
        op("op_1", "update", "regions", "reg_hub_oakwatch", {"unknown_property": True}),
        op("op_1", "create", "regions", "reg_bad", npc_patch("reg_bad")),
        op("op_1", "create", "regions", "reg_bad", {k: v for k, v in region_patch("reg_bad").items() if k != "grid_size"}),
        op("op_1", "update", "regions", "reg_hub_oakwatch", {"region_type": "space_station"}),
        op("op_1", "update", "regions", "reg_hub_oakwatch", {"status": "exploded"}),
    ],
    ids=["width_negative", "unknown_property", "wrong_entity_type", "missing_required", "bad_region_type", "bad_status_enum"],
)
def test_structurally_invalid_candidate_is_not_success(s1_raw, operation):
    s1_before = copy.deepcopy(s1_raw)
    r = run(s1_raw, [operation])
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID
    assert not r.ok
    assert r.candidate_world is None and r.candidate_state_hash is None
    assert r.error_codes() and set(r.error_codes()) == {"CANDIDATE_SCHEMA_INVALID"}
    assert all(e.path and e.path.startswith("content_definitions.regions") for e in r.errors)
    assert s1_raw == s1_before


def test_normalisation_change_fails_closed(s1_raw):
    r = run(s1_raw, [op("op_1", "update", "npcs", "npc_smith_talia", {"role": "  padded  "})])
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID
    assert r.error_codes() == ["CANDIDATE_NORMALIZATION_CHANGED"]
    r = run(s1_raw, [op("op_1", "update", "regions", "reg_hub_oakwatch", {"grid_size": {"width": "30"}})])
    assert r.error_codes() == ["CANDIDATE_NORMALIZATION_CHANGED"]


# --- write conflicts (no silent last-write-wins) ---

def test_same_path_different_values_conflict(s1_raw):
    r = run(s1_raw, [
        op("op_1", "update", "npcs", "npc_smith_talia", {"role": "smith"}),
        op("op_2", "update", "npcs", "npc_smith_talia", {"role": "spy"}, task_id="t_2"),
    ])
    assert r.status == PatchStatus.REJECTED_WRITE_CONFLICT
    assert r.errors[0].details["writers"] == ["op_1", "op_2"]
    assert r.candidate_world is None


def test_same_path_same_value_is_idempotent(s1_raw):
    r = run(s1_raw, [
        op("op_1", "update", "npcs", "npc_smith_talia", {"role": "spy"}),
        op("op_2", "update", "npcs", "npc_smith_talia", {"role": "spy"}),
    ])
    assert r.ok and entity(r, "npcs", "npc_smith_talia")["role"] == "spy"


def test_parent_child_overlap_conflict_in_content(s1_raw):
    r = run(s1_raw, [
        op("op_1", "update", "npcs", "npc_smith_talia", {"default_position": {"x": 3}}),
        op("op_2", "deactivate", "npcs", "npc_smith_talia"),
        op("op_3", "remove", "npcs", "npc_smith_talia"),
    ])
    assert r.status == PatchStatus.REJECTED_WRITE_CONFLICT
    pairs = {tuple(sorted(e.details["writers"])) for e in r.errors}
    assert ("op_1", "op_3") in pairs and ("op_2", "op_3") in pairs


def test_deactivate_and_update_status_active_conflict(s1_raw):
    r = run(s1_raw, [
        op("op_1", "deactivate", "npcs", "npc_smith_talia"),
        op("op_2", "update", "npcs", "npc_smith_talia", {"status": "active"}),
    ])
    assert r.status == PatchStatus.REJECTED_WRITE_CONFLICT


def test_create_then_update_new_entity_with_disjoint_fields(s1_raw):
    r = run(s1_raw, [
        op("op_1", "create", "npcs", "$tmp_guard", npc_patch("$tmp_guard")),
        op("op_2", "update", "npcs", "$tmp_guard", {"goals": ["patrol"]}),
    ])
    assert r.ok
    assert entity(r, "npcs", "npc_gen_guard")["goals"] == ["patrol"]


def test_content_and_runtime_writes_never_overlap(s1_raw):
    r = run(
        s1_raw,
        [op("op_1", "update", "npcs", "npc_smith_talia", {"role": "spy"})],
        [adj("adj_1", "npc_runtime.npc_smith_talia.affinity_to_player", 5)],
    )
    assert r.ok


# --- isolation on success and failure ---

@pytest.mark.parametrize("bad", [False, True])
def test_inputs_never_mutated(s1_raw, s1, bad):
    bundle_raw = load_fixture("repaired_content_update_bundle.json")
    if bad:
        bundle_raw["operations"][0]["target_id"] = "enc_missing"
    bundle = ContentUpdateBundle.model_validate(bundle_raw)
    s1_dump, bundle_dump, raw_copy = s1.model_dump(mode="json"), bundle.model_dump(mode="json"), copy.deepcopy(s1_raw)
    r1 = process_bundle(s1, bundle)
    r2 = process_bundle(s1_raw, bundle_raw)
    assert r1.status == r2.status
    assert r1.ok is (not bad)
    assert s1.model_dump(mode="json") == s1_dump
    assert bundle.model_dump(mode="json") == bundle_dump
    assert s1_raw == raw_copy
    assert compute_world_state_hash(s1_raw) == s1_raw["state_hash"]
    if r1.ok:
        r1.candidate_world.runtime_state.world_flags["poke"] = 1
        assert "poke" not in s1.runtime_state.world_flags


def test_failure_after_partial_application_returns_no_candidate(s1_raw):
    r = run(s1_raw, [
        op("op_1", "update", "npcs", "npc_smith_talia", {"role": "spy"}),
        op("op_2", "update", "npcs", "npc_missing", {"role": "x"}),
    ])
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.candidate_world is None and r.candidate_state_hash is None and r.resolved_bundle is None
    assert s1_raw["content_definitions"]["npcs"]["npc_smith_talia"]["role"] != "spy"


def test_candidate_is_never_s2(s1_raw):
    r = run(s1_raw, [], [adj("adj_1", "world_flags.x", True)])
    assert r.candidate_world.state_stage == StateStage.CANDIDATE_UNCOMMITTED
    assert r.candidate_world.world_version == s1_raw["world_version"]
    assert isinstance(r.candidate_world, WorldSnapshot)
