"""
OpenAI-compatible provider adapter (official `openai` Python SDK, Chat Completions API).

Verified against the installed SDK source (openai 3.63.0, transport httpx2):
- `AsyncOpenAI(api_key=..., base_url=..., timeout=..., max_retries=..., http_client=httpx2.AsyncClient)`;
- `client.chat.completions.create(model=..., messages=..., stream=False, response_format=...,
  temperature/top_p/seed/max_tokens|max_completion_tokens, timeout=...)` returns `ChatCompletion`
  with `choices[0].message.content/.refusal`, `choices[0].finish_reason`, `model`,
  `system_fingerprint`, `usage` (prompt/completion/total tokens + details) and `_request_id`;
- errors: AuthenticationError, PermissionDeniedError, NotFoundError, BadRequestError,
  UnprocessableEntityError, RateLimitError, InternalServerError / APIStatusError (5xx),
  APITimeoutError, APIConnectionError, APIResponseValidationError.

SDK-internal retries are disabled (`max_retries=0`): the ModelClient owns retry, backoff and
budget accounting, so no request is ever sent without being counted.

`base_url` lets the same adapter reach OpenAI or another endpoint implementing the Chat
Completions protocol. Whether that endpoint supports `json_schema` structured output is a
property of the endpoint; the profile's `structured_output_mode` must match it.
"""
from __future__ import annotations

import email.utils
import time
from typing import Any, Dict, Optional

from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.base import ProviderRequest, ProviderResponse
from app.llm.redaction import redact, redact_text


def _sdk():
    import openai  # imported lazily so the validator never needs the SDK

    return openai


def sdk_version() -> str:
    try:
        return _sdk().__version__
    except Exception:  # noqa: BLE001
        return "unavailable"


def _retry_after(headers: Any) -> Optional[float]:
    if headers is None:
        return None
    try:
        ms = headers.get("retry-after-ms")
        if ms is not None:
            return max(0.0, float(ms) / 1000)
        value = headers.get("retry-after")
        if value is None:
            return None
        try:
            return max(0.0, float(value))
        except ValueError:
            parsed = email.utils.parsedate_to_datetime(value)
            return max(0.0, parsed.timestamp() - time.time())
    except Exception:  # noqa: BLE001 - malformed header: ignore rather than guess
        return None


def classify_openai_error(exc: Exception, secrets: tuple = ()) -> ProviderError:
    openai = _sdk()
    message = redact_text(str(getattr(exc, "message", None) or exc), secrets)
    status = getattr(exc, "status_code", None)
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) if response is not None else None
    request_id = getattr(exc, "request_id", None)
    code = (getattr(exc, "code", None) or "") if not isinstance(exc, openai.APIConnectionError) else ""
    body = redact(getattr(exc, "body", None), secrets)
    kw = dict(status_code=status, request_id=request_id, body=body)
    if isinstance(exc, openai.APITimeoutError):
        return ProviderError(ErrorClass.TIMEOUT, message, **kw)
    if isinstance(exc, openai.APIConnectionError):
        return ProviderError(ErrorClass.PROVIDER_CONNECTION, message, **kw)
    if isinstance(exc, openai.AuthenticationError):
        return ProviderError(ErrorClass.PROVIDER_AUTH, message, **kw)
    if isinstance(exc, openai.PermissionDeniedError):
        return ProviderError(ErrorClass.PROVIDER_PERMISSION, message, **kw)
    if isinstance(exc, openai.NotFoundError):
        return ProviderError(ErrorClass.PROVIDER_NOT_FOUND, message, **kw)
    if isinstance(exc, openai.RateLimitError):
        if code == "insufficient_quota":
            return ProviderError(ErrorClass.PROVIDER_QUOTA, message, **kw)
        return ProviderError(ErrorClass.RATE_LIMIT, message, retry_after_s=_retry_after(headers), **kw)
    if isinstance(exc, (openai.BadRequestError, openai.UnprocessableEntityError)):
        if code == "context_length_exceeded" or "context length" in message.lower() or "maximum context" in message.lower():
            return ProviderError(ErrorClass.CONTEXT_LIMIT, message, **kw)
        return ProviderError(ErrorClass.PROVIDER_BAD_REQUEST, message, **kw)
    if isinstance(exc, openai.APIStatusError):
        if status is not None and status >= 500:
            return ProviderError(ErrorClass.PROVIDER_SERVER, message, retry_after_s=_retry_after(headers), **kw)
        if status == 402:  # payment required / insufficient balance (e.g. DeepSeek)
            return ProviderError(ErrorClass.PROVIDER_QUOTA, message, **kw)
        return ProviderError(ErrorClass.PROVIDER_ERROR, message, **kw)
    return ProviderError(ErrorClass.PROVIDER_ERROR, message, **kw)


class OpenAICompatibleProvider:
    name = "openai_compatible"
    sdk_name = "openai"
    is_mock = False

    def __init__(self, *, api_key: str, base_url: Optional[str], timeout_s: float, http_client: Any = None) -> None:
        openai = _sdk()
        self.sdk_version = openai.__version__
        self._secrets = (api_key,)
        kwargs: Dict[str, Any] = dict(api_key=api_key, timeout=timeout_s, max_retries=0)
        if base_url:
            kwargs["base_url"] = base_url
        if http_client is not None:
            kwargs["http_client"] = http_client
        self._client = openai.AsyncOpenAI(**kwargs)

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        kwargs: Dict[str, Any] = dict(model=request.model_id, messages=request.messages, stream=False, timeout=request.timeout_s)
        kwargs.update(request.params)
        if request.response_format is not None:
            kwargs["response_format"] = request.response_format
        if request.extra_body:
            kwargs["extra_body"] = request.extra_body
        try:
            resp = await self._client.chat.completions.create(**kwargs)
        except _sdk().OpenAIError as exc:
            raise classify_openai_error(exc, self._secrets) from None
        if not resp.choices:
            return ProviderResponse(text=None, finish_reason=None, returned_model=resp.model,
                                    raw_usage=resp.usage.model_dump() if resp.usage else None,
                                    provider_request_id=getattr(resp, "_request_id", None), response_id=resp.id)
        choice = resp.choices[0]
        reasoning = getattr(choice.message, "reasoning_content", None)  # provider extension (e.g. DeepSeek thinking mode)
        return ProviderResponse(
            text=choice.message.content,
            refusal=getattr(choice.message, "refusal", None),
            finish_reason=choice.finish_reason,
            returned_model=resp.model,
            system_fingerprint=resp.system_fingerprint,
            provider_request_id=getattr(resp, "_request_id", None),
            response_id=resp.id,
            raw_usage=resp.usage.model_dump(mode="json") if resp.usage else None,
            metadata={"service_tier": resp.service_tier, "created": resp.created,
                      "reasoning_content_chars": len(reasoning) if isinstance(reasoning, str) else None},
        )

    async def aclose(self) -> None:
        await self._client.close()
