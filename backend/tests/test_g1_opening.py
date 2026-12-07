import json
from pathlib import Path

import pytest

from app.contracts.baseline import G1ProposalV1_3, compile_g1_proposal
from app.services.opening_progression import opening_paths

ROOT = Path(__file__).resolve().parents[2]
DIAGNOSIS = ROOT / "fyp/results/phase7/imp702/opening-failure-diagnosis/round2-20261206/opening_diagnosis.json"


@pytest.mark.parametrize(("run", "playable"), [
    ("real-20261205T122009Z", False),
    ("real-smoke-20261205T094829Z", True),
    ("real-20261205T120925Z", True),
])
def test_archived_opening_path(run, playable):
    report = json.loads(DIAGNOSIS.read_text())
    row = next(row for rows in report.values() if isinstance(rows, list)
               for row in rows if isinstance(row, dict) and row.get("run") == run and "audit" in row)
    audit = json.loads((ROOT / row["audit"]).read_text())
    paths = opening_paths(audit["validation"]["candidate_world"])
    assert bool(paths) is playable
    if playable:
        assert any(path["steps"][0]["kind"] == "exit" for path in paths)


def test_explicit_connection_preserves_direction_and_rejects_missing_destination():
    proposal = G1ProposalV1_3.model_validate({
        "decision": "update", "generation_intent": "打开朝东的通道", "runtime_adjustments": [],
        "operations": [{"kind": "connect_regions", "op_id": "link", "reason": "打开通道",
                        "source_region_id": "sanctuary", "exit_id": "east",
                        "exit": {"target_region_id": "woods", "entry_coords": {"x": 4, "y": 2},
                                 "target_spawn": {"x": 1, "y": 2}}}],
    })
    with pytest.raises(ValueError, match="woods"):
        compile_g1_proposal(proposal, {"regions": {"sanctuary": {}}})
    bundle, mapping = compile_g1_proposal(proposal, {"regions": {"sanctuary": {}, "woods": {}}})
    assert bundle["operations"][0]["target_id"] == "sanctuary"
    assert bundle["operations"][0]["patch"]["exits"]["east"]["target_region_id"] == "woods"
    assert mapping["operations"][0]["outputs"][0]["path"] == "exits.east"


def _archived_opening(prefix):
    d = ROOT / "fyp/results/phase7/imp702/single-agent-adventure"
    file = next(d.glob(f"*/backend-audit/real/{prefix}*.json"))
    return json.loads(file.read_text())


def test_typed_opening_drives_shared_validator_and_keeps_audit(tmp_path):
    import asyncio

    from app.llm.client import CancellationToken
    from app.services.g1_replay import ReplayModelClient, ReplayScript
    from app.services.single_agent import SingleAgentBaseline, select_prompt

    archived = _archived_opening("2a6905")
    raw = json.loads(archived["model_call"]["raw_text"])
    typed_ops = []
    for operation in raw["operations"]:
        op = operation.copy()
        patch = op["patch"]
        if op["domain"] == "regions" and op["op"] == "create":
            op = {"kind": "create_region", "region": {**patch, "id": op["target_id"]},
                  "op_id": op["op_id"], "reason": op["reason"]}
        elif op["domain"] == "npcs" and op["op"] == "create":
            target = op["target_id"]
            runtime = {"region_id": patch["home_region_id"], "position": patch["default_position"],
                       "alive": True, "disposition_to_player": "neutral", "affinity_to_player": 0}
            op = {"kind": "create_npc", "npc": {**patch, "id": target}, "runtime": runtime,
                  "op_id": op["op_id"], "reason": op["reason"]}
        else:
            op["kind"] = "standard"
        typed_ops.append(op)
    raw["operations"] = typed_ops
    (tmp_path / "raw.json").write_text(json.dumps(raw, ensure_ascii=False))
    manifest = tmp_path / "test.json"
    manifest.write_text(json.dumps({"script_id": "typed_projection", "source_label": "HUMAN_CORRECTED_MODEL_OUTPUT",
                                    "steps": [{"step_id": "typed_opening", "raw_text_file": "raw.json"}]}))
    client = ReplayModelClient(ReplayScript(manifest), profile_id="typed_projection")
    baseline = SingleAgentBaseline(client, prompt=select_prompt("1.3"))

    async def run():
        try:
            return await baseline.generate(archived["world_context"], CancellationToken(), audit, require_opening=True)
        finally:
            await client.aclose()

    audit = {}
    status, reason, envelope = asyncio.run(run())
    assert (status, reason) == ("completed", "VALIDATED_UPDATE"), audit.get("conversion_error") or audit.get("validation")
    assert audit["output_contract"] == "G1ProposalV1_3"
    assert json.loads(audit["model_call"]["raw_text"]) == raw
    assert len(audit["conversion"]["operations"]) == len(typed_ops)
    assert envelope["opening_paths"]
    assert envelope["candidate_world"]["content_definitions"] == archived["validation"]["candidate_world"]["content_definitions"]
    expected_runtime = archived["validation"]["candidate_world"]["runtime_state"]
    assert envelope["candidate_world"]["runtime_state"] == {
        **expected_runtime, "npc_runtime": {"npc_sanctum_keeper": runtime},
    }


def test_opening_session_caps_and_old_receipt_cannot_publish(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from time import sleep

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.world_update import Jobs, lifespan, router
    from app.services.adventure_session import AdventureSessions, SessionLimits
    from app.services.single_agent import LIMITS

    class DelayedBaseline:
        limits = LIMITS

        class Client:
            profile = SimpleNamespace(profile_id="injected_failure_test")

            async def aclose(self):
                pass

        client = Client()

        async def generate(self, context, cancel, audit, *, require_opening=False):
            assert require_opening
            await asyncio.sleep(0.08)
            audit["budget"] = {"calls_sent": 1, "cost_used": 0}
            return "completed", "VALIDATED_UPDATE", {"provenance": {"label": "REAL_MODEL_CALL"}}

    context = _archived_opening("2a6905")["world_context"]
    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    app.state.g1_jobs = Jobs(DelayedBaseline(), tmp_path, mode="real",
                             sessions=AdventureSessions(SessionLimits(2, 2, 0.03, 0.014)),
                             opening_limit=1)
    url = "/v1/world/update"

    def submit(driver, generation, attempt):
        body = {**context, "request_id": f"t_g{generation}_req_opening_{attempt}"}
        return driver.post(url, json=body)

    with TestClient(app) as driver:
        first = submit(driver, 1, 1).json()
        assert driver.post(first["cancel_url"]).json()["status"] == "cancelled"
        assert submit(driver, 1, 2).json()["error_code"] == "OPENING_ATTEMPT_BUDGET_EXHAUSTED"
        next_game = submit(driver, 2, 1).json()
        assert next_game["request_id"] != first["request_id"]
        assert submit(driver, 3, 1).json()["error_code"] == "SESSION_BUDGET_EXHAUSTED"
        sleep(0.12)
        expired = driver.get(first["poll_url"]).json()
        assert (expired["status"], expired["envelope"]) == ("cancelled", None)
        assert driver.get(next_game["poll_url"]).json()["status"] == "completed"
        assert driver.get(first["poll_url"].split("?")[0] + "?receipt=wrong").status_code == 404


@pytest.mark.parametrize(("uncapped", "override", "expected"), [
    ("0", None, 5), ("0", "1", 1), ("0", "4", 4), ("0", "8", 5),
    ("1", None, 0), ("1", "1", 1),
])
def test_real_opening_admission_configuration(tmp_path, monkeypatch, uncapped, override, expected):
    from types import SimpleNamespace

    from app.api.world_update import jobs_for

    for key, value in {
        "FYP_G1_MODE": "real", "FYP_LLM_REAL_CALLS": "0", "FYP_G1_SESSION_MODE": "adventure",
        "FYP_G1_PROMPT_VERSION": "1.3", "FYP_G1_SESSION_MAX_CALLS": "5", "FYP_G1_SESSION_MAX_COST_USD": "0.08",
        "FYP_G1_EVIDENCE_DIR": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("FYP_G1_REPLAY_SCRIPT", raising=False)
    monkeypatch.setenv("FYP_G1_UNCAPPED_OPENING", uncapped)
    if override is None:
        monkeypatch.delenv("FYP_G1_OPENING_MAX_ATTEMPTS", raising=False)
    else:
        monkeypatch.setenv("FYP_G1_OPENING_MAX_ATTEMPTS", override)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    assert jobs_for(request).opening_limit == expected


def test_uncapped_opening_keeps_its_usage_and_leaves_followup_budget():
    from app.services.adventure_session import AdventureSessions, SessionLimits

    sessions = AdventureSessions(SessionLimits(1, 1, 0.02, 0.014))
    opening = _archived_opening("2a6905")["world_context"]
    for attempt in range(1, 5):
        request_id = f"test_g1_req_opening_a{attempt}"
        assert sessions.admit(request_id, opening, uncapped_opening=True) is None
        sessions.settle(request_id, "rejected", "REJECTED_KEEP_S1",
                        {"budget": {"calls_sent": 1, "cost_used": 0.01}})

    assert sessions.admit("test_g1_req_followup", opening) is None
    assert sessions.admit("test_g1_req_extra", opening)[1] == "SESSION_BUDGET_EXHAUSTED"
    ledger = sessions.ledger("test_g1")
    assert ledger["calls_admitted"] == 5
    assert ledger["cost_settled_usd"] == 0.04
    assert ledger["uncapped_opening_calls"] == 4
    assert ledger["uncapped_opening_cost_usd"] == 0.04
    assert all(entry["uncapped_opening"] for entry in ledger["entries"])


def test_uncapped_adventure_admits_eleventh_followup_with_old_budget_settings(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.world_update import lifespan, router

    for key, value in {
        "FYP_G1_MODE": "real", "FYP_LLM_REAL_CALLS": "0", "FYP_G1_SESSION_MODE": "adventure",
        "FYP_G1_UNCAPPED_ADVENTURE": "1", "FYP_G1_PROMPT_VERSION": "1.3",
        "FYP_G1_SESSION_MAX_CALLS": "10", "FYP_G1_SESSION_MAX_COST_USD": "0.001",
        "FYP_G1_SESSION_MAX_SESSIONS": "1", "FYP_G1_SESSION_MAX_INPUT_TOKENS": "1000",
        "FYP_G1_SESSION_MAX_WALL_CLOCK_S": "150", "FYP_G1_EVIDENCE_DIR": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("FYP_G1_REPLAY_SCRIPT", raising=False)
    monkeypatch.delenv("FYP_G1_OPENING_MAX_ATTEMPTS", raising=False)

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    opening = _archived_opening("27a9f63")["world_context"]
    continuation = _archived_opening("48ebfd5")["world_context"]

    with TestClient(app) as driver:
        for index, context in enumerate([opening, *([continuation] * 11)], start=1):
            reply = driver.post("/v1/world/update", json={**context, "request_id": f"test_g1_req_{index}"})
            assert reply.status_code == 202, reply.text
        fresh_game = driver.post("/v1/world/update", json={**opening, "request_id": "test_g2_req_opening"})
        assert fresh_game.status_code == 202, fresh_game.text

    jobs = app.state.g1_jobs
    assert jobs.opening_limit == 0
    assert jobs.baseline.limits.max_cost is None
    assert jobs.baseline.limits.max_input_tokens is None
    assert jobs.baseline.limits.max_output_tokens is None
    assert jobs.baseline.limits.max_wall_clock_s == 150
    ledger = jobs.sessions.ledger("test_g1")
    assert ledger["calls_admitted"] == 12 and ledger["refusals"] == []
    assert len(ledger["entries"]) == 12 and ledger["calls_sent"] == 0
