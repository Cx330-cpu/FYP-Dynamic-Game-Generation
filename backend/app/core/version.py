"""Unified contract version identifiers (mirrors Task 3.10 contracts/contract_version.json)."""
from __future__ import annotations

# v1.2.1 (IMP-401) is a compatible relaxation of v1.2.0: EngineCapabilities.valid_npc_prefabs,
# allowed_condition_predicates, allowed_effect_ops and allowed_patch_ops may be empty.
# Every valid v1.2.0 document is a valid v1.2.1 document.
CONTRACT_VERSION = "1.2.1"
SCHEMA_VERSION = "1.2.1"
SUPPORTED_CONTRACT_VERSIONS = ("1.2.0", "1.2.1")
# The canonical hash specification is unchanged since v1.2.0 and does not cover
# contract_version or schema_version.
HASH_SPEC_VERSION = "1.2.0"
SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_ID_TEMPLATE = "https://fyp-dgg.local/schemas/v{version}/{name}.schema.json"


def version_info() -> dict:
    return {
        "contract_version": CONTRACT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "schema_dialect": SCHEMA_DIALECT,
    }
