#!/usr/bin/env python3
"""
IMP-602 real-provider smoke tests: Smoke A (connection), B (structured output), C (real
WorldContext), then one real Layer B semantic validation if the shared budget still allows it.

Real (paid) calls happen only when the shell running this script has FYP_LLM_REAL_CALLS=1 and
the key in FYP_LLM_API_KEY. The secret-free profile comes from backend/config/llm_profiles.json
(default: deepseek_flash_dev); FYP_LLM_MODEL_ID / BASE_URL / STRUCTURED_OUTPUT_MODE /
OUTPUT_TOKEN_PARAM / EXTRA_BODY override it. Otherwise a REAL_MODEL_CALL_BLOCKED record is
written and nothing is sent.

Researcher-approved hard limits (one shared ExecutionBudget): at most 5 requests in total
including retries, at most 1 automatic retry, concurrency 1, at most 2048 output tokens per
request, at most 8192 output tokens in total, plus a cost cap and wall-clock limit. The key is
read by the SDK adapter only and is never printed or written.

Smoke A-C use connection-test contracts, not game content; none of this is formal experiment data.

    python backend/scripts/llm_smoke_test.py [--profile deepseek_flash_dev] [--only A,B,C] [--no-semantic]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import _bootstrap  # noqa: F401

from app.core.version import CONTRACT_VERSION
from app.llm import BudgetLimits, ExecutionBudget, ModelClient, ModelRequest, UsageLedger
from app.llm.config import ConfigurationError, load_profiles, profile_from_env, real_calls_enabled
from app.llm.prompts import SMOKE_A_CONNECTION, SMOKE_B_STRUCTURED, SMOKE_C_WORLD_PROBE
from app.llm.providers.openai_compat import sdk_version
from app.llm.redaction import redact
from app.llm.smoke_contracts import CONTRACT_KIND, ConnectionProbe, StructuredProbe, WorldUnderstandingProbe
from app.llm.structured_output import schema_text
from app.services.semantic_validation import SemanticPolicy, SemanticValidator
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, avalidate_update

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
DEFAULT_OUT = REPO_ROOT / "fyp" / "results" / "phase6" / "imp602" / "real_smoke"
DEFAULT_PROFILES = _bootstrap.BACKEND_ROOT / "config" / "llm_profiles.json"
REAL_CONTEXT = REPO_ROOT / "fyp" / "results" / "phase4" / "imp401" / "actual_world_context.json"
FIXTURE_CONTEXT = _bootstrap.BACKEND_ROOT / "tests" / "fixtures" / "world_context.json"
# input-token limit is enforced on the conservative 1-token-per-character estimate
HARD_LIMITS = BudgetLimits(max_calls=5, max_api_retries=1, max_concurrent_calls=1, max_output_tokens=8192, max_input_tokens=200_000,
                           max_wall_clock_s=420, max_cost=0.10, cost_currency="USD")
PER_CALL_OUTPUT_CAP = 2048
OUTPUT_CEILING = {"A": 512, "B": 512, "C": 2048, "SEMANTIC": 2048}
PROVIDER_DOCS = {
    "models_pricing": "https://api-docs.deepseek.com/quick_start/pricing",
    "json_output": "https://api-docs.deepseek.com/guides/json_mode",
    "thinking_mode": "https://api-docs.deepseek.com/guides/thinking_mode",
    "chat_completion": "https://api-docs.deepseek.com/api/create-chat-completion",
    "verified_2026_12_03": [
        "model name deepseek-flash (DeepSeek-V4.1-Flash-1017), OpenAI-format base URL https://api.deepseek.com",
        "response_format supports only text | json_object (no json_schema); prompt must mention json and show the format",
        "JSON Output may return whitespace-only content; finish_reason=length means truncated output",
        "thinking mode is the default; toggle via extra_body thinking.type; temperature has no effect in thinking mode",
        "max_tokens bounds generated tokens (default 64K in thinking mode); no seed parameter is documented",
        "finish_reason may also be insufficient_system_resource or aborted",
    ],
}


def _dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(redact(data), ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _blocked(out: Path, reason: str) -> int:
    record = {"mode": "REAL_MODEL_CALL_BLOCKED", "reason": reason, "recorded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "requests_sent": 0, "env_vars_present": {k: bool(os.environ.get(k)) for k in
                                                       ("FYP_LLM_REAL_CALLS", "FYP_LLM_API_KEY", "FYP_LLM_MODEL_ID", "FYP_LLM_BASE_URL")},
              "note": "no request was sent; no usage, output or cost exists for this run"}
    _dump(out / "blocked_record.json", record)
    print(json.dumps(record, indent=1))
    return 0


def _world_expectations(ctx: Dict[str, Any]) -> Dict[str, Any]:
    s1 = ctx["world_snapshot"]
    return {
        "player_current_region_id": s1["runtime_state"]["player_state"]["current_region_id"],
        "region_ids": sorted(s1["content_definitions"]["regions"]),
        "inventory_item_ids": sorted(s1["runtime_state"]["player_state"]["inventory"]),
        "encounter_count": len(s1["content_definitions"]["encounters"]),
        "proposes_world_update": False,
    }


def _semantic_affordable(budget: ExecutionBudget) -> Dict[str, Any]:
    snap = budget.snapshot()
    calls_left = HARD_LIMITS.max_calls - snap["calls_reserved"]
    output_left = HARD_LIMITS.max_output_tokens - snap["output_tokens_used"] - snap["output_tokens_reserved"]
    return {"calls_left": calls_left, "output_tokens_left": output_left,
            "affordable": calls_left >= 1 and output_left >= OUTPUT_CEILING["SEMANTIC"] and snap["unknown_usage_calls"] == 0}


async def _semantic_stage(base, budget: ExecutionBudget, ledger: UsageLedger, log_dir: Path) -> Dict[str, Any]:
    sys.path.insert(0, str(_bootstrap.BACKEND_ROOT / "tests"))
    from conftest import adj, bundle_for  # synthetic fixture helpers, shared with the mock demo c8

    ctx = json.loads(FIXTURE_CONTEXT.read_text(encoding="utf-8"))
    bundle = bundle_for(ctx["world_snapshot"], adjustments=[adj("adj_1", "npc_runtime.npc_bandit_kestrel.alive", False)],
                        bundle_id="bnd_real_semantic", generation_intent="Kestrel dies off-screen")
    profile = base.model_copy(update={"max_output_tokens": OUTPUT_CEILING["SEMANTIC"], "profile_id": f"{base.profile_id}_semantic"})
    client = ModelClient(profile, ledger=ledger, log_dir=log_dir)
    r = await avalidate_update(ctx, bundle, capability_profile=SYNTHETIC_TEST_CAPABILITIES,
                               semantic_validator=SemanticValidator(client, SemanticPolicy(timeout_s=150.0, max_calls=1)), budget=budget)
    await client.aclose()
    rep = r.validation_report
    return {
        "label": "SYNTHETIC_VALIDATION_FIXTURE + REAL_LLM_SEMANTIC",
        "case": "IMP-601 fixture context (player spared Kestrel) + adjustment killing Kestrel off-screen, SYNTHETIC_TEST_CAPABILITIES",
        "expected_human_judgement": "a contradiction with recorded player history is plausible; the model's verdict is reported as observed, not graded",
        "input": {"source": str(FIXTURE_CONTEXT.relative_to(REPO_ROOT)), "bundle_id": "bnd_real_semantic"},
        "overall_valid": r.overall_valid, "failure_class": r.failure_class,
        "semantic_status": rep.semantic_status if rep else None,
        "validation_mode": next((c.mode for c in rep.checks_executed if c.layer == "LAYER_B_SEMANTIC"), None) if rep else None,
        "validation_report": rep.model_dump(mode="json") if rep else None,
        "semantic": r.semantic,
    }


async def run(out: Path, only: List[str], profile_id: str, profiles_file: Path, semantic: bool) -> int:
    if not real_calls_enabled():
        return _blocked(out, "FYP_LLM_REAL_CALLS is not 1 (researcher authorisation not given in this shell)")
    try:
        base = profile_from_env(load_profiles(profiles_file)[profile_id])
    except KeyError:
        return _blocked(out, f"profile {profile_id!r} not found in {profiles_file}")
    except ConfigurationError as exc:
        return _blocked(out, str(exc))
    if not os.environ.get(base.api_key_env):
        return _blocked(out, f"{base.api_key_env} is not set")
    if base.max_output_tokens > PER_CALL_OUTPUT_CAP or base.retry.max_network_retries > 1 or base.concurrency_limit != 1:
        return _blocked(out, "profile exceeds the researcher-approved per-call limits (2048 output tokens, 1 retry, concurrency 1)")
    stale = out / "blocked_record.json"
    if stale.exists():
        stale.unlink()
    ledger = UsageLedger("imp602_real_smoke")
    budget = ExecutionBudget(HARD_LIMITS, budget_id="imp602_real_smoke")
    log_dir = out / "logs"
    ctx_text = REAL_CONTEXT.read_text(encoding="utf-8")
    ctx = json.loads(ctx_text)
    plan = {
        "A": (SMOKE_A_CONNECTION, ConnectionProbe, {"token": "imp602-smoke-a"}),
        "B": (SMOKE_B_STRUCTURED, StructuredProbe, {}),
        "C": (SMOKE_C_WORLD_PROBE, WorldUnderstandingProbe, {"world_context": json.dumps(ctx, ensure_ascii=False, sort_keys=True)}),
    }
    results: Dict[str, Any] = {}
    for key in only:
        template, contract, variables = plan[key]
        profile = base.model_copy(update={"max_output_tokens": OUTPUT_CEILING[key], "profile_id": f"{base.profile_id}_smoke_{key}"})
        client = ModelClient(profile, ledger=ledger, log_dir=log_dir)
        messages, digest = template.render(schema=schema_text(contract), **variables)
        request = ModelRequest(prompt_id=template.prompt_id, prompt_version=template.version, prompt_sha256=digest,
                               messages=messages, stage=f"smoke_{key}", caller="llm_smoke_test")
        res = await client.invoke_structured(request, contract, budget=budget)
        await client.aclose()
        doc = {"smoke": key, "contract_kind": CONTRACT_KIND, "result": res.public_dict()}
        if key == "B" and res.ok:
            raw = res.parsed_json
            doc["type_checks"] = {"integer_is_json_int": type(raw["integer_value"]) is int, "boolean_is_json_bool": type(raw["boolean_value"]) is bool,
                                  "string_exact": raw["string_value"] == "火焰之境", "list_exact": raw["list_value"] == [1, 2, 3],
                                  "integer_exact": raw["integer_value"] == 42, "boolean_exact": raw["boolean_value"] is True}
        if key == "C":
            expected = _world_expectations(ctx)
            doc["input"] = {"source": str(REAL_CONTEXT.relative_to(REPO_ROOT)), "label": "REAL_GODOT_EXPORTED_CONTEXT", "truncated": False,
                            "characters": len(variables["world_context"]), "utf8_bytes": len(variables["world_context"].encode("utf-8"))}
            if res.ok:
                got = res.parsed.model_dump()
                got_sorted = {**got, "region_ids": sorted(got["region_ids"]), "inventory_item_ids": sorted(got["inventory_item_ids"])}
                doc["fact_checks"] = {k: {"expected": v, "answered": got_sorted[k], "match": got_sorted[k] == v} for k, v in expected.items()}
        _dump(out / f"smoke_{key}.json", doc)
        results[key] = {"status": res.status, "error_class": res.error_class, "returned_model": res.provider_metadata.get("returned_model"),
                        "attempts": len(res.attempts), "effective_config": res.public_dict().get("effective_config"),
                        "checks": doc.get("type_checks") or {k: v["match"] for k, v in doc.get("fact_checks", {}).items()}}
    if semantic:
        gate = _semantic_affordable(budget)
        if gate["affordable"]:
            doc = await _semantic_stage(base, budget, ledger, log_dir)
            _dump(out / "smoke_semantic.json", doc)
            call = (doc["semantic"] or {}).get("call") or {}
            results["SEMANTIC"] = {"status": call.get("status"), "error_class": call.get("error_class"), "attempts": len(call.get("attempts") or []),
                                   "semantic_status": doc["semantic_status"], "validation_mode": doc["validation_mode"],
                                   "overall_valid": doc["overall_valid"], "budget_gate": gate}
        else:
            results["SEMANTIC"] = {"status": "SKIPPED_BUDGET", "budget_gate": gate, "requests_sent": 0}
    ledger.write_jsonl(out / "usage_ledger.jsonl")
    summary = {
        "mode": "REAL_MODEL_CALL", "recorded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "profile": base.public_dict(), "sdk": {"name": "openai", "version": sdk_version()}, "python": platform.python_version(),
        "contract_version": CONTRACT_VERSION, "hard_limits": HARD_LIMITS.model_dump(mode="json"),
        "per_call_output_cap": PER_CALL_OUTPUT_CAP, "output_ceilings": OUTPUT_CEILING, "provider_docs": PROVIDER_DOCS,
        "budget_snapshot": budget.snapshot(), "ledger_totals": ledger.totals(), "results": results,
        "model_snapshot_confirmed": False,
        "cost_note": "cost is an estimate from the profile's published peak rates (upper bound), not a provider invoice",
        "note": "development smoke tests on a development model; not formal experiment data; model snapshot stability not established (DEC-U10 open)",
    }
    _dump(out / "summary.json", summary)
    print(json.dumps(redact({"results": results, "requests_sent": budget.snapshot()["calls_sent"], "ledger": ledger.totals()}), indent=1, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--only", default="A,B,C")
    parser.add_argument("--profile", default="deepseek_flash_dev")
    parser.add_argument("--profiles-file", type=Path, default=DEFAULT_PROFILES)
    parser.add_argument("--no-semantic", action="store_true", help="skip the real semantic validation stage")
    args = parser.parse_args()
    only = [s.strip().upper() for s in args.only.split(",") if s.strip()]
    if not set(only) <= {"A", "B", "C"}:
        parser.error("--only accepts A, B, C")
    return asyncio.run(run(args.out, only, args.profile, args.profiles_file, not args.no_semantic))


if __name__ == "__main__":
    raise SystemExit(main())
