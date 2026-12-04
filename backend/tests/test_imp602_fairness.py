"""IMP-602 experimental-fairness properties of the shared infrastructure."""
from __future__ import annotations

import asyncio
import inspect
import json

import pytest

from app.llm import BudgetLimits, ExecutionBudget, ModelClient, ModelProfile, ModelRequest, RetryPolicy
from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.mock import MockProvider, mock_response
from app.llm.smoke_contracts import ConnectionProbe
from app.services import semantic_validation, validator
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, validate_update

from .conftest import bundle_for, npc_patch, op
from .imp602_support import fixture_context

PROFILE = ModelProfile(profile_id="frozen", purpose="mock_test", provider="mock", model_id="mock-model",
                       retry=RetryPolicy(backoff_base_s=0.001, jitter=False))
OK = '{"status": "ok", "echo_token": "t"}'


def request(caller):
    return ModelRequest(prompt_id="p", prompt_version="1", messages=[{"role": "user", "content": "x"}], caller=caller, stage=caller)


def test_same_inputs_same_result():
    ctx = fixture_context()
    b = bundle_for(ctx["world_snapshot"], [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_unknown_sprite"))])
    a = validate_update(ctx, b, capability_profile=SYNTHETIC_TEST_CAPABILITIES)
    c = validate_update(ctx, b, capability_profile=SYNTHETIC_TEST_CAPABILITIES)
    assert a.validation_report.model_dump() == c.validation_report.model_dump()
    assert a.config_fingerprint == c.config_fingerprint


@pytest.mark.parametrize("fn", [validator.validate_update, validator.avalidate_update, semantic_validation.SemanticValidator.validate])
def test_no_architecture_parameter(fn):
    params = set(inspect.signature(fn).parameters)
    assert not params & {"architecture", "arch", "baseline", "is_baseline", "pipeline", "agent_mode"}


def test_no_ground_truth_parameter():
    for fn in (validator.validate_update, semantic_validation.SemanticValidator.validate, semantic_validation.build_semantic_messages):
        params = set(inspect.signature(fn).parameters)
        assert not any(p in params for p in ("ground_truth", "oracle", "expected", "labels", "answer"))


def test_profile_can_be_frozen():
    with pytest.raises(Exception):
        PROFILE.model_id = "other"  # type: ignore[misc]


def test_callers_share_one_budget():
    budget = ExecutionBudget(BudgetLimits(max_calls=3))

    async def go():
        a = ModelClient(PROFILE, MockProvider(default=mock_response(OK)))
        b = ModelClient(PROFILE, MockProvider(default=mock_response(OK)))
        r = [await a.invoke_structured(request("baseline"), ConnectionProbe, budget=budget),
             await b.invoke_structured(request("manager"), ConnectionProbe, budget=budget),
             await a.invoke_structured(request("semantic_validation"), ConnectionProbe, budget=budget),
             await b.invoke_structured(request("repair"), ConnectionProbe, budget=budget)]
        return r

    results = asyncio.run(go())
    assert [x.status for x in results] == ["SUCCESS", "SUCCESS", "SUCCESS", "BUDGET_EXHAUSTED"]
    assert budget.snapshot()["stage_calls"] == {"baseline": 1, "manager": 1, "semantic_validation": 1}


def test_retry_cost_is_counted():
    budget = ExecutionBudget(BudgetLimits(max_calls=5))
    provider = MockProvider([ProviderError(ErrorClass.RATE_LIMIT, "429"), mock_response(OK)])
    res = asyncio.run(ModelClient(PROFILE, provider).invoke_structured(request("x"), ConnectionProbe, budget=budget))
    assert res.ok and len(res.attempts) == 2
    snap = budget.snapshot()
    assert snap["calls_sent"] == 2 and snap["retries"] == 1 and snap["unknown_usage_calls"] == 1


def test_no_hidden_content_repair():
    """An almost-valid output is rejected, never patched up."""
    budget = ExecutionBudget(BudgetLimits(max_calls=5))
    provider = MockProvider([mock_response('{"status": "ok"}')])
    res = asyncio.run(ModelClient(PROFILE, provider).invoke_structured(request("x"), ConnectionProbe, budget=budget))
    assert res.status == "FAILED" and res.error_class == "SCHEMA_VIOLATION" and res.parsed is None
    assert len(provider.requests) == 1  # no hidden second call


def test_real_and_synthetic_inputs_are_labelled():
    ctx = fixture_context()
    r = validate_update(ctx, bundle_for(ctx["world_snapshot"]), capability_profile=SYNTHETIC_TEST_CAPABILITIES)
    assert r.capability_profile == SYNTHETIC_TEST_CAPABILITIES
    assert json.loads(json.dumps(r.validation_report.model_dump(mode="json")))["bundle_id"] == "bnd_test"
