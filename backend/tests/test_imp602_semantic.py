"""
IMP-602 shared semantic validation through ModelClient + MockProvider.

MOCK_SEMANTIC only: proves call-chain, evidence checking and report handling. It says
nothing about the accuracy of any real model's semantic judgement.
"""
from __future__ import annotations

import asyncio
import copy
import json

import pytest

from app.llm import BudgetLimits, ExecutionBudget, ModelClient, ModelProfile, RetryPolicy
from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.mock import MockProvider, mock_response
from app.services.semantic_validation import SemanticPolicy, SemanticValidationOutput, SemanticValidator, build_semantic_messages
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, StageStatus, avalidate_update

from .conftest import adj, bundle_for, npc_patch, op
from .imp602_support import fixture_context

PROFILE = ModelProfile(profile_id="sem", purpose="mock_test", provider="mock", model_id="mock-sem",
                       retry=RetryPolicy(max_network_retries=0, backoff_base_s=0.001))


def finding(**kw):
    f = {"conflict_type": "WORLD_FACT_CONTRADICTION", "involved_entities": ["npc_bandit_kestrel"], "involved_operations": ["a1"],
         "cited_world_paths": ["world_history.recent_events.1.summary"],
         "cited_candidate_paths": ["runtime_state.npc_runtime.npc_bandit_kestrel.alive"],
         "basis": "OBJECTIVE_FACT", "confidence": 0.95, "needs_further_verification": False,
         "explanation": "History records the player spared Kestrel; the candidate kills him without any event."}
    f.update(kw)
    return f


def output(verdict="CONFLICTS_FOUND", findings=None, summary="s"):
    return json.dumps({"verdict": verdict, "findings": findings if findings is not None else ([finding()] if verdict == "CONFLICTS_FOUND" else []),
                       "summary": summary})


def kill_kestrel():
    ctx = fixture_context()
    return ctx, bundle_for(ctx["world_snapshot"], adjustments=[adj("a1", "npc_runtime.npc_bandit_kestrel.alive", False)])


def validate(steps, ctx=None, bundle=None, policy=SemanticPolicy(), delay=0.0, **kw):
    if ctx is None:
        ctx, bundle = kill_kestrel()
    provider = MockProvider(steps, delay_s=delay)
    sv = SemanticValidator(ModelClient(PROFILE, provider), policy)
    res = asyncio.run(avalidate_update(ctx, bundle, capability_profile=SYNTHETIC_TEST_CAPABILITIES, semantic_validator=sv, **kw))
    return res, provider


def test_deterministic_pass_but_semantic_conflict_is_distinguished():
    res, provider = validate([mock_response(output())])
    rep = res.validation_report
    assert rep.deterministic_valid is True and rep.overall_valid is False
    assert rep.semantic_status == "CONFLICTS_FOUND"
    sem = [c for c in rep.conflicts if c.detection_layer == "LAYER_B_SEMANTIC"]
    assert len(sem) == 1 and sem[0].detection_mode.value == "MOCK_SEMANTIC"
    assert sem[0].evidence_status.value == "CANDIDATE_SEMANTIC" and sem[0].severity.value == "BLOCKING"
    assert sem[0].involved_adjustments == [] and sem[0].involved_operations == ["a1"]
    assert any("SEMANTIC_MOCK_SIMULATED" in w for w in rep.warnings)
    assert len(provider.requests) == 1


def test_character_opinion_and_knowledge_limits_are_not_conflicts():
    """The mock returns NO_CONFLICT for subjective beliefs; the pipeline records it as a mock result only."""
    ctx = fixture_context()
    b = bundle_for(ctx["world_snapshot"], [op("o", "update", "npcs", "npc_scout_maren",
                                              {"personality": "convinced Kestrel still holds the seal (she has not heard the news)"})])
    res, provider = validate([mock_response(output("NO_CONFLICT"))], ctx=ctx, bundle=b)
    assert res.validation_report.semantic_status == "MOCK_SIMULATED"
    assert res.validation_report.overall_valid is True
    prompt = provider.requests[0].messages[0]["content"]
    assert "NPC holding a mistaken or biased opinion" in prompt and "not knowing an event" in prompt


def test_low_confidence_or_judgement_basis_is_warning():
    res, _ = validate([mock_response(output(findings=[finding(basis="SEMANTIC_JUDGEMENT", confidence=0.6)]))])
    sem = [c for c in res.validation_report.conflicts if c.detection_layer == "LAYER_B_SEMANTIC"]
    assert sem[0].severity.value == "WARNING"


def test_unresolvable_evidence_makes_result_uncertain():
    bad = finding(cited_world_paths=["content_definitions.npcs.npc_imaginary"], involved_entities=["npc_imaginary"])
    profile = PROFILE
    ctx, b = kill_kestrel()
    sv = SemanticValidator(ModelClient(profile, MockProvider([mock_response(output(findings=[bad]))])))
    out = asyncio.run(sv.validate(_ctx_model(ctx), _bundle_model(b), _cand(ctx, b), []))
    assert out.status == "UNCERTAIN"
    assert out.findings[0].severity.value == "WARNING" and out.evidence_checks[0]["valid"] is False


def _ctx_model(ctx):
    from app.contracts import WorldContext
    return WorldContext.model_validate(ctx)


def _bundle_model(b):
    from app.contracts import ContentUpdateBundle
    return ContentUpdateBundle.model_validate(b)


def _cand(ctx, b):
    from app.services.patch_processor import process_bundle
    return process_bundle(ctx["world_snapshot"], b, protected_paths=ctx["engine_capabilities"]["immutable_paths"]).candidate_world.model_dump(mode="json")


def test_legal_quest_failure_judged_no_conflict():
    ctx = fixture_context()
    b = bundle_for(ctx["world_snapshot"], adjustments=[adj("a1", "world_flags.forge_deadline_missed", True)])
    res, _ = validate([mock_response(output("NO_CONFLICT"))], ctx=ctx, bundle=b)
    assert res.validation_report.semantic_status == "MOCK_SIMULATED"


@pytest.mark.parametrize("step,error", [
    (mock_response(None, refusal="cannot comply"), "REFUSAL"),
    (ProviderError(ErrorClass.PROVIDER_SERVER, "down"), "PROVIDER_SERVER"),
    (mock_response('{"verdict": "NO_CONFLICT", "findings": [{"x": 1}], "summary": ""}'), "SCHEMA_VIOLATION"),
])
def test_failed_semantic_call_is_uncertain_never_pass(step, error):
    res, _ = validate([step])
    rep = res.validation_report
    assert rep.semantic_status == "UNCERTAIN" and rep.overall_valid is False
    assert res.stage("semantic_validation").status == StageStatus.UNKNOWN
    assert error in res.semantic["reason"]


def test_semantic_timeout_is_uncertain():
    res, _ = validate([mock_response(output("NO_CONFLICT"))], policy=SemanticPolicy(timeout_s=0.05), delay=0.5)
    assert res.validation_report.semantic_status == "UNCERTAIN"
    assert "DEADLINE_EXCEEDED" in res.semantic["reason"] or "TIMEOUT" in res.semantic["reason"]


def test_model_uncertain_verdict():
    res, _ = validate([mock_response(output("UNCERTAIN"))])
    assert res.validation_report.semantic_status == "UNCERTAIN"


def test_inconsistent_verdict_rejected_by_contract():
    with pytest.raises(Exception):
        SemanticValidationOutput.model_validate({"verdict": "NO_CONFLICT", "findings": [finding()], "summary": ""})
    with pytest.raises(Exception):
        SemanticValidationOutput.model_validate({"verdict": "CONFLICTS_FOUND", "findings": [], "summary": ""})


def test_validator_does_not_modify_candidate_or_inputs_and_never_repairs():
    ctx, b = kill_kestrel()
    ctx0, b0 = copy.deepcopy(ctx), copy.deepcopy(b)
    res, provider = validate([mock_response(output())], ctx=ctx, bundle=b)
    assert ctx == ctx0 and b == b0
    assert res.candidate_world.runtime_state.npc_runtime["npc_bandit_kestrel"].alive is False
    assert len(provider.requests) == 1  # no repair or regeneration call
    assert not hasattr(SemanticValidator, "repair")


def test_semantic_skipped_when_deterministic_blocking_unless_configured():
    from app.services.validator import ValidationConfig

    ctx = fixture_context()
    b = bundle_for(ctx["world_snapshot"], [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_unknown_sprite"))])
    res, provider = validate([mock_response(output("NO_CONFLICT"))], ctx=ctx, bundle=b)
    assert provider.requests == [] and res.validation_report.semantic_status == "SKIPPED"
    assert res.stage("semantic_validation").status == StageStatus.NOT_EXECUTED
    res, provider = validate([mock_response(output("NO_CONFLICT"))], ctx=ctx, bundle=b,
                             config=ValidationConfig(run_semantic_when_deterministic_fails=True))
    assert len(provider.requests) == 1


def test_no_update_needs_no_semantic_call():
    ctx = fixture_context()
    res, provider = validate([], ctx=ctx, bundle=bundle_for(ctx["world_snapshot"]))
    assert provider.requests == [] and res.validation_report.overall_valid is True
    assert res.stage("semantic_validation").status == StageStatus.NOT_APPLICABLE


def test_semantic_input_contains_full_world_and_no_ground_truth():
    ctx, b = kill_kestrel()
    messages, digest = build_semantic_messages(_ctx_model(ctx), _bundle_model(b), _cand(ctx, b), [])
    user = messages[1]["content"]
    assert "Player spared npc_bandit_kestrel" in user  # full history, not a summary
    assert "runtime_state.npc_runtime.npc_bandit_kestrel.alive" in user  # diff
    assert digest.startswith("sha256:")
    for forbidden in ("ground_truth", "oracle", "expected_conflict"):
        assert forbidden not in user.lower()


def test_semantic_shares_the_run_budget():
    ctx, b = kill_kestrel()
    budget = ExecutionBudget(BudgetLimits(max_calls=0))
    res, provider = validate([mock_response(output())], ctx=ctx, bundle=b, budget=budget)
    assert provider.requests == [] and res.validation_report.semantic_status == "UNCERTAIN"
    assert "BUDGET_EXHAUSTED" in res.semantic["reason"]


def test_bracket_index_citation_is_canonicalised_but_dropped_prefix_still_fails():
    # path shapes observed in the real DeepSeek development smoke run (prompt v1)
    bracket = finding(cited_world_paths=["world_history.recent_events[1]"])
    res, _ = validate([mock_response(output(findings=[bracket]))])
    sem = res.semantic
    assert sem["evidence_checks"][0]["valid"] is True
    assert sem["evidence_checks"][0]["normalised_paths"] == {"world_history.recent_events[1]": "world_history.recent_events.1"}
    dropped = finding(cited_world_paths=["world_flags.kestrel_spared_and_paid", "world_history.recent_events[1]"])
    res, _ = validate([mock_response(output(findings=[dropped]))])
    check = res.semantic["evidence_checks"][0]
    assert check["valid"] is False
    assert check["problems"] == ["world path does not resolve in S1: 'world_flags.kestrel_spared_and_paid'"]
    assert res.validation_report.semantic_status == "UNCERTAIN" and res.validation_report.overall_valid is False
    good = finding(cited_world_paths=["runtime_state.world_flags.kestrel_spared_and_paid"])
    res, _ = validate([mock_response(output(findings=[good]))])
    assert res.semantic["evidence_checks"][0]["valid"] is True


def test_semantic_prompt_states_the_path_grammar():
    from app.llm.prompts import SEMANTIC_VALIDATION
    assert SEMANTIC_VALIDATION.version == "2"
    assert "never [N]" in SEMANTIC_VALIDATION.system and "world_snapshot" in SEMANTIC_VALIDATION.system
