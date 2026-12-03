"""IMP-401: validation of Godot-exported WorldSnapshot / PlayerObservation / WorldContext JSON."""
from __future__ import annotations

import copy
import json
import subprocess
import sys

import pytest

from app.core.hashing import compute_world_state_hash
from app.services.godot_export_validation import (
    FAIL,
    PARTIAL,
    PASS,
    S0_STAGE,
    S1_STAGE,
    check_context_consistency,
    check_transition,
    load_json_strict,
    runtime_deltas,
    validate_player_observation,
    validate_world_context,
    validate_world_snapshot,
)

from .conftest import BACKEND_ROOT, load_fixture

SCRIPT = BACKEND_ROOT / "scripts" / "validate_godot_export.py"


def rehash(world):
    world["state_hash"] = compute_world_state_hash(world)
    return world


@pytest.fixture
def context():
    return load_fixture("world_context.json")


@pytest.fixture
def transition():
    """A consistent S0 -> observation -> S1 triple derived from the S1 fixture."""
    base = load_fixture("s1_world_snapshot.json")
    s0 = copy.deepcopy(base)
    s0["state_stage"] = S0_STAGE
    rehash(s0)
    s1 = copy.deepcopy(base)
    s1["world_version"] = base["world_version"] + 1
    s1["runtime_state"]["player_state"]["gold"] += 5
    s1["runtime_state"]["player_state"]["inventory"]["item_probe"] = 1
    region = s1["runtime_state"]["player_state"]["current_region_id"]
    events = s1["world_history"]["recent_events"]
    events.append({
        "event_seq": (events[-1]["event_seq"] + 1) if events else 1, "world_version": s1["world_version"],
        "timestamp": "2026-01-01T00:00:09Z", "type": "chest_open", "actor": "player", "region_id": region,
        "summary": "玩家打开宝箱", "immutable_entity_refs": [],
    })
    rehash(s1)
    obs = {
        "observation_id": "obs_000001", "world_version_before": s0["world_version"], "world_version_after": s1["world_version"],
        "action_type": "chest_open", "actor": "player", "region_id": region, "target_ids": ["obj_chest"],
        "committed_state_deltas": runtime_deltas(s0["runtime_state"], s1["runtime_state"]), "summary": "玩家打开宝箱",
    }
    return s0, obs, s1


def test_valid_fixture_documents_pass(context):
    assert validate_world_context(context)["status"] == PASS
    assert validate_world_snapshot(load_fixture("s1_world_snapshot.json"), S1_STAGE)["status"] == PASS
    assert validate_player_observation(load_fixture("player_observation.json"))["status"] == PASS


def test_v121_empty_unimplemented_capabilities_pass(context):
    caps = context["engine_capabilities"]
    for field in ("valid_npc_prefabs", "allowed_condition_predicates", "allowed_effect_ops", "allowed_patch_ops"):
        caps[field] = []
    r = validate_world_context(context)
    assert r["status"] == PASS, r
    assert r["pydantic_errors"] == [] and r["normalization_diffs"] == []


def test_still_required_capability_list_empty_is_partial_with_exact_errors(context):
    context["engine_capabilities"]["valid_item_prefabs"] = []
    r = validate_world_context(context)
    assert r["status"] == PARTIAL
    assert [(e["loc"], e["type"]) for e in r["capability_gap_errors"]] == [("engine_capabilities.valid_item_prefabs", "too_short")]
    assert r["other_errors"] == []
    assert r["components"]["world_snapshot"]["status"] == PASS


def test_capability_gap_plus_another_error_is_fail(context):
    context["engine_capabilities"]["valid_enemy_prefabs"] = []
    del context["player_observation"]["summary"]
    r = validate_world_context(context)
    assert r["status"] == FAIL
    assert any(e["loc"] == "player_observation.summary" for e in r["other_errors"])


def test_extra_field_in_context_fails(context):
    context["ground_truth"] = {"leak": True}
    assert validate_world_context(context)["status"] == FAIL


def test_snapshot_hash_mismatch_fails():
    world = load_fixture("s1_world_snapshot.json")
    world["runtime_state"]["player_state"]["gold"] += 1
    r = validate_world_snapshot(world)
    assert r["status"] == FAIL and r["hash"]["match"] is False and r["pydantic_errors"] == []


def test_silent_whitespace_normalisation_is_reported():
    world = load_fixture("s1_world_snapshot.json")
    region = next(iter(world["content_definitions"]["regions"].values()))
    region["name"] = " " + region["name"]
    rehash(world)
    r = validate_world_snapshot(world)
    assert r["pydantic_errors"] == [] and r["hash"]["match"]
    assert r["status"] == FAIL
    assert r["normalization_diffs"][0]["kind"] == "VALUE_CHANGED"


def test_stage_expectation():
    world = load_fixture("s1_world_snapshot.json")
    assert validate_world_snapshot(world, S0_STAGE)["status"] == FAIL


def test_transition_consistency(transition):
    s0, obs, s1 = transition
    r = check_transition(s0, obs, s1)
    assert r["status"] == PASS, r["checks"]
    assert set(obs["committed_state_deltas"]) == {"runtime_state.player_state.gold", "runtime_state.player_state.inventory"}


@pytest.mark.parametrize("tamper", ["delta", "version", "history", "stage"])
def test_transition_tampering_detected(transition, tamper):
    s0, obs, s1 = transition
    if tamper == "delta":
        obs["committed_state_deltas"]["runtime_state.player_state.gold"]["to"] += 1
    elif tamper == "version":
        obs["world_version_after"] += 1
    elif tamper == "history":
        s1["world_history"]["recent_events"].pop()
    else:
        s0["state_stage"] = S1_STAGE
    assert check_transition(s0, obs, s1)["status"] == FAIL


def test_context_consistency(context, transition):
    s0, obs, s1 = transition
    context["world_snapshot"] = s1
    context["player_observation"] = obs
    assert check_context_consistency(context, s1, obs)["status"] == PASS
    other = copy.deepcopy(s1)
    other["world_version"] += 1
    assert check_context_consistency(context, other, obs)["status"] == FAIL


def test_runtime_deltas_atomic_inventory_and_position():
    a = {"player_state": {"inventory": {"k": 1}, "position": {"x": 1, "y": 2}, "hp": 3}, "world_flags": {"f": False}}
    b = {"player_state": {"inventory": {"k": 1, "o": 1}, "position": {"x": 1, "y": 3}, "hp": 3}, "world_flags": {"f": True}}
    d = runtime_deltas(a, b)
    assert set(d) == {"runtime_state.player_state.inventory", "runtime_state.player_state.position", "runtime_state.world_flags.f"}
    assert d["runtime_state.player_state.inventory"] == {"from": {"k": 1}, "to": {"k": 1, "o": 1}}


def test_bool_and_int_are_distinct_in_deltas():
    d = runtime_deltas({"world_flags": {"f": 1}}, {"world_flags": {"f": True}})
    assert "runtime_state.world_flags.f" in d


def test_strict_loader_rejects_non_finite_and_keeps_big_ints():
    with pytest.raises(ValueError):
        load_json_strict('{"x": NaN}')
    assert load_json_strict('{"x": 9007199254740993}')["x"] == 9007199254740993


def test_cli_exit_codes(tmp_path, context, transition):
    s0, obs, s1 = transition
    context["world_snapshot"] = s1
    context["player_observation"] = obs
    context["engine_capabilities"]["valid_tile_themes"] = []
    for name, doc in (("s0", s0), ("obs", obs), ("s1", s1), ("ctx", context)):
        (tmp_path / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "result.json"
    args = [sys.executable, str(SCRIPT), "--s0", str(tmp_path / "s0.json"), "--observation", str(tmp_path / "obs.json"),
            "--s1", str(tmp_path / "s1.json"), "--context", str(tmp_path / "ctx.json"), "--provenance", "SYNTHETIC_FIXTURE",
            "--out", str(out)]
    r = subprocess.run(args, cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 2, r.stdout + r.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["overall_status"] == PARTIAL and report["provenance"] == "SYNTHETIC_FIXTURE"
    assert report["summary"]["s0_observation_s1_transition"] == PASS
    (tmp_path / "s1.json").write_text("{not json", encoding="utf-8")
    r = subprocess.run(args, cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 1
