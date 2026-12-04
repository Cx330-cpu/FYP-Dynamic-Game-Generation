#!/usr/bin/env python3
"""
IMP-602 minimum integration demonstrations (no network, no real model calls).

  A  REAL_GODOT_EXPORTED_CONTEXT    shared validator on the IMP-401 actual WorldContext with the
                                    real EngineCapabilities (legal no-op + unsupported candidate).
  B  SYNTHETIC_VALIDATION_FIXTURE   deterministic + functional validation of synthetic candidates
                                    on the IMP-601 fixture world with a labelled synthetic
                                    capability profile. Not evidence that Godot can run them.
  C  MOCK_MODEL_CALL                ModelClient call chain with the scripted MockProvider,
                                    including mock semantic validation (MOCK_SEMANTIC).

    python backend/scripts/run_imp602_demos.py [--out fyp/results/phase6/imp602]
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import _bootstrap  # noqa: F401

sys.path.insert(0, str(_bootstrap.BACKEND_ROOT / "tests"))

from conftest import adj, bundle_for, npc_patch, op, region_patch  # noqa: E402
from imp602_support import FIXTURE_CONTEXT_PATH, REAL_CONTEXT_PATH, exit_  # noqa: E402

from app.core.version import CONTRACT_VERSION  # noqa: E402
from app.llm import BudgetLimits, CancellationToken, ExecutionBudget, ModelClient, ModelProfile, ModelRequest, RetryPolicy, UsageLedger  # noqa: E402
from app.llm.errors import ErrorClass, ProviderError  # noqa: E402
from app.llm.prompts import SMOKE_A_CONNECTION  # noqa: E402
from app.llm.providers.mock import MockProvider, mock_response  # noqa: E402
from app.llm.smoke_contracts import ConnectionProbe  # noqa: E402
from app.llm.structured_output import schema_text  # noqa: E402
from app.services.functional_validation import FunctionalBudget, FunctionalConfig  # noqa: E402
from app.services.semantic_validation import SemanticValidator  # noqa: E402
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, ValidationConfig, avalidate_update, validate_update  # noqa: E402

REPO_ROOT = _bootstrap.BACKEND_ROOT.parent
DEFAULT_OUT = REPO_ROOT / "fyp" / "results" / "phase6" / "imp602"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False, default=str) + "\n", encoding="utf-8")


def _result_doc(label: str, case: str, r) -> Dict[str, Any]:
    return {
        "label": label,
        "case": case,
        "overall_valid": r.overall_valid,
        "failure_class": r.failure_class,
        "patch_status": r.patch_status,
        "capability_profile": r.capability_profile,
        "stages": [s.model_dump(mode="json") for s in r.stages],
        "validation_report": r.validation_report.model_dump(mode="json") if r.validation_report else None,
        "conflict_traces": [t.model_dump(mode="json") for t in r.conflict_traces],
        "input_errors": r.input_errors,
        "functional": r.functional,
        "semantic": r.semantic,
        "diagnostic_candidate_present": r.diagnostic_candidate is not None,
        "config_fingerprint": r.config_fingerprint,
    }


def _summary_row(case: str, r, expect: str) -> Dict[str, Any]:
    rep = r.validation_report
    return {
        "case": case,
        "expectation": expect,
        "overall_valid": r.overall_valid,
        "functional_status": rep.functional_status if rep else None,
        "semantic_status": rep.semantic_status if rep else None,
        "conflicts": [f"{c.conflict_id}:{c.subtype}:{c.severity.value}" for c in rep.conflicts] if rep else [],
        "input_errors": [e.get("code") for e in r.input_errors],
    }


# --------------------------------------------------------------------------- Demo A
def demo_a(out: Path) -> Dict[str, Any]:
    label = "REAL_GODOT_EXPORTED_CONTEXT"
    before = _sha(REAL_CONTEXT_PATH)
    raw_text = REAL_CONTEXT_PATH.read_text(encoding="utf-8")
    ctx = json.loads(raw_text)
    s1 = ctx["world_snapshot"]
    rows = []
    r = validate_update(raw_text, bundle_for(s1, bundle_id="bnd_demo_a_noop", generation_intent="no update"))
    _dump(out / "demo_a_real_context" / "a1_no_update.json", _result_doc(label, "legal no-update bundle", r))
    rows.append(_summary_row("a1_no_update", r, "valid; candidate stages NOT_APPLICABLE"))
    bad = bundle_for(s1, [op("op1", "create", "npcs", "npc_demo", npc_patch("npc_demo", home_region_id=s1["runtime_state"]["player_state"]["current_region_id"],
                                                                         archetype_prefab="npc_guard_sprite"))],
                     bundle_id="bnd_demo_a_npc", generation_intent="add an NPC the real engine cannot render")
    r = validate_update(raw_text, bad)
    _dump(out / "demo_a_real_context" / "a2_unsupported_candidate.json", _result_doc(label, "NPC creation against real capabilities", r))
    rows.append(_summary_row("a2_unsupported_candidate", r, "rejected: engine has no patch ops and no NPC prefabs"))
    after = _sha(REAL_CONTEXT_PATH)
    summary = {"label": label, "source": str(REAL_CONTEXT_PATH.relative_to(REPO_ROOT)), "source_sha256_before": before,
               "source_sha256_after": after, "s1_unchanged": before == after, "s1_state_hash": s1["state_hash"],
               "engine_capabilities": ctx["engine_capabilities"], "cases": rows}
    _dump(out / "demo_a_real_context" / "summary.json", summary)
    return summary


# --------------------------------------------------------------------------- Demo B
def _crypt_bundle(s1: Dict[str, Any], *, alternative_path: bool, bundle_id: str) -> Dict[str, Any]:
    ops = [
        op("op_key", "create", "items", "item_crypt_key", {"id": "item_crypt_key", "name": "Crypt Key", "item_type": "key",
                                                           "archetype_prefab": "item_key_gold", "description": "Opens the crypt arch.",
                                                           "value_gold": 0, "stackable": False, "effects": []}),
        op("op_stone", "create", "items", "item_sunstone", {"id": "item_sunstone", "name": "Sunstone", "item_type": "quest_item",
                                                            "archetype_prefab": "item_orb_cyan", "description": "Rests on the crypt altar.",
                                                            "value_gold": 0, "stackable": False, "effects": []}),
        op("op_enc", "create", "encounters", "enc_crypt_warden", {"id": "enc_crypt_warden", "region_id": "reg_sunken_crypt",
                                                                  "trigger_anchor": "poi_crypt_altar", "leader_npc_id": None,
                                                                  "enemies": [{"archetype_prefab": "enemy_skeleton_warden", "count": 1, "hp": 40, "damage": 6}],
                                                                  "loot_table": ["item_crypt_key", "item_sunstone"]}),
        op("op_lock", "update", "regions", "reg_whispering_ruins", {"exits": {"exit_north_crypt": {"locked": True, "lock_item_id": "item_crypt_key"}}}),
        op("op_quest", "create", "quests", "quest_sunstone", {"id": "quest_sunstone", "title": "The Sunstone", "giver_npc_id": "npc_elder_rowan",
                                                              "optional": False, "description": "Bring the Sunstone from the crypt altar.",
                                                              "objectives": {"obj_stone": {"description": "Obtain the Sunstone",
                                                                                           "completion_condition": {"predicate": "has_item", "item_id": "item_sunstone", "quantity": 1},
                                                                                           "optional": False}},
                                                              "rewards": {"gold": 0, "items": []}, "prerequisite_quest_ids": [], "failure_condition": None}),
    ]
    if alternative_path:
        ops.append(op("op_tunnel", "update", "regions", "reg_hub_oakwatch",
                      {"exits": {"exit_old_tunnel": exit_("reg_sunken_crypt")}}))
    return bundle_for(s1, ops, bundle_id=bundle_id, generation_intent="synthetic functional scenario")


def demo_b(out: Path) -> Dict[str, Any]:
    label = "SYNTHETIC_VALIDATION_FIXTURE"
    ctx = json.loads(FIXTURE_CONTEXT_PATH.read_text(encoding="utf-8"))
    s1 = ctx["world_snapshot"]
    pristine = copy.deepcopy(ctx)
    kw = dict(capability_profile=SYNTHETIC_TEST_CAPABILITIES)
    cases = [
        ("b1_legal_cross_domain", bundle_for(s1, [
            op("op_r", "create", "regions", "reg_watchtower", region_patch("reg_watchtower", tile_theme="scribble_dungeon_forest",
                                                                           exits={"x_hub": exit_("reg_hub_oakwatch")})),
            op("op_n", "create", "npcs", "npc_lookout", npc_patch("npc_lookout", home_region_id="reg_watchtower", archetype_prefab="npc_guard_sprite")),
            op("op_x", "update", "regions", "reg_hub_oakwatch", {"exits": {"exit_watchtower": exit_("reg_watchtower")}}),
        ], bundle_id="bnd_b1"), {}, "valid cross-domain candidate"),
        ("b2_dangling_reference", bundle_for(s1, [op("op_n", "create", "npcs", "npc_lost", npc_patch("npc_lost", home_region_id="reg_does_not_exist",
                                                                                               archetype_prefab="npc_guard_sprite"))], bundle_id="bnd_b2"),
         {}, "DANGLING_REFERENCE attributed to op_n"),
        ("b3_illegal_domain_field", bundle_for(s1, [op("op_n", "create", "npcs", "npc_flyer", npc_patch("npc_flyer", archetype_prefab="npc_guard_sprite",
                                                                                                  can_fly=True))], bundle_id="bnd_b3"),
         {}, "candidate schema rejects unknown NPC field; diagnostic candidate kept"),
        ("b4_player_fact_rewrite", bundle_for(s1, adjustments=[adj("adj_1", "world_flags.kestrel_spared_and_paid", False)], bundle_id="bnd_b4"),
         {}, "COMMITTED_WORLD_FLAG_OVERRIDE"),
        ("b4b_player_hp_rewrite", bundle_for(s1, adjustments=[adj("adj_1", "player_state.hp", 100)], bundle_id="bnd_b4b"),
         {}, "PROTECTED_PATH_WRITE"),
        ("b5_lock_key_deadlock", _crypt_bundle(s1, alternative_path=False, bundle_id="bnd_b5"), {}, "QUEST_COMPLETION_INFEASIBLE (key locked behind its own door)"),
        ("b6_legal_alternative_path", _crypt_bundle(s1, alternative_path=True, bundle_id="bnd_b6"), {}, "valid: tunnel bypasses the locked arch"),
        ("b7_functional_budget_exhausted", _crypt_bundle(s1, alternative_path=True, bundle_id="bnd_b7"),
         {"config": ValidationConfig(functional=FunctionalConfig(budget=FunctionalBudget(max_states=3)))}, "UNKNOWN_INCONCLUSIVE, not valid"),
        ("b8_candidate_failure_s1_preserved", bundle_for(s1, [op("op_r", "create", "regions", "reg_bad", region_patch("reg_bad", grid_size={"width": 0, "height": 4}))],
                                                         bundle_id="bnd_b8"), {}, "CANDIDATE_SCHEMA_INVALID; S1 unchanged"),
    ]
    rows = []
    for name, bundle, extra, expect in cases:
        r = validate_update(ctx, bundle, **kw, **extra)
        _dump(out / "demo_b_synthetic" / f"{name}.json", _result_doc(label, expect, r))
        rows.append(_summary_row(name, r, expect))
    summary = {"label": label, "capability_profile": SYNTHETIC_TEST_CAPABILITIES, "base_world": str(FIXTURE_CONTEXT_PATH.relative_to(REPO_ROOT)),
               "s1_unchanged_after_all_cases": ctx == pristine,
               "note": "synthetic candidates on the IMP-601 fixture world; this does not show that Godot can execute them",
               "cases": rows}
    _dump(out / "demo_b_synthetic" / "summary.json", summary)
    return summary


# --------------------------------------------------------------------------- Demo C
async def _demo_c_calls(out: Path) -> Dict[str, Any]:
    profile = ModelProfile(profile_id="demo_mock", purpose="mock_test", provider="mock", model_id="mock-model", temperature=0.0, seed=1,
                           max_output_tokens=64, retry=RetryPolicy(max_network_retries=2, backoff_base_s=0.01, jitter=False))
    ledger = UsageLedger("imp602_demo_c_mock")
    budget = ExecutionBudget(BudgetLimits(max_calls=6, max_total_tokens=5000, max_api_retries=2), budget_id="demo_c")
    log_dir = out / "demo_c_model_client_mock" / "logs"
    messages, digest = SMOKE_A_CONNECTION.render(token="demo-token", schema=schema_text(ConnectionProbe))
    request = ModelRequest(prompt_id=SMOKE_A_CONNECTION.prompt_id, prompt_version=SMOKE_A_CONNECTION.version, prompt_sha256=digest,
                           messages=messages, stage="demo", caller="run_imp602_demos")
    ok = '{"status": "ok", "echo_token": "demo-token"}'
    scenarios = [
        ("c1_success", [mock_response(ok)], None),
        ("c2_schema_violation", [mock_response('{"status": "ok"}')], None),
        ("c3_duplicate_key", [mock_response('{"status": "ok", "echo_token": "a", "echo_token": "b"}')], None),
        ("c4_truncated", [mock_response('{"status": "o', finish_reason="length")], None),
        ("c5_rate_limit_then_success", [ProviderError(ErrorClass.RATE_LIMIT, "429 rate limited", retry_after_s=0.01), mock_response(ok)], None),
        ("c6_cancelled_before_send", [mock_response(ok)], "cancel"),
        ("c7_budget_exhausted", [mock_response(ok)], None),
    ]
    rows, results = [], {}
    for name, steps, special in scenarios:  # c1..c6 use all 6 calls of the shared budget, so c7 is refused
        cancel = CancellationToken() if special == "cancel" else None
        if cancel:
            cancel.cancel()
        client = ModelClient(profile, MockProvider(steps), ledger=ledger, log_dir=log_dir)
        res = await client.invoke_structured(request, ConnectionProbe, budget=budget, cancel=cancel)
        results[name] = res.public_dict()
        rows.append({"case": name, "status": res.status, "mode": res.mode, "error_class": res.error_class,
                     "attempts": [f"{a.attempt_kind}:{a.status}:{a.error_class or ''}" for a in res.attempts]})
    for name, doc in results.items():
        _dump(out / "demo_c_model_client_mock" / f"{name}.json", doc)
    ledger.write_jsonl(out / "demo_c_model_client_mock" / "usage_ledger.jsonl")

    ctx = json.loads(FIXTURE_CONTEXT_PATH.read_text(encoding="utf-8"))
    sem_bundle = bundle_for(ctx["world_snapshot"], adjustments=[adj("adj_1", "npc_runtime.npc_bandit_kestrel.alive", False)],
                            bundle_id="bnd_c_semantic", generation_intent="Kestrel dies off-screen")
    sem_out = {"verdict": "CONFLICTS_FOUND", "summary": "scripted mock verdict",
               "findings": [{"conflict_type": "PLAYER_ACTION_CONTRADICTION", "involved_entities": ["npc_bandit_kestrel"], "involved_operations": ["adj_1"],
                             "cited_world_paths": ["world_history.recent_events.1.summary"],
                             "cited_candidate_paths": ["runtime_state.npc_runtime.npc_bandit_kestrel.alive"],
                             "basis": "OBJECTIVE_FACT", "confidence": 0.9, "needs_further_verification": False,
                             "explanation": "scripted: history records the player spared Kestrel"}]}
    sem_client = ModelClient(profile, MockProvider([mock_response(json.dumps(sem_out))]), ledger=ledger, log_dir=log_dir)
    sem_budget = ExecutionBudget(BudgetLimits(max_calls=1), budget_id="demo_c_semantic")
    sem = await avalidate_update(ctx, sem_bundle, capability_profile=SYNTHETIC_TEST_CAPABILITIES,
                                 semantic_validator=SemanticValidator(sem_client), budget=sem_budget)
    _dump(out / "demo_c_model_client_mock" / "c8_semantic_validation_mock.json",
          _result_doc("SYNTHETIC_VALIDATION_FIXTURE + MOCK_SEMANTIC", "mock semantic validation through the shared validator", sem))
    rows.append({"case": "c8_semantic_validation_mock", "status": sem.validation_report.semantic_status, "mode": "MOCK_SEMANTIC",
                 "overall_valid": sem.overall_valid})
    summary = {"label": "MOCK_MODEL_CALL", "note": "scripted MockProvider; proves call-chain behaviour only, not real model quality or API compatibility",
               "profile": profile.public_dict(), "prompt": {"prompt_id": request.prompt_id, "version": request.prompt_version, "sha256": digest},
               "budget_snapshot": budget.snapshot(), "ledger_totals": ledger.totals(), "cases": rows}
    _dump(out / "demo_c_model_client_mock" / "summary.json", summary)
    return summary


def main(argv: List[str] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    out = args.out
    for sub in ("demo_c_model_client_mock/logs",):
        target = out / sub
        if target.exists():
            for f in target.rglob("*.jsonl"):
                f.unlink()
    a = demo_a(out)
    b = demo_b(out)
    c = asyncio.run(_demo_c_calls(out))
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "manifest.json")
    manifest = {
        "task": "IMP-602", "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "command": "python backend/scripts/run_imp602_demos.py", "python": platform.python_version(), "contract_version": CONTRACT_VERSION,
        "labels": {"demo_a": a["label"], "demo_b": b["label"], "demo_c": c["label"]},
        "files": [{"path": str(p.relative_to(out)), "sha256": _sha(p)} for p in files],
    }
    _dump(out / "manifest.json", manifest)
    print(json.dumps({"demo_a": a["cases"], "demo_b": b["cases"], "demo_c": c["cases"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
