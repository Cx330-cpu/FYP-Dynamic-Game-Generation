"""
Strict JSON text boundary for untrusted external input (LLM output, future HTTP bodies).

`parse_json_text` turns text into JSON values without any repair:
- duplicate object keys, NaN/Infinity tokens, lone surrogates, trailing data or a second
  top-level value, a wrong top-level type, and inputs beyond the size or nesting limits
  are rejected with a classified error;
- truncated output surfaces as INVALID_JSON with the decoder position;
- no fragment is ever extracted from surrounding prose.

Wrapper policy (identical for every caller and architecture): exactly one Markdown code
fence enclosing the whole document (```json ... ``` or ``` ... ```, surrounding whitespace
only) may be removed, and the removal is reported as `wrapper_removed`. Nothing else is
stripped, inferred or completed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple

DEFAULT_MAX_BYTES = 2_000_000
DEFAULT_MAX_DEPTH = 64

INVALID_JSON = "INVALID_JSON"
DUPLICATE_KEY = "DUPLICATE_KEY"
NON_FINITE_NUMBER = "NON_FINITE_NUMBER"
INVALID_UNICODE = "INVALID_UNICODE"
MULTIPLE_TOP_LEVEL_VALUES = "MULTIPLE_TOP_LEVEL_VALUES"
WRONG_TOP_LEVEL_TYPE = "WRONG_TOP_LEVEL_TYPE"
INPUT_TOO_LARGE = "INPUT_TOO_LARGE"
NESTING_TOO_DEEP = "NESTING_TOO_DEEP"
EMPTY_INPUT = "EMPTY_INPUT"

_FENCE = re.compile(r"\A\s*```(?:json|JSON)?[ \t]*\r?\n(?P<body>.*?)\r?\n```\s*\Z", re.DOTALL)


class JsonBoundaryError(ValueError):
    def __init__(self, code: str, message: str, position: Optional[int] = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.position = position

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "position": self.position}


@dataclass(frozen=True)
class ParsedJson:
    value: Any
    raw_text: str
    parsed_text: str
    wrapper_removed: Optional[str] = None
    notes: List[str] = field(default_factory=list)


def _pairs_hook(pairs: List[Tuple[str, Any]]) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise JsonBoundaryError(DUPLICATE_KEY, f"duplicate object key {key!r}")
        out[key] = value
    return out


def _reject_constant(token: str) -> Any:
    raise JsonBoundaryError(NON_FINITE_NUMBER, f"non-standard JSON constant {token}")


def _depth(value: Any, limit: int) -> int:
    stack = [(value, 1)]
    deepest = 0
    while stack:
        cur, d = stack.pop()
        if isinstance(cur, (dict, list)):
            deepest = max(deepest, d)
            if deepest > limit:
                return deepest
            children = cur.values() if isinstance(cur, dict) else cur
            stack.extend((c, d + 1) for c in children)
    return deepest


def _check_unicode(value: Any) -> None:
    stack = [value]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            try:
                cur.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise JsonBoundaryError(INVALID_UNICODE, f"string contains an unpaired surrogate ({exc.reason})")
        elif isinstance(cur, dict):
            stack.extend(cur.keys())
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def strip_code_fence(text: str) -> Tuple[str, Optional[str]]:
    match = _FENCE.match(text)
    if not match:
        return text, None
    return match.group("body"), "markdown_code_fence"


def parse_json_text(
    text: Any,
    *,
    expected_top_level: Optional[type] = dict,
    allow_code_fence: bool = True,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> ParsedJson:
    """Parse `text` (str or UTF-8 bytes) strictly; raise JsonBoundaryError on any violation."""
    if isinstance(text, (bytes, bytearray)):
        if len(text) > max_bytes:
            raise JsonBoundaryError(INPUT_TOO_LARGE, f"{len(text)} bytes exceeds the limit of {max_bytes}")
        try:
            text = bytes(text).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise JsonBoundaryError(INVALID_UNICODE, f"input is not valid UTF-8 ({exc.reason})", exc.start)
    if not isinstance(text, str):
        raise JsonBoundaryError(INVALID_JSON, f"expected text, got {type(text).__name__}")
    raw_text = text
    size = len(text.encode("utf-8", errors="surrogatepass"))
    if size > max_bytes:
        raise JsonBoundaryError(INPUT_TOO_LARGE, f"{size} bytes exceeds the limit of {max_bytes}")
    wrapper = None
    if allow_code_fence:
        text, wrapper = strip_code_fence(text)
    if not text.strip():
        raise JsonBoundaryError(EMPTY_INPUT, "no JSON content")

    decoder = json.JSONDecoder(object_pairs_hook=_pairs_hook, parse_constant=_reject_constant)
    start = len(text) - len(text.lstrip())
    try:
        value, end = decoder.raw_decode(text, start)
    except JsonBoundaryError:
        raise
    except json.JSONDecodeError as exc:
        raise JsonBoundaryError(INVALID_JSON, exc.msg, exc.pos)
    except RecursionError:
        raise JsonBoundaryError(NESTING_TOO_DEEP, "nesting exceeds the interpreter recursion limit")
    if text[end:].strip():
        raise JsonBoundaryError(MULTIPLE_TOP_LEVEL_VALUES, "data after the first top-level JSON value", end)
    if expected_top_level is not None and not isinstance(value, expected_top_level):
        raise JsonBoundaryError(WRONG_TOP_LEVEL_TYPE, f"top-level value is {type(value).__name__}, expected {expected_top_level.__name__}")
    if _depth(value, max_depth) > max_depth:
        raise JsonBoundaryError(NESTING_TOO_DEEP, f"nesting deeper than {max_depth}")
    _check_unicode(value)
    notes = [f"removed {wrapper}"] if wrapper else []
    return ParsedJson(value=value, raw_text=raw_text, parsed_text=text, wrapper_removed=wrapper, notes=notes)
