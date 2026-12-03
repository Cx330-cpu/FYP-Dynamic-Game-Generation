"""IMP-401: Python <-> Godot exchange boundary (int64, U+0000, non-finite numbers)."""
from __future__ import annotations

import json

import pytest

from app.core.exchange import (
    INT64_MAX,
    INT64_MIN,
    INTEGER_OUT_OF_INT64_RANGE,
    NON_FINITE_NUMBER,
    NUL_CHARACTER_UNSUPPORTED,
    godot_exchange_violations,
    is_godot_exchangeable,
)
from app.services.patch_processor import PatchStatus, process_bundle

from .conftest import BACKEND_ROOT, adj, bundle_for

BOUNDARY = BACKEND_ROOT / "test_vectors" / "godot_boundary_vectors.json"


@pytest.mark.parametrize(
    "value",
    [INT64_MAX, INT64_MIN, 2**53 + 1, 0, -1, 1.5, -0.0, 1e300, "中文 🐉 é", {"键": ["ok", None, True]}, "", [], {}],
)
def test_supported_values(value):
    assert godot_exchange_violations(value) == []


@pytest.mark.parametrize(
    "value,code,path",
    [
        (INT64_MAX + 1, INTEGER_OUT_OF_INT64_RANGE, ""),
        (INT64_MIN - 1, INTEGER_OUT_OF_INT64_RANGE, ""),
        ({"a": [1, 10**20]}, INTEGER_OUT_OF_INT64_RANGE, "a[1]"),
        ("a\x00b", NUL_CHARACTER_UNSUPPORTED, ""),
        ({"x": {"k\x00": 1}}, NUL_CHARACTER_UNSUPPORTED, "x.'k\\x00'"),
        (float("nan"), NON_FINITE_NUMBER, ""),
        ({"f": float("-inf")}, NON_FINITE_NUMBER, "f"),
    ],
)
def test_unsupported_values_are_reported_with_path(value, code, path):
    v = godot_exchange_violations(value)
    assert [(x.code, x.path) for x in v] == [(code, path)]
    assert not is_godot_exchangeable(value)


def test_bool_is_not_an_integer():
    assert godot_exchange_violations([True, False]) == []


def test_checker_does_not_mutate():
    value = {"a": [2**70, "x\x00"]}
    before = json.dumps(value)
    godot_exchange_violations(value)
    assert json.dumps(value) == before


def test_boundary_vectors_flag_exactly_the_unrepresentable_cases():
    doc = json.loads(BOUNDARY.read_text(encoding="utf-8"))
    flagged = {c["id"]: c["godot_unsupported"] for c in doc["value_cases"] + doc["world_cases"] if c["godot_unsupported"]}
    assert flagged == {
        "NF0": [NON_FINITE_NUMBER], "NF1": [NON_FINITE_NUMBER], "NF2": [NON_FINITE_NUMBER], "J11": [NON_FINITE_NUMBER],
        "I11": [INTEGER_OUT_OF_INT64_RANGE], "I12": [INTEGER_OUT_OF_INT64_RANGE], "I13": [INTEGER_OUT_OF_INT64_RANGE],
        "J08": [INTEGER_OUT_OF_INT64_RANGE], "S06": [NUL_CHARACTER_UNSUPPORTED], "K00": [NUL_CHARACTER_UNSUPPORTED],
    }
    assert all(c["outside_int64"] == (INTEGER_OUT_OF_INT64_RANGE in c["godot_unsupported"]) for c in doc["value_cases"])


@pytest.mark.parametrize(
    "value,reason",
    [(2**63, INTEGER_OUT_OF_INT64_RANGE), (-(2**63) - 1, INTEGER_OUT_OF_INT64_RANGE), ("门\x00", NUL_CHARACTER_UNSUPPORTED)],
)
def test_patch_processor_rejects_candidate_godot_cannot_hold(s1_raw, value, reason):
    r = process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "world_flags.probe", value)]))
    assert r.status == PatchStatus.REJECTED_CANDIDATE_INVALID
    assert r.error_codes() == ["CANDIDATE_NOT_GODOT_EXCHANGEABLE"]
    assert r.errors[0].path == "runtime_state.world_flags.probe" and r.errors[0].details == {"reason": reason}
    assert r.candidate_world is None


@pytest.mark.parametrize("value", [2**63 - 1, -(2**63), "门已打开 🐉", 0.1234565])
def test_patch_processor_accepts_values_inside_the_boundary(s1_raw, value):
    r = process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "world_flags.probe", value)]))
    assert r.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID, r.errors


def test_non_finite_keeps_its_existing_rejection(s1_raw):
    r = process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "world_flags.probe", float("nan"))]))
    assert r.status in (PatchStatus.REJECTED_INVALID_INPUT, PatchStatus.REJECTED_CANDIDATE_INVALID)
    assert "CANDIDATE_NOT_GODOT_EXCHANGEABLE" not in r.error_codes()
