"""Error classification shared by every provider adapter and the ModelClient."""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional


class ErrorClass(str, Enum):
    REFUSAL = "REFUSAL"
    CONTENT_FILTER = "CONTENT_FILTER"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"
    OUTPUT_TRUNCATED = "OUTPUT_TRUNCATED"
    INVALID_JSON = "INVALID_JSON"
    DUPLICATE_KEY = "DUPLICATE_KEY"
    SCHEMA_VIOLATION = "SCHEMA_VIOLATION"
    NORMALIZATION_CHANGED = "NORMALIZATION_CHANGED"
    UNSUPPORTED_EXCHANGE_VALUE = "UNSUPPORTED_EXCHANGE_VALUE"
    CONTEXT_LIMIT = "CONTEXT_LIMIT"
    PROVIDER_AUTH = "PROVIDER_AUTH"
    PROVIDER_PERMISSION = "PROVIDER_PERMISSION"
    PROVIDER_QUOTA = "PROVIDER_QUOTA"
    PROVIDER_NOT_FOUND = "PROVIDER_NOT_FOUND"
    PROVIDER_BAD_REQUEST = "PROVIDER_BAD_REQUEST"
    RATE_LIMIT = "RATE_LIMIT"
    PROVIDER_SERVER = "PROVIDER_SERVER"
    PROVIDER_CONNECTION = "PROVIDER_CONNECTION"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    TIMEOUT = "TIMEOUT"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    CANCELLED = "CANCELLED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    REAL_CALLS_DISABLED = "REAL_CALLS_DISABLED"


# Transient failures the ModelClient may retry within the retry policy, budget and deadline.
RETRYABLE = frozenset({ErrorClass.RATE_LIMIT, ErrorClass.PROVIDER_SERVER, ErrorClass.PROVIDER_CONNECTION, ErrorClass.TIMEOUT})
# Output-format failures; retried only when ModelProfile.retry.max_format_retries > 0, by resending the identical request.
FORMAT_RETRYABLE = frozenset({
    ErrorClass.EMPTY_RESPONSE, ErrorClass.INVALID_JSON, ErrorClass.DUPLICATE_KEY, ErrorClass.SCHEMA_VIOLATION,
    ErrorClass.NORMALIZATION_CHANGED, ErrorClass.UNSUPPORTED_EXCHANGE_VALUE,
})


class ProviderError(Exception):
    """Raised by provider adapters. `message` must already be redacted."""

    def __init__(self, error_class: ErrorClass, message: str, *, status_code: Optional[int] = None,
                 retry_after_s: Optional[float] = None, request_id: Optional[str] = None, body: Any = None) -> None:
        super().__init__(f"{error_class.value}: {message}")
        self.error_class = error_class
        self.message = message
        self.status_code = status_code
        self.retry_after_s = retry_after_s
        self.request_id = request_id
        self.body = body


class ConfigurationError(ValueError):
    pass
