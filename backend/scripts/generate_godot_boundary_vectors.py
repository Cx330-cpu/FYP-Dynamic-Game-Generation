#!/usr/bin/env python3
"""
Generate the IMP-401 Godot boundary vectors (numeric, Unicode, field-presence and
metadata cases) on top of the 15 IMP-601 vectors, which are not modified.

    python backend/scripts/generate_godot_boundary_vectors.py            # write backend/test_vectors/
    python backend/scripts/generate_godot_boundary_vectors.py --check    # exit 1 if the file is stale

Every expected value comes from the production hash service (app.core.hashing).
Nothing here is derived from Godot output.

Each case carries:
- `typed`: an unambiguous value tree for native construction in Godot (ints as
  decimal strings, floats as their IEEE-754 bit pattern), so Godot's native-value
  layer does not depend on any JSON number parsing;
- `json_text`: the JSON text Python would exchange, for the JSON round-trip layers;
- `expected`: canonical text and digest, or the CanonicalizationError message.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
import struct
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from app.core.hashing import (
    CanonicalizationError,
    canonical_json_bytes,
    canonicalize_world_state,
    compute_world_state_hash,
)
from app.core.exchange import godot_exchange_violations
from app.core.version import HASH_SPEC_VERSION

BACKEND_ROOT = _bootstrap.BACKEND_ROOT
DEFAULT_OUT = BACKEND_ROOT / "test_vectors" / "godot_boundary_vectors.json"
ORIGINAL_VECTORS = BACKEND_ROOT / "test_vectors" / "canonical_hash_vectors.json"
INT64_MIN, INT64_MAX = -(2**63), 2**63 - 1
RANDOM_SEED = 401
RANDOM_FLOATS = 1500


def float_bits(x: float) -> str:
    return str(struct.unpack("<q", struct.pack("<d", x))[0])


def typed(value):
    if value is None:
        return {"t": "null"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, int):
        return {"t": "int", "v": str(value)}
    if isinstance(value, float):
        return {"t": "float", "bits": float_bits(value), "repr": repr(value)}
    if isinstance(value, str):
        return {"t": "str", "v": value}
    if isinstance(value, list):
        return {"t": "list", "v": [typed(x) for x in value]}
    if isinstance(value, dict):
        return {"t": "dict", "v": [[str(k), typed(v)] for k, v in value.items()]}
    raise TypeError(type(value).__name__)


def has_out_of_int64(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return not INT64_MIN <= value <= INT64_MAX
    if isinstance(value, list):
        return any(has_out_of_int64(x) for x in value)
    if isinstance(value, dict):
        return any(has_out_of_int64(x) for x in value.values())
    return False


def unsupported_codes(value) -> list:
    """Production exchange-boundary verdict (app.core.exchange) for the case value."""
    return sorted({v.code for v in godot_exchange_violations(value)})


def expected_value(value) -> dict:
    try:
        data = canonical_json_bytes(value)
    except CanonicalizationError as exc:
        return {"error": str(exc)}
    import hashlib

    return {"canonical": data.decode("utf-8"), "sha256": "sha256:" + hashlib.sha256(data).hexdigest()}


def value_case(cid: str, category: str, value, json_text: str | None = None, note: str = "") -> dict:
    if json_text is None:
        json_text = json.dumps(value, ensure_ascii=False, allow_nan=True)
    case = {
        "id": cid,
        "category": category,
        "typed": typed(value),
        "json_text": json_text,
        "expected": expected_value(value),
        "outside_int64": has_out_of_int64(value),
        "godot_unsupported": unsupported_codes(value),
    }
    if isinstance(value, float) and math.isfinite(value):
        case["python_repr"] = repr(value)
    if note:
        case["note"] = note
    return case


def base_world() -> dict:
    return {
        "contract_version": HASH_SPEC_VERSION,
        "world_version": 3,
        "state_stage": "S1_POST_PLAYER_ACTION",
        "state_hash": "sha256:" + "0" * 64,
        "meta": {"world_id": "vec_world", "created_at": "2026-12-03T00:00:00Z"},
        "content_definitions": {"items": {"item_key": {"id": "item_key", "name": "钥匙", "status": "active"}}},
        "runtime_state": {"player_state": {"gold": 10, "hp": 20, "inventory": {"item_key": 1}}, "world_flags": {}},
        "world_history": {"compressed_summary": "", "recent_events": [], "immutable_history_ids": []},
    }


def world_case(cid: str, category: str, world: dict, note: str = "", **relation) -> dict:
    return {
        "id": cid,
        "category": category,
        "typed": typed(world),
        "json_text": json.dumps(world, ensure_ascii=False),
        "expected_canonical": canonicalize_world_state(world),
        "expected_sha256": compute_world_state_hash(world),
        "godot_unsupported": unsupported_codes(world),
        "note": note,
        **relation,
    }


FLOAT_BOUNDARIES = [
    0.5e-6, 1.5e-6, 2.5e-6, 0.0000005, 0.0000015, 0.0000025, 1.0000005, 2.0000005, 1.0000015,
    -0.0000005, -1.0000005, -2.0000005, 0.1234565, 0.1234575, 1.2345675, -1.2345675, 2.675, -2.675,
    0.9999995, 0.99999949999, -0.9999995, 99999999.9999995, 1e-5, 1.5e-5, 9.9e-5, 9.99999e-5,
    0.0001, 0.00012, 0.000123456, 1e-6, 1e-7, 4e-7, 5e-7, 6e-7, -4e-7, -5e-7, -6e-7, 1e-300, 5e-324,
    -5e-324, 2.2250738585072014e-308, 1e15, 1e16, 1.5e16, 1e17, 1e22, 1e300, 1.7976931348623157e308,
    -1.7976931348623157e308, float(2**53), float(2**53 + 2), float(2**63), float(2**64),
    123456789.123456, 1234567890.1234567, 4503599627370495.5, 1234567890123.0001, 9007199254740991.0,
    0.1 + 0.2, 1 / 3, 2 / 3, -2 / 3, 1e15 + 0.3, 3.14159265, 0.1, -2.5, -0.0, 0.0, 10.0, 20.0,
    1.000000000001, 0.30000000000000004, 1e-4 - 1e-20, 12345.6789015, 0.000001499999, 0.0000015000001,
]


def random_floats() -> list:
    rng = random.Random(RANDOM_SEED)
    out = []
    for i in range(RANDOM_FLOATS):
        mode = i % 6
        if mode == 0:
            out.append(rng.uniform(-1000, 1000))
        elif mode == 1:
            out.append(rng.uniform(-1, 1) * 10 ** rng.randint(-9, 15))
        elif mode == 2:  # near a 6-dp half-way point
            k = rng.randint(-10**9, 10**9)
            out.append((k + 0.5) / 1e6 + rng.choice([-1, 0, 1]) * 1e-13)
        elif mode == 3:
            out.append(rng.randint(-10**6, 10**6) / 10 ** rng.randint(0, 8))
        elif mode == 4:
            out.append(struct.unpack("<d", struct.pack("<Q", rng.getrandbits(64)))[0])
        else:
            out.append(rng.uniform(1e9, 2**53) * rng.choice([-1, 1]))
    return [x for x in out if math.isfinite(x)]


def build_value_cases() -> list:
    cases = []
    for i, x in enumerate(FLOAT_BOUNDARIES):
        cases.append(value_case(f"F{i:03d}", "float_boundary", x))
    for i, x in enumerate(random_floats()):
        cases.append(value_case(f"R{i:04d}", "float_random", x))
    for i, x in enumerate([float("nan"), float("inf"), float("-inf")]):
        cases.append(value_case(f"NF{i}", "non_finite", x, note="Python raises CanonicalizationError"))
    ints = [0, -1, 1, 2**31, 2**53 - 1, 2**53, 2**53 + 1, -(2**53 + 1), 2**53 + 2, INT64_MAX, INT64_MIN,
            2**63, -(2**63) - 1, 10**20]
    for i, n in enumerate(ints):
        cases.append(value_case(f"I{i:02d}", "integer", n))
    json_forms = [
        ("1e3", "exponent integral float"), ("1E-7", "exponent tiny"), ("-0", "negative zero int literal"),
        ("-0.0", "negative zero float"), ("1.0e2", "exponent with fraction"), ("2.5E+1", "exponent plus sign"),
        ("9007199254740993.0", "2^53+1 as float literal (Python rounds to 2^53)"), ("0.1234565", "half-way literal"),
        ("12345678901234567890", "integer beyond int64"), ("9007199254740993", "integer 2^53+1"),
        ("-9223372036854775808", "int64 minimum"), ("1e400", "overflow to infinity"),
        ("[1, 1.0, 1.5, -0.0, 100000000000000000000.0]", "mixed array"),
        ("{\"a\": 1e-05, \"b\": 0.00001, \"c\": 1.00000000000000000001}", "object of equivalent spellings"),
    ]
    for i, (text, note) in enumerate(json_forms):
        value = json.loads(text)
        cases.append(value_case(f"J{i:02d}", "json_number_form", value, json_text=text, note=note))
    strings = {
        "S00": "中文对话：你好，冒险者。",
        "S01": "ascii only",
        "S02": "emoji 🗝️ and 🐉",
        "S03": "non-BMP 𝄞 𠀀",
        "S04": "quote \" and backslash \\ and slash /",
        "S05": "newline\nreturn\rtab\tbackspace\bformfeed\f",
        "S06": "controls \u0000 \u0001 \u001f end",
        "S07": "del \u007f line-sep \u2028 para-sep \u2029",
        "S08": "e\u0301 (decomposed) vs \u00e9 (composed) stay distinct",
        "S09": "\ufeffleading BOM character is data",
        "S10": "",
    }
    for cid, s in strings.items():
        cases.append(value_case(cid, "string", s))
    keys = {"b": 1, "a": 2, "B": 3, "中": 4, "Z": 5, "é": 6, "e\u0301": 7, "😀": 8, "\uffff": 9, "": 10,
            "a\u0000": 11, "10": 12, "9": 13, "区域_已解锁": 14, "\U00010000": 15}
    cases.append(value_case("K00", "unicode_key_order", keys))
    nested = {"z": {"y": [3, {"b": 1, "a": [2, 1]}], "x": None}, "a": [True, False, None, 0, 0.0, "", [], {}]}
    cases.append(value_case("N00", "nested", nested))
    cases.append(value_case("N01", "nested", {"a": [{"b": 1, "a": 2}], "z": {"y": [3, {"a": [2, 1], "b": 1}], "x": None}}))
    return cases


def build_world_cases() -> list:
    cases = []
    w = base_world()
    cases.append(world_case("W00_base", "base", w))
    v = {k: w[k] for k in reversed(list(w))}
    v["runtime_state"] = {"world_flags": {}, "player_state": {"inventory": {"item_key": 1}, "hp": 20, "gold": 10}}
    cases.append(world_case("W01_insertion_order", "dict_insertion_order", v, equals="W00_base"))
    v = copy.deepcopy(w)
    del v["state_stage"]
    cases.append(world_case("W02_missing_state_stage", "missing_vs_default", v, equals="W00_base",
                            note="hash_basis defaults a missing state_stage to S1_POST_PLAYER_ACTION"))
    v = copy.deepcopy(w)
    v["state_stage"] = None
    cases.append(world_case("W03_null_state_stage", "missing_vs_null", v, differs_from="W00_base"))
    v = copy.deepcopy(w)
    del v["content_definitions"]
    cases.append(world_case("W04_missing_content_definitions", "missing_vs_default", v,
                            note="missing content_definitions hashes as {}"))
    v = copy.deepcopy(w)
    v["content_definitions"] = {}
    cases.append(world_case("W05_empty_content_definitions", "missing_vs_default", v,
                            equals="W04_missing_content_definitions"))
    v = copy.deepcopy(w)
    v["runtime_state"]["player_state"]["equipped_weapon_id"] = None
    cases.append(world_case("W06_explicit_null_field", "missing_vs_null", v, differs_from="W00_base",
                            note="explicit null is not the same as an absent key"))
    v = copy.deepcopy(w)
    v["content_definitions"]["items"]["item_key"]["stackable"] = True
    cases.append(world_case("W07_explicit_default_field", "missing_vs_default", v, differs_from="W00_base",
                            note="exclude_unset semantics: an explicitly written default is part of the hash"))
    v = copy.deepcopy(w)
    v["runtime_state"]["world_flags"] = {"f": False, "zero": 0, "empty_list": [], "empty_obj": {}, "empty_str": ""}
    cases.append(world_case("W08_falsy_values", "falsy", v, differs_from="W00_base"))
    v = copy.deepcopy(w)
    v["runtime_state"]["world_flags"] = {"f": 0, "zero": False, "empty_list": {}, "empty_obj": [], "empty_str": None}
    cases.append(world_case("W09_falsy_types_swapped", "falsy", v, differs_from="W08_falsy_values"))
    v = copy.deepcopy(w)
    v["meta"] = {"world_id": "other", "created_at": "1999-01-01T00:00:00Z", "title": "改"}
    v["contract_version"] = "0.0.0"
    v["schema_version"] = "0.0.0"
    v["state_hash"] = "sha256:" + "f" * 64
    v["request_id"] = "not part of a snapshot"
    cases.append(world_case("W10_metadata_excluded", "metadata_excluded", v, equals="W00_base"))
    v = copy.deepcopy(w)
    v["world_version"] = 4
    cases.append(world_case("W11_world_version_changed", "revision", v, differs_from="W00_base"))
    v = copy.deepcopy(w)
    v["runtime_state"]["player_state"]["inventory"]["item_key"] = 2
    cases.append(world_case("W12_world_state_changed", "world_state", v, differs_from="W00_base"))
    v = copy.deepcopy(w)
    v["state_stage"] = "S0_PRE_PLAYER_ACTION"
    cases.append(world_case("W13_stage_s0", "state_stage", v, differs_from="W00_base"))
    v = copy.deepcopy(w)
    v["world_history"]["recent_events"] = [
        {"event_seq": 1, "world_version": 1, "timestamp": "t1", "type": "a", "actor": "player", "region_id": "r", "summary": "一"},
        {"event_seq": 2, "world_version": 2, "timestamp": "t2", "type": "b", "actor": "player", "region_id": "r", "summary": "二"},
    ]
    cases.append(world_case("W14_history_order", "array_order", v))
    v2 = copy.deepcopy(v)
    v2["world_history"]["recent_events"].reverse()
    cases.append(world_case("W15_history_order_reversed", "array_order", v2, differs_from="W14_history_order"))
    v = copy.deepcopy(w)
    v["runtime_state"]["player_state"]["position"] = {"x": 12.0, "y": 9.0000004}
    v2 = copy.deepcopy(w)
    v2["runtime_state"]["player_state"]["position"] = {"x": 12, "y": 9}
    cases.append(world_case("W16_hash_granularity_float", "hash_granularity", v, equals="W17_hash_granularity_int",
                            note="6-dp normalisation makes 9.0000004 and 9 hash-equal; gameplay values still differ"))
    cases.append(world_case("W17_hash_granularity_int", "hash_granularity", v2))
    return cases


def build_document() -> dict:
    original = json.loads(ORIGINAL_VECTORS.read_text(encoding="utf-8"))
    return {
        "format_version": 1,
        "contract_version": HASH_SPEC_VERSION,
        "purpose": "IMP-401 Godot parity: boundary cases beyond the 15 IMP-601 vectors (which are unchanged).",
        "expected_values_source": "backend/app/core/hashing.py (production); never Godot output",
        "random_seed": RANDOM_SEED,
        "value_cases": build_value_cases(),
        "world_cases": build_world_cases(),
        "original_vectors_typed": [{"id": v["id"], "typed": typed(v["input"])} for v in original["vectors"]],
    }


def render(doc: dict) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render(build_document())
    if args.check:
        if not args.out.is_file() or args.out.read_text(encoding="utf-8") != text:
            print(f"Godot boundary vectors are stale or missing: {args.out}")
            return 1
        print(f"Godot boundary vectors up to date: {args.out}")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    doc = json.loads(text)
    print(f"Wrote {len(doc['value_cases'])} value cases and {len(doc['world_cases'])} world cases to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
