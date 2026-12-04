"""
IMP-602 ModelClient with the scripted MockProvider.

MOCK_MODEL_CALL only: these tests prove call-chain behaviour (parsing, validation, retries,
budget, cancellation, recording). They are not real LLM API verification.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from app.llm import BudgetLimits, CancellationToken, ExecutionBudget, ModelClient, ModelProfile, ModelRequest, RetryPolicy
from app.llm.config import ConfigurationError, profile_from_env
from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.mock import MockProvider, mock_response
from app.llm.smoke_contracts import ConnectionProbe, StructuredProbe

OK = '{"status": "ok", "echo_token": "abc"}'


def profile(**kw):
    kw.setdefault("retry", RetryPolicy(backoff_base_s=0.001, backoff_max_s=0.01, jitter=False))
    return ModelProfile(profile_id="t", purpose="mock_test", provider="mock", model_id="mock-model", **kw)


def req(**kw):
    return ModelRequest(prompt_id="p", prompt_version="1", messages=[{"role": "user", "content": "hello"}], **kw)


def call(steps, model=ConnectionProbe, prof=None, budget=None, **kw):
    provider = MockProvider(steps)
    client = ModelClient(prof or profile(), provider)
    budget = budget or ExecutionBudget(BudgetLimits(max_calls=10))
    res = asyncio.run(client.invoke_structured(req(), model, budget=budget, **kw))
    return res, provider, budget


def test_success_and_request_parameters():
    res, provider, budget = call([mock_response(OK)], prof=profile(temperature=0.0, seed=7, max_output_tokens=50))
    assert res.status == "SUCCESS" and res.mode == "MOCK_MODEL_CALL"
    assert res.parsed == ConnectionProbe(status="ok", echo_token="abc")
    sent = provider.requests[0]
    assert sent.model_id == "mock-model" and sent.params["temperature"] == 0.0 and sent.params["max_tokens"] == 50
    assert sent.params["seed"] == 7
    assert res.attempts[0].usage.status == "REPORTED"
    assert res.model_snapshot_confirmed is False
    assert budget.snapshot()["calls_sent"] == 1


def test_structured_output_mode_strict_schema_for_closed_contract():
    res, provider, _ = call([mock_response('{"integer_value": 42, "boolean_value": true, "string_value": "火", "list_value": [1,2,3]}')],
                            model=StructuredProbe, prof=profile(structured_output_mode="json_schema"))
    assert res.ok
    assert provider.requests[0].response_format["type"] == "json_schema"
    assert provider.requests[0].response_format["json_schema"]["strict"] is True


def test_unsupported_params_are_recorded_not_sent():
    res, provider, _ = call([mock_response(OK)], prof=profile(seed=1, supported_params=("temperature", "max_tokens")))
    assert "seed" not in provider.requests[0].params
    assert "seed" in res.unsupported_params


@pytest.mark.parametrize("response,error", [
    (mock_response(None), "EMPTY_RESPONSE"),
    (mock_response("   "), "EMPTY_RESPONSE"),
    (mock_response(None, refusal="I can't help with that"), "REFUSAL"),
    (mock_response('{"status": "ok"', finish_reason="length"), "OUTPUT_TRUNCATED"),
    (mock_response(OK, finish_reason="content_filter"), "CONTENT_FILTER"),
    (mock_response("not json"), "INVALID_JSON"),
    (mock_response('{"status": "ok", "status": "ok", "echo_token": "x"}'), "DUPLICATE_KEY"),
    (mock_response('{"status": "ok"}'), "SCHEMA_VIOLATION"),
    (mock_response('{"status": "ok", "echo_token": "x", "extra": 1}'), "SCHEMA_VIOLATION"),
    (mock_response('{"status": "OK", "echo_token": "x"}'), "SCHEMA_VIOLATION"),
])
def test_output_failures_are_classified(response, error):
    res, provider, _ = call([response])
    assert res.status == "FAILED" and res.error_class == error and res.parsed is None
    assert len(provider.requests) == 1


def test_type_coercion_is_rejected_as_normalization_change():
    res, _, _ = call([mock_response('{"integer_value": "42", "boolean_value": true, "string_value": "s", "list_value": []}')], model=StructuredProbe)
    assert res.status == "FAILED"
    assert res.error_class in ("NORMALIZATION_CHANGED", "SCHEMA_VIOLATION")
    assert res.raw_text.startswith('{"integer_value": "42"')


def test_exchange_boundary_on_output():
    res, _, _ = call([mock_response(json.dumps({"integer_value": 2 ** 63, "boolean_value": True, "string_value": "s", "list_value": []}))], model=StructuredProbe)
    assert res.error_class == "UNSUPPORTED_EXCHANGE_VALUE"


def test_fenced_output_is_accepted_and_recorded():
    res, _, _ = call([mock_response("```json\n" + OK + "\n```")])
    assert res.ok and res.wrapper_removed


def test_format_retry_disabled_by_default_and_explicit_when_enabled():
    res, provider, _ = call([mock_response("bad"), mock_response(OK)])
    assert res.status == "FAILED" and len(provider.requests) == 1
    res, provider, budget = call([mock_response("bad"), mock_response(OK)], prof=profile(retry=RetryPolicy(max_format_retries=1, backoff_base_s=0.001)))
    assert res.ok and [a.attempt_kind for a in res.attempts] == ["initial", "format_retry"]
    assert provider.requests[0].messages == provider.requests[1].messages  # identical request, no error feedback
    assert budget.snapshot()["calls_sent"] == 2


@pytest.mark.parametrize("err", [ErrorClass.RATE_LIMIT, ErrorClass.PROVIDER_SERVER, ErrorClass.PROVIDER_CONNECTION, ErrorClass.TIMEOUT])
def test_transient_errors_retried(err):
    res, provider, budget = call([ProviderError(err, "transient"), mock_response(OK)])
    assert res.ok and [a.attempt_kind for a in res.attempts] == ["initial", "network_retry"]
    assert res.attempts[0].error_class == err.value
    assert budget.snapshot()["retries"] == 1


@pytest.mark.parametrize("err", [ErrorClass.PROVIDER_AUTH, ErrorClass.PROVIDER_PERMISSION, ErrorClass.PROVIDER_QUOTA,
                                 ErrorClass.PROVIDER_BAD_REQUEST, ErrorClass.CONTEXT_LIMIT, ErrorClass.PROVIDER_NOT_FOUND])
def test_permanent_errors_not_retried(err):
    res, provider, _ = call([ProviderError(err, "permanent"), mock_response(OK)])
    assert res.status == "FAILED" and res.error_class == err.value and len(provider.requests) == 1


def test_retries_exhausted():
    res, provider, _ = call([ProviderError(ErrorClass.RATE_LIMIT, "x")] * 5, prof=profile(retry=RetryPolicy(max_network_retries=2, backoff_base_s=0.001)))
    assert res.status == "FAILED" and len(provider.requests) == 3


def test_retry_after_respected_but_bounded_by_deadline():
    res, provider, _ = call([ProviderError(ErrorClass.RATE_LIMIT, "x", retry_after_s=30), mock_response(OK)], deadline_s=1.0)
    assert res.status == "FAILED" and "deadline" in res.termination_reason and len(provider.requests) == 1


def test_timeout_classified():
    provider = MockProvider([mock_response(OK)], delay_s=0.5)
    client = ModelClient(profile(request_timeout_s=0.05, retry=RetryPolicy(max_network_retries=0)), provider)
    res = asyncio.run(client.invoke_structured(req(), ConnectionProbe, budget=ExecutionBudget(BudgetLimits())))
    assert res.status == "FAILED" and res.error_class == "TIMEOUT"
    assert res.attempts[0].usage.status == "UNKNOWN"


def test_run_deadline_bounds_request_timeout():
    provider = MockProvider([mock_response(OK)], delay_s=0.5)
    client = ModelClient(profile(request_timeout_s=10, retry=RetryPolicy(max_network_retries=0)), provider)
    res = asyncio.run(client.invoke_structured(req(), ConnectionProbe, budget=ExecutionBudget(BudgetLimits()), deadline_s=0.05))
    assert res.error_class == "DEADLINE_EXCEEDED"


def test_cancel_before_send():
    tok = CancellationToken()
    tok.cancel()
    res, provider, budget = call([mock_response(OK)], cancel=tok)
    assert res.status == "CANCELLED" and provider.requests == [] and budget.snapshot()["calls_sent"] == 0


def test_cancel_in_flight_discards_late_response():
    tok = CancellationToken()
    provider = MockProvider([mock_response(OK)], delay_s=0.5)
    client = ModelClient(profile(), provider)
    budget = ExecutionBudget(BudgetLimits(max_calls=5))

    async def go():
        async def cancel_soon():
            await asyncio.sleep(0.05)
            tok.cancel()
        asyncio.ensure_future(cancel_soon())
        return await client.invoke_structured(req(), ConnectionProbe, budget=budget, cancel=tok)

    res = asyncio.run(go())
    assert res.status == "CANCELLED" and res.parsed is None
    assert provider.cancelled == 1 and provider.completed == 0
    snap = budget.snapshot()
    assert snap["calls_sent"] == 1 and snap["unknown_usage_calls"] == 1 and snap["active"] == 0
    assert res.attempts[0].status == "CANCELLED" and res.attempts[0].usage.status == "UNKNOWN"


def test_cancel_during_backoff_starts_no_new_request():
    tok = CancellationToken()
    provider = MockProvider([ProviderError(ErrorClass.RATE_LIMIT, "x", retry_after_s=0.5), mock_response(OK)])
    client = ModelClient(profile(), provider)

    async def go():
        async def cancel_soon():
            await asyncio.sleep(0.05)
            tok.cancel()
        asyncio.ensure_future(cancel_soon())
        return await client.invoke_structured(req(), ConnectionProbe, budget=ExecutionBudget(BudgetLimits()), cancel=tok)

    res = asyncio.run(go())
    assert res.status == "CANCELLED" and len(provider.requests) == 1


def test_context_limit_precheck_sends_nothing():
    res, provider, _ = call([mock_response(OK)], prof=profile(max_context_tokens=20, max_output_tokens=10))
    assert res.error_class == "CONTEXT_LIMIT" and provider.requests == []


def test_real_provider_blocked_without_authorisation(monkeypatch):
    monkeypatch.delenv("FYP_LLM_REAL_CALLS", raising=False)
    prof = ModelProfile(profile_id="r", purpose="smoke_test", provider="openai_compatible", model_id="some-model")
    client = ModelClient(prof)
    res = asyncio.run(client.invoke_structured(req(), ConnectionProbe, budget=ExecutionBudget(BudgetLimits(max_calls=1))))
    assert res.status == "BLOCKED" and res.mode == "REAL_MODEL_CALL_BLOCKED" and res.error_class == "REAL_CALLS_DISABLED"
    assert res.attempts == []


def test_missing_key_is_configuration_error(monkeypatch):
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "1")
    monkeypatch.delenv("FYP_TEST_ABSENT_KEY", raising=False)
    prof = ModelProfile(profile_id="r", purpose="smoke_test", provider="openai_compatible", model_id="m", api_key_env="FYP_TEST_ABSENT_KEY")
    res = asyncio.run(ModelClient(prof).invoke_structured(req(), ConnectionProbe, budget=ExecutionBudget(BudgetLimits(max_calls=1))))
    assert res.status == "BLOCKED" and res.error_class == "CONFIGURATION_ERROR"
    assert "FYP_TEST_ABSENT_KEY" in res.error_message


def test_invalid_profile_rejected():
    with pytest.raises(Exception):
        ModelProfile(profile_id="x", purpose="nonsense", provider="mock", model_id="m")
    with pytest.raises(Exception):
        ModelProfile(profile_id="x", purpose="mock_test", provider="mock", model_id="")
    with pytest.raises(ConfigurationError):
        ModelClient(profile())  # mock profile without an explicit MockProvider


def test_profile_from_env_reads_names_only(monkeypatch):
    monkeypatch.setenv("FYP_LLM_MODEL_ID", "provider-model-x")
    monkeypatch.setenv("FYP_LLM_BASE_URL", "https://example.invalid/v1")
    prof = profile_from_env(purpose="smoke_test", profile_id="smoke")
    assert prof.model_id == "provider-model-x" and prof.base_url == "https://example.invalid/v1"
    public = prof.public_dict()
    assert "api_key" not in public and public["api_key_env"] == "FYP_LLM_API_KEY"


def test_jsonl_log_is_written_under_mode_directory(tmp_path):
    client = ModelClient(profile(), MockProvider([mock_response(OK)]), log_dir=tmp_path)
    asyncio.run(client.invoke_structured(req(), ConnectionProbe, budget=ExecutionBudget(BudgetLimits())))
    lines = (tmp_path / "mock" / "model_calls.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["mode"] == "MOCK_MODEL_CALL"
