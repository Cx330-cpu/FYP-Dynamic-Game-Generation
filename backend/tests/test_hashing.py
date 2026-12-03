"""Canonical hash service tests and Python-side verification of the IMP-401 cross-language vectors."""
from __future__ import annotations

import copy
import hashlib
import json

import pytest

from app.core.hashing import (
    CanonicalizationError,
    canonical_json_bytes,
    canonicalize_world_state,
    compute_world_state_hash,
    verify_world_state_hash,
)

from .conftest import BACKEND_ROOT, load_fixture

VECTORS_PATH = BACKEND_ROOT / "test_vectors" / "canonical_hash_vectors.json"


def _world(**flags):
    return {
        "world_version": 3,
        "state_stage": "S1_POST_PLAYER_ACTION",
        "content_definitions": {"npcs": {"npc_a": {"id": "npc_a", "name": "Guard"}}},
        "runtime_state": {"player_state": {"gold": 10}, "world_flags": dict(flags)},
        "world_history": {"recent_events": []},
    }


def test_fixture_hashes_recompute():
    for name in ("s0_world_snapshot.json", "s1_world_snapshot.json", "expected_candidate_world.json", "failure_s1_world_snapshot.json"):
        assert verify_world_state_hash(load_fixture(name)), name


def test_deterministic_and_key_order_independent():
    a = _world(x=1, y={"b": 2, "a": 1})
    b = json.loads(json.dumps(a))
    b["runtime_state"]["world_flags"] = {"y": {"a": 1, "b": 2}, "x": 1}
    b = {k: b[k] for k in reversed(list(b))}
    assert compute_world_state_hash(a) == compute_world_state_hash(a) == compute_world_state_hash(b)


def test_literal_canonical_form_and_digest():
    w = _world(区域="中文", n=None, t=True, f=1.50)
    expected = (
        '{"content_definitions":{"npcs":{"npc_a":{"id":"npc_a","name":"Guard"}}},'
        '"runtime_state":{"player_state":{"gold":10},"world_flags":{"f":1.5,"n":null,"t":true,"区域":"中文"}},'
        '"state_stage":"S1_POST_PLAYER_ACTION","world_history":{"recent_events":[]},"world_version":3}'
    )
    assert canonicalize_world_state(w) == expected
    assert compute_world_state_hash(w) == "sha256:" + hashlib.sha256(expected.encode("utf-8")).hexdigest()


def test_array_order_is_significant():
    assert compute_world_state_hash(_world(a=[1, 2])) != compute_world_state_hash(_world(a=[2, 1]))


def test_semantic_change_changes_hash():
    base = _world()
    for mutate in (
        lambda w: w.update(world_version=4),
        lambda w: w.update(state_stage="CANDIDATE_UNCOMMITTED"),
        lambda w: w["runtime_state"]["player_state"].update(gold=11),
        lambda w: w["content_definitions"]["npcs"]["npc_a"].update(name="Guard2"),
        lambda w: w["world_history"]["recent_events"].append({"event_seq": 1}),
    ):
        w = copy.deepcopy(base)
        mutate(w)
        assert compute_world_state_hash(w) != compute_world_state_hash(base)


def test_excluded_fields_do_not_change_hash():
    base = _world()
    w = copy.deepcopy(base)
    w.update(state_hash="sha256:" + "a" * 64, contract_version="0.0.1", schema_version="x", meta={"created_at": "now"})
    assert compute_world_state_hash(w) == compute_world_state_hash(base)


def test_numeric_normalisation():
    assert compute_world_state_hash(_world(v=10)) == compute_world_state_hash(_world(v=10.0))
    assert compute_world_state_hash(_world(v=0.1234564)) == compute_world_state_hash(_world(v=0.123456))
    assert compute_world_state_hash(_world(v=-0.0)) == compute_world_state_hash(_world(v=0))
    assert canonical_json_bytes({"v": 0.0000004}) == b'{"v":0}'
    assert canonical_json_bytes({"v": True}) == b'{"v":true}'
    assert canonical_json_bytes({"v": 1}) == b'{"v":1}'


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_numbers_rejected(bad):
    with pytest.raises(CanonicalizationError):
        compute_world_state_hash(_world(v=bad))


def test_unsupported_type_rejected():
    with pytest.raises(CanonicalizationError):
        compute_world_state_hash(_world(v={1, 2}))


def test_input_not_mutated():
    w = _world(z=10.0, a={"y": 1, "x": 2})
    before = copy.deepcopy(w)
    compute_world_state_hash(w)
    canonicalize_world_state(w)
    assert w == before
    assert list(w["runtime_state"]["world_flags"]) == ["z", "a"]
    assert isinstance(w["runtime_state"]["world_flags"]["z"], float)


def test_verify_detects_tampering(s1_raw):
    assert verify_world_state_hash(s1_raw)
    s1_raw["runtime_state"]["player_state"]["gold"] += 1
    assert not verify_world_state_hash(s1_raw)
    assert not verify_world_state_hash({k: v for k, v in s1_raw.items() if k != "state_hash"})


# --- cross-language vectors (Python side only; Godot parity is IMP-401) ---

def _vectors():
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def test_vector_file_shape():
    doc = _vectors()
    assert doc["contract_version"] == "1.2.0"
    ids = [v["id"] for v in doc["vectors"]]
    assert len(ids) == len(set(ids)) >= 15
    for v in doc["vectors"]:
        assert {"id", "description", "input", "expected_canonical", "expected_sha256"} <= set(v)


@pytest.mark.parametrize("vector", _vectors()["vectors"], ids=lambda v: v["id"])
def test_vector_recomputes(vector):
    assert canonicalize_world_state(vector["input"]) == vector["expected_canonical"]
    digest = hashlib.sha256(vector["expected_canonical"].encode("utf-8")).hexdigest()
    assert vector["expected_sha256"] == f"sha256:{digest}"
    assert compute_world_state_hash(vector["input"]) == vector["expected_sha256"]


def test_vector_relations():
    by_id = {v["id"]: v for v in _vectors()["vectors"]}
    relations = 0
    for v in by_id.values():
        if "equals_vector" in v:
            assert v["expected_sha256"] == by_id[v["equals_vector"]]["expected_sha256"], v["id"]
            relations += 1
        if "differs_from_vector" in v:
            assert v["expected_sha256"] != by_id[v["differs_from_vector"]]["expected_sha256"], v["id"]
            relations += 1
    assert relations >= 7
    assert by_id["V01_real_s1_fixture"]["expected_sha256"] == by_id["V01_real_s1_fixture"]["input"]["state_hash"]
