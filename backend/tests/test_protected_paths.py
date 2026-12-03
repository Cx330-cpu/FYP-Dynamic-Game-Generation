"""Built-in (always-on) and caller-extended protected paths for operations and runtime adjustments."""
from __future__ import annotations

import copy

import pytest

from app.contracts import WorldSnapshot
from app.services.patch_processor import (
    STRUCTURALLY_UNWRITABLE_ROOTS,
    SYSTEM_PROTECTED_PATHS,
    PatchStatus,
    effective_protected_paths,
    process_bundle,
)
from app.services.patch_semantics import DELETE_SENTINEL

from .conftest import adj, bundle_for, load_fixture, op, region_patch

IMMUTABLE_PATHS = load_fixture("world_context.json")["engine_capabilities"]["immutable_paths"]


def run(s1_raw, adjustments=(), operations=(), **kw):
    return process_bundle(s1_raw, bundle_for(s1_raw, operations, adjustments), **kw)


def assert_protected(r, path=None):
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.candidate_world is None and r.candidate_state_hash is None
    assert set(r.error_codes()) == {"PROTECTED_PATH_WRITE"}
    if path is not None:
        assert {e.details["protected_path"] for e in r.errors} == {path}


def test_system_paths_are_the_runtime_entries_of_frozen_immutable_paths():
    assert set(SYSTEM_PROTECTED_PATHS) == {p for p in IMMUTABLE_PATHS if p.startswith("runtime_state.")}
    assert set(IMMUTABLE_PATHS) - set(SYSTEM_PROTECTED_PATHS) == {"world_history.recent_events"}


@pytest.mark.parametrize(
    "path,value,protected",
    [
        ("player_state.gold", 9999, "runtime_state.player_state.gold"),
        ("runtime_state.player_state.hp", 1, "runtime_state.player_state.hp"),
        ("player_state.inventory", {}, "runtime_state.player_state.inventory"),
        ("player_state.inventory.item_x", 1, "runtime_state.player_state.inventory"),
        ("player_state.gold", DELETE_SENTINEL, "runtime_state.player_state.gold"),
    ],
)
def test_default_call_without_protected_paths_blocks_player_outcome(s1_raw, path, value, protected):
    before = copy.deepcopy(s1_raw)
    r = run(s1_raw, [adj("adj_1", path, value)])
    assert_protected(r, protected)
    assert r.errors[0].details["system"] is True
    assert r.errors[0].adjustment_id == "adj_1"
    assert s1_raw == before


def test_empty_protected_paths_cannot_disable_system_protection(s1_raw):
    r = run(s1_raw, [adj("adj_1", "player_state.gold", 1)], protected_paths=[])
    assert_protected(r, "runtime_state.player_state.gold")


def test_parent_path_replacement_is_blocked_even_with_unchanged_child(s1_raw):
    player = copy.deepcopy(s1_raw["runtime_state"]["player_state"])
    r = run(s1_raw, [adj("adj_1", "player_state", player)])
    assert_protected(r)
    assert len(r.errors) == 1 and r.errors[0].details["protected_path"] in SYSTEM_PROTECTED_PATHS
    assert r.errors[0].path == "runtime_state.player_state"
    r = run(s1_raw, [adj("adj_1", "runtime_state.player_state", {**player, "max_hp": player["max_hp"] + 5})])
    assert_protected(r)


def test_unprotected_runtime_writes_still_pass_by_default(s1_raw):
    r = run(s1_raw, [
        adj("adj_1", "player_state.max_hp", s1_raw["runtime_state"]["player_state"]["max_hp"] + 5),
        adj("adj_2", "player_state.position", {"x": 2, "y": 3}),
        adj("adj_3", "world_flags.storm", True),
    ])
    assert r.ok, r.errors


def test_caller_paths_extend_system_protection(s1_raw):
    extra = ["runtime_state.world_flags.rowan_briefed"]
    r = run(s1_raw, [adj("adj_1", "world_flags.rowan_briefed", False)], protected_paths=extra)
    assert_protected(r, "runtime_state.world_flags.rowan_briefed")
    assert r.errors[0].details["system"] is False
    r = run(s1_raw, [adj("adj_1", "world_flags", {"rowan_briefed": True})], protected_paths=extra)
    assert_protected(r, "runtime_state.world_flags.rowan_briefed")
    r = run(s1_raw, [adj("adj_1", "player_state.gold", 1)], protected_paths=extra)
    assert_protected(r, "runtime_state.player_state.gold")
    assert effective_protected_paths(extra + list(SYSTEM_PROTECTED_PATHS)) == list(SYSTEM_PROTECTED_PATHS) + extra


@pytest.mark.parametrize(
    "operation",
    [
        op("op_1", "update", "npcs", "npc_smith_talia", {"role": "baker"}),
        op("op_1", "deactivate", "npcs", "npc_smith_talia"),
        op("op_1", "remove", "npcs", "npc_smith_talia"),
    ],
    ids=["update", "deactivate", "remove"],
)
def test_caller_protected_entity_blocks_content_operations(s1_raw, operation):
    r = run(s1_raw, operations=[operation], protected_paths=["content_definitions.npcs.npc_smith_talia"])
    assert_protected(r, "content_definitions.npcs.npc_smith_talia")
    assert r.errors[0].op_id == "op_1"


@pytest.mark.parametrize(
    "patch",
    [
        {"exits": {}},
        {"exits": DELETE_SENTINEL},
        {"exits": {"north_gate": {"target_region_id": "reg_hub_oakwatch"}}},
    ],
    ids=["empty_parent_dict", "delete_parent", "nested_child"],
)
def test_content_parent_and_child_overlap_with_protected_field(s1_raw, patch):
    protected = ["content_definitions.regions.reg_hub_oakwatch.exits"]
    r = run(s1_raw, operations=[op("op_1", "update", "regions", "reg_hub_oakwatch", patch)], protected_paths=protected)
    assert_protected(r, protected[0])
    r = run(s1_raw, operations=[op("op_1", "remove", "regions", "reg_hub_oakwatch")], protected_paths=protected)
    assert_protected(r, protected[0])
    r = run(s1_raw, operations=[op("op_1", "update", "regions", "reg_hub_oakwatch", {"name": "Oakwatch Keep"})], protected_paths=protected)
    assert r.ok, r.errors


def test_caller_protected_domain_blocks_create(s1_raw):
    r = run(s1_raw, operations=[op("op_1", "create", "regions", "reg_new", region_patch("reg_new"))],
            protected_paths=["content_definitions.regions"])
    assert_protected(r, "content_definitions.regions")


def test_structurally_unwritable_roots_are_exactly_the_non_state_fields():
    assert set(STRUCTURALLY_UNWRITABLE_ROOTS) == {
        "contract_version", "schema_version", "world_version", "state_stage", "state_hash", "meta", "world_history",
    }
    assert set(WorldSnapshot.model_fields) == set(STRUCTURALLY_UNWRITABLE_ROOTS) | {"content_definitions", "runtime_state"}


@pytest.mark.parametrize("root", sorted(STRUCTURALLY_UNWRITABLE_ROOTS))
def test_unwritable_roots_unreachable_by_runtime_adjustments(s1_raw, root):
    for path in (root, f"{root}.x", f"runtime_state.{root}", f"runtime_state.{root}.x"):
        r = run(s1_raw, [adj("adj_1", path, "x")])
        assert r.error_codes() == ["INVALID_RUNTIME_PATH"], path


@pytest.mark.parametrize("domain", ["world_history", "runtime_state", "meta", "state_hash"])
def test_unwritable_roots_unreachable_by_content_operations(s1_raw, domain):
    r = run(s1_raw, operations=[op("op_1", "update", domain, "x", {"a": 1})])
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT
    assert set(r.error_codes()) == {"INVALID_CONTENT_UPDATE_BUNDLE"}


@pytest.mark.parametrize(
    "bad",
    [["player_state.gold"], [""], ["runtime_state..gold"], [" runtime_state.player_state"], ["unknown_root.x"], "runtime_state.world_flags"],
    ids=["relative", "empty", "empty_segment", "whitespace", "unknown_root", "bare_string"],
)
def test_invalid_caller_protected_paths_fail_closed(s1_raw, bad):
    r = run(s1_raw, [adj("adj_1", "world_flags.storm", True)], protected_paths=bad)
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT
    assert set(r.error_codes()) == {"INVALID_PROTECTED_PATH"}
    assert r.candidate_world is None


def test_failure_fixture_rejected_by_default():
    s1 = load_fixture("failure_s1_world_snapshot.json")
    r = process_bundle(s1, load_fixture("failure_illegal_bundle.json"))
    assert_protected(r, "runtime_state.player_state.gold")


def test_golden_bundle_passes_with_default_protection(s1_raw):
    r = process_bundle(s1_raw, load_fixture("repaired_content_update_bundle.json"))
    assert r.ok, r.errors
    assert r.candidate_state_hash == load_fixture("expected_candidate_world.json")["state_hash"]
