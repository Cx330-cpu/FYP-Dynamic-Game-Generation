"""IMP-602 raw JSON boundary: strict parsing before any contract validation."""
from __future__ import annotations

import pytest

from app.services.raw_json import JsonBoundaryError, parse_json_text


def code_of(text, **kw):
    with pytest.raises(JsonBoundaryError) as exc:
        parse_json_text(text, **kw)
    return exc.value.code


def test_plain_object_parses_without_changes():
    p = parse_json_text('{"a": 1, "b": [true, null, "火"]}')
    assert p.value == {"a": 1, "b": [True, None, "火"]}
    assert p.wrapper_removed is None


@pytest.mark.parametrize("text,code", [
    ('{"a": 1, "a": 2}', "DUPLICATE_KEY"),
    ('{"outer": {"k": 1, "k": 1}}', "DUPLICATE_KEY"),
    ('{"a": NaN}', "NON_FINITE_NUMBER"),
    ('{"a": Infinity}', "NON_FINITE_NUMBER"),
    ('{"a": -Infinity}', "NON_FINITE_NUMBER"),
    ('{"a": 1} {"b": 2}', "MULTIPLE_TOP_LEVEL_VALUES"),
    ('{"a": 1} trailing', "MULTIPLE_TOP_LEVEL_VALUES"),
    ('{"a": 1', "INVALID_JSON"),
    ("{'a': 1}", "INVALID_JSON"),
    ('[1, 2]', "WRONG_TOP_LEVEL_TYPE"),
    ("   ", "EMPTY_INPUT"),
    ('{"a": "\\ud800"}', "INVALID_UNICODE"),
])
def test_rejections(text, code):
    assert code_of(text) == code


def test_size_and_depth_limits():
    assert code_of('{"a": "' + "x" * 200 + '"}', max_bytes=100) == "INPUT_TOO_LARGE"
    deep = '{"a":' * 70 + "1" + "}" * 70
    assert code_of(deep, max_depth=64) == "NESTING_TOO_DEEP"


def test_single_whole_document_fence_is_removed_and_recorded():
    p = parse_json_text('```json\n{"a": 1}\n```')
    assert p.value == {"a": 1}
    assert p.wrapper_removed


@pytest.mark.parametrize("text", [
    'Here you go: {"a": 1}',
    '```json\n{"a": 1}\n```\nextra prose',
    '```json\n{"a": 1}\n```\n```json\n{"b": 2}\n```',
])
def test_no_extraction_from_prose_or_multiple_blocks(text):
    with pytest.raises(JsonBoundaryError):
        parse_json_text(text)


def test_fence_can_be_disallowed():
    with pytest.raises(JsonBoundaryError):
        parse_json_text('```json\n{"a": 1}\n```', allow_code_fence=False)


def test_error_position_reported():
    with pytest.raises(JsonBoundaryError) as exc:
        parse_json_text('{"a": 1, "a": 2}')
    assert exc.value.as_dict()["code"] == "DUPLICATE_KEY"
