"""Unified contract version identifiers (mirrors Task 3.10 contracts/contract_version.json)."""
from __future__ import annotations

CONTRACT_VERSION = "1.2.0"
SCHEMA_VERSION = "1.2.0"
SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_ID_TEMPLATE = "https://fyp-dgg.local/schemas/v{version}/{name}.schema.json"


def version_info() -> dict:
    return {
        "contract_version": CONTRACT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "schema_dialect": SCHEMA_DIALECT,
    }
