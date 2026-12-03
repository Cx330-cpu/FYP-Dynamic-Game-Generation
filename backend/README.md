# FYP Dynamic Game Generation — Python Backend

Unified Contract **v1.2.0** backend foundation (IMP-601). It contains:

- `app/contracts/` — the authoritative Pydantic v2 contracts (22 logical contracts). This is the production
  single source of truth; `docs/Task_3.10_Unified_Architecture/contracts/` is a frozen research reference and
  is never imported.
- `app/core/hashing.py` — the only canonical world-state hash implementation.
- `app/services/patch_processor.py` — pure projection `S1 + ContentUpdateBundle -> CANDIDATE_UNCOMMITTED`.
- `app/main.py` — a minimal FastAPI app (`GET /v1/health`, `GET /v1/contracts/version`).
- `schemas/` — 22 JSON Schemas (Draft 2020-12) generated from the models. Do not edit by hand.
- `test_vectors/canonical_hash_vectors.json` — cross-language hash vectors for the Godot side (IMP-401).

Not implemented here: Godot integration, LLM clients, agents, scheduler, Validator (IMP-602), repair, experiments.

## Environment

| Item | Value |
|---|---|
| Supported Python | CPython 3.13 and 3.14 (`requires-python = ">=3.13"`); tested on 3.13.18 and 3.14.9. 3.11/3.12 are not tested |
| Runtime deps | `fastapi`, `pydantic>=2.10,<3`, `uvicorn` |
| Dev deps (`[dev]`) | `pytest`, `httpx`, `jsonschema` |
| Exact tested environment | `requirements-lock.txt` (all direct and transitive packages, identical on 3.13 and 3.14) |

Reproducible install (recommended):

```bash
cd backend
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m pip install --no-deps -e ".[dev]"
```

`pip install -e ".[dev]"` alone also works but resolves the newest versions allowed by `pyproject.toml`.

## Commands (all work from any working directory)

```bash
backend/.venv/bin/python -m pytest backend/tests -q        # or: cd backend && .venv/bin/python -m pytest
backend/.venv/bin/python backend/scripts/export_schemas.py            # regenerate backend/schemas/
backend/.venv/bin/python backend/scripts/export_schemas.py --check    # fail on schema drift
backend/.venv/bin/python backend/scripts/generate_hash_vectors.py [--check]
backend/.venv/bin/python backend/scripts/run_integration_check.py    # S1 -> candidate data chain
backend/.venv/bin/python backend/scripts/render_issue_register.py [--check]  # fyp/docs/development_issue_register.md
cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

No API key or `.env` is needed. `.env.example` documents only host and port.

## Importing

```python
from app.contracts import WorldSnapshot, WorldContext, PlayerObservation, ContentUpdateBundle, CONTRACT_REGISTRY
from app.core.hashing import compute_world_state_hash, verify_world_state_hash, canonicalize_world_state
from app.services.patch_processor import process_bundle, PatchStatus
```

## Canonical hash

Basis: `world_version`, `state_stage`, `content_definitions`, `runtime_state`, `world_history`.
Excluded: everything else (`state_hash`, `contract_version`, `schema_version`, `meta`).
Dict keys are sorted recursively and list order is kept. Floats are rounded to 6 dp, and an integral result
is written as an int (so GDScript `10.0` becomes `10`). NaN and Infinity are rejected. The JSON is UTF-8 with
`ensure_ascii=False` and `(",", ":")` separators, hashed as `"sha256:" + hex`.

## PatchProcessor contract

`process_bundle(world, bundle, *, protected_paths=())` never mutates its inputs and returns a `PatchResult`:

| Status | Meaning | Candidate |
|---|---|---|
| `CANDIDATE_STRUCTURALLY_VALID` | applied and full `WorldSnapshot` validation passed | yes, `CANDIDATE_UNCOMMITTED` |
| `NO_UPDATE_DECLARED` | bundle has no non-noop operations and no runtime adjustments | no |
| `NO_EFFECTIVE_CHANGE` | operations applied but produced no state difference | no |
| `REJECTED_INVALID_INPUT` | invalid models, Pydantic would normalise raw input, invalid `protected_paths`, wrong contract version, non-S1 base, S1 hash mismatch | no |
| `REJECTED_STALE_WORLD` | `base_world_version` / `base_state_hash` differ from S1 | no |
| `REJECTED_PATCH_ERROR` | temp-ID, runtime-path, protected-path, missing/duplicate target errors | no |
| `REJECTED_WRITE_CONFLICT` | overlapping writes with different values (no last-write-wins) | no |
| `REJECTED_CANDIDATE_INVALID` | projected world fails `WorldSnapshot` validation or Pydantic would normalise values | no |

Protection: `SYSTEM_PROTECTED_PATHS` (`runtime_state.player_state.hp`, `.gold`, `.inventory`) always apply.
`protected_paths` (full dot-paths from the `WorldSnapshot` root, e.g. `EngineCapabilities.immutable_paths`)
can only add to them. Writes equal to, below or above a protected path are rejected, including parent
replacement and entity removal. Contract metadata, `world_version`, `state_stage`, `state_hash`, `meta` and
`world_history` cannot be written at all: operations only target `content_definitions.<domain>.<id>` and
runtime adjustments only `RuntimeState` roots.

Normalisation: raw JSON inputs and the projected candidate are compared with their Pydantic dump by a
recursive JSON-type-aware comparison (`app/core/json_compare.py`). Any coercion (`"10"`→`10`, `1`↔`true`,
whitespace stripping) is rejected; only canonical number forms (`10.0`→`10`) are accepted. Pre-built models
have lost their raw JSON, so they get a `RAW_INPUT_UNAVAILABLE` warning; API and LLM boundaries must pass raw JSON.

Issues are tracked only in `fyp/docs/development_issue_register.json`.

"Structurally valid" is not "ready to commit". Semantic, cross-domain, S1-dependent player-outcome (dead NPC revival,
defeated encounter reset, completed quest reversal) and reachability checks belong to the IMP-602 Validator, and Godot performs the authoritative CAS and atomic commit.
