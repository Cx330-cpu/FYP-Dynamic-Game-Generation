"""
Model configuration (ModelProfile) and secret resolution.

A ModelProfile is a frozen, secret-free description of one model configuration. Profiles
are classified by purpose (development, smoke_test, experimental, mock_test); this task
does not choose the formal experiment model (DEC-U10 stays open). The ModelClient never
selects a model from the caller's identity.

Requested vs effective configuration: `effective_params()` sends only parameters listed in
`supported_params`; everything else that was requested is reported as unsupported and not
sent, and parameters left unset are reported as provider defaults.

Secrets: the API key is read only from the environment variable named by `api_key_env`
at call time; it is never stored on the profile, logged or written to artefacts. Real
calls additionally require FYP_LLM_REAL_CALLS=1.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

from app.llm.errors import ConfigurationError

REAL_CALLS_ENV = "FYP_LLM_REAL_CALLS"
ENV_PREFIX = "FYP_LLM_"


class RetryPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_network_retries: int = Field(default=2, ge=0, le=5)
    max_format_retries: int = Field(default=0, ge=0, le=2)
    backoff_base_s: float = Field(default=0.5, ge=0)
    backoff_max_s: float = Field(default=8.0, ge=0)
    jitter: bool = True


class Pricing(BaseModel):
    """Researcher-confirmed price table; never invented. Rates are per one million tokens."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    currency: str = Field(min_length=1)
    input_per_million: float = Field(ge=0)
    output_per_million: float = Field(ge=0)
    cached_input_per_million: Optional[float] = Field(default=None, ge=0)
    source: str = Field(min_length=1)
    effective_date: str = Field(min_length=1)


class ModelProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str = Field(min_length=1)
    purpose: Literal["development", "smoke_test", "experimental", "mock_test"]
    provider: Literal["openai_compatible", "mock"]
    model_id: str = Field(min_length=1)
    base_url: Optional[str] = None
    api_key_env: str = "FYP_LLM_API_KEY"
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    seed: Optional[int] = None
    max_output_tokens: int = Field(default=1024, ge=1)
    max_context_tokens: Optional[int] = Field(default=None, ge=1)
    request_timeout_s: float = Field(default=60.0, gt=0)
    structured_output_mode: Literal["json_schema", "json_object", "prompt_json"] = "json_schema"
    supported_params: Tuple[str, ...] = ("temperature", "top_p", "seed", "max_output_tokens")
    output_token_param: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"
    retry: RetryPolicy = RetryPolicy()
    concurrency_limit: int = Field(default=1, ge=1)
    prompt_version: Optional[str] = None
    pricing: Optional[Pricing] = None
    # provider-specific request fields sent verbatim (e.g. DeepSeek {"thinking": {"type": "disabled"}}); never secrets
    extra_body: Optional[Dict[str, Any]] = None

    def requested_params(self) -> Dict[str, Any]:
        return {k: getattr(self, k) for k in ("temperature", "top_p", "seed", "max_output_tokens") if getattr(self, k) is not None}

    def effective_params(self) -> Tuple[Dict[str, Any], List[str], List[str]]:
        """(params to send in provider vocabulary, unsupported requested params, params left to provider default)."""
        sent: Dict[str, Any] = {}
        unsupported: List[str] = []
        defaults: List[str] = []
        for name in ("temperature", "top_p", "seed", "max_output_tokens"):
            value = getattr(self, name)
            if value is None:
                defaults.append(name)
            elif name not in self.supported_params:
                unsupported.append(name)
            else:
                sent[self.output_token_param if name == "max_output_tokens" else name] = value
        return sent, unsupported, defaults

    def public_dict(self) -> Dict[str, Any]:
        """Profile as recorded in artefacts (contains no secret, only the env var name)."""
        return self.model_dump(mode="json")


def real_calls_enabled() -> bool:
    return os.environ.get(REAL_CALLS_ENV) == "1"


def resolve_api_key(profile: ModelProfile) -> str:
    value = os.environ.get(profile.api_key_env)
    if not value:
        raise ConfigurationError(f"environment variable {profile.api_key_env} is not set")
    return value


def load_profiles(path: Path) -> Dict[str, ModelProfile]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {p["profile_id"]: ModelProfile.model_validate(p) for p in data["profiles"]}


def profile_from_env(base: Optional[ModelProfile] = None, env: Optional[Mapping[str, str]] = None, *,
                     purpose: str = "smoke_test", profile_id: str = "env_profile") -> ModelProfile:
    """Build or override a profile from FYP_LLM_MODEL_ID / BASE_URL / STRUCTURED_OUTPUT_MODE / OUTPUT_TOKEN_PARAM / EXTRA_BODY."""
    env = os.environ if env is None else env
    model_id = env.get(f"{ENV_PREFIX}MODEL_ID") or (base.model_id if base else None)
    if not model_id:
        raise ConfigurationError(f"{ENV_PREFIX}MODEL_ID is not set")
    data = base.model_dump() if base else {"profile_id": profile_id, "purpose": purpose, "provider": "openai_compatible"}
    data["model_id"] = model_id
    if env.get(f"{ENV_PREFIX}BASE_URL"):
        data["base_url"] = env[f"{ENV_PREFIX}BASE_URL"]
    if env.get(f"{ENV_PREFIX}STRUCTURED_OUTPUT_MODE"):
        data["structured_output_mode"] = env[f"{ENV_PREFIX}STRUCTURED_OUTPUT_MODE"]
    if env.get(f"{ENV_PREFIX}OUTPUT_TOKEN_PARAM"):
        data["output_token_param"] = env[f"{ENV_PREFIX}OUTPUT_TOKEN_PARAM"]
    if env.get(f"{ENV_PREFIX}EXTRA_BODY"):
        try:
            data["extra_body"] = json.loads(env[f"{ENV_PREFIX}EXTRA_BODY"])
        except json.JSONDecodeError as exc:
            raise ConfigurationError(f"{ENV_PREFIX}EXTRA_BODY is not a JSON object: {exc}") from None
    return ModelProfile.model_validate(data)
