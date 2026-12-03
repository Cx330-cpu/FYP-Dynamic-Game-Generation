"""
Python <-> Godot exchange boundary (IMP-401).

Godot 4.3 stores integers as int64 and its String cannot hold U+0000, so a JSON value
outside those limits cannot reach the authoritative runtime unchanged. Such a value is
reported here instead of being truncated, rounded or replaced. Supported data:

- integers in [-2**63, 2**63 - 1];
- finite floats (the canonical hash still rounds them to 6 decimal places);
- strings and object keys without U+0000 (any other Unicode, including Chinese and
  astral-plane characters, is allowed);
- null, booleans, arrays and objects.

NaN and Infinity are reported as well; the canonical hash rejects them independently.
The checker does not change the canonical hash algorithm and never mutates its input.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, List

from app.core.json_compare import _join, json_type

INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1

INTEGER_OUT_OF_INT64_RANGE = "INTEGER_OUT_OF_INT64_RANGE"
NUL_CHARACTER_UNSUPPORTED = "NUL_CHARACTER_UNSUPPORTED"
NON_FINITE_NUMBER = "NON_FINITE_NUMBER"
UNSUPPORTED_VALUE = "UNSUPPORTED_VALUE"


@dataclass(frozen=True)
class ExchangeViolation:
    path: str
    code: str
    detail: str

    def as_dict(self) -> dict:
        return {"path": self.path, "code": self.code, "detail": self.detail}


def godot_exchange_violations(value: Any, path: str = "", limit: int = 100) -> List[ExchangeViolation]:
    """Every value under `value` that Godot cannot represent exactly, up to `limit`."""
    out: List[ExchangeViolation] = []
    _walk(value, path, out, limit)
    return out


def is_godot_exchangeable(value: Any) -> bool:
    return not godot_exchange_violations(value, limit=1)


def _walk(value: Any, path: str, out: List[ExchangeViolation], limit: int) -> None:
    if len(out) >= limit:
        return
    kind = json_type(value)
    if kind == "number":
        if isinstance(value, float):
            if not math.isfinite(value):
                out.append(ExchangeViolation(path, NON_FINITE_NUMBER, repr(value)))
        elif not INT64_MIN <= value <= INT64_MAX:
            out.append(ExchangeViolation(path, INTEGER_OUT_OF_INT64_RANGE, f"{value} is outside the int64 range"))
    elif kind == "string":
        if "\x00" in value:
            out.append(ExchangeViolation(path, NUL_CHARACTER_UNSUPPORTED, f"U+0000 at offset {value.index(chr(0))}"))
    elif kind == "array":
        for i, item in enumerate(value):
            _walk(item, f"{path}[{i}]", out, limit)
    elif kind == "object":
        for key, item in value.items():
            key_text = str(key)
            if "\x00" in key_text and len(out) < limit:
                out.append(ExchangeViolation(_join(path, repr(key_text)), NUL_CHARACTER_UNSUPPORTED, "U+0000 in object key"))
            _walk(item, _join(path, key_text), out, limit)
    elif kind.startswith("unsupported"):
        out.append(ExchangeViolation(path, UNSUPPORTED_VALUE, kind))
