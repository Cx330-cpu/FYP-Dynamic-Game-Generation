"""IMP-602 ExecutionBudget (incl. concurrency) and usage / latency / cost accounting."""
from __future__ import annotations

import asyncio
import json
import threading

import pytest

from app.llm import BudgetExhausted, BudgetLimits, CancellationToken, ExecutionBudget, ModelClient, ModelProfile, ModelRequest, Pricing, RetryPolicy, UsageLedger
from app.llm.accounting import NormalizedUsage, estimate_cost, normalize_openai_usage
from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.mock import MockProvider, mock_response
from app.llm.smoke_contracts import ConnectionProbe

OK = '{"status": "ok", "echo_token": "t"}'
PROFILE = ModelProfile(profile_id="b", purpose="mock_test", provider="mock", model_id="m", max_output_tokens=100,
                       retry=RetryPolicy(backoff_base_s=0.001, jitter=False))
REQ = ModelRequest(prompt_id="p", prompt_version="1", messages=[{"role": "user", "content": "hi"}])


def invoke(budget, steps=None, prof=PROFILE, request=REQ, delay=0.0, ledger=None):
    provider = MockProvider(steps or [], default=mock_response(OK), delay_s=delay)
    return asyncio.run(ModelClient(prof, provider, ledger=ledger).invoke_structured(request, ConnectionProbe, budget=budget)), provider


# --------------------------------------------------------------------------- budget
def test_normal_consumption_settles_to_reported_usage():
    budget = ExecutionBudget(BudgetLimits(max_calls=2))
    res, _ = invoke(budget)
    snap = budget.snapshot()
    assert res.ok and snap["calls_sent"] == 1 and snap["input_tokens_used"] == 10
    assert snap["output_tokens_reserved"] == 0 and snap["input_tokens_reserved"] == 0 and snap["active"] == 0


def test_call_cap_and_no_request_after_exhaustion():
    budget = ExecutionBudget(BudgetLimits(max_calls=1))
    invoke(budget)
    res, provider = invoke(budget)
    assert res.status == "BUDGET_EXHAUSTED" and provider.requests == []
    assert budget.snapshot()["refusals"] == {"max_calls": 1}


def test_token_budget_reserves_output_ceiling():
    budget = ExecutionBudget(BudgetLimits(max_output_tokens=150))
    assert invoke(budget)[0].ok  # reserves 100, settles to the reported completion tokens
    res, provider = invoke(budget, prof=PROFILE.model_copy(update={"max_output_tokens": 200}))
    assert res.status == "BUDGET_EXHAUSTED" and provider.requests == []


def test_total_deadline():
    t = [0.0]
    budget = ExecutionBudget(BudgetLimits(max_wall_clock_s=10), clock=lambda: t[0])
    assert invoke(budget)[0].ok
    t[0] = 11.0
    res, provider = invoke(budget)
    assert res.status == "BUDGET_EXHAUSTED" and "max_wall_clock_s" in res.error_message and provider.requests == []


def test_retry_budget():
    budget = ExecutionBudget(BudgetLimits(max_api_retries=1))
    res, provider = invoke(budget, steps=[ProviderError(ErrorClass.RATE_LIMIT, "x")] * 3)
    assert res.status == "BUDGET_EXHAUSTED" and len(provider.requests) == 2
    assert budget.snapshot()["retries"] == 1


def test_failed_calls_are_counted_and_charged_conservatively():
    budget = ExecutionBudget(BudgetLimits(max_calls=5))
    res, _ = invoke(budget, steps=[ProviderError(ErrorClass.PROVIDER_BAD_REQUEST, "bad")])
    snap = budget.snapshot()
    assert res.status == "FAILED" and snap["calls_sent"] == 1 and snap["unknown_usage_calls"] == 1
    assert snap["output_tokens_used"] == 100  # unknown usage keeps the reservation charged


def test_missing_provider_usage_is_unknown_not_zero():
    budget = ExecutionBudget(BudgetLimits())
    res, _ = invoke(budget, steps=[mock_response(OK, usage={})])
    assert res.ok and res.attempts[0].usage.status == "UNKNOWN"
    assert budget.snapshot()["unknown_usage_calls"] == 1


def test_cancelled_call_state():
    budget = ExecutionBudget(BudgetLimits(max_calls=3))
    tok = CancellationToken()
    tok.cancel()
    res = asyncio.run(ModelClient(PROFILE, MockProvider([mock_response(OK)])).invoke_structured(REQ, ConnectionProbe, budget=budget, cancel=tok))
    snap = budget.snapshot()
    assert res.status == "CANCELLED" and snap["calls_reserved"] == 0 and snap["active"] == 0


def test_stages_share_one_total_budget():
    budget = ExecutionBudget(BudgetLimits(max_calls=2, stage_call_limits={"semantic_validation": 1}))
    sem = REQ.model_copy(update={"stage": "semantic_validation"})
    assert invoke(budget, request=sem)[0].ok
    assert invoke(budget, request=sem)[0].status == "BUDGET_EXHAUSTED"
    assert invoke(budget, request=REQ.model_copy(update={"stage": "generation"}))[0].ok
    assert invoke(budget, request=REQ.model_copy(update={"stage": "generation"}))[0].status == "BUDGET_EXHAUSTED"


def test_last_slot_race_async():
    """Many coroutines race for the last request slot: exactly the allowed number are sent."""
    budget = ExecutionBudget(BudgetLimits(max_calls=3, max_concurrent_calls=8))
    provider = MockProvider(default=mock_response(OK), delay_s=0.01)
    client = ModelClient(PROFILE, provider)

    async def go():
        return await asyncio.gather(*[client.invoke_structured(REQ, ConnectionProbe, budget=budget) for _ in range(25)])

    results = asyncio.run(go())
    assert sum(r.ok for r in results) == 3
    assert sum(r.status == "BUDGET_EXHAUSTED" for r in results) == 22
    assert len(provider.requests) == 3 and budget.snapshot()["calls_sent"] == 3


def test_last_slot_race_threads():
    """Separate event loops in separate threads share one budget safely."""
    budget = ExecutionBudget(BudgetLimits(max_calls=1))
    reservations, refusals = [], []
    barrier = threading.Barrier(16)

    def worker():
        barrier.wait()
        try:
            reservations.append(asyncio.run(budget.reserve(stage="x")))
        except BudgetExhausted:
            refusals.append(1)

    threads = [threading.Thread(target=worker) for _ in range(16)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert len(reservations) == 1 and len(refusals) == 15


def test_concurrency_limit_waits_rather_than_fails():
    budget = ExecutionBudget(BudgetLimits(max_calls=4, max_concurrent_calls=1))
    provider = MockProvider(default=mock_response(OK), delay_s=0.02)
    client = ModelClient(PROFILE, provider)

    async def go():
        return await asyncio.gather(*[client.invoke_structured(REQ, ConnectionProbe, budget=budget) for _ in range(4)])

    results = asyncio.run(go())
    assert all(r.ok for r in results)
    assert any(r.attempts[0].timings.budget_wait_ms > 0 for r in results)


def test_overrun_blocks_later_reservations():
    budget = ExecutionBudget(BudgetLimits(max_total_tokens=100))
    res = asyncio.run(budget.reserve(est_input_tokens=10, max_output_tokens=10))
    budget.mark_sent(res)
    budget.settle(res, NormalizedUsage(status="REPORTED", input_tokens=90, output_tokens=50, total_tokens=140))
    with pytest.raises(BudgetExhausted) as exc:
        asyncio.run(budget.reserve())
    assert exc.value.dimension == "overrun"


def test_cost_cap_without_pricing_refuses():
    budget = ExecutionBudget(BudgetLimits(max_cost=0.01, cost_currency="USD"))
    res, provider = invoke(budget)
    assert res.status == "BUDGET_EXHAUSTED" and provider.requests == []


def test_special_research_counters():
    budget = ExecutionBudget(BudgetLimits(max_rq2_repair_iterations=1))
    budget.consume_special("rq2_repair_iterations")
    with pytest.raises(BudgetExhausted):
        budget.consume_special("rq2_repair_iterations")


# --------------------------------------------------------------------------- accounting
def test_usage_normalization_keeps_subsets_inside_totals():
    u = normalize_openai_usage({"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140,
                                "prompt_tokens_details": {"cached_tokens": 30}, "completion_tokens_details": {"reasoning_tokens": 25}})
    assert (u.input_tokens, u.output_tokens, u.total_tokens, u.cached_input_tokens, u.reasoning_tokens) == (100, 40, 140, 30, 25)
    assert normalize_openai_usage(None).status == "UNKNOWN"


def test_raw_usage_preserved_and_not_double_counted():
    ledger = UsageLedger("t")
    raw = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "completion_tokens_details": {"reasoning_tokens": 4}}
    invoke(ExecutionBudget(BudgetLimits()), steps=[mock_response(OK, usage=raw)], ledger=ledger)
    rec = ledger.records[0]
    assert rec.raw_usage == raw
    totals = ledger.totals()
    assert totals["total_tokens"]["sum_reported"] == 15 and totals["output_tokens"]["sum_reported"] == 5


def test_failures_and_retries_recorded_with_latency():
    ledger = UsageLedger("t")
    invoke(ExecutionBudget(BudgetLimits()), steps=[ProviderError(ErrorClass.PROVIDER_SERVER, "x"), mock_response(OK)], ledger=ledger)
    recs = ledger.records
    assert [r.status for r in recs] == ["FAILED", "SUCCESS"]
    assert recs[0].usage.status == "UNKNOWN" and recs[1].attempt_kind == "network_retry"
    assert all(r.timings.request_ms is not None for r in recs) and recs[1].timings.validation_ms is not None
    totals = ledger.totals()
    assert totals["network_retries"] == 1 and totals["input_tokens"]["calls_with_unknown"] == 1


def test_cost_estimated_only_with_configured_pricing():
    pricing = Pricing(currency="USD", input_per_million=1.0, output_per_million=2.0, cached_input_per_million=0.5,
                      source="researcher-supplied test value", effective_date="2026-12-01")
    usage = NormalizedUsage(status="REPORTED", input_tokens=1_000_000, output_tokens=500_000, total_tokens=1_500_000, cached_input_tokens=200_000)
    c = estimate_cost(usage, pricing)
    assert c.status == "ESTIMATED" and c.amount == pytest.approx(0.8 + 0.1 + 1.0)
    assert estimate_cost(usage, None).status == "UNKNOWN"
    assert estimate_cost(NormalizedUsage(), pricing).status == "UNKNOWN"


def test_ledger_jsonl_contains_no_credentials(tmp_path, monkeypatch):
    secret = "sk-live-SHOULD-NEVER-APPEAR-123456"
    monkeypatch.setenv("FYP_LLM_API_KEY", secret)
    ledger = UsageLedger("t")
    invoke(ExecutionBudget(BudgetLimits()), steps=[ProviderError(ErrorClass.PROVIDER_AUTH, f"invalid key {secret}")], ledger=ledger)
    path = tmp_path / "ledger.jsonl"
    ledger.write_jsonl(path)
    text = path.read_text(encoding="utf-8")
    assert secret not in text and "PROVIDER_AUTH" in text
    assert json.loads(text.splitlines()[0])["status"] == "FAILED"
