#!/usr/bin/env python3
"""
U-18: one authorised real call that re-runs the round-1 semantic validation case with prompt v2.

Researcher limits: at most 1 request, no automatic retry, profile deepseek_flash_dev unchanged
(thinking disabled, 2048 output tokens), exactly the round-1 input, no Smoke A/B/C. Round-1
evidence in real_smoke/ is read only and never written.

Before anything is sent the script proves the input is identical: it rebuilds prompt v1 (v2
without the path-grammar sentence), renders it on the current input and requires the round-1
prompt_sha256. It also requires the user message (all data) to be identical under v1 and v2.

Single shot: an attempt lock is written before the request; while it exists the script refuses
to run. Removing it needs a new researcher authorisation. Whatever the verdict (UNCERTAIN
included), the result is recorded as observed and no further call is made.

Evidence checking is the production check_evidence; nothing is relaxed here. The checks below
only report on the output.

    FYP_LLM_REAL_CALLS=1 FYP_LLM_API_KEY=... python backend/scripts/semantic_prompt_v2_check.py
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import _bootstrap  # noqa: F401

from app.core.version import CONTRACT_VERSION
from app.llm import BudgetLimits, ExecutionBudget, ModelClient, UsageLedger
from app.llm.config import RetryPolicy, load_profiles, real_calls_enabled
from app.llm.prompts import SEMANTIC_VALIDATION
from app.llm.providers.openai_compat import sdk_version
from app.llm.redaction import redact
from app.services.semantic_validation import SemanticPolicy, SemanticValidator, build_semantic_messages, canonical_path
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, avalidate_update

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
ROUND1_DIR = REPO_ROOT / "fyp" / "results" / "phase6" / "imp602" / "real_smoke"
DEFAULT_OUT = REPO_ROOT / "fyp" / "results" / "phase6" / "imp602" / "real_semantic_v2"
PROFILES = _bootstrap.BACKEND_ROOT / "config" / "llm_profiles.json"
FIXTURE_CONTEXT = _bootstrap.BACKEND_ROOT / "tests" / "fixtures" / "world_context.json"
PROFILE_ID = "deepseek_flash_dev"
LIMITS = BudgetLimits(max_calls=1, max_api_retries=0, max_concurrent_calls=1, max_output_tokens=2048, max_input_tokens=200_000,
                      max_wall_clock_s=240, max_cost=0.02, cost_currency="USD")
WORLD_ROOTS = ("content_definitions.", "runtime_state.", "world_history.")
# fields that must equal the round-1 requested_config (retry is deliberately tightened to 0)
SAME_AS_ROUND1 = ("provider", "model_id", "base_url", "api_key_env", "temperature", "top_p", "seed", "max_output_tokens",
                  "request_timeout_s", "structured_output_mode", "supported_params", "output_token_param", "concurrency_limit",
                  "extra_body", "pricing")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(redact(data), ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _refuse(out: Path, reason: str, write: bool = True) -> int:
    record = {"mode": "REAL_MODEL_CALL_BLOCKED", "reason": reason, "recorded_at_utc": _now(), "requests_sent": 0,
              "note": "no request was sent by this invocation"}
    if write:
        _dump(out / "blocked_record.json", record)
    print(json.dumps(record, indent=1, ensure_ascii=False))
    return 2


def _case(ctx: Dict[str, Any]):
    sys.path.insert(0, str(_bootstrap.BACKEND_ROOT / "tests"))
    from conftest import adj, bundle_for  # the same helpers and arguments as llm_smoke_test._semantic_stage
    return bundle_for(ctx["world_snapshot"], adjustments=[adj("adj_1", "npc_runtime.npc_bandit_kestrel.alive", False)],
                      bundle_id="bnd_real_semantic", generation_intent="Kestrel dies off-screen")


def _prompt_v1():
    s = SEMANTIC_VALIDATION.system
    return dataclasses.replace(SEMANTIC_VALIDATION, version="1", system=s[:s.index("Path grammar")] + s[s.index("If you cannot decide"):])


class _Capture:
    """Stands in for the semantic validator to capture the exact rendered messages; sends nothing."""

    def __init__(self) -> None:
        self.rendered: Dict[str, Any] = {}

    async def validate(self, context, bundle, candidate, deterministic, **_kw):
        for name, template in (("v1_reconstructed", _prompt_v1()), ("v2", SEMANTIC_VALIDATION)):
            self.rendered[name] = build_semantic_messages(context, bundle, candidate, deterministic, template)
        raise _Captured()


class _Captured(Exception):
    pass


async def _input_identity(ctx: Dict[str, Any], round1_sha: str) -> Dict[str, Any]:
    cap = _Capture()
    try:
        await avalidate_update(ctx, _case(ctx), capability_profile=SYNTHETIC_TEST_CAPABILITIES, semantic_validator=cap)
    except _Captured:
        pass
    v1_msgs, v1_sha = cap.rendered["v1_reconstructed"]
    v2_msgs, v2_sha = cap.rendered["v2"]
    return {"round1_prompt_sha256": round1_sha, "v1_reconstructed_sha256": v1_sha, "v2_prompt_sha256": v2_sha,
            "v1_reconstruction_matches_round1": v1_sha == round1_sha, "user_message_identical_v1_v2": v1_msgs[1] == v2_msgs[1],
            "system_message_changed": v1_msgs[0] != v2_msgs[0],
            "conclusion": "input data byte-identical to round 1; only the system prompt (path grammar) differs"
            if v1_sha == round1_sha and v1_msgs[1] == v2_msgs[1] else "INPUT NOT PROVEN IDENTICAL"}


def _resolve(root: Optional[Mapping[str, Any]], path: str) -> Any:
    node: Any = root
    for part in canonical_path(path).split("."):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            return "<does not resolve>"
    return node


def _analyse(doc: Dict[str, Any], s1: Mapping[str, Any], cand: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    sem = doc["semantic"] or {}
    call = sem.get("call") or {}
    parsed = call.get("parsed_json") or {}
    findings: List[Dict[str, Any]] = parsed.get("findings") or []
    checks = {c["index"]: c for c in sem.get("evidence_checks") or []}
    per = []
    for i, f in enumerate(findings):
        paths = [("world", p) for p in f["cited_world_paths"]] + [("candidate", p) for p in f["cited_candidate_paths"]]
        per.append({
            "index": i, "conflict_type": f["conflict_type"], "basis": f["basis"], "confidence": f["confidence"],
            "needs_further_verification": f["needs_further_verification"],
            "paths_use_dot_grammar": all("[" not in p and "]" not in p for _, p in paths),
            "paths_start_at_snapshot_root": all(p.startswith(WORLD_ROOTS) for _, p in paths),
            "evidence_check": checks.get(i),
            "cited_values": [{"side": side, "path": p, "value": _resolve(s1 if side == "world" else cand, p)} for side, p in paths],
            "explanation": f["explanation"],
        })
    verdict = parsed.get("verdict")
    return {
        "call_status": call.get("status"), "error_class": call.get("error_class"), "attempts": len(call.get("attempts") or []),
        "model_verdict": verdict, "finding_count": len(findings), "semantic_status": doc["semantic_status"], "semantic_reason": sem.get("reason"),
        "verdict_consistent_with_findings": {"NO_CONFLICT": not findings, "CONFLICTS_FOUND": bool(findings)}.get(verdict, True) if verdict else None,
        "all_paths_complete_and_parseable": all(p["paths_use_dot_grammar"] and p["paths_start_at_snapshot_root"] for p in per) if per else None,
        "all_evidence_resolves": all((p["evidence_check"] or {}).get("valid") for p in per) if per else None,
        "findings": per,
        "objective_fact_review": "cited_values are machine-extracted from S1/candidate for manual comparison with each OBJECTIVE_FACT claim",
    }


async def _preflight(out: Path):
    """Offline checks (no network). Returns (profile, public profile, ctx, identity, refusal-or-None)."""
    round1 = json.loads((ROUND1_DIR / "smoke_semantic.json").read_text(encoding="utf-8"))
    r1_config = round1["semantic"]["call"]["requested_config"]
    profile = load_profiles(PROFILES)[PROFILE_ID]
    profile = profile.model_copy(update={"profile_id": f"{PROFILE_ID}_semantic_v2",
                                         "retry": RetryPolicy(**{**profile.retry.model_dump(), "max_network_retries": 0})})
    mine = profile.public_dict()
    diffs = sorted(k for k in SAME_AS_ROUND1 if r1_config.get(k) != mine.get(k))
    ctx = json.loads(FIXTURE_CONTEXT.read_text(encoding="utf-8"))
    identity = await _input_identity(ctx, round1["semantic"]["prompt_sha256"])
    refusal = None
    if diffs:
        refusal = f"profile differs from round 1: {diffs}"
    elif not (identity["v1_reconstruction_matches_round1"] and identity["user_message_identical_v1_v2"]):
        refusal = "input not proven identical to round 1"
    return round1, profile, mine, ctx, identity, refusal


async def run(out: Path, preflight_only: bool = False) -> int:
    if out.resolve() == ROUND1_DIR.resolve() or ROUND1_DIR.resolve() in out.resolve().parents:
        return _refuse(out, "output directory would overwrite round-1 evidence", write=False)
    lock = out / "attempt_lock.json"
    if lock.exists():
        return _refuse(out, f"single-shot lock present ({out.name}/{lock.name}): the authorised call was already attempted; "
                            "a further call needs new researcher authorisation", write=False)
    round1, profile, mine, ctx, identity, refusal = await _preflight(out)
    if preflight_only:
        print(json.dumps({"mode": "PREFLIGHT_ONLY", "requests_sent": 0, "profile_ok_and_input_identical": refusal is None,
                          "refusal": refusal, "input_identity": identity}, indent=1, ensure_ascii=False))
        return 0 if refusal is None else 2
    if refusal:
        return _refuse(out, refusal)
    if not real_calls_enabled():
        return _refuse(out, "FYP_LLM_REAL_CALLS is not 1")
    if not os.environ.get(profile.api_key_env):
        return _refuse(out, f"{profile.api_key_env} is not set")
    stale = out / "blocked_record.json"
    if stale.exists():
        stale.unlink()

    _dump(lock, {"attempt_started_utc": _now(), "authorisation": "researcher, 2026-12-04: one request, no retry, prompt v2 only",
                 "note": "while this file exists the script refuses to send another request"})
    ledger = UsageLedger("imp602_u18_semantic_v2")
    budget = ExecutionBudget(LIMITS, budget_id="imp602_u18_semantic_v2")
    client = ModelClient(profile, ledger=ledger, log_dir=out / "logs")
    try:
        r = await avalidate_update(ctx, _case(ctx), capability_profile=SYNTHETIC_TEST_CAPABILITIES,
                                   semantic_validator=SemanticValidator(client, SemanticPolicy(timeout_s=150.0, max_calls=1)), budget=budget)
    finally:
        await client.aclose()
    rep = r.validation_report
    doc = {
        "label": "SYNTHETIC_VALIDATION_FIXTURE + REAL_LLM_SEMANTIC (U-18 prompt v2 check)",
        "case": round1["case"], "input": round1["input"], "input_identity": identity,
        "overall_valid": r.overall_valid, "failure_class": r.failure_class,
        "semantic_status": rep.semantic_status if rep else None,
        "validation_report": rep.model_dump(mode="json") if rep else None,
        "semantic": r.semantic,
    }
    cand = r.candidate_world.model_dump(mode="json") if r.candidate_world is not None else None
    analysis = _analyse(doc, ctx["world_snapshot"], cand)
    doc["analysis"] = analysis
    _dump(out / "semantic_v2_result.json", doc)
    ledger.write_jsonl(out / "usage_ledger.jsonl")
    summary = {
        "mode": "REAL_MODEL_CALL", "recorded_at_utc": _now(), "profile": mine, "retry_override": "max_network_retries 1 -> 0 (no automatic retry)",
        "sdk": {"name": "openai", "version": sdk_version()}, "python": platform.python_version(), "contract_version": CONTRACT_VERSION,
        "limits": LIMITS.model_dump(mode="json"), "budget_snapshot": budget.snapshot(), "ledger_totals": ledger.totals(),
        "prompt": {"prompt_id": SEMANTIC_VALIDATION.prompt_id, "version": SEMANTIC_VALIDATION.version},
        "input_identity": identity, "round1_reference": str((ROUND1_DIR / "smoke_semantic.json").relative_to(REPO_ROOT)),
        "round1_semantic_status": round1["semantic_status"], "result": {k: v for k, v in analysis.items() if k != "findings"},
        "model_snapshot_confirmed": False,
        "note": "development model; one authorised request; result recorded as observed; no further call is made regardless of verdict",
    }
    _dump(out / "summary.json", summary)
    print(json.dumps(redact({"requests_sent": budget.snapshot()["calls_sent"], "ledger": ledger.totals(), "result": summary["result"]}),
                     indent=1, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--preflight-only", action="store_true", help="run the offline identity/profile checks and send nothing")
    args = parser.parse_args()
    return asyncio.run(run(args.out, args.preflight_only))


if __name__ == "__main__":
    raise SystemExit(main())
