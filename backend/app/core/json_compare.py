"""
Recursive, JSON-type-aware comparison used to detect silent Pydantic normalisation.

Python equality is not sufficient: `True == 1`, `1 == 1.0` and `"a" == StrEnum("a")`
all hold, and dict equality says nothing about which value changed. This module
classifies every value into a JSON type and compares type first, then value.

Rules:
- JSON types are null, boolean, number, string, array, object; bool is never a number;
- numbers are equal when their canonical hash form is equal (`10` vs `10.0`), which is
  the only normalisation accepted, because the canonical hash cannot observe it;
- strings must be identical (whitespace stripping is a change);
- objects must have the same key set; arrays the same length and order;
- non-finite numbers and non-JSON Python objects are reported, never ignored.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, List, Mapping

from app.core.hashing import canonical_json_bytes

_ABSENT = "<absent>"


@dataclass(frozen=True)
class JsonDifference:
    path: str
    kind: str  # TYPE_CHANGED | VALUE_CHANGED | KEY_ADDED | KEY_REMOVED | LENGTH_CHANGED | UNSUPPORTED_VALUE
    original: Any
    normalized: Any

    def as_dict(self) -> dict:
        return {"path": self.path, "kind": self.kind, "original": _describe(self.original), "normalized": _describe(self.normalized)}


def json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, (list, tuple)):
        return "array"
    if isinstance(value, Mapping):
        return "object"
    return f"unsupported:{type(value).__name__}"


def _describe(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    return f"<{json_type(value)}>"


def _join(path: str, key: Any) -> str:
    return f"{path}.{key}" if path else str(key)


def json_type_aware_diff(original: Any, normalized: Any, path: str = "", limit: int = 100) -> List[JsonDifference]:
    """All differences between `original` (raw JSON) and `normalized` (model dump), up to `limit`."""
    out: List[JsonDifference] = []
    _diff(original, normalized, path, out, limit)
    return out


def _diff(a: Any, b: Any, path: str, out: List[JsonDifference], limit: int) -> None:
    if len(out) >= limit:
        return
    ta, tb = json_type(a), json_type(b)
    if ta.startswith("unsupported") or tb.startswith("unsupported"):
        out.append(JsonDifference(path, "UNSUPPORTED_VALUE", a, b))
        return
    if ta != tb:
        out.append(JsonDifference(path, "TYPE_CHANGED", a, b))
        return
    if ta == "number":
        if not (math.isfinite(a) and math.isfinite(b)) or canonical_json_bytes(a) != canonical_json_bytes(b):
            out.append(JsonDifference(path, "VALUE_CHANGED", a, b))
        return
    if ta == "object":
        for k in a:
            if k not in b:
                out.append(JsonDifference(_join(path, k), "KEY_REMOVED", a[k], _ABSENT))
            else:
                _diff(a[k], b[k], _join(path, k), out, limit)
        for k in b:
            if k not in a:
                out.append(JsonDifference(_join(path, k), "KEY_ADDED", _ABSENT, b[k]))
        return
    if ta == "array":
        if len(a) != len(b):
            out.append(JsonDifference(path, "LENGTH_CHANGED", len(a), len(b)))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out, limit)
        return
    if a != b:
        out.append(JsonDifference(path, "VALUE_CHANGED", a, b))
