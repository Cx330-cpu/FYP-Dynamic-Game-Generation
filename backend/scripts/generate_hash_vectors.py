#!/usr/bin/env python3
"""
Generate the cross-language canonical hash test vectors for IMP-401 (Godot WorldRegistry).

    python backend/scripts/generate_hash_vectors.py            # write backend/test_vectors/
    python backend/scripts/generate_hash_vectors.py --check    # exit 1 if the file is stale

Only Python-side correctness is established here; Godot parity is verified in IMP-401.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from app.core.hashing import HASH_BASIS_FIELDS, canonicalize_world_state, compute_world_state_hash
from app.core.version import HASH_SPEC_VERSION

BACKEND_ROOT = _bootstrap.BACKEND_ROOT
DEFAULT_OUT = BACKEND_ROOT / "test_vectors" / "canonical_hash_vectors.json"
S1_FIXTURE = BACKEND_ROOT / "tests" / "fixtures" / "s1_world_snapshot.json"


def _base_world() -> dict:
    return {
        "contract_version": HASH_SPEC_VERSION,
        "world_version": 3,
        "state_stage": "S1_POST_PLAYER_ACTION",
        "state_hash": "sha256:" + "0" * 64,
        "meta": {"world_id": "vec_world", "created_at": "2026-12-03T00:00:00Z"},
        "content_definitions": {"npcs": {"npc_a": {"id": "npc_a", "name": "Guard", "status": "active"}}},
        "runtime_state": {"player_state": {"gold": 10, "hp": 20}, "world_flags": {}},
        "world_history": {"compressed_summary": "", "recent_events": [], "immutable_history_ids": []},
    }


def build_vectors() -> list:
    vectors = []

    def add(vid: str, description: str, world: dict, **extra) -> None:
        vectors.append(
            {
                "id": vid,
                "description": description,
                "input": world,
                "expected_canonical": canonicalize_world_state(world),
                "expected_sha256": compute_world_state_hash(world),
                **extra,
            }
        )

    s1 = json.loads(S1_FIXTURE.read_text(encoding="utf-8"))
    add("V01_real_s1_fixture", "Real v1.2.0 S1 WorldSnapshot fixture (end_to_end_success/03); hash equals its state_hash.", s1)

    base = _base_world()
    add("V02_minimal_world", "Minimal world with ordinary ASCII data.", base)

    reordered = {k: base[k] for k in reversed(list(base))}
    reordered["runtime_state"] = {"world_flags": {}, "player_state": {"hp": 20, "gold": 10}}
    add("V03_key_order_variant", "Same semantics as V02 with every dict key order reversed; hash must equal V02.", reordered,
        equals_vector="V02_minimal_world")

    w = copy.deepcopy(base)
    w["content_definitions"]["npcs"]["npc_a"]["name"] = "守卫·李"
    w["runtime_state"]["world_flags"] = {"区域_已解锁": True, "emoji_flag": "🗝️", "Zeta": 1, "alpha": 2}
    add("V04_unicode_chinese", "Chinese and astral-plane text, raw UTF-8 (ensure_ascii=False), keys sorted by code point.", w)

    w = copy.deepcopy(base)
    w["runtime_state"]["world_flags"] = {"outer": {"z": {"b": 1, "a": 2}, "a": [3, 1, 2]}}
    add("V05_nested_objects_and_array_order", "Nested dicts sorted recursively; array order preserved.", w)

    w = copy.deepcopy(base)
    w["runtime_state"]["world_flags"] = {"outer": {"a": [1, 2, 3], "z": {"a": 2, "b": 1}}}
    add("V06_array_order_changed", "Same as V05 but array [3,1,2] -> [1,2,3]; hash must differ from V05.", w,
        differs_from_vector="V05_nested_objects_and_array_order")

    w = copy.deepcopy(base)
    w["runtime_state"]["player_state"]["equipped_weapon_id"] = None
    w["runtime_state"]["world_flags"] = {"t": True, "f": False, "n": None}
    add("V07_null_and_boolean", "null, true and false serialise as JSON literals.", w)

    w = copy.deepcopy(base)
    w["runtime_state"]["player_state"]["gold"] = 10.0
    w["runtime_state"]["player_state"]["hp"] = 20.0
    add("V08_integral_float_normalised", "GDScript-style 10.0 / 20.0 normalise to 10 / 20; hash must equal V02.", w,
        equals_vector="V02_minimal_world")

    w = copy.deepcopy(base)
    w["runtime_state"]["world_flags"] = {"pi": 3.14159265, "tenth": 0.1, "neg": -2.5, "neg_zero": -0.0, "tiny": 0.0000004}
    add("V09_non_integral_floats", "Non-integral floats rounded to 6 dp and emitted with Python repr; -0.0 -> 0; 4e-7 -> 0.0 -> 0.", w)

    w = copy.deepcopy(base)
    w["runtime_state"]["world_flags"] = {"int_max_safe": 9007199254740991, "negative": -42, "zero": 0}
    add("V10_integers", "Integers including 2^53-1 (largest integer exactly representable as a Godot JSON float).", w)

    w = copy.deepcopy(base)
    w["runtime_state"]["world_flags"] = {"beyond_safe": 9007199254740993}
    add("V11_integer_beyond_2_53", "2^53+1: exact in Python; Godot JSON.parse yields a float and will lose precision.", w,
        godot_risk="Godot parses JSON numbers as float; values above 2^53 cannot round-trip. Avoid in world state.")

    w = copy.deepcopy(base)
    w["world_version"] = 4
    add("V12_world_version_changed", "Only world_version 3 -> 4; hash must differ from V02.", w, differs_from_vector="V02_minimal_world")

    w = copy.deepcopy(base)
    w["runtime_state"]["player_state"]["gold"] = 11
    add("V13_runtime_state_changed", "Only player gold 10 -> 11; hash must differ from V02.", w, differs_from_vector="V02_minimal_world")

    w = copy.deepcopy(base)
    w["state_stage"] = "CANDIDATE_UNCOMMITTED"
    add("V14_state_stage_changed", "Only state_stage S1 -> CANDIDATE_UNCOMMITTED; hash must differ from V02.", w,
        differs_from_vector="V02_minimal_world")

    w = copy.deepcopy(base)
    w["state_hash"] = "sha256:" + "f" * 64
    w["contract_version"] = "9.9.9"
    w["meta"] = {"world_id": "other", "created_at": "1999-01-01T00:00:00Z"}
    add("V15_excluded_fields_changed", "state_hash, contract_version and meta are excluded; hash must equal V02.", w,
        equals_vector="V02_minimal_world")

    return vectors


def build_document() -> dict:
    return {
        "format_version": 1,
        "contract_version": HASH_SPEC_VERSION,
        "algorithm": {
            "hash_basis_fields": list(HASH_BASIS_FIELDS),
            "excluded": "every other top-level field, including state_hash, contract_version, schema_version and meta",
            "dict_keys": "converted to string and sorted recursively by Unicode code point",
            "arrays": "order preserved",
            "numbers": "floats round(x, 6); integral results -> int, others shortest repr; NaN/Infinity rejected",
            "json": "UTF-8, ensure_ascii=False, separators (',', ':'), no whitespace",
            "digest": "'sha256:' + lowercase hex SHA-256 of the canonical UTF-8 bytes",
        },
        "verification_status": "Python-side only. Godot 4.3 parity NOT VERIFIED until IMP-401.",
        "vectors": build_vectors(),
    }


def render(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render(build_document())
    if args.check:
        if not args.out.is_file() or args.out.read_text(encoding="utf-8") != text:
            print(f"Hash vectors are stale or missing: {args.out}")
            return 1
        print(f"Hash vectors up to date: {args.out}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"Wrote {len(build_vectors())} hash vectors to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
