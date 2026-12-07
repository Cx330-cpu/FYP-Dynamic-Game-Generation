"""IMP-702 real Single-Agent adventure sessions (U-29). No upstream call is made by any test."""
import json
import re
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.world_update import Jobs, adventure_sessions, router
from app.services.adventure_session import (
    PER_CALL_ENV, AdventureSessions, SessionLimits, adventure_per_call_limits, adventure_profile_update, session_key,
)
from app.services.single_agent import (
    LIMITS, PRO_DIAGNOSTIC_PROFILE, REAL_LIMITS, SingleAgentBaseline, compact, development_client, select_prompt,
)
from app.contracts.baseline import BaselineProposal
from app.contracts.world import ContentDefinitions
from app.services.validation_rules import HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_CONTENT_FIELDS
from .conftest import REPO_ROOT

URL = "/v1/world/update"
B1_AUDITS = REPO_ROOT / "fyp/results/phase7/imp702/human-control-full-adventure/backend-audit/replay"
B1_FIXTURES = REPO_ROOT / "fyp/tests/imp702/fixtures/full_adventure"
R5_AUDIT = REPO_ROOT / ("fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/"
                        "64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json")
ENV = {"FYP_G1_SESSION_MODE": "adventure", "FYP_G1_SESSION_MAX_CALLS": "3", "FYP_G1_SESSION_MAX_COST_USD": "0.05"}


def b1_contexts():
    """The archived B1 checkpoint contexts of one goal-world session, in world_version order."""
    contexts = [json.loads(p.read_bytes())["world_context"] for p in B1_AUDITS.glob("*.json")]
    contexts.sort(key=lambda c: c["world_snapshot"]["world_version"])
    assert len({session_key(c["request_id"]) for c in contexts}) == 1
    return contexts


def limits(**kw):
    base = {"max_sessions": 1, "max_calls_per_session": 3, "max_cost_usd_per_session": 0.05,
            "per_call_max_cost_usd": REAL_LIMITS.max_cost}
    return SessionLimits(**{**base, **kw})


def settled(cost, sent=1):
    return {"budget": {"cost_used": cost, "calls_sent": sent, "input_tokens_used": 100, "output_tokens_used": 10}}


# --- configuration: one-shot stays the default ------------------------------------------------

def test_one_shot_remains_the_default_for_real_mode():
    assert adventure_sessions("real", "deepseek_flash_dev", "1.2", REAL_LIMITS, None, environ={}) is None
    assert adventure_sessions("real", "deepseek_flash_dev", None, REAL_LIMITS, None,
                              environ={"FYP_G1_SESSION_MODE": "one_shot"}) is None


@pytest.mark.parametrize("args, env, message", [
    (("mock", "deepseek_flash_dev", "1.2"), ENV, "FYP_G1_MODE=real only"),
    (("replay", "deepseek_flash_dev", "1.2"), ENV, "FYP_G1_MODE=real only"),
    (("real", PRO_DIAGNOSTIC_PROFILE, "1.2"), ENV, "herb-quest"),
    (("real", "deepseek_flash_dev", None), ENV, "FYP_G1_PROMPT_VERSION"),
    (("real", "deepseek_flash_dev", "1.2"), {**ENV, "FYP_G1_REPLAY_SCRIPT": "x.json"}, "replay script"),
    (("real", "deepseek_flash_dev", "1.2"), {"FYP_G1_SESSION_MODE": "adventure"}, "explicit"),
    (("real", "deepseek_flash_dev", "1.2"), {**ENV, "FYP_G1_SESSION_MAX_COST_USD": "0.001"}, "below one per-call"),
    (("real", "deepseek_flash_dev", "1.2"), {**ENV, "FYP_G1_SESSION_MODE": "unlimited"}, "must be one of"),
])
def test_adventure_configuration_is_refused_unless_explicit_and_consistent(args, env, message):
    with pytest.raises(ValueError, match=message):
        adventure_sessions(*args, REAL_LIMITS, None, environ=env)


def test_one_shot_and_adventure_are_exclusive(tmp_path):
    with pytest.raises(ValueError):
        Jobs(None, tmp_path, one_shot=True, sessions=AdventureSessions(limits()))


def test_per_call_limits_are_unchanged():
    s = adventure_sessions("real", "deepseek_flash_dev", "1.2", REAL_LIMITS, None, environ=ENV)
    assert s.limits.per_call_max_cost_usd == REAL_LIMITS.max_cost == 0.01446
    assert REAL_LIMITS.max_calls == 1 and REAL_LIMITS.max_api_retries == 0 and REAL_LIMITS.max_input_tokens == 40000


def flash_pricing():
    return development_client("real", "deepseek_flash_dev", "1.2").profile.pricing


INPUT, OUTPUT, WALL = (PER_CALL_ENV[k] for k in ("max_input_tokens", "max_output_tokens", "max_wall_clock_s"))


def test_per_call_limits_are_unchanged_unless_overridden_for_an_adventure_session():
    assert adventure_per_call_limits(REAL_LIMITS, flash_pricing(), ENV) is REAL_LIMITS
    assert adventure_profile_update(ENV) == {}
    for name in (INPUT, OUTPUT, WALL):
        with pytest.raises(ValueError, match="adventure only"):
            adventure_per_call_limits(REAL_LIMITS, flash_pricing(), {name: "120000"})
    with pytest.raises(ValueError, match="pricing"):
        adventure_per_call_limits(REAL_LIMITS, None, {**ENV, INPUT: "120000"})
    with pytest.raises(ValueError, match="at least"):
        adventure_per_call_limits(REAL_LIMITS, flash_pricing(), {**ENV, INPUT: "10"})


def test_a_raised_input_guard_recomputes_the_per_call_cost_ceiling():
    raised = adventure_per_call_limits(REAL_LIMITS, flash_pricing(), {**ENV, INPUT: "120000"})
    assert raised.max_input_tokens == 120000 and raised.max_cost == 0.03846
    assert (raised.max_calls, raised.max_api_retries, raised.max_output_tokens, raised.max_wall_clock_s) == (1, 0, 2048, 60)
    session = adventure_sessions("real", "deepseek_flash_dev", "1.2", raised, None,
                                 environ={**ENV, "FYP_G1_SESSION_MAX_COST_USD": "0.2"})
    assert session.limits.per_call_max_cost_usd == 0.03846
    assert REAL_LIMITS.max_input_tokens == 40000 and REAL_LIMITS.max_cost == 0.01446


def test_raised_output_and_wall_clock_ceilings_reach_the_budget_and_the_model_request():
    env = {**ENV, INPUT: "120000", OUTPUT: "8192", WALL: "150"}
    raised = adventure_per_call_limits(REAL_LIMITS, flash_pricing(), env)
    assert (raised.max_output_tokens, raised.max_wall_clock_s, raised.max_cost) == (8192, 150, 0.04584)
    assert (raised.max_calls, raised.max_api_retries) == (1, 0)
    update = adventure_profile_update(env)
    assert update == {"max_output_tokens": 8192, "request_timeout_s": 150.0}
    profile = development_client("real", "deepseek_flash_dev", "1.2", update).profile
    assert (profile.max_output_tokens, profile.request_timeout_s, profile.retry.max_network_retries) == (8192, 150.0, 0)
    assert development_client("real", "deepseek_flash_dev", "1.2").profile.max_output_tokens == 2048


# --- admission ------------------------------------------------------------------------------

def test_calls_are_capped_per_session_and_refusals_are_recorded(tmp_path):
    ctx = b1_contexts()
    s = AdventureSessions(limits(max_calls_per_session=2), tmp_path)
    assert s.admit(ctx[0]["request_id"], ctx[0]) is None
    s.settle(ctx[0]["request_id"], "completed", "VALIDATED_UPDATE", settled(0.004))
    assert s.admit(ctx[1]["request_id"], ctx[1]) is None
    status, code, detail = s.admit(ctx[2]["request_id"], ctx[2])
    assert (status, code) == (429, "SESSION_BUDGET_EXHAUSTED") and "call limit" in detail
    ledger = json.loads((tmp_path / "sessions" / (session_key(ctx[0]["request_id"]) + ".json")).read_text())
    assert ledger["calls_admitted"] == 2 and ledger["refusals"][0]["request_id"] == ctx[2]["request_id"]
    assert ledger["cost_settled_usd"] == 0.004 and ledger["cost_reserved_usd"] == REAL_LIMITS.max_cost


def test_worst_case_cost_is_reserved_before_a_call_and_replaced_by_settled_cost():
    ctx = b1_contexts()
    cap = 2 * REAL_LIMITS.max_cost + 0.004  # 0.03292
    s = AdventureSessions(limits(max_calls_per_session=10, max_cost_usd_per_session=cap))
    assert s.admit(ctx[0]["request_id"], ctx[0]) is None
    assert s.admit(ctx[1]["request_id"], ctx[1]) is None
    assert s.admit(ctx[2]["request_id"], ctx[2])[1] == "SESSION_BUDGET_EXHAUSTED"  # 3 ceilings = 0.04338
    s.settle(ctx[0]["request_id"], "completed", "NO_UPDATE_DECLARED", settled(0.003))
    assert s.admit(ctx[2]["request_id"], ctx[2]) is None  # 0.003 + 2 ceilings = 0.03192
    s.settle(ctx[1]["request_id"], "completed", "VALIDATED_UPDATE", settled(0.005))
    s.settle(ctx[2]["request_id"], "completed", "VALIDATED_UPDATE", settled(0.012))
    assert s.admit(ctx[3]["request_id"], ctx[3])[1] == "SESSION_BUDGET_EXHAUSTED"  # 0.020 + 1 ceiling = 0.03446


def test_session_count_is_capped_and_a_new_game_is_a_new_session():
    ctx = b1_contexts()[0]
    s = AdventureSessions(limits(max_sessions=1))
    assert s.admit(ctx["request_id"], ctx) is None
    second = dict(ctx, request_id=re.sub(r"_g1_req_", "_g2_req_", ctx["request_id"]))
    assert session_key(second["request_id"]) != session_key(ctx["request_id"])
    assert s.admit(second["request_id"], second) == (429, "SESSION_BUDGET_EXHAUSTED", "session limit reached (1)")


def test_adventure_sessions_run_in_the_goal_world_only():
    legacy = json.loads(R5_AUDIT.read_bytes())["world_context"]
    assert AdventureSessions(limits()).admit(legacy["request_id"], legacy)[:2] == (422, "ADVENTURE_WORLD_MISMATCH")


# --- through the checkpoint API, with a real-mode client that cannot send ----------------------

def wait(http, handle):
    for _ in range(300):
        value = http.get(handle["poll_url"]).json()
        if value["status"] != "running":
            return value
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_real_adventure_chain_without_authorisation_sends_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("FYP_LLM_REAL_CALLS", raising=False)
    monkeypatch.delenv("FYP_LLM_API_KEY", raising=False)
    client = development_client("real", "deepseek_flash_dev", "1.2")
    sessions = AdventureSessions(limits(max_calls_per_session=2), tmp_path)
    app = FastAPI()
    app.include_router(router)
    app.state.g1_jobs = Jobs(SingleAgentBaseline(client, REAL_LIMITS, select_prompt("1.2")), tmp_path, mode="real", sessions=sessions)
    http = TestClient(app)
    ctx = b1_contexts()
    for c in ctx[:2]:
        done = wait(http, http.post(URL, content=compact(c)).json())
        assert done["status"] == "failed" and done["envelope"] is None
    refused = http.post(URL, content=compact(ctx[2]))
    assert refused.status_code == 429 and refused.json()["error_code"] == "SESSION_BUDGET_EXHAUSTED"
    ledger = sessions.ledger(session_key(ctx[0]["request_id"]))
    assert ledger["calls_sent"] == 0 and ledger["cost_settled_usd"] == 0
    audits = [json.loads(p.read_text()) for p in tmp_path.glob("*.json")]
    assert len(audits) == 2 and all(a["model_call"]["status"] == "BLOCKED" for a in audits)


def test_the_mock_and_replay_paths_keep_their_earlier_behaviour(tmp_path):
    app = FastAPI()
    app.include_router(router)
    app.state.g1_jobs = Jobs(SingleAgentBaseline(development_client("mock"), LIMITS), tmp_path, mode="mock")
    http = TestClient(app)
    for c in b1_contexts()[:3]:
        assert http.post(URL, content=compact(c)).status_code == 202


# --- the real model never sees the scripted B1 adventure --------------------------------------

def b1_authored_strings():
    """Generated IDs plus every authored name and title in the four scripted B1 responses."""
    out = set()
    for path in B1_FIXTURES.glob("b*.json"):
        text = path.read_text(encoding="utf-8")
        out.update(re.findall(r"\b(?:region|npc|quest|dialogue|encounter|item|world_event)_gen_\w+", text))
        for operation in json.loads(text)["operations"]:
            for key in ("name", "title"):
                if isinstance(operation["patch"].get(key), str):
                    out.add(operation["patch"][key])
    return out


def test_the_rendered_prompt_for_the_opening_checkpoint_contains_no_scripted_b1_content():
    opening = b1_contexts()[0]
    assert opening["player_observation"]["action_type"] == "opening_completed"
    messages, _ = select_prompt("1.2").render(
        context=compact(opening), schema=compact(BaselineProposal.model_json_schema()),
        entities=compact(ContentDefinitions.model_json_schema()), mutable=compact(HISTORY_MUTABLE_CONTENT_FIELDS),
        append_only=compact(HISTORY_APPEND_ONLY_FIELDS))
    text = "".join(m["content"] for m in messages)
    authored = b1_authored_strings()
    assert {"region_gen_tide", "region_gen_wind", "灰烬荒原", "潮汐洞窟", "风语高地"} <= authored
    assert [s for s in authored if s in text] == []
