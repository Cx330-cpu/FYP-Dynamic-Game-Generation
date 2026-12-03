"""Type-aware normalisation checks at the raw-input boundary and the candidate boundary."""
from __future__ import annotations

import copy

import pytest

from app.contracts import ContentUpdateBundle, WorldSnapshot
from app.core.hashing import compute_world_state_hash
from app.core.json_compare import json_type_aware_diff
from app.services.patch_processor import PatchStatus, process_bundle

from .conftest import adj, bundle_for, load_fixture, op


def kinds(a, b):
    return [(d.path, d.kind) for d in json_type_aware_diff(a, b)]


# --- comparator ---

def test_python_equality_is_not_type_aware_but_the_comparator_is():
    assert {"x": True} == {"x": 1} and {"x": 1} == {"x": 1.0}
    assert kinds({"x": True}, {"x": 1}) == [("x", "TYPE_CHANGED")]
    assert kinds({"x": 1}, {"x": True}) == [("x", "TYPE_CHANGED")]
    assert kinds({"x": 1}, {"x": 1.0}) == []


@pytest.mark.parametrize(
    "original,normalized,expected",
    [
        ("10", 10, "TYPE_CHANGED"),
        (10, "10", "TYPE_CHANGED"),
        ("  a  ", "a", "VALUE_CHANGED"),
        (1, 2, "VALUE_CHANGED"),
        (None, 0, "TYPE_CHANGED"),
        ([1], {"0": 1}, "TYPE_CHANGED"),
        (float("nan"), float("nan"), "VALUE_CHANGED"),
        ({1, 2}, [1, 2], "UNSUPPORTED_VALUE"),
    ],
)
def test_comparator_reports_changes(original, normalized, expected):
    assert kinds(original, normalized) == [("", expected)]


@pytest.mark.parametrize("a,b", [(10, 10.0), (10.0, 10), (0.5, 0.5), (4e-7, 0), (True, True), ("Ω", "Ω"), (None, None)])
def test_canonical_numeric_normalisation_is_accepted(a, b):
    assert kinds(a, b) == []


def test_comparator_is_recursive_and_reports_paths():
    a = {"a": [{"b": "1"}, {"c": True}], "k": 1, "gone": 0}
    b = {"a": [{"b": 1}, {"c": 1}], "k": 1, "new": 0}
    assert kinds(a, b) == [("a[0].b", "TYPE_CHANGED"), ("a[1].c", "TYPE_CHANGED"), ("gone", "KEY_REMOVED"), ("new", "KEY_ADDED")]
    assert kinds([1, 2], [1]) == [("", "LENGTH_CHANGED")]


# --- boundary 1: raw input parsed by Pydantic ---

def rehash(s1):
    s1["state_hash"] = compute_world_state_hash(s1)
    return s1


@pytest.mark.parametrize(
    "mutate,path,kind",
    [
        (lambda s: s["runtime_state"]["player_state"].__setitem__("hp", str(s["runtime_state"]["player_state"]["hp"])),
         "world_snapshot.runtime_state.player_state.hp", "TYPE_CHANGED"),
        (lambda s: s["runtime_state"]["npc_runtime"]["npc_scout_maren"].__setitem__("alive", 1),
         "world_snapshot.runtime_state.npc_runtime.npc_scout_maren.alive", "TYPE_CHANGED"),
        (lambda s: s["runtime_state"]["player_state"].__setitem__("max_hp", True),
         "world_snapshot.runtime_state.player_state.max_hp", "TYPE_CHANGED"),
        (lambda s: s["content_definitions"]["npcs"]["npc_smith_talia"].__setitem__("role", " smith "),
         "world_snapshot.content_definitions.npcs.npc_smith_talia.role", "VALUE_CHANGED"),
    ],
    ids=["string_to_int", "int_to_bool", "bool_to_int", "whitespace"],
)
def test_world_snapshot_input_normalisation_rejected(s1_raw, mutate, path, kind):
    s1 = copy.deepcopy(s1_raw)
    mutate(s1)
    rehash(s1)
    WorldSnapshot.model_validate(copy.deepcopy(s1))  # Pydantic itself accepts the coerced input
    r = process_bundle(s1, bundle_for(s1, [], [adj("adj_1", "world_flags.storm", True)]))
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT
    assert r.error_codes() == ["INPUT_NORMALIZATION_CHANGED"]
    assert [(d["path"], d["kind"]) for d in r.errors[0].details["differences"]] == [(path, kind)]
    assert r.candidate_world is None


@pytest.mark.parametrize(
    "mutate,path,kind",
    [
        (lambda b: b.__setitem__("base_world_version", str(b["base_world_version"])), "bundle.base_world_version", "TYPE_CHANGED"),
        (lambda b: b.__setitem__("is_repaired", 0), "bundle.is_repaired", "TYPE_CHANGED"),
        (lambda b: b.__setitem__("repair_iterations_used", False), "bundle.repair_iterations_used", "TYPE_CHANGED"),
        (lambda b: b["runtime_adjustments"][0].__setitem__("reason", "  padded "), "bundle.runtime_adjustments[0].reason", "VALUE_CHANGED"),
    ],
    ids=["string_to_int", "int_to_bool", "bool_to_int", "whitespace"],
)
def test_bundle_input_normalisation_rejected(s1_raw, mutate, path, kind):
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.storm", True)])
    mutate(b)
    ContentUpdateBundle.model_validate(copy.deepcopy(b))
    r = process_bundle(s1_raw, b)
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT
    assert r.error_codes() == ["INPUT_NORMALIZATION_CHANGED"]
    assert [(d["path"], d["kind"]) for d in r.errors[0].details["differences"]] == [(path, kind)]


def test_canonical_numeric_input_is_accepted(s1_raw):
    s1 = copy.deepcopy(s1_raw)
    s1["runtime_state"]["player_state"]["max_hp"] = float(s1["runtime_state"]["player_state"]["max_hp"])
    assert compute_world_state_hash(s1) == s1_raw["state_hash"]
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.storm", True)])
    b["base_world_version"] = float(b["base_world_version"])
    r = process_bundle(s1, b)
    assert r.ok, r.errors
    assert r.warnings == []


@pytest.mark.parametrize(
    "s1_name,bundle_name",
    [
        ("s1_world_snapshot.json", "repaired_content_update_bundle.json"),
        ("s1_world_snapshot.json", "aggregated_candidate_bundle.json"),
        ("failure_s1_world_snapshot.json", "failure_illegal_bundle.json"),
    ],
)
def test_reference_fixtures_are_already_canonical(s1_name, bundle_name):
    for name, cls in ((s1_name, WorldSnapshot), (bundle_name, ContentUpdateBundle)):
        raw = load_fixture(name)
        assert json_type_aware_diff(raw, cls.model_validate(copy.deepcopy(raw)).model_dump(mode="json", exclude_unset=True)) == []


def test_prebuilt_models_skip_the_input_check_with_a_warning(s1_raw):
    """Documented limitation: a model built by the caller has already lost its raw JSON."""
    coerced = copy.deepcopy(s1_raw)
    coerced["runtime_state"]["player_state"]["hp"] = str(coerced["runtime_state"]["player_state"]["hp"])
    model = WorldSnapshot.model_validate(coerced)
    assert model.state_hash == compute_world_state_hash(model.model_dump(mode="json", exclude_unset=True))
    b = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.storm", True)])
    r = process_bundle(model, ContentUpdateBundle.model_validate(b))
    assert r.ok
    assert [(w.code, w.path) for w in r.warnings] == [("RAW_INPUT_UNAVAILABLE", "world_snapshot"), ("RAW_INPUT_UNAVAILABLE", "bundle")]
    assert process_bundle(coerced, b).error_codes() == ["INPUT_NORMALIZATION_CHANGED"]


# --- boundary 2: patched candidate validated by Pydantic ---

@pytest.mark.parametrize(
    "operations,adjustments,path,kind",
    [
        ([op("op_1", "update", "regions", "reg_hub_oakwatch", {"grid_size": {"width": "30"}})], [],
         "candidate.content_definitions.regions.reg_hub_oakwatch.grid_size.width", "TYPE_CHANGED"),
        ([], [adj("adj_1", "npc_runtime.npc_scout_maren.alive", 0)],
         "candidate.runtime_state.npc_runtime.npc_scout_maren.alive", "TYPE_CHANGED"),
        ([], [adj("adj_1", "player_state.max_hp", True)],
         "candidate.runtime_state.player_state.max_hp", "TYPE_CHANGED"),
        ([op("op_1", "update", "npcs", "npc_smith_talia", {"role": "  padded  "})], [],
         "candidate.content_definitions.npcs.npc_smith_talia.role", "VALUE_CHANGED"),
    ],
    ids=["string_to_int", "int_to_bool", "bool_to_int", "whitespace"],
)
def test_candidate_normalisation_rejected(s1_raw, operations, adjustments, path, kind):
    r = process_bundle(s1_raw, bundle_for(s1_raw, operations, adjustments))
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID
    assert r.error_codes() == ["CANDIDATE_NORMALIZATION_CHANGED"]
    assert [(d["path"], d["kind"]) for d in r.errors[0].details["differences"]] == [(path, kind)]
    assert r.candidate_world is None and r.candidate_state_hash is None


def test_candidate_canonical_numeric_normalisation_is_accepted(s1_raw):
    new_max = s1_raw["runtime_state"]["player_state"]["max_hp"] + 5
    r_float = process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "player_state.max_hp", float(new_max))]))
    r_int = process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "player_state.max_hp", new_max)]))
    assert r_float.ok and r_int.ok
    assert r_float.candidate_world.runtime_state.player_state.max_hp == new_max
    assert r_float.candidate_state_hash == r_int.candidate_state_hash
