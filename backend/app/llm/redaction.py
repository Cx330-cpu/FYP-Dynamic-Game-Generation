"""Credential redaction for every string the LLM layer logs, stores or raises."""
from __future__ import annotations

import os
import re
from typing import Any, Iterable

REDACTED = "[REDACTED]"
_PATTERNS = (
    re.compile(r"(?i)(authorization\s*[:=]\s*)(bearer\s+)?[^\s,'\"}]+"),
    re.compile(r"(?i)(api[-_]?key\s*[:=]\s*['\"]?)[^\s,'\"}]+"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}"),
)
_SECRET_ENV_HINTS = ("KEY", "TOKEN", "SECRET", "PASSWORD")
_SENSITIVE_KEYS = ("authorization", "api_key", "api-key", "x-api-key", "openai-api-key", "token", "access_token", "secret",
                   "password", "client_secret")


def _known_secrets(extra: Iterable[str] = ()) -> list:
    values = [v for k, v in os.environ.items() if any(h in k.upper() for h in _SECRET_ENV_HINTS) and v and len(v) >= 8]
    values += [v for v in extra if v and len(v) >= 4]
    return sorted(set(values), key=len, reverse=True)


def redact_text(text: str, secrets: Iterable[str] = ()) -> str:
    if not isinstance(text, str):
        return text
    for value in _known_secrets(secrets):
        text = text.replace(value, REDACTED)
    for pat in _PATTERNS:
        text = pat.sub(lambda m: (m.group(1) if m.lastindex and m.group(1) else "") + REDACTED, text)
    return text


def redact(value: Any, secrets: Iterable[str] = ()) -> Any:
    secrets = list(secrets)
    if isinstance(value, str):
        return redact_text(value, secrets)
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if isinstance(k, str) and k.lower() in _SENSITIVE_KEYS:
                out[k] = REDACTED
            else:
                out[k] = redact(v, secrets)
        return out
    if isinstance(value, (list, tuple)):
        return [redact(v, secrets) for v in value]
    return value
