"""Runtime adjustment tests: path guards, protected paths, write conflicts, runtime-only updates."""
from __future__ import annotations

import copy

import pytest

from app.services.patch_processor import PatchStatus, process_bundle
from app.services.patch_semantics import DELETE_SENTINEL

from .conftest import adj, bundle_for, load_fixture, op

IMMUTABLE_PATHS = load_fixture("world_context.json")["engine_capabilities"]["immutable_paths"]


def run(s1_raw, adjustments, operations=(), **kw):
    return process_bundle(s1_raw, bundle_for(s1_raw, operations, adjustments), **kw)


def test_valid_leaf_and_nested_paths(s1_raw):
    r = run(s1_raw, [
        adj("adj_1", "world_flags.storm", True),
        adj("adj_2", "npc_runtime.npc_scout_maren.affinity_to_player", 15),
        adj("adj_3", "faction_affinity.bandits", -5),
    ])
    assert r.ok
    rt = r.candidate_world.runtime_state
    assert rt.world_flags["storm"] is True
    assert rt.npc_runtime["npc_scout_maren"].affinity_to_player == 15
    assert rt.faction_affinity == {"bandits": -5}
    assert r.applied_adjustment_ids == ["adj_1", "adj_2", "adj_3"]


def test_runtime_state_prefix_is_accepted(s1_raw):
    r = run(s1_raw, [adj("adj_1", "runtime_state.world_flags.storm", True)])
    assert r.ok and r.candidate_world.runtime_state.world_flags["storm"] is True


def test_runtime_only_update_is_not_noop(s1_raw):
    r = run(s1_raw, [adj("adj_1", "world_flags.storm", True)])
    assert r.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID
    assert r.candidate_state_hash != s1_raw["state_hash"]


def test_runtime_write_of_existing_value_is_no_effective_change(s1_raw):
    current = s1_raw["runtime_state"]["player_state"]["max_hp"]
    r = run(s1_raw, [adj("adj_1", "player_state.max_hp", current)])
    assert r.status == PatchStatus.NO_EFFECTIVE_CHANGE


@pytest.mark.parametrize(
    "path",
    ["world_history.recent_events", "meta.world_id", "state_hash", "contract_version", "world_version", "unknown_root.x", "world_flags..x"],
)
def test_paths_outside_runtime_state_roots_rejected(s1_raw, path):
    r = run(s1_raw, [adj("adj_1", path, "x")])
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["INVALID_RUNTIME_PATH"]
    assert r.candidate_world is None


def test_missing_parent_path_rejected(s1_raw):
    r = run(s1_raw, [adj("adj_1", "npc_runtime.npc_ghost.alive", False)])
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR and r.error_codes() == ["RUNTIME_PATH_PARENT_MISSING"]


def test_array_or_scalar_traversal_rejected(s1_raw):
    r = run(s1_raw, [adj("adj_1", "player_state.max_hp.value", 3)])
    assert r.error_codes() == ["RUNTIME_PATH_NOT_TRAVERSABLE"]
    qid = next(iter(s1_raw["runtime_state"]["quest_runtime"]))
    r = run(s1_raw, [adj("adj_1", f"quest_runtime.{qid}.completed_objectives.0", "obj")])
    assert r.error_codes() == ["RUNTIME_PATH_NOT_TRAVERSABLE"]


def test_whole_array_replacement_via_parent_path(s1_raw):
    qid = next(iter(s1_raw["runtime_state"]["quest_runtime"]))
    r = run(s1_raw, [adj("adj_1", f"quest_runtime.{qid}.completed_objectives", ["a", "b"])])
    assert r.ok and r.candidate_world.runtime_state.quest_runtime[qid].completed_objectives == ["a", "b"]


@pytest.mark.parametrize(
    "path,value",
    [("player_state.max_hp", "lots"), ("player_state.max_hp", 0), ("npc_runtime.npc_scout_maren.alive", "maybe"), ("player_state.position", {"x": 1})],
)
def test_type_incompatible_values_rejected_by_candidate_validation(s1_raw, path, value):
    r = run(s1_raw, [adj("adj_1", path, value)])
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID
    assert r.candidate_world is None


def test_unknown_runtime_field_rejected(s1_raw):
    r = run(s1_raw, [adj("adj_1", "player_state.mana", 10)])
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID


def test_delete_sentinel_and_root_delete(s1_raw):
    flag = next(iter(s1_raw["runtime_state"]["world_flags"]))
    r = run(s1_raw, [adj("adj_1", f"world_flags.{flag}", DELETE_SENTINEL)])
    assert r.ok and flag not in r.candidate_world.runtime_state.world_flags
    r = run(s1_raw, [adj("adj_1", "world_flags", DELETE_SENTINEL)])
    assert r.error_codes() == ["INVALID_RUNTIME_PATH"]


@pytest.mark.parametrize(
    "path,value",
    [("player_state.gold", 9999), ("player_state", {"gold": 1}), ("player_state.inventory.item_x", 1), ("runtime_state.player_state.hp", 1)],
)
def test_protected_paths_from_engine_capabilities(s1_raw, path, value):
    r = run(s1_raw, [adj("adj_1", path, value)], protected_paths=IMMUTABLE_PATHS)
    assert r.status == PatchStatus.REJECTED_PATCH_ERROR
    assert r.error_codes() == ["PROTECTED_PATH_WRITE"]


def test_protected_paths_do_not_block_unrelated_writes(s1_raw):
    r = run(s1_raw, [adj("adj_1", "world_flags.storm", True)], protected_paths=IMMUTABLE_PATHS)
    assert r.ok


def test_same_path_different_values_conflict(s1_raw):
    r = run(s1_raw, [adj("adj_1", "world_flags.storm", True), adj("adj_2", "world_flags.storm", False)])
    assert r.status == PatchStatus.REJECTED_WRITE_CONFLICT
    assert r.errors[0].details["writers"] == ["adj_1", "adj_2"]


def test_repeated_same_value_is_idempotent(s1_raw):
    r = run(s1_raw, [adj("adj_1", "world_flags.storm", True), adj("adj_2", "world_flags.storm", True)])
    assert r.ok


def test_parent_child_conflict_and_compatible_overlap(s1_raw):
    maren = copy.deepcopy(s1_raw["runtime_state"]["npc_runtime"]["npc_scout_maren"])
    replaced = {**maren, "affinity_to_player": 30}
    r = run(s1_raw, [
        adj("adj_1", "npc_runtime.npc_scout_maren", replaced),
        adj("adj_2", "npc_runtime.npc_scout_maren.affinity_to_player", 31),
    ])
    assert r.status == PatchStatus.REJECTED_WRITE_CONFLICT
    r = run(s1_raw, [
        adj("adj_1", "npc_runtime.npc_scout_maren", replaced),
        adj("adj_2", "npc_runtime.npc_scout_maren.affinity_to_player", 30),
    ])
    assert r.ok
    r = run(s1_raw, [
        adj("adj_1", "npc_runtime.npc_scout_maren", {k: v for k, v in replaced.items() if k != "alive"}),
        adj("adj_2", "npc_runtime.npc_scout_maren.alive", True),
    ])
    assert r.status == PatchStatus.REJECTED_WRITE_CONFLICT


def test_content_operation_and_runtime_adjustment_relationship(s1_raw):
    """Different roots never collide; cross-root consistency is an IMP-602 Validator concern."""
    r = run(
        s1_raw,
        [adj("adj_1", "npc_runtime.npc_scout_maren.alive", False)],
        [op("op_1", "deactivate", "npcs", "npc_scout_maren")],
    )
    assert r.ok
    assert r.candidate_world.content_definitions.npcs["npc_scout_maren"].status.value == "inactive"
    assert r.candidate_world.runtime_state.npc_runtime["npc_scout_maren"].alive is False


def test_inputs_unchanged(s1_raw):
    before = copy.deepcopy(s1_raw)
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.storm", True), adj("adj_2", "player_state.max_hp", "bad")])
    b_before = copy.deepcopy(b)
    process_bundle(s1_raw, b)
    process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "world_flags.storm", True)]))
    assert s1_raw == before and b == b_before
