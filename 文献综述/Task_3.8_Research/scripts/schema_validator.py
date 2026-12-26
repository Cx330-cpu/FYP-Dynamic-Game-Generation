#!/usr/bin/env python3
"""
Formal JSON Schema Draft 2020-12 validator.
Uses `jsonschema` if installed; otherwise executes a strict pure-Python
Draft 2020-12 validator covering type, required, additionalProperties,
properties, enum, minimum, maximum, minLength, minItems, pattern, items,
and union types (e.g., ["object", "null"]).
"""

import re
from typing import Any, Dict, List

try:
    import jsonschema  # type: ignore
    HAS_JSONSCHEMA = True
except ImportError:
    jsonschema = None
    HAS_JSONSCHEMA = False


def _check_type(value: Any, expected: Any) -> bool:
    if isinstance(expected, list):
        return any(_check_type(value, t) for t in expected)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return False


def _validate_node(instance: Any, schema: Dict[str, Any], path: str, errors: List[str]) -> None:
    if "type" in schema:
        if not _check_type(instance, schema["type"]):
            errors.append(f"{path}: expected type {schema['type']}, got {type(instance).__name__}")
            return

    if "enum" in schema:
        if instance not in schema["enum"]:
            errors.append(f"{path}: value {instance!r} not in enum {schema['enum']}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string length {len(instance)} < minLength {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: string {instance!r} does not match pattern {schema['pattern']!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: value {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: value {instance} > maximum {schema['maximum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: array length {len(instance)} < minItems {schema['minItems']}")
        if "items" in schema:
            for idx, item in enumerate(instance):
                _validate_node(item, schema["items"], f"{path}[{idx}]", errors)

    if isinstance(instance, dict):
        required = schema.get("required", [])
        for req_key in required:
            if req_key not in instance:
                errors.append(f"{path}: missing required property {req_key!r}")

        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for key, val in instance.items():
            if key in props:
                _validate_node(val, props[key], f"{path}.{key}", errors)
            elif addl is False:
                errors.append(f"{path}: additional property {key!r} is not allowed")
            elif isinstance(addl, dict):
                _validate_node(val, addl, f"{path}.{key}", errors)


def validate_against_schema(instance: Any, schema: Dict[str, Any]) -> List[str]:
    """Validate instance against JSON Schema. Returns list of error strings (empty = valid)."""
    if HAS_JSONSCHEMA:
        validator = jsonschema.Draft202012Validator(schema)
        return [f"{'/'.join(str(p) for p in err.path) or '$'}: {err.message}" for err in validator.iter_errors(instance)]
    errors: List[str] = []
    _validate_node(instance, schema, "$", errors)
    return errors


def validator_backend_name() -> str:
    return f"jsonschema ({jsonschema.__version__})" if HAS_JSONSCHEMA else "pure-python Draft 2020-12 subset validator"
