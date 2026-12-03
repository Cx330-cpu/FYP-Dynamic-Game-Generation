#!/usr/bin/env python3
"""
Export (or check) the 22 v1.2.0 JSON Schemas from the production Pydantic models.

    python backend/scripts/export_schemas.py            # write backend/schemas/
    python backend/scripts/export_schemas.py --check    # exit 1 if backend/schemas/ drifted
    python backend/scripts/export_schemas.py --out DIR  # write to another directory
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from app.contracts.schema_export import DEFAULT_SCHEMA_DIR, check_schemas, export_all_schemas
from app.core.version import CONTRACT_VERSION


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_SCHEMA_DIR, help="schema directory")
    parser.add_argument("--check", action="store_true", help="verify instead of writing")
    args = parser.parse_args(argv)

    if args.check:
        problems = check_schemas(args.out)
        for p in problems:
            print(p)
        if problems:
            print(f"Schema check FAILED: {len(problems)} problem(s) in {args.out}")
            return 1
        print(f"Schema check OK: {args.out} matches the live v{CONTRACT_VERSION} models")
        return 0

    written = export_all_schemas(args.out)
    print(f"Exported {len(written)} JSON Schemas (contract_version={CONTRACT_VERSION}) to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
