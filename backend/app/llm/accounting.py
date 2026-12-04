"""
Usage, latency and cost accounting for every provider request actually sent.

- NormalizedUsage keeps the provider's own numbers. `reasoning_tokens` and
  `cached_input_tokens` are subsets of output and input tokens respectively and are never
  added again. Missing usage is UNKNOWN, never zero.
- Costs come only from a researcher-confirmed Pricing table: ESTIMATED when one exists,
  UNKNOWN otherwise (a missing price is not "free").
- Every attempt (success, failure, timeout, retry, cancellation after sending) becomes a
  CallRecord in the run's UsageLedger; mock and real calls are labelled separately.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional

from pydantic import BaseModel, Field

from app.llm.redaction import redact

MOCK_MODEL_CALL = "MOCK_MODEL_CALL"
REAL_MODEL_CALL = "REAL_MODEL_CALL"


class NormalizedUsage(BaseModel):
    status: Literal["REPORTED", "UNKNOWN"] = "UNKNOWN"
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    cached_input_tokens: Optional[int] = None  # subset of input_tokens
    reasoning_tokens: Optional[int] = None  # subset of output_tokens
    note: str = ""


def normalize_openai_usage(raw: Optional[Mapping[str, Any]]) -> NormalizedUsage:
    if not raw or raw.get("prompt_tokens") is None or raw.get("completion_tokens") is None:
        return NormalizedUsage(status="UNKNOWN", note="provider returned no usage object")
    details_in = raw.get("prompt_tokens_details") or {}
    details_out = raw.get("completion_tokens_details") or {}
    return NormalizedUsage(
        status="REPORTED",
        input_tokens=raw["prompt_tokens"],
        output_tokens=raw["completion_tokens"],
        total_tokens=raw.get("total_tokens"),
        cached_input_tokens=details_in.get("cached_tokens"),
        reasoning_tokens=details_out.get("reasoning_tokens"),
        note="reasoning_tokens are included in output_tokens; cached_input_tokens are included in input_tokens",
    )


class CostRecord(BaseModel):
    status: Literal["ESTIMATED", "PROVIDER_REPORTED", "UNKNOWN"] = "UNKNOWN"
    amount: Optional[float] = None
    currency: Optional[str] = None
    pricing_source: Optional[str] = None
    pricing_effective_date: Optional[str] = None
    rule: str = ""


def estimate_cost(usage: Optional[NormalizedUsage], pricing: Any) -> CostRecord:
    if pricing is None:
        return CostRecord(status="UNKNOWN", rule="no researcher-confirmed pricing configured")
    if usage is None or usage.status != "REPORTED":
        return CostRecord(status="UNKNOWN", currency=pricing.currency, pricing_source=pricing.source,
                          pricing_effective_date=pricing.effective_date, rule="usage unknown")
    cached = usage.cached_input_tokens or 0
    cached_rate = pricing.cached_input_per_million if pricing.cached_input_per_million is not None else pricing.input_per_million
    amount = ((usage.input_tokens - cached) * pricing.input_per_million + cached * cached_rate
              + usage.output_tokens * pricing.output_per_million) / 1_000_000
    return CostRecord(status="ESTIMATED", amount=round(amount, 10), currency=pricing.currency, pricing_source=pricing.source,
                      pricing_effective_date=pricing.effective_date,
                      rule="(input-cached)*input_rate + cached*cached_rate + output*output_rate, per 1M tokens")


def ceiling_cost(input_tokens: int, output_tokens: int, pricing: Any) -> Optional[float]:
    if pricing is None:
        return None
    return (input_tokens * pricing.input_per_million + output_tokens * pricing.output_per_million) / 1_000_000


class CallTimings(BaseModel):
    budget_wait_ms: float = 0.0
    retry_wait_ms: float = 0.0
    request_ms: Optional[float] = None
    extraction_ms: Optional[float] = None
    validation_ms: Optional[float] = None


class CallRecord(BaseModel):
    call_id: str
    attempt: int
    attempt_kind: Literal["initial", "network_retry", "format_retry"]
    mode: Literal["MOCK_MODEL_CALL", "REAL_MODEL_CALL"]
    provider: str
    stage: str
    caller: str
    prompt_id: str
    prompt_version: str
    requested_model: str
    returned_model: Optional[str] = None
    system_fingerprint: Optional[str] = None
    provider_request_id: Optional[str] = None
    sent: bool
    status: Literal["SUCCESS", "FAILED", "CANCELLED"]
    error_class: Optional[str] = None
    error_message: Optional[str] = None
    finish_reason: Optional[str] = None
    usage: NormalizedUsage = Field(default_factory=NormalizedUsage)
    raw_usage: Optional[Dict[str, Any]] = None
    cost: CostRecord = Field(default_factory=CostRecord)
    timings: CallTimings = Field(default_factory=CallTimings)
    started_at_utc: str
    effective_params: Dict[str, Any] = Field(default_factory=dict)


class UsageLedger:
    """Thread-safe append-only record of every attempt in one run."""

    def __init__(self, run_label: str = "run") -> None:
        self.run_label = run_label
        self._lock = threading.Lock()
        self._records: List[CallRecord] = []

    def add(self, record: CallRecord) -> None:
        with self._lock:
            self._records.append(record)

    @property
    def records(self) -> List[CallRecord]:
        with self._lock:
            return list(self._records)

    def totals(self) -> Dict[str, Any]:
        recs = [r for r in self.records if r.sent]

        def total(attr: str) -> Dict[str, Any]:
            known = [getattr(r.usage, attr) for r in recs if r.usage.status == "REPORTED" and getattr(r.usage, attr) is not None]
            return {"sum_reported": sum(known), "calls_with_unknown": len(recs) - len(known)}

        costs = [r.cost for r in recs]
        return {
            "run_label": self.run_label,
            "attempts_recorded": len(self.records),
            "requests_sent": len(recs),
            "successful": sum(r.status == "SUCCESS" for r in recs),
            "failed": sum(r.status == "FAILED" for r in recs),
            "cancelled_after_send": sum(r.status == "CANCELLED" for r in recs),
            "network_retries": sum(r.attempt_kind == "network_retry" for r in recs),
            "format_retries": sum(r.attempt_kind == "format_retry" for r in recs),
            "mock_calls": sum(r.mode == MOCK_MODEL_CALL for r in recs),
            "real_calls": sum(r.mode == REAL_MODEL_CALL for r in recs),
            "input_tokens": total("input_tokens"),
            "output_tokens": total("output_tokens"),
            "total_tokens": total("total_tokens"),
            "cached_input_tokens": total("cached_input_tokens"),
            "reasoning_tokens_subset_of_output": total("reasoning_tokens"),
            "cost": {
                "estimated_sum": round(sum(c.amount for c in costs if c.status == "ESTIMATED" and c.amount is not None), 10),
                "currency": next((c.currency for c in costs if c.currency), None),
                "calls_with_unknown_cost": sum(c.status == "UNKNOWN" for c in costs),
            },
            "request_ms_sum": round(sum(r.timings.request_ms or 0 for r in recs), 3),
            "retry_wait_ms_sum": round(sum(r.timings.retry_wait_ms for r in self.records), 3),
            "budget_wait_ms_sum": round(sum(r.timings.budget_wait_ms for r in self.records), 3),
        }

    def to_trace_totals(self) -> Dict[str, Any]:
        """Inputs for a future ExecutionTrace; unknown usage is reported, not zero-filled."""
        t = self.totals()
        return {
            "total_llm_calls": t["requests_sent"],
            "total_input_tokens": t["input_tokens"]["sum_reported"],
            "total_output_tokens": t["output_tokens"]["sum_reported"],
            "calls_with_unknown_usage": t["input_tokens"]["calls_with_unknown"],
        }

    def write_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            for r in self.records:
                fh.write(json.dumps(redact(r.model_dump(mode="json")), ensure_ascii=False) + "\n")
