"""Minimal provider interface used by the ModelClient."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Protocol

from pydantic import BaseModel, Field


class ProviderRequest(BaseModel):
    model_id: str
    messages: List[Dict[str, str]]
    params: Dict[str, Any] = Field(default_factory=dict)  # already filtered to supported params
    response_format: Optional[Dict[str, Any]] = None
    extra_body: Optional[Dict[str, Any]] = None
    timeout_s: float


class ProviderResponse(BaseModel):
    text: Optional[str] = None
    refusal: Optional[str] = None
    finish_reason: Optional[str] = None
    returned_model: Optional[str] = None
    system_fingerprint: Optional[str] = None
    provider_request_id: Optional[str] = None
    response_id: Optional[str] = None
    raw_usage: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Provider(Protocol):
    name: str
    sdk_name: str
    sdk_version: str
    is_mock: bool

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        """Send one request; raise app.llm.errors.ProviderError on failure. Never retries internally."""
        ...

    async def aclose(self) -> None:
        ...
