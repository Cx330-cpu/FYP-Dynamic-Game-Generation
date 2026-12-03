"""
JSON Schema (Draft 2020-12) export for the production v1.2.0 contracts.

The Pydantic models in app.contracts are the only generation source; exported files
must never be edited by hand. Paths are resolved from this module's location, so the
exporter behaves the same from any working directory.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from app.contracts import CONTRACT_REGISTRY
from app.core.version import CONTRACT_VERSION, SCHEMA_DIALECT, SCHEMA_ID_TEMPLATE

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_DIR = BACKEND_ROOT / "schemas"


def schema_filename(name: str) -> str:
    return f"{name}.schema.json"


def build_schema(name: str) -> dict:
    schema = CONTRACT_REGISTRY[name].model_json_schema()
    schema["$schema"] = SCHEMA_DIALECT
    schema["$id"] = SCHEMA_ID_TEMPLATE.format(version=CONTRACT_VERSION, name=name)
    schema["x-contract-version"] = CONTRACT_VERSION
    return schema


def render_schema(schema: dict) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def build_all_schemas() -> Dict[str, dict]:
    return {name: build_schema(name) for name in CONTRACT_REGISTRY}


def export_all_schemas(out_dir: Path = DEFAULT_SCHEMA_DIR) -> List[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, schema in build_all_schemas().items():
        path = out_dir / schema_filename(name)
        path.write_text(render_schema(schema), encoding="utf-8")
        written.append(path)
    return written


def check_schemas(schema_dir: Path = DEFAULT_SCHEMA_DIR) -> List[str]:
    """Return a list of drift messages; empty means the directory matches the live models exactly."""
    schema_dir = Path(schema_dir)
    problems: List[str] = []
    expected = build_all_schemas()
    for name, schema in expected.items():
        path = schema_dir / schema_filename(name)
        if not path.is_file():
            problems.append(f"missing: {path.name}")
            continue
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        if on_disk != schema:
            problems.append(f"structural drift: {path.name}")
        elif path.read_text(encoding="utf-8") != render_schema(schema):
            problems.append(f"formatting drift: {path.name}")
    expected_files = {schema_filename(n) for n in expected}
    for path in sorted(schema_dir.glob("*.schema.json")):
        if path.name not in expected_files:
            problems.append(f"unexpected file: {path.name}")
    return problems
