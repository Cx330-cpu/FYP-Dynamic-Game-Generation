"""
ExecutionBudget: one shared resource budget per run / content update.

Every caller of a run (future Manager, specialist agents, Single-Agent baseline, semantic
validator, repair) reserves from the same object, so no caller gets its own copy of the
total. Reservation is atomic (a threading.Lock guards all counters, which also makes the
budget usable from several event loops or threads):

    reserve()  books one call slot, one concurrency slot, the estimated input tokens and the
               requested output-token ceiling, and the estimated cost if a cost cap is set;
    mark_sent() records that the request left the process; from then on the call always counts;
    settle()   replaces the reservation by provider-reported usage; when usage is UNKNOWN the
               reserved amounts stay charged (unknown is never treated as zero);
    release()  undoes a reservation whose request was never sent.

Strictness: call counts, concurrency, retries and the deadline are enforced before a request
starts. Token and cost limits are enforced on reservation with the output ceiling and an
input estimate; providers report actual usage only afterwards, so actual usage can exceed an
estimate. Any recorded overrun is reported and blocks every later reservation.

Reserved but unused counters for later research mechanisms (RQ1 replanning, RQ2 repair
iterations and scope expansion) are limits only; no such flow is implemented here.
"""
from __future__ import annotations

import asyncio
import itertools
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.llm.accounting import NormalizedUsage


class BudgetLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_calls: Optional[int] = Field(default=None, ge=0)
    max_input_tokens: Optional[int] = Field(default=None, ge=0)
    max_output_tokens: Optional[int] = Field(default=None, ge=0)
    max_total_tokens: Optional[int] = Field(default=None, ge=0)
    max_wall_clock_s: Optional[float] = Field(default=None, gt=0)
    max_api_retries: Optional[int] = Field(default=None, ge=0)
    max_concurrent_calls: Optional[int] = Field(default=None, ge=1)
    max_cost: Optional[float] = Field(default=None, ge=0)
    cost_currency: Optional[str] = None
    stage_call_limits: Dict[str, int] = Field(default_factory=dict)
    max_rq1_replans: Optional[int] = Field(default=None, ge=0)
    max_rq2_repair_iterations: Optional[int] = Field(default=None, ge=0)
    max_rq2_scope_expansions: Optional[int] = Field(default=None, ge=0)


class BudgetExhausted(Exception):
    def __init__(self, dimension: str, detail: str) -> None:
        super().__init__(f"{dimension}: {detail}")
        self.dimension = dimension
        self.detail = detail


@dataclass
class Reservation:
    reservation_id: int
    stage: str
    est_input_tokens: int
    max_output_tokens: int
    est_cost: Optional[float]
    is_retry: bool
    sent: bool = False
    closed: bool = False
    wait_ms: float = 0.0


@dataclass
class _Counters:
    calls_reserved: int = 0
    calls_sent: int = 0
    active: int = 0
    retries: int = 0
    input_used: int = 0
    output_used: int = 0
    total_used: int = 0
    input_reserved: int = 0
    output_reserved: int = 0
    cost_used: float = 0.0
    cost_reserved: float = 0.0
    unknown_usage_calls: int = 0
    stage_calls: Dict[str, int] = field(default_factory=dict)
    overruns: list = field(default_factory=list)
    refusals: Dict[str, int] = field(default_factory=dict)
    special: Dict[str, int] = field(default_factory=dict)


class ExecutionBudget:
    def __init__(self, limits: BudgetLimits, budget_id: str = "run", clock: Callable[[], float] = time.monotonic) -> None:
        self.limits = limits
        self.budget_id = budget_id
        self._clock = clock
        self._lock = threading.Lock()
        self._c = _Counters()
        self._ids = itertools.count(1)
        self.started_at = clock()

    # ------------------------------------------------------------------ queries
    def elapsed_s(self) -> float:
        return self._clock() - self.started_at

    def remaining_time_s(self) -> Optional[float]:
        if self.limits.max_wall_clock_s is None:
            return None
        return self.limits.max_wall_clock_s - self.elapsed_s()

    def _check(self, stage: str, est_in: int, max_out: int, est_cost: Optional[float], is_retry: bool) -> Optional[BudgetExhausted]:
        lim, c = self.limits, self._c
        rem = self.remaining_time_s()
        if rem is not None and rem <= 0:
            return BudgetExhausted("max_wall_clock_s", f"deadline of {lim.max_wall_clock_s}s reached")
        if c.overruns:
            return BudgetExhausted("overrun", f"a previous call exceeded the budget: {c.overruns[-1]}")
        if lim.max_calls is not None and c.calls_reserved + 1 > lim.max_calls:
            return BudgetExhausted("max_calls", f"{c.calls_reserved} of {lim.max_calls} calls already used or reserved")
        if is_retry and lim.max_api_retries is not None and c.retries + 1 > lim.max_api_retries:
            return BudgetExhausted("max_api_retries", f"{c.retries} of {lim.max_api_retries} retries used")
        if stage in lim.stage_call_limits and c.stage_calls.get(stage, 0) + 1 > lim.stage_call_limits[stage]:
            return BudgetExhausted(f"stage_call_limits.{stage}", f"stage limit {lim.stage_call_limits[stage]} reached")
        if lim.max_input_tokens is not None and c.input_used + c.input_reserved + est_in > lim.max_input_tokens:
            return BudgetExhausted("max_input_tokens", f"used {c.input_used} + reserved {c.input_reserved} + estimate {est_in} > {lim.max_input_tokens}")
        if lim.max_output_tokens is not None and c.output_used + c.output_reserved + max_out > lim.max_output_tokens:
            return BudgetExhausted("max_output_tokens", f"used {c.output_used} + reserved {c.output_reserved} + ceiling {max_out} > {lim.max_output_tokens}")
        if lim.max_total_tokens is not None and (c.total_used + c.input_reserved + c.output_reserved + est_in + max_out) > lim.max_total_tokens:
            return BudgetExhausted("max_total_tokens", f"total would exceed {lim.max_total_tokens}")
        if lim.max_cost is not None:
            if est_cost is None:
                return BudgetExhausted("max_cost", "a cost cap is set but no confirmed pricing exists, so cost cannot be bounded")
            if c.cost_used + c.cost_reserved + est_cost > lim.max_cost:
                return BudgetExhausted("max_cost", f"cost would exceed {lim.max_cost} {lim.cost_currency or ''}".strip())
        return None

    def _concurrency_free(self) -> bool:
        lim = self.limits.max_concurrent_calls
        return lim is None or self._c.active < lim

    # ------------------------------------------------------------------ reservation lifecycle
    async def reserve(self, *, stage: str = "unspecified", est_input_tokens: int = 0, max_output_tokens: int = 0,
                      est_cost: Optional[float] = None, is_retry: bool = False, cancel: Any = None,
                      concurrency_limit: Optional[int] = None) -> Reservation:
        start = self._clock()
        while True:
            with self._lock:
                err = self._check(stage, est_input_tokens, max_output_tokens, est_cost, is_retry)
                if err is not None:
                    self._c.refusals[err.dimension] = self._c.refusals.get(err.dimension, 0) + 1
                    raise err
                caller_ok = concurrency_limit is None or self._c.active < concurrency_limit
                if self._concurrency_free() and caller_ok:
                    c = self._c
                    c.calls_reserved += 1
                    c.active += 1
                    c.input_reserved += est_input_tokens
                    c.output_reserved += max_output_tokens
                    c.cost_reserved += est_cost or 0.0
                    c.stage_calls[stage] = c.stage_calls.get(stage, 0) + 1
                    if is_retry:
                        c.retries += 1
                    return Reservation(next(self._ids), stage, est_input_tokens, max_output_tokens, est_cost, is_retry,
                                       wait_ms=round((self._clock() - start) * 1000, 3))
            if cancel is not None and cancel.cancelled:
                raise asyncio.CancelledError("cancelled while waiting for a concurrency slot")
            await asyncio.sleep(0.002)

    def mark_sent(self, res: Reservation) -> None:
        with self._lock:
            if not res.sent:
                res.sent = True
                self._c.calls_sent += 1

    def _unreserve(self, res: Reservation) -> None:
        c = self._c
        c.active -= 1
        c.input_reserved -= res.est_input_tokens
        c.output_reserved -= res.max_output_tokens
        c.cost_reserved -= res.est_cost or 0.0

    def release(self, res: Reservation) -> None:
        """Undo a reservation whose request was never sent."""
        with self._lock:
            if res.closed:
                return
            res.closed = True
            self._unreserve(res)
            if res.sent:
                self._charge_unknown(res)
                return
            c = self._c
            c.calls_reserved -= 1
            c.stage_calls[res.stage] -= 1
            if res.is_retry:
                c.retries -= 1

    def _charge_unknown(self, res: Reservation) -> None:
        c = self._c
        c.unknown_usage_calls += 1
        c.input_used += res.est_input_tokens
        c.output_used += res.max_output_tokens
        c.total_used += res.est_input_tokens + res.max_output_tokens
        c.cost_used += res.est_cost or 0.0

    def settle(self, res: Reservation, usage: Optional[NormalizedUsage], cost: Optional[float] = None) -> None:
        with self._lock:
            if res.closed:
                return
            res.closed = True
            self._unreserve(res)
            if not res.sent:
                self._c.calls_sent += 1
                res.sent = True
            if usage is None or usage.status != "REPORTED":
                self._charge_unknown(res)
                return
            c, lim = self._c, self.limits
            inp, out = usage.input_tokens or 0, usage.output_tokens or 0
            c.input_used += inp
            c.output_used += out
            c.total_used += usage.total_tokens if usage.total_tokens is not None else inp + out
            c.cost_used += cost if cost is not None else (res.est_cost or 0.0)
            for name, used, cap in (("max_input_tokens", c.input_used, lim.max_input_tokens),
                                    ("max_output_tokens", c.output_used, lim.max_output_tokens),
                                    ("max_total_tokens", c.total_used, lim.max_total_tokens),
                                    ("max_cost", c.cost_used, lim.max_cost)):
                if cap is not None and used > cap:
                    c.overruns.append({"dimension": name, "used": used, "limit": cap, "reservation_id": res.reservation_id})

    def consume_special(self, counter: str) -> None:
        """Reserved research counters (rq1_replans / rq2_repair_iterations / rq2_scope_expansions)."""
        limit = {"rq1_replans": self.limits.max_rq1_replans, "rq2_repair_iterations": self.limits.max_rq2_repair_iterations,
                 "rq2_scope_expansions": self.limits.max_rq2_scope_expansions}[counter]
        with self._lock:
            used = self._c.special.get(counter, 0)
            if limit is not None and used + 1 > limit:
                raise BudgetExhausted(counter, f"limit {limit} reached")
            self._c.special[counter] = used + 1

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            c = self._c
            return {
                "budget_id": self.budget_id,
                "limits": self.limits.model_dump(mode="json"),
                "elapsed_s": round(self.elapsed_s(), 6),
                "calls_reserved": c.calls_reserved,
                "calls_sent": c.calls_sent,
                "active": c.active,
                "retries": c.retries,
                "input_tokens_used": c.input_used,
                "output_tokens_used": c.output_used,
                "total_tokens_used": c.total_used,
                "input_tokens_reserved": c.input_reserved,
                "output_tokens_reserved": c.output_reserved,
                "cost_used": round(c.cost_used, 10),
                "unknown_usage_calls": c.unknown_usage_calls,
                "stage_calls": dict(c.stage_calls),
                "overruns": list(c.overruns),
                "refusals": dict(c.refusals),
                "special_counters": dict(c.special),
                "token_enforcement": "pre-request reservation with input estimate and output ceiling; settled with provider usage",
            }
