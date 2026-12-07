"""IMP-702 Human Output Control replay at the model-response boundary (no upstream calls)."""
import hashlib
import json
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.world_update import Jobs, router
from app.services.g1_replay import IDLE_TEXT, ReplayModelClient, ReplayScript, ReplayScriptError
from app.services.single_agent import (
    LIMITS, PRO_DIAGNOSTIC_PROFILE, REAL_PROFILE_LIMITS, SingleAgentBaseline, development_client, replay_limits, select_prompt,
)
from .conftest import REPO_ROOT

URL = "/v1/world/update"
R5 = REPO_ROOT / "fyp/results/phase7/imp701/pro-v1_2-round5-20261204"
R5_AUDIT = R5 / "live/requests/real/64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json"
FIXTURES = REPO_ROOT / "fyp/tests/imp702/fixtures"
R5_HASH = "sha256:c372a0f054e1b5fa5a8b336ae4d9ba958ed6e66e8371afdf66cf3ac7d193b730"


def r5_context():
    return json.loads(R5_AUDIT.read_bytes())["world_context"]


def api(tmp_path, script_path, limits=LIMITS, prompt=None):
    client = ReplayModelClient(ReplayScript(script_path))
    app = FastAPI()
    app.include_router(router)
    app.state.g1_jobs = Jobs(SingleAgentBaseline(client, limits, prompt or select_prompt("1.2")), tmp_path, mode="replay")
    return TestClient(app), client


def wait(http, handle):
    for _ in range(300):
        value = http.get(handle["poll_url"]).json()
        if value["status"] != "running":
            return value
        time.sleep(.02)
    pytest.fail("job did not finish")


def audit_of(tmp_path):
    return json.loads(next(tmp_path.glob("*.json")).read_text())


def write_script(tmp_path, steps, **extra):
    path = tmp_path / "script.json"
    path.write_text(json.dumps({"script_id": "t", "source_label": "HUMAN_AUTHORED_CONTROL", "steps": steps, **extra}))
    return path


def proposal_text(target="reg_prologue", name="测试"):
    return json.dumps({"decision": "update", "generation_intent": "人工对照测试", "runtime_adjustments": [],
                       "operations": [{"op_id": "op_t", "op": "update", "domain": "regions", "target_id": target,
                                       "patch": {"description": name}, "agent_id": "single_agent_baseline",
                                       "task_id": "g1", "reason": "测试"}]}, ensure_ascii=False)


def test_a1_archived_r5_output_is_rejected_keep_s1(tmp_path):
    before = hashlib.sha256(R5_AUDIT.read_bytes()).hexdigest()
    evidence = tmp_path / "audit"
    http, client = api(evidence, FIXTURES / "r5_archived/script.json", replay_limits(PRO_DIAGNOSTIC_PROFILE))
    ctx = r5_context()
    with http:
        done = wait(http, http.post(URL, json=ctx).json())
    assert done["termination_status"] == "REJECTED_KEEP_S1" and done["envelope"] is None
    audit = audit_of(evidence)
    original = json.loads(R5_AUDIT.read_bytes())
    assert audit["model_call"]["raw_text"] == original["model_call"]["raw_text"]
    assert audit["b0"]["operations"] == original["b0"]["operations"]
    assert audit["validation"]["status"] == original["validation"]["status"]
    src = audit["generation_source"]
    assert src["label"] == "ARCHIVED_MODEL_OUTPUT" and src["decision"] == "STEP" and src["base_state_hash"] == R5_HASH
    assert src["raw_sha256"] == "sha256:" + hashlib.sha256(original["model_call"]["raw_text"].encode()).hexdigest()
    assert done["generation_source"] == src
    assert audit["model_call"]["mode"] == "MOCK_MODEL_CALL" and audit["budget"]["calls_sent"] == 1
    assert hashlib.sha256(R5_AUDIT.read_bytes()).hexdigest() == before


def test_rejected_job_response_summarises_the_proposal_for_the_status_hud(tmp_path):
    http, _ = api(tmp_path, FIXTURES / "r5_archived/script.json", replay_limits(PRO_DIAGNOSTIC_PROFILE))
    with http:
        handle = http.post(URL, json=r5_context()).json()
        done = wait(http, handle)
    assert handle["proposal_summary"] is None
    b0 = audit_of(tmp_path)["b0"]
    summary = done["proposal_summary"]
    assert summary["generation_intent"] == b0["generation_intent"]
    assert [(o["op"], o["domain"], o["target_id"]) for o in summary["operations"]] == \
        [(o["op"], o["domain"], o["target_id"]) for o in b0["operations"]]
    assert summary["runtime_adjustments"] == len(b0["runtime_adjustments"])
    assert done["envelope"] is None and done["termination_status"] == "REJECTED_KEEP_S1"


def test_a2_human_corrected_r5_output_validates(tmp_path):
    http, _ = api(tmp_path, FIXTURES / "r5_corrected/script.json", replay_limits(PRO_DIAGNOSTIC_PROFILE))
    with http:
        done = wait(http, http.post(URL, json=r5_context()).json())
    assert done["termination_status"] == "VALIDATED_UPDATE"
    env = done["envelope"]
    assert env["overall_valid"] and env["provenance"]["label"] == "MOCK_MODEL_CALL"
    corrected = json.loads((R5 / "functional-diagnosis/corrected_bundle.json").read_text())
    assert env["bundle"]["operations"] == corrected["operations"]
    assert audit_of(tmp_path)["generation_source"]["label"] == "HUMAN_CORRECTED_MODEL_OUTPUT"


def test_fixture_derivation_is_current():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, str(REPO_ROOT / "fyp/tests/imp702/build_replay_fixtures.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_strict_order_idle_and_precondition_mismatch(tmp_path):
    ctx = r5_context()
    (tmp_path / "a.json").write_text(proposal_text())
    path = write_script(tmp_path, [
        {"step_id": "s1", "when": {"action_type_in": ["quest_completed"]}, "require": {"has_items": ["item_orb_fire"]},
         "raw_text_file": "a.json"},
    ])
    script = ReplayScript(path)
    client = ReplayModelClient(script)
    responder = client._provider._default

    class Req:
        def __init__(self, c):
            self.messages = [{"role": "user", "content": json.dumps(c)}]

    other = json.loads(json.dumps(ctx))
    other["request_id"] = "r_other"
    other["player_observation"]["action_type"] = "item_pickup"
    assert responder(Req(other)).text == IDLE_TEXT
    assert script.records["r_other"]["decision"] == "IDLE_NO_UPDATE" and script.cursor == 0
    assert responder(Req(ctx)).text == IDLE_TEXT
    rec = script.records[ctx["request_id"]]
    assert rec["decision"] == "REPLAY_PRECONDITION_MISMATCH" and rec["unmet"] == ["has_items:item_orb_fire"]
    assert script.cursor == 0
    ctx["world_snapshot"]["runtime_state"]["player_state"]["inventory"]["item_orb_fire"] = 1
    assert responder(Req(ctx)).text == proposal_text()
    assert script.records[ctx["request_id"]]["decision"] == "STEP" and script.cursor == 1
    assert responder(Req(ctx)).text == IDLE_TEXT
    assert script.records[ctx["request_id"]]["when_not_matched"] == ["script_exhausted"]


def test_new_engine_session_restarts_the_script(tmp_path):
    (tmp_path / "a.json").write_text(proposal_text())
    script = ReplayScript(write_script(tmp_path, [{"step_id": "s1", "raw_text_file": "a.json"}]))
    responder = ReplayModelClient(script)._provider._default

    def ask(rid):
        ctx = r5_context()
        ctx["request_id"] = rid
        return responder(type("Req", (), {"messages": [{"role": "user", "content": json.dumps(ctx)}]})()).text

    assert ask("run1_g1_req_world_x_v2_obs_000001") == proposal_text()
    assert ask("run1_g1_req_world_x_v3_obs_000002") == IDLE_TEXT
    assert ask("run1_g2_req_world_x_v2_obs_000001") == proposal_text()
    rec = script.records["run1_g2_req_world_x_v2_obs_000001"]
    assert rec["session"] == "run1_g2" and rec["script_restarted"] is True and rec["decision"] == "STEP"


def test_script_rejects_unknown_labels_and_predicates(tmp_path):
    (tmp_path / "a.json").write_text(proposal_text())
    with pytest.raises(ReplayScriptError):
        ReplayScript(write_script(tmp_path, [{"step_id": "x", "source_label": "REAL_MODEL_OUTPUT", "raw_text_file": "a.json"}]))
    with pytest.raises(ReplayScriptError):
        ReplayScript(write_script(tmp_path, [{"step_id": "x", "when": {"route_to_agent": "npc"}, "raw_text_file": "a.json"}]))


def test_replay_goes_through_the_shared_validator(tmp_path):
    """A protected-path write in a replayed text is rejected exactly as from a model."""
    bad = json.dumps({"decision": "update", "generation_intent": "试图直接发放宝珠", "operations": [],
                      "runtime_adjustments": [{"adjustment_id": "adj_1", "path": "player_state.inventory.item_orb_fire",
                                               "value": 1, "reason": "伪造", "agent_id": "single_agent_baseline",
                                               "task_id": "g1"}]}, ensure_ascii=False)
    (tmp_path / "bad.json").write_text(bad)
    evidence = tmp_path / "audit"
    http, _ = api(evidence, write_script(tmp_path, [{"step_id": "bad", "raw_text_file": "bad.json"}]))
    with http:
        done = wait(http, http.post(URL, json=r5_context()).json())
    assert done["termination_status"] == "REJECTED_KEEP_S1" and done["envelope"] is None
    report = audit_of(evidence)["validation"]["validation_report"]
    assert any(c["subtype"] == "PROTECTED_PATH_WRITE" for c in report["conflicts"])


def test_expected_sha256_is_verified(tmp_path):
    (tmp_path / "a.json").write_text(proposal_text())
    step = {"step_id": "x", "raw_text_file": "a.json", "expected_sha256": "sha256:" + "0" * 64}
    with pytest.raises(ReplayScriptError):
        ReplayScript(write_script(tmp_path, [step]))
    step["expected_sha256"] = "sha256:" + hashlib.sha256((tmp_path / "a.json").read_bytes()).hexdigest()
    assert ReplayScript(write_script(tmp_path, [step])).steps[0]["raw_sha256"] == step["expected_sha256"]


def test_authored_fixtures_are_current():
    import subprocess, sys
    out = subprocess.run([sys.executable, str(FIXTURES.parent / "author_fixtures.py"), "--check"],
                         capture_output=True, text=True, env={"PYTHONDONTWRITEBYTECODE": "1"})
    assert out.returncode == 0, out.stdout + out.stderr


def test_mode_wiring_and_limits(monkeypatch, tmp_path):
    with pytest.raises(ValueError):
        monkeypatch.delenv("FYP_G1_REPLAY_SCRIPT", raising=False)
        development_client("replay")
    monkeypatch.setenv("FYP_G1_REPLAY_SCRIPT", str(FIXTURES / "r5_archived/script.json"))
    client = development_client("replay")
    assert isinstance(client, ReplayModelClient) and client.mode == "MOCK_MODEL_CALL"
    with pytest.raises(ValueError):
        development_client("hidden")
    parity = replay_limits(PRO_DIAGNOSTIC_PROFILE)
    real = REAL_PROFILE_LIMITS[PRO_DIAGNOSTIC_PROFILE]
    assert parity.max_input_tokens == real.max_input_tokens == 40000 and parity.max_calls == real.max_calls == 1
    assert parity.max_cost is None and replay_limits(None) == LIMITS
    jobs = Jobs(SingleAgentBaseline(development_client("mock"), LIMITS), tmp_path, mode="mock")
    assert jobs.generation_source("x") == {"label": "MOCK_PLAYTEST_OUTPUT"}
