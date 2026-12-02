# Unified Data Contracts (`v1.2.0`)

## Authoritative Source of Truth
- **Single Source of Truth**: `contracts/models/*.py` (**Pydantic v2** models).
- **Generated Artifacts**: `contracts/schemas/*.schema.json` (exported automatically via `contracts/export_schemas.py` using Draft 2020-12). Never hand-edit generated JSON Schemas.
- **Business Validation Boundary**: JSON Schema enforces structural types, required fields, enums, and `additionalProperties: false` (`extra="forbid"`). Cross-entity referential integrity, lock-key reachability, immutable history protection, nested write conflict detection, and post-patch scope diff checks are enforced by the deterministic business validators.

## Regenerating Schemas
```bash
/opt/homebrew/bin/python3.14 contracts/export_schemas.py
```
