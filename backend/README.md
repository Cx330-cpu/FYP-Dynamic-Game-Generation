# FYP Dynamic Game Generation — Python Backend

Unified Contract **v1.2.1** backend (IMP-601 foundation, IMP-602 shared Validator and model client). It contains:

- `app/contracts/` — the authoritative Pydantic v2 contracts (22 logical contracts). This is the production
  single source of truth; `docs/Task_3.10_Unified_Architecture/contracts/` is a frozen research reference and
  is never imported.
- `app/core/hashing.py` — the only canonical world-state hash implementation.
- `app/services/patch_processor.py` — pure projection `S1 + ContentUpdateBundle -> CANDIDATE_UNCOMMITTED`.
- `app/services/validator.py` — the shared Layer A/B Validator (IMP-602): one entry point for every architecture.
  Helpers: `raw_json.py` (strict JSON boundary), `contract_input.py`, `references.py`, `validation_rules.py`,
  `functional_validation.py` (symbolic reachability), `semantic_validation.py` (Layer B through the model client).
- `app/llm/` — `ModelClient` (structured output, retries, cancellation, JSONL logs), `ExecutionBudget` (shared
  call/token/cost/time limits), `UsageLedger`, redaction, prompts, and providers (`MockProvider`, OpenAI-compatible SDK adapter).
- `config/llm_profiles.json` — secret-free model profiles (e.g. `deepseek_flash_dev`, a development-only profile).
- `app/main.py` — a minimal FastAPI app (`GET /v1/health`, `GET /v1/contracts/version`).
- `schemas/` — 22 JSON Schemas (Draft 2020-12) generated from the models. Do not edit by hand.
- `test_vectors/canonical_hash_vectors.json` — cross-language hash vectors for the Godot side (IMP-401).

Added since IMP-602 (current state 2026-12-05):

- IMP-701: `app/api/world_update.py`, which serves `POST /v1/world/update` as an asynchronous job with poll and cancel. It runs the single-agent baseline G1 (`app/services/single_agent.py`): prompt → strict JSON → BaselineProposal → B0 → Shared Validator → envelope. The Godot side performs CAS, staging and the atomic S2 commit.
- IMP-702: Human Output Control (`app/services/g1_replay.py`). `FYP_G1_MODE=replay` with `FYP_G1_REPLAY_SCRIPT=<script.json>` feeds scripted raw responses through the same chain, accounted as `MOCK_MODEL_CALL` with no upstream call. Job responses and audits carry `generation_source` (`ARCHIVED_MODEL_OUTPUT`, `HUMAN_CORRECTED_MODEL_OUTPUT`, `HUMAN_AUTHORED_CONTROL`, `MOCK_PLAYTEST_OUTPUT`). `FYP_G1_MODE` is `mock` (default), `replay` or `real`; real mode keeps the IMP-701 single-call guards.
- Playtest launcher with zero real calls: `fyp/tests/imp702/start_playtest.zsh` (see `fyp/docs/phase7/IMP-702_Manual_Playtest_Guide.md`).

Not implemented here: agents, Manager, scheduler (IMP-801), repair (IMP-901), experiment runner (IMP-1001).
There is no HTTP endpoint for the Validator or the model client on their own.

## Environment

| Item | Value |
|---|---|
| Supported Python | CPython 3.13 and 3.14 (`requires-python = ">=3.13"`); tested on 3.13.18 and 3.14.9. 3.11/3.12 are not tested |
| Runtime deps | `fastapi`, `pydantic>=2.10,<3`, `uvicorn`, `openai>=3.63,<4.0` (SDK `max_retries=0`; the client owns retries) |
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
backend/.venv/bin/python backend/scripts/render_decision_register.py [--check]  # fyp/docs/research_decision_register.md
backend/.venv/bin/python backend/scripts/run_imp602_demos.py          # validator + mock model-client demos -> fyp/results/phase6/imp602/
backend/.venv/bin/python backend/scripts/llm_smoke_test.py            # real smoke tests; blocked unless authorised (below)
backend/.venv/bin/python backend/scripts/replay_semantic_evidence.py  # offline re-check of a recorded real semantic output
backend/.venv/bin/python backend/scripts/semantic_prompt_v2_check.py --preflight-only
                                                                      # U-18: offline input-identity check; without the flag
                                                                      # it sends the single authorised prompt-v2 request
backend/.venv/bin/python backend/scripts/collect_imp602_artefacts.py --python backend/.venv/bin/python --python backend/.venv314/bin/python
                                                                      # pytest + checks -> named IMP-602 artefacts
cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Tests, demos and every check script need no API key and make no network call (the SDK adapter is tested
against an in-process `httpx2.MockTransport`). `.env.example` lists variable names only; the backend reads
environment variables and never loads a `.env` file.

## Real model calls (researcher authorisation required)

Paid calls are blocked unless `FYP_LLM_REAL_CALLS=1` and the key variable named by the profile
(`FYP_LLM_API_KEY`) are set in the shell. Otherwise a `REAL_MODEL_CALL_BLOCKED` record is written and nothing is sent.
Enter the key so that it never reaches shell history or the repository (zsh, from the repository root):

```zsh
( read -rs "FYP_LLM_API_KEY?API key (input hidden): "; echo; export FYP_LLM_API_KEY FYP_LLM_REAL_CALLS=1; backend/.venv/bin/python backend/scripts/llm_smoke_test.py )
```

The smoke script uses one shared `ExecutionBudget` (at most 5 requests including retries, 1 retry, concurrency 1,
2048 output tokens per request, 8192 in total, USD 0.10 estimated cost cap). Keys are redacted from every log and
result file. `deepseek_flash_dev` (DeepSeek `deepseek-flash`, `json_object` output, thinking disabled through
`extra_body`) is a development profile only; the formal experiment model is not chosen (DEC-U10 open).

U-18 prompt-v2 check (one authorised request, no retry, round-1 input; refuses to run again once
`fyp/results/phase6/imp602/real_semantic_v2/attempt_lock.json` exists):

```zsh
( read -rs "FYP_LLM_API_KEY?API key (input hidden): "; echo; export FYP_LLM_API_KEY FYP_LLM_REAL_CALLS=1; backend/.venv/bin/python backend/scripts/semantic_prompt_v2_check.py )
```

## Validator

```python
from app.services.validator import validate_update, avalidate_update, SYNTHETIC_TEST_CAPABILITIES
result = validate_update(world_context_json, bundle_json)       # raw JSON text or dicts; models get RAW_INPUT_UNAVAILABLE
report = result.validation_report                               # v1.2.1 ValidationReport (+ ConflictRecords)
```

Stage order: input contracts → base snapshot (hash, stage, CAS) → PatchProcessor → referential integrity →
engine compatibility → world-state integrity → functional (symbolic reachability) → optional semantic (Layer B).
A failed prerequisite marks later stages `NOT_EXECUTED`; an inconclusive functional or semantic result is never a pass.
Problems already present in S1 are reported as `INFO`, not blamed on the candidate. The Validator never repairs,
rewrites or commits anything. Against the real EngineCapabilities (empty `allowed_patch_ops`) every effective
change is rejected; positive-path demos use the labelled `SYNTHETIC_TEST_CAPABILITIES` profile.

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
defeated encounter reset, completed quest reversal) and reachability checks are done by the shared Validator
(`app/services/validator.py`), and Godot performs the authoritative CAS and atomic commit.

### G1 playable opening

The real adventure launcher defaults to Prompt 1.3 and accounting-only mode (`FYP_G1_UNCAPPED_ADVENTURE=1`). The opening regenerates until a playable update commits or the player cancels. Both opening and continuation record calls, tokens and costs without local session, call-count, input-token or cost caps. Request timeouts and the provider response-length setting still apply. Use `--bounded --max-calls N --max-cost-usd X` for research budgets, with `--opening-attempts 1` for a single-attempt opening. Real adventure jobs check opening paths after the Shared Validator. The client verifies a witness in the staged scene before committing. The offline launcher `fyp/tests/imp702/start_playtest.zsh g1-opening` enables the same gate explicitly for an archived replay.

The audit saves the model output contract, prompt version, raw response, B0, and the typed conversion's operation and runtime-path mapping. The validator report, resolved bundle, and Godot S2 can be joined by request and bundle IDs. The session ledger distinguishes actual calls, budget refusals and unsettled provider usage. See the IMP-702 implementation report for evidence and operating commands.
