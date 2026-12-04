"""
Scripted deterministic provider for tests and the mock demonstration.

Every call through it is recorded as MOCK_MODEL_CALL; it proves call-chain behaviour only,
never real model quality or real API compatibility.
"""
from __future__ import annotations

import asyncio
from typing import Any, Callable, List, Optional, Sequence, Union

from app.llm.errors import ProviderError
from app.llm.providers.base import ProviderRequest, ProviderResponse

Step = Union[ProviderResponse, ProviderError, Callable[[ProviderRequest], Any]]


def mock_response(text: Optional[str], *, finish_reason: str = "stop", usage: Optional[dict] = None, refusal: Optional[str] = None,
                  model: str = "mock-model") -> ProviderResponse:
    if usage is None and text is not None:
        usage = {"prompt_tokens": 10, "completion_tokens": max(1, len(text) // 4), "total_tokens": 10 + max(1, len(text) // 4)}
    return ProviderResponse(text=text, refusal=refusal, finish_reason=finish_reason, returned_model=model,
                            provider_request_id="mock-req", raw_usage=usage)


class MockProvider:
    name = "mock"
    sdk_name = "none"
    sdk_version = "n/a"
    is_mock = True

    def __init__(self, steps: Sequence[Step] = (), *, default: Optional[Step] = None, delay_s: float = 0.0) -> None:
        self._steps: List[Step] = list(steps)
        self._default = default
        self.delay_s = delay_s
        self.requests: List[ProviderRequest] = []
        self.completed = 0
        self.cancelled = 0

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        self.requests.append(request)
        step = self._steps.pop(0) if self._steps else self._default
        try:
            if self.delay_s:
                await asyncio.sleep(self.delay_s)
            if callable(step) and not isinstance(step, (ProviderResponse, ProviderError)):
                step = step(request)
                if asyncio.iscoroutine(step):
                    step = await step
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        if step is None:
            raise AssertionError("MockProvider has no scripted response left")
        if isinstance(step, ProviderError):
            raise step
        self.completed += 1
        return step

    async def aclose(self) -> None:
        return None
