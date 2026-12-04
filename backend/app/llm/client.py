"""
ModelClient: the one model-calling path shared by every future caller (baseline, Manager,
specialist agents, semantic validator, repair).

    validated ModelRequest -> profile resolution (requested vs effective params)
      -> context-limit check (no truncation) -> ExecutionBudget reservation
      -> provider request (SDK retries off; per-request timeout bounded by the run deadline;
         raced with cancellation) -> response extraction (refusal / truncation / empty)
      -> strict raw JSON parsing (app.services.raw_json)
      -> full contract validation incl. type-aware normalisation and exchange boundary
      -> usage settlement + CallRecord -> ModelCallResult

The client calls, parses and validates. It never fills in missing fields, picks substitute
ids, removes operations, edits stories or makes a hidden second call to fix content. Network
retries (transient errors only) and format retries (off by default; identical request resent,
no error feedback) are explicit, counted against the shared budget, recorded per attempt and
identical for every architecture. SDK retries, client retries, future Manager replanning and
future RQ2 repair are separate layers; only the first two live here and the SDK layer is off.

Cancellation is local: a cancelled call starts no further request and never returns SUCCESS,
and an in-flight request is abandoned with usage UNKNOWN because the provider may still
compute and bill it.
"""
from __future__ import annotations

import asyncio
import random
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Type

from pydantic import BaseModel, ConfigDict, Field

from app.core.version import CONTRACT_VERSION
from app.llm.accounting import (
    MOCK_MODEL_CALL,
    REAL_MODEL_CALL,
    CallRecord,
    CallTimings,
    NormalizedUsage,
    UsageLedger,
    ceiling_cost,
    estimate_cost,
    normalize_openai_usage,
)
from app.llm.budget import BudgetExhausted, ExecutionBudget
from app.llm.config import ModelProfile, real_calls_enabled, resolve_api_key
from app.llm.errors import FORMAT_RETRYABLE, RETRYABLE, ConfigurationError, ErrorClass, ProviderError
from app.llm.providers.base import Provider, ProviderRequest, ProviderResponse
from app.llm.redaction import redact, redact_text
from app.llm.structured_output import build_response_format
from app.services.contract_input import validate_raw_contract
from app.services.raw_json import DUPLICATE_KEY, JsonBoundaryError, parse_json_text


class CancellationToken:
    """Thread-safe, event-loop-agnostic cancellation flag."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()


class ModelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt_id: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    prompt_sha256: Optional[str] = None
    messages: List[Dict[str, str]] = Field(min_length=1)
    stage: str = "unspecified"
    caller: str = "unspecified"


class ModelCallResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    call_id: str
    status: Literal["SUCCESS", "FAILED", "CANCELLED", "BUDGET_EXHAUSTED", "BLOCKED"]
    mode: Literal["MOCK_MODEL_CALL", "REAL_MODEL_CALL", "REAL_MODEL_CALL_BLOCKED"]
    error_class: Optional[str] = None
    error_message: Optional[str] = None
    termination_reason: str = ""
    parsed: Optional[BaseModel] = None
    parsed_json: Optional[Any] = None
    raw_text: Optional[str] = None
    wrapper_removed: Optional[str] = None
    contract_errors: List[Dict[str, Any]] = Field(default_factory=list)
    provider_metadata: Dict[str, Any] = Field(default_factory=dict)
    attempts: List[CallRecord] = Field(default_factory=list)
    requested_config: Dict[str, Any] = Field(default_factory=dict)
    effective_config: Dict[str, Any] = Field(default_factory=dict)
    unsupported_params: List[str] = Field(default_factory=list)
    provider_default_params: List[str] = Field(default_factory=list)
    schema_adaptation: Dict[str, Any] = Field(default_factory=dict)
    prompt: Dict[str, Any] = Field(default_factory=dict)
    output_contract: str = ""
    contract_version: str = CONTRACT_VERSION
    sdk: Dict[str, str] = Field(default_factory=dict)
    model_snapshot_confirmed: bool = False
    input_size: Dict[str, int] = Field(default_factory=dict)
    timings_ms: Dict[str, float] = Field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == "SUCCESS"

    def public_dict(self) -> Dict[str, Any]:
        data = self.model_dump(mode="json", exclude={"parsed"})
        data["parsed"] = self.parsed.model_dump(mode="json") if self.parsed is not None else None
        return redact(data)


def estimate_tokens(messages: List[Dict[str, str]]) -> int:
    """Conservative estimate: one token per character plus per-message overhead (labelled ESTIMATED)."""
    return sum(len(m.get("content", "")) + 8 for m in messages) + 8


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class _Failure(Exception):
    def __init__(self, error_class: ErrorClass, message: str, contract_errors: Optional[List[Dict[str, Any]]] = None) -> None:
        super().__init__(message)
        self.error_class = error_class
        self.message = message
        self.contract_errors = contract_errors or []


def extract_and_validate(response: ProviderResponse, output_model: Type[BaseModel]) -> Dict[str, Any]:
    """Response -> parsed contract model. Raises _Failure with the error class; never repairs."""
    if response.refusal:
        raise _Failure(ErrorClass.REFUSAL, f"model refusal: {response.refusal[:500]}")
    if response.finish_reason == "content_filter":
        raise _Failure(ErrorClass.CONTENT_FILTER, "provider content filter stopped the output")
    if response.finish_reason == "length":
        raise _Failure(ErrorClass.OUTPUT_TRUNCATED, "finish_reason=length: output hit the token ceiling and is incomplete")
    if response.finish_reason in ("insufficient_system_resource", "aborted"):
        raise _Failure(ErrorClass.PROVIDER_SERVER, f"finish_reason={response.finish_reason}: generation interrupted by the provider")
    if response.text is None or not response.text.strip():
        raise _Failure(ErrorClass.EMPTY_RESPONSE, "provider returned no text content")
    try:
        parsed = parse_json_text(response.text, expected_top_level=dict, allow_code_fence=True)
    except JsonBoundaryError as exc:
        cls = ErrorClass.DUPLICATE_KEY if exc.code == DUPLICATE_KEY else ErrorClass.INVALID_JSON
        raise _Failure(cls, f"{exc.code}: {exc.message}", [exc.as_dict()])
    check = validate_raw_contract(parsed.value, output_model, "model_output", invalid_code="SCHEMA_VIOLATION", check_exchange=True)
    if check.errors:
        codes = {e.code for e in check.errors}
        cls = (ErrorClass.UNSUPPORTED_EXCHANGE_VALUE if "UNSUPPORTED_EXCHANGE_VALUE" in codes
               else ErrorClass.SCHEMA_VIOLATION if "SCHEMA_VIOLATION" in codes
               else ErrorClass.NORMALIZATION_CHANGED)
        raise _Failure(cls, f"{len(check.errors)} contract error(s): {check.errors[0].message}", [e.as_dict() for e in check.errors])
    return {"model": check.model, "json": parsed.value, "wrapper_removed": parsed.wrapper_removed}


class ModelClient:
    def __init__(self, profile: ModelProfile, provider: Optional[Provider] = None, *, ledger: Optional[UsageLedger] = None,
                 log_dir: Optional[Path] = None, sleep=asyncio.sleep, rng: Optional[random.Random] = None) -> None:
        self.profile = profile
        self.ledger = ledger or UsageLedger(profile.profile_id)
        self.log_dir = Path(log_dir) if log_dir else None
        self._sleep = sleep
        self._rng = rng or random.Random()
        self._provider = provider
        self._blocked: Optional[str] = None
        if provider is None:
            if profile.provider == "mock":
                raise ConfigurationError("profile.provider == 'mock' requires an explicit MockProvider")
            if not real_calls_enabled():
                self._blocked = "real model calls are disabled (set FYP_LLM_REAL_CALLS=1 after researcher authorisation)"
            else:
                try:
                    from app.llm.providers.openai_compat import OpenAICompatibleProvider

                    self._provider = OpenAICompatibleProvider(api_key=resolve_api_key(profile), base_url=profile.base_url,
                                                              timeout_s=profile.request_timeout_s)
                except ConfigurationError as exc:
                    self._blocked = str(exc)
        elif not provider.is_mock and not real_calls_enabled():
            self._blocked = "real model calls are disabled (set FYP_LLM_REAL_CALLS=1 after researcher authorisation)"

    @property
    def mode(self) -> str:
        if self._blocked:
            return "REAL_MODEL_CALL_BLOCKED"
        return MOCK_MODEL_CALL if self._provider.is_mock else REAL_MODEL_CALL

    async def aclose(self) -> None:
        if self._provider is not None:
            await self._provider.aclose()

    async def _wait(self, seconds: float, cancel: Optional[CancellationToken]) -> bool:
        """Sleep in small steps; False if cancelled."""
        end = time.monotonic() + seconds
        while True:
            if cancel is not None and cancel.cancelled:
                return False
            left = end - time.monotonic()
            if left <= 0:
                return True
            await self._sleep(min(left, 0.02))

    async def _race(self, coro: Any, cancel: Optional[CancellationToken], timeout: float) -> Any:
        task = asyncio.ensure_future(coro)
        start = time.monotonic()
        try:
            while True:
                done, _ = await asyncio.wait({task}, timeout=0.01)
                if done:
                    return task.result()
                if cancel is not None and cancel.cancelled:
                    raise asyncio.CancelledError("cancelled by caller")
                if time.monotonic() - start > timeout:
                    raise asyncio.TimeoutError()
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except BaseException:  # noqa: BLE001 - abandoned request
                    pass

    def _backoff(self, attempt: int, retry_after: Optional[float]) -> float:
        r = self.profile.retry
        delay = min(r.backoff_max_s, r.backoff_base_s * (2 ** (attempt - 1)))
        if r.jitter:
            delay = delay * (0.5 + self._rng.random() / 2)
        if retry_after is not None:
            delay = max(delay, retry_after)
        return delay

    async def invoke_structured(self, request: ModelRequest, output_model: Type[BaseModel], *, budget: ExecutionBudget,
                                cancel: Optional[CancellationToken] = None, deadline_s: Optional[float] = None) -> ModelCallResult:
        t_start = time.monotonic()
        call_id = uuid.uuid4().hex
        prof = self.profile
        params, unsupported, defaults = prof.effective_params()
        response_format, adaptation = build_response_format(output_model, prof.structured_output_mode)
        est_in = estimate_tokens(request.messages)
        result = ModelCallResult(
            call_id=call_id, status="FAILED", mode=self.mode, output_contract=output_model.__name__,
            requested_config=prof.public_dict(),
            effective_config={"params": params, "response_format_type": (response_format or {}).get("type", "none"), "extra_body": prof.extra_body},
            unsupported_params=unsupported, provider_default_params=defaults, schema_adaptation=adaptation,
            prompt={"prompt_id": request.prompt_id, "version": request.prompt_version, "sha256": request.prompt_sha256},
            sdk={"name": getattr(self._provider, "sdk_name", "unconfigured"), "version": getattr(self._provider, "sdk_version", "n/a")},
            input_size={"characters": sum(len(m.get("content", "")) for m in request.messages),
                        "utf8_bytes": sum(len(m.get("content", "").encode("utf-8")) for m in request.messages),
                        "estimated_tokens": est_in},
        )

        def finish(status: str, reason: str, error: Optional[ErrorClass] = None, message: Optional[str] = None) -> ModelCallResult:
            result.status = status  # type: ignore[assignment]
            result.termination_reason = reason
            result.error_class = error.value if error else None
            result.error_message = redact_text(message) if message else None
            result.timings_ms["total"] = round((time.monotonic() - t_start) * 1000, 3)
            if self.log_dir is not None:
                self._log(result)
            return result

        if self._blocked:
            return finish("BLOCKED", self._blocked, ErrorClass.REAL_CALLS_DISABLED if "disabled" in self._blocked else ErrorClass.CONFIGURATION_ERROR, self._blocked)
        if prof.max_context_tokens is not None and est_in + prof.max_output_tokens > prof.max_context_tokens:
            return finish("FAILED", "input does not fit the configured context window; nothing was truncated or sent", ErrorClass.CONTEXT_LIMIT,
                          f"estimated input {est_in} + output ceiling {prof.max_output_tokens} > max_context_tokens {prof.max_context_tokens}")

        network_attempts = format_attempts = 0
        attempt = 0
        kind = "initial"
        retry_wait_ms = 0.0
        while True:
            attempt += 1
            if cancel is not None and cancel.cancelled:
                return finish("CANCELLED", "cancelled before the request was sent", ErrorClass.CANCELLED)
            remaining = budget.remaining_time_s()
            if deadline_s is not None:
                elapsed = time.monotonic() - t_start
                remaining = min(remaining, deadline_s - elapsed) if remaining is not None else deadline_s - elapsed
            try:
                res = await budget.reserve(stage=request.stage, est_input_tokens=est_in, max_output_tokens=prof.max_output_tokens,
                                           est_cost=ceiling_cost(est_in, prof.max_output_tokens, prof.pricing),
                                           is_retry=kind == "network_retry", cancel=cancel, concurrency_limit=prof.concurrency_limit)
            except BudgetExhausted as exc:
                return finish("BUDGET_EXHAUSTED", f"budget exhausted ({exc.dimension}); no new request started", ErrorClass.BUDGET_EXHAUSTED, str(exc))
            except asyncio.CancelledError:
                return finish("CANCELLED", "cancelled while waiting for a budget slot", ErrorClass.CANCELLED)
            if cancel is not None and cancel.cancelled:
                budget.release(res)
                return finish("CANCELLED", "cancelled before the request was sent", ErrorClass.CANCELLED)
            if remaining is not None and remaining <= 0:
                budget.release(res)
                return finish("FAILED", "deadline reached before sending", ErrorClass.DEADLINE_EXCEEDED, "no time left in the run deadline")
            timeout = prof.request_timeout_s if remaining is None else min(prof.request_timeout_s, remaining)
            deadline_bound = remaining is not None and remaining < prof.request_timeout_s
            preq = ProviderRequest(model_id=prof.model_id, messages=request.messages, params=params, response_format=response_format,
                                   extra_body=prof.extra_body, timeout_s=timeout)
            record = dict(call_id=call_id, attempt=attempt, attempt_kind=kind, mode=MOCK_MODEL_CALL if self._provider.is_mock else REAL_MODEL_CALL,
                          provider=self._provider.name, stage=request.stage, caller=request.caller, prompt_id=request.prompt_id,
                          prompt_version=request.prompt_version, requested_model=prof.model_id, sent=True, started_at_utc=_utc(),
                          effective_params=params)
            timings = CallTimings(budget_wait_ms=res.wait_ms, retry_wait_ms=retry_wait_ms)
            retry_wait_ms = 0.0
            budget.mark_sent(res)
            t_req = time.monotonic()
            try:
                response = await self._race(self._provider.complete(preq), cancel, timeout)
            except asyncio.CancelledError:
                timings.request_ms = round((time.monotonic() - t_req) * 1000, 3)
                budget.settle(res, None)
                self._add(result, CallRecord(**record, status="CANCELLED", error_class=ErrorClass.CANCELLED.value,
                                             error_message="cancelled while the request was in flight; provider-side cost may still be incurred",
                                             usage=NormalizedUsage(status="UNKNOWN", note="request abandoned locally"),
                                             cost=estimate_cost(None, prof.pricing), timings=timings))
                return finish("CANCELLED", "cancelled while the request was in flight; the late response, if any, is discarded", ErrorClass.CANCELLED)
            except (asyncio.TimeoutError, ProviderError) as exc:
                timings.request_ms = round((time.monotonic() - t_req) * 1000, 3)
                if isinstance(exc, ProviderError):
                    err, msg, retry_after = exc.error_class, exc.message, exc.retry_after_s
                    record["provider_request_id"] = exc.request_id
                else:
                    err = ErrorClass.DEADLINE_EXCEEDED if deadline_bound else ErrorClass.TIMEOUT
                    msg, retry_after = f"no response within {round(timeout, 3)}s", None
                budget.settle(res, None)
                self._add(result, CallRecord(**record, status="FAILED", error_class=err.value, error_message=redact_text(msg),
                                             usage=NormalizedUsage(status="UNKNOWN", note="failed request; provider usage not reported"),
                                             cost=estimate_cost(None, prof.pricing), timings=timings))
                if err in RETRYABLE and network_attempts < prof.retry.max_network_retries:
                    delay = self._backoff(network_attempts + 1, retry_after)
                    rem = budget.remaining_time_s()
                    if deadline_s is not None:
                        d = deadline_s - (time.monotonic() - t_start)
                        rem = d if rem is None else min(rem, d)
                    if rem is not None and delay >= rem:
                        return finish("FAILED", f"retry wait {round(delay, 3)}s would pass the deadline", err, msg)
                    t_w = time.monotonic()
                    if not await self._wait(delay, cancel):
                        return finish("CANCELLED", "cancelled during retry backoff", ErrorClass.CANCELLED)
                    retry_wait_ms = round((time.monotonic() - t_w) * 1000, 3)
                    network_attempts += 1
                    kind = "network_retry"
                    continue
                return finish("FAILED", f"provider error {err.value} (not retried or retries exhausted)", err, msg)

            timings.request_ms = round((time.monotonic() - t_req) * 1000, 3)
            usage = normalize_openai_usage(response.raw_usage)
            cost = estimate_cost(usage, prof.pricing)
            budget.settle(res, usage, cost.amount if cost.status == "ESTIMATED" else None)
            record.update(returned_model=response.returned_model, system_fingerprint=response.system_fingerprint,
                          provider_request_id=response.provider_request_id, finish_reason=response.finish_reason)
            result.raw_text = response.text
            result.provider_metadata = {"returned_model": response.returned_model, "system_fingerprint": response.system_fingerprint,
                                        "provider_request_id": response.provider_request_id, "response_id": response.response_id,
                                        "finish_reason": response.finish_reason, "refusal": response.refusal, **response.metadata}
            result.model_snapshot_confirmed = False
            t_val = time.monotonic()
            try:
                out = extract_and_validate(response, output_model)
            except _Failure as fail:
                timings.validation_ms = round((time.monotonic() - t_val) * 1000, 3)
                result.contract_errors = fail.contract_errors
                self._add(result, CallRecord(**record, status="FAILED", error_class=fail.error_class.value, error_message=redact_text(fail.message),
                                             usage=usage, raw_usage=response.raw_usage, cost=cost, timings=timings))
                if fail.error_class in FORMAT_RETRYABLE and format_attempts < prof.retry.max_format_retries:
                    format_attempts += 1
                    kind = "format_retry"
                    continue
                return finish("FAILED", f"output rejected: {fail.error_class.value}", fail.error_class, fail.message)
            timings.validation_ms = round((time.monotonic() - t_val) * 1000, 3)
            result.contract_errors = []
            self._add(result, CallRecord(**record, status="SUCCESS", usage=usage, raw_usage=response.raw_usage, cost=cost, timings=timings))
            if cancel is not None and cancel.cancelled:
                return finish("CANCELLED", "cancelled after the response arrived; the result is discarded", ErrorClass.CANCELLED)
            result.parsed = out["model"]
            result.parsed_json = out["json"]
            result.wrapper_removed = out["wrapper_removed"]
            return finish("SUCCESS", "validated structured output")

    def _add(self, result: ModelCallResult, record: CallRecord) -> None:
        result.attempts.append(record)
        self.ledger.add(record)

    def _log(self, result: ModelCallResult) -> None:
        sub = "real" if result.mode == REAL_MODEL_CALL else "mock" if result.mode == MOCK_MODEL_CALL else "blocked"
        path = self.log_dir / sub / "model_calls.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        import json

        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(result.public_dict(), ensure_ascii=False) + "\n")
