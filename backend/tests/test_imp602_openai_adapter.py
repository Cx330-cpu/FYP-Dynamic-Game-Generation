"""
IMP-602 OpenAI-compatible adapter against an in-process httpx2.MockTransport.

No network traffic and no real API key: the transport answers locally. This verifies the
adapter's use of the installed openai SDK (request shape, response extraction, error
mapping), not the behaviour of any real provider.
"""
from __future__ import annotations

import asyncio
import json

import httpx2
import pytest

from app.llm import BudgetLimits, ExecutionBudget, ModelClient, ModelProfile, ModelRequest, RetryPolicy
from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.base import ProviderRequest
from app.llm.providers.openai_compat import OpenAICompatibleProvider
from app.llm.smoke_contracts import ConnectionProbe

FAKE_KEY = "sk-test-not-a-real-key-0000000000"


def completion(content='{"status": "ok", "echo_token": "e"}', finish="stop", usage=True, refusal=None):
    body = {"id": "chatcmpl-1", "object": "chat.completion", "created": 1, "model": "provider-model-2026-01-01",
            "system_fingerprint": "fp_1",
            "choices": [{"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": content, "refusal": refusal}}]}
    if usage:
        body["usage"] = {"prompt_tokens": 11, "completion_tokens": 5, "total_tokens": 16,
                         "prompt_tokens_details": {"cached_tokens": 3}, "completion_tokens_details": {"reasoning_tokens": 2}}
    return body


class Recorder:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        status, body, headers = self.responses.pop(0)
        return httpx2.Response(status, json=body, headers={"x-request-id": "req_abc", **(headers or {})})


def provider(rec):
    return OpenAICompatibleProvider(api_key=FAKE_KEY, base_url="http://mock.local/v1", timeout_s=5,
                                    http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(rec)))


def preq(**kw):
    return ProviderRequest(model_id="provider-model", messages=[{"role": "user", "content": "hi"}], timeout_s=5, **kw)


def test_request_shape_and_response_extraction():
    rec = Recorder([(200, completion(), None)])
    p = provider(rec)
    r = asyncio.run(p.complete(preq(params={"temperature": 0, "max_tokens": 32, "seed": 3}, response_format={"type": "json_object"})))
    body = json.loads(rec.requests[0].content)
    assert rec.requests[0].url.path == "/v1/chat/completions"
    assert body["model"] == "provider-model" and body["max_tokens"] == 32 and body["response_format"] == {"type": "json_object"}
    assert body["stream"] is False and body["seed"] == 3
    assert rec.requests[0].headers["authorization"] == f"Bearer {FAKE_KEY}"
    assert r.text == '{"status": "ok", "echo_token": "e"}'
    assert r.returned_model == "provider-model-2026-01-01" and r.system_fingerprint == "fp_1"
    assert r.provider_request_id == "req_abc" and r.raw_usage["total_tokens"] == 16


@pytest.mark.parametrize("status,body,headers,expected,retry_after", [
    (401, {"error": {"message": "bad key sk-test-not-a-real-key-0000000000", "type": "auth", "code": "invalid_api_key"}}, None, ErrorClass.PROVIDER_AUTH, None),
    (403, {"error": {"message": "no", "type": "perm", "code": None}}, None, ErrorClass.PROVIDER_PERMISSION, None),
    (404, {"error": {"message": "model not found", "type": "x", "code": "model_not_found"}}, None, ErrorClass.PROVIDER_NOT_FOUND, None),
    (400, {"error": {"message": "bad", "type": "invalid_request_error", "code": None}}, None, ErrorClass.PROVIDER_BAD_REQUEST, None),
    (400, {"error": {"message": "too long", "type": "invalid_request_error", "code": "context_length_exceeded"}}, None, ErrorClass.CONTEXT_LIMIT, None),
    (429, {"error": {"message": "slow down", "type": "rate", "code": "rate_limit_exceeded"}}, {"retry-after": "3"}, ErrorClass.RATE_LIMIT, 3.0),
    (429, {"error": {"message": "quota", "type": "insufficient_quota", "code": "insufficient_quota"}}, None, ErrorClass.PROVIDER_QUOTA, None),
    (503, {"error": {"message": "down", "type": "server", "code": None}}, {"retry-after-ms": "1500"}, ErrorClass.PROVIDER_SERVER, 1.5),
    (402, {"error": {"message": "Insufficient Balance", "type": "unknown_error", "code": "invalid_request_error"}}, None, ErrorClass.PROVIDER_QUOTA, None),
    (422, {"error": {"message": "Invalid Parameters", "type": "invalid_request_error", "code": None}}, None, ErrorClass.PROVIDER_BAD_REQUEST, None),
])
def test_error_mapping(status, body, headers, expected, retry_after):
    p = provider(Recorder([(status, body, headers)]))
    with pytest.raises(ProviderError) as exc:
        asyncio.run(p.complete(preq()))
    assert exc.value.error_class == expected and exc.value.status_code == status
    assert exc.value.retry_after_s == retry_after
    assert FAKE_KEY not in exc.value.message and FAKE_KEY not in json.dumps(exc.value.body or {})


def test_connection_error_mapping():
    def boom(request):
        raise httpx2.ConnectError("unreachable")

    p = OpenAICompatibleProvider(api_key=FAKE_KEY, base_url="http://mock.local/v1", timeout_s=5,
                                 http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(boom)))
    with pytest.raises(ProviderError) as exc:
        asyncio.run(p.complete(preq()))
    assert exc.value.error_class == ErrorClass.PROVIDER_CONNECTION


def test_timeout_mapping():
    def slow(request):
        raise httpx2.ReadTimeout("slow")

    p = OpenAICompatibleProvider(api_key=FAKE_KEY, base_url="http://mock.local/v1", timeout_s=5,
                                 http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(slow)))
    with pytest.raises(ProviderError) as exc:
        asyncio.run(p.complete(preq()))
    assert exc.value.error_class == ErrorClass.TIMEOUT


def test_sdk_does_not_retry_internally():
    rec = Recorder([(500, {"error": {"message": "x", "type": "server", "code": None}}, None)] * 3)
    with pytest.raises(ProviderError):
        asyncio.run(provider(rec).complete(preq()))
    assert len(rec.requests) == 1


def test_full_client_through_sdk(monkeypatch):
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "1")  # the transport is local; no external request is possible
    rec = Recorder([(429, {"error": {"message": "slow", "type": "rate", "code": "rate_limit_exceeded"}}, {"retry-after": "0"}),
                    (200, completion(finish="length", content='{"status"'), None),
                    (200, completion(), None)])
    prof = ModelProfile(profile_id="sdk", purpose="development", provider="openai_compatible", model_id="provider-model",
                        retry=RetryPolicy(backoff_base_s=0.001, jitter=False))
    client = ModelClient(prof, provider(rec))
    budget = ExecutionBudget(BudgetLimits(max_calls=5))
    request = ModelRequest(prompt_id="p", prompt_version="1", messages=[{"role": "user", "content": "x"}])
    res = asyncio.run(client.invoke_structured(request, ConnectionProbe, budget=budget))
    assert res.status == "FAILED" and res.error_class == "OUTPUT_TRUNCATED"
    assert [a.attempt_kind for a in res.attempts] == ["initial", "network_retry"]
    assert res.attempts[1].usage.input_tokens == 11 and res.attempts[1].usage.cached_input_tokens == 3
    assert res.sdk["name"] == "openai"
    assert FAKE_KEY not in json.dumps(res.public_dict())


def test_extra_body_is_sent_and_reasoning_content_is_only_measured():
    body = completion()
    body["choices"][0]["message"]["reasoning_content"] = "private chain of thought"
    rec = Recorder([(200, body, None)])
    r = asyncio.run(provider(rec).complete(preq(params={"max_tokens": 64}, extra_body={"thinking": {"type": "disabled"}})))
    sent = json.loads(rec.requests[0].content)
    assert sent["thinking"] == {"type": "disabled"} and sent["max_tokens"] == 64
    assert r.metadata["reasoning_content_chars"] == len("private chain of thought")
    assert "private chain of thought" not in json.dumps(r.metadata)


def test_client_forwards_profile_extra_body_and_records_it(monkeypatch):
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "1")
    rec = Recorder([(200, completion(), None)])
    prof = ModelProfile(profile_id="ds", purpose="development", provider="openai_compatible", model_id="provider-model",
                        structured_output_mode="json_object", supported_params=("max_output_tokens",), max_output_tokens=128,
                        extra_body={"thinking": {"type": "disabled"}})
    res = asyncio.run(ModelClient(prof, provider(rec)).invoke_structured(
        ModelRequest(prompt_id="p", prompt_version="1", messages=[{"role": "user", "content": "json"}]), ConnectionProbe,
        budget=ExecutionBudget(BudgetLimits(max_calls=1))))
    sent = json.loads(rec.requests[0].content)
    assert res.ok and sent["thinking"] == {"type": "disabled"} and sent["response_format"] == {"type": "json_object"}
    assert sent["max_tokens"] == 128 and "temperature" not in sent and "seed" not in sent
    assert res.effective_config["extra_body"] == {"thinking": {"type": "disabled"}}


@pytest.mark.parametrize("finish", ["insufficient_system_resource", "aborted"])
def test_provider_interrupted_finish_reasons_fail_as_server_errors(monkeypatch, finish):
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "1")
    rec = Recorder([(200, completion(finish=finish), None)])
    prof = ModelProfile(profile_id="ds", purpose="development", provider="openai_compatible", model_id="provider-model")
    res = asyncio.run(ModelClient(prof, provider(rec)).invoke_structured(
        ModelRequest(prompt_id="p", prompt_version="1", messages=[{"role": "user", "content": "x"}]), ConnectionProbe,
        budget=ExecutionBudget(BudgetLimits(max_calls=1))))
    assert res.status == "FAILED" and res.error_class == "PROVIDER_SERVER" and res.parsed is None


def test_repo_profile_file_is_secret_free_and_within_approved_limits():
    from pathlib import Path
    from app.llm.config import load_profiles
    path = Path(__file__).resolve().parents[1] / "config" / "llm_profiles.json"
    text = path.read_text(encoding="utf-8")
    assert "sk-" not in text and "Bearer" not in text
    prof = load_profiles(path)["deepseek_flash_dev"]
    assert prof.api_key_env == "FYP_LLM_API_KEY" and prof.structured_output_mode == "json_object"
    assert prof.max_output_tokens <= 2048 and prof.retry.max_network_retries <= 1 and prof.concurrency_limit == 1
    assert prof.extra_body == {"thinking": {"type": "disabled"}} and prof.pricing is not None and prof.pricing.source
