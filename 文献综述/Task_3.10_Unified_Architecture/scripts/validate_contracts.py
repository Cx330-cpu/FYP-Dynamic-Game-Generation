#!/usr/bin/env python3
"""scripts/validate_contracts.py — Verifies 1:1 sync between Pydantic v2 models and exported JSON Schemas."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contracts.models import CONTRACT_REGISTRY, CONTRACT_VERSION


def main() -> int:
    schemas_dir = ROOT / "contracts" / "schemas"
    errors = []
    checked = 0
    for name, cls in CONTRACT_REGISTRY.items():
        path = schemas_dir / f"{name}.schema.json"
        if not path.exists():
            errors.append(f"Missing schema file: {path.name}")
            continue
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        expected = cls.model_json_schema()
        expected["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        expected["$id"] = f"https://fyp-dgg.local/schemas/v{CONTRACT_VERSION}/{name}.schema.json"
        expected["x-contract-version"] = CONTRACT_VERSION
        if on_disk != expected:
            errors.append(f"Schema drift detected for {name}.schema.json")
        checked += 1

    if errors:
        print(f"FAIL validate_contracts: {len(errors)} errors")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"PASS validate_contracts: {checked}/{len(CONTRACT_REGISTRY)} Pydantic v2 <-> JSON Schema Draft 2020-12 exact match (v{CONTRACT_VERSION})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
