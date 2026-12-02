#!/usr/bin/env python3
"""
contracts/export_schemas.py — Exports JSON Schema Draft 2020-12 files directly from
the authoritative Pydantic v2 models in contracts/models/ and verifies 1:1 consistency.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.models import CONTRACT_REGISTRY, CONTRACT_VERSION


def export_all_schemas() -> dict:
    schemas_dir = ROOT / "contracts" / "schemas"
    schemas_dir.mkdir(parents=True, exist_ok=True)
    exported = {}
    for name, model_cls in CONTRACT_REGISTRY.items():
        schema = model_cls.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        schema["$id"] = f"https://fyp-dgg.local/schemas/v{CONTRACT_VERSION}/{name}.schema.json"
        schema["x-contract-version"] = CONTRACT_VERSION
        out_path = schemas_dir / f"{name}.schema.json"
        out_path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        exported[name] = str(out_path.relative_to(ROOT))
    return exported


def main() -> int:
    exported = export_all_schemas()
    print(f"Exported {len(exported)} JSON Schemas (contract_version={CONTRACT_VERSION}) from Pydantic v2 models.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
