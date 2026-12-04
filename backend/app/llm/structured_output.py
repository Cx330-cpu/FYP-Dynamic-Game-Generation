"""
Provider schema adaptation for structured output.

The authoritative contract is always the full Pydantic model; the schema sent to a provider
is only a hint. Native strict JSON-schema mode (OpenAI `response_format.type=json_schema`,
`strict=true`) supports a subset of JSON Schema: every object must be closed
(`additionalProperties: false`) and list every property as required. A model that needs
open maps (`Dict[str, X]`, e.g. ContentUpdateBundle.patch or WorldContext dicts) or optional
properties with defaults cannot be expressed losslessly, so the request falls back to
`json_object` mode with the full schema in the prompt, and the adaptation is recorded.
No business constraint is removed from the authoritative model to make it fit.
"""
from __future__ import annotations

import copy
import json
from typing import Any, Dict, List, Optional, Tuple, Type

from pydantic import BaseModel

_STRICT_UNSUPPORTED_KEYWORDS = ("default", "patternProperties", "propertyNames", "unevaluatedProperties", "dependentRequired",
                                "dependentSchemas", "if", "then", "else", "not")


def _strict_issues(schema: Any, path: str, issues: List[str]) -> None:
    if isinstance(schema, dict):
        if schema.get("type") == "object" or "properties" in schema:
            ap = schema.get("additionalProperties", True)
            if ap is not False:
                issues.append(f"{path or '/'}: object is open (additionalProperties={'schema' if isinstance(ap, dict) else ap})")
            props = set((schema.get("properties") or {}).keys())
            req = set(schema.get("required") or [])
            if props - req:
                issues.append(f"{path or '/'}: optional properties {sorted(props - req)}")
        for kw in _STRICT_UNSUPPORTED_KEYWORDS:
            if kw in schema:
                issues.append(f"{path or '/'}: keyword '{kw}'")
        for key, value in schema.items():
            if key in ("properties", "$defs"):
                for name, sub in (value or {}).items():
                    _strict_issues(sub, f"{path}/{key}/{name}", issues)
            elif key in ("items", "additionalProperties") and isinstance(value, dict):
                _strict_issues(value, f"{path}/{key}", issues)
            elif key in ("anyOf", "oneOf", "allOf") and isinstance(value, list):
                for i, sub in enumerate(value):
                    _strict_issues(sub, f"{path}/{key}/{i}", issues)


def contract_schema(model: Type[BaseModel]) -> Dict[str, Any]:
    return model.model_json_schema(mode="validation")


def build_response_format(model: Type[BaseModel], mode: str) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """(response_format to send or None, adaptation record)."""
    schema = contract_schema(model)
    record: Dict[str, Any] = {"requested_mode": mode, "schema_name": model.__name__}
    if mode == "json_schema":
        issues: List[str] = []
        _strict_issues(schema, "", issues)
        if not issues:
            strict_schema = copy.deepcopy(schema)
            record.update(effective_mode="json_schema", strict=True, unsupported_features=[])
            return ({"type": "json_schema", "json_schema": {"name": model.__name__[:64], "schema": strict_schema, "strict": True}}, record)
        record.update(effective_mode="json_object", strict=False, unsupported_features=issues[:50],
                      note="strict json_schema cannot express this contract losslessly; full schema sent in the prompt "
                           "and the full Pydantic contract validates the output")
        return {"type": "json_object"}, record
    if mode == "json_object":
        record.update(effective_mode="json_object", strict=False, unsupported_features=[])
        return {"type": "json_object"}, record
    record.update(effective_mode="prompt_json", strict=False, unsupported_features=[])
    return None, record


def schema_text(model: Type[BaseModel]) -> str:
    return json.dumps(contract_schema(model), ensure_ascii=False, sort_keys=True)
