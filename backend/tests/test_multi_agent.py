import asyncio
from copy import deepcopy
import json
from time import monotonic, sleep

from fastapi.testclient import TestClient
import pytest

from app.contracts.coordination import AgentOutput, TaskPlan
from app.llm.client import CancellationToken, ModelClient
from app.llm.config import ModelProfile, RetryPolicy
from app.llm.providers.mock import MockProvider, mock_response
from app.services.dependency_graph import extract_dependency_graph
from app.services.g4_mock import scripted_g4_client
from app.services.multi_agent import MultiAgentGenerator
from app.services.single_agent import LIMITS, SingleAgentBaseline
from app.services.task_coordination import (
    CoordinationError, aggregate_outputs, binding, validate_task_plan,
)
from tests.g4_fixture import ROOT, archives, scenarios, script_for_archive


@pytest.fixture
def opening():
    return archives()["archived_playable"]


def test_dependency_cycles_are_content_evidence(opening):
    candidate = opening["validation"]["candidate_world"]
    original = deepcopy(candidate)
    graph = extract_dependency_graph(candidate)
    assert candidate == original
    assert graph.world_state_hash == candidate["state_hash"]
    assert any({"reg_sanctuary", "reg_crossroads"} <= set(group) for group in graph.legal_cycles_detected)
    assert any(edge.src == "reg_sanctuary" and edge.dst == "reg_crossroads" and edge.evidence for edge in graph.edges)
    reverse = {**candidate, "content_definitions": {
        domain: dict(reversed(list(rows.items()))) for domain, rows in candidate["content_definitions"].items()
    }}
    assert extract_dependency_graph(reverse) == graph


def make_plan(opening):
    context = opening["world_context"]
    return dict(plan_id="opening_plan", **binding(context), **script_for_archive(opening)["plan"])


@pytest.mark.parametrize(("defect", "code"), [
    ("cycle", "CYCLIC_TASK_DAG"), ("overlap", "PARALLEL_WRITE_CONFLICT"),
    ("missing", "MISSING_PREREQUISITE"), ("undeclared", "UNDECLARED_DEPENDENCY"),
    ("wrong_output", "MISSING_UPSTREAM_OUTPUT_DECL"), ("wrong_world", "PLAN_BINDING_MISMATCH"),
    ("role", "UNAUTHORIZED_DOMAIN_WRITE"), ("duplicate", "DUPLICATE_TASK_ID"),
])
def test_mandatory_plan_checks(opening, defect, code):
    raw = make_plan(opening)
    world, narrative, quest = raw["tasks"]
    if defect == "cycle":
        world["depends_on"] = ["quest"]
    elif defect == "overlap":
        raw["tasks"].append({**world, "task_id": "overlap", "write_set": ["regions.reg_sanctuary.name"]})
    elif defect == "missing":
        quest["depends_on"].append("missing")
    elif defect == "undeclared":
        quest["depends_on"].remove("world")
    elif defect == "wrong_output":
        world["produced_outputs"] = ["other"]
    elif defect == "wrong_world":
        raw["base_world_version"] += 1
    elif defect == "role":
        narrative["allowed_domains"] += ["items"]
    elif defect == "duplicate":
        raw["tasks"].append(world)
    with pytest.raises(CoordinationError) as error:
        validate_task_plan(TaskPlan.model_validate(raw), opening["world_context"], 0)
    assert error.value.code == code


def test_parallel_reads_are_evidence(opening):
    raw = make_plan(opening)
    raw["tasks"][1]["read_set"] = ["regions.reg_sanctuary"]
    _, waves, overlaps, _ = validate_task_plan(TaskPlan.model_validate(raw), opening["world_context"], 0)
    assert waves == [["narrative", "world"], ["quest"]]
    assert overlaps == [{"reader": "narrative", "writer": "world",
                         "read": "content_definitions.regions.reg_sanctuary",
                         "write": "content_definitions.regions.reg_sanctuary"}]


def test_aggregation_merges_equal_leaves_and_rejects_type_conflict(opening):
    context = opening["world_context"]
    common = dict(op="update", domain="regions", target_id="reg_sanctuary",
                  agent_id="agent_world_combat", reason="test")

    def output(task_id, value, **more):
        return AgentOutput(task_id=task_id, agent_id=common["agent_id"], summary="test", operations=[
            dict(**common, op_id=task_id, task_id=task_id, patch={"tags": [value], **more}),
        ])

    evidence = {}
    candidate = aggregate_outputs(context, "test", {"a": output("a", True),
                                                     "b": output("b", True, name="试验")}, evidence)
    assert [op.patch for op in candidate.operations] == [{"tags": [True]}, {"name": "试验"}]
    assert evidence["deduplicated_writes"] == {"b": {"content_definitions.regions.reg_sanctuary.tags": "a"}}
    with pytest.raises(CoordinationError) as error:
        aggregate_outputs(context, "test", {"a": output("a", True), "b": output("b", 1)}, {})
    assert error.value.code == "WRITE_CONFLICT"


def test_preallocated_cross_task_references_resolve_in_shared_validator(opening, tmp_path):
    temp_ids = {"reg_crossroads": "$tmp_crossroads", "npc_crossroads_guard": "$tmp_crossroads_guard"}
    allocations = [
        {"temp_id": "$tmp_crossroads", "domain": "regions", "owner_task_id": "world", "summary": "Crossroads"},
        {"temp_id": "$tmp_crossroads_guard", "domain": "npcs", "owner_task_id": "narrative", "summary": "Guard"},
    ]

    def replace(value):
        if isinstance(value, dict):
            return {key: replace(child) for key, child in value.items()}
        if isinstance(value, list):
            return [replace(child) for child in value]
        if isinstance(value, str):
            if value in temp_ids:
                return temp_ids[value]
            head, sep, tail = value.partition(".")
            if sep and head in {"npcs", "regions"} and tail in temp_ids:
                return head + sep + temp_ids[tail]
        return value

    scenario = replace(script_for_archive(opening))
    scenario["plan"]["temp_id_preallocations"] = allocations
    for allocation, permanent in zip(allocations, temp_ids, strict=True):
        scenario["outputs"][allocation["owner_task_id"]]["declared_temp_ids"] = {
            allocation["temp_id"]: permanent,
        }
    fixture = tmp_path / "temporary_references.json"
    fixture.write_text(json.dumps({"opening_completed": scenario}), encoding="utf-8")
    client = scripted_g4_client(fixture)
    limits = LIMITS.model_copy(update={"max_calls": 8, "max_input_tokens": 1000000,
                                      "max_output_tokens": 100000, "max_concurrent_calls": 3})

    async def run():
        try:
            return await MultiAgentGenerator(client, limits).generate(
                opening["world_context"], CancellationToken(), {}, require_opening=True,
            )
        finally:
            await client.aclose()

    status, reason, response = asyncio.run(run())
    assert (status, reason) == ("completed", "VALIDATED_UPDATE")
    assert response["temp_id_map"] == {temporary: permanent for permanent, temporary in temp_ids.items()}
    assert response["candidate_world"]["content_definitions"] == opening["validation"]["candidate_world"]["content_definitions"]


@pytest.mark.parametrize(("fault", "reason", "calls"), [
    ("success", "VALIDATED_UPDATE", 5),
    ("invalid_manager", "INVALID_MODEL_OUTPUT", 1),
    ("cycle", "CYCLIC_TASK_DAG", 2),
    ("replan", "VALIDATED_UPDATE", 8),
    ("persistent", "TASK_EXECUTION_FAILED", 7),
    ("budget", "BUDGET_EXHAUSTED", 2),
    ("cancel", "REQUEST_CANCELLED", 1),
    ("shared_reject", "REJECTED_KEEP_S1", 5),
])
def test_generation_pipeline(opening, fault, reason, calls):
    scenario = script_for_archive(opening)
    context = deepcopy(opening["world_context"])
    cancel = CancellationToken()
    audit, dispatched = {}, []
    wave_tasks = set()

    async def respond(request):
        data = json.loads(request.messages[-1]["content"])
        stage = data["stage"]
        dispatched.append(data)
        if fault == "cancel":
            cancel.cancel()
            await asyncio.sleep(0.1)
        if stage == "g4_impact":
            if fault == "invalid_manager":
                return mock_response('{"broken":')
            body = {"request_id": context["request_id"], "observation_id": context["player_observation"]["observation_id"],
                    "update_rationale": scenario["intent"]}
        elif stage == "g4_plan":
            if data["replan_count"]:
                assert data["prior_failure"]["errors"][0]["task_id"] == "narrative"
            tasks = deepcopy(scenario["plan"]["tasks"])
            if fault == "cycle":
                tasks[0]["depends_on"] = ["quest"]
            body = {**binding(context), "plan_id": "g4_test", "replan_count": data["replan_count"], "tasks": tasks}
        else:
            task = data["task"]
            task_id = task["task_id"]
            this_plan = sum(row["stage"] == "g4_plan" for row in dispatched)
            wave_tasks.add((this_plan, task_id))
            if task_id in ("world", "narrative"):
                await asyncio.sleep(0.02)
                assert (this_plan, "world") in wave_tasks and (this_plan, "narrative") in wave_tasks
            else:
                assert set(data["upstream_uncommitted"]) == {"world", "narrative"}
            body = dict(task_id=task_id, agent_id=task["agent_id"], **deepcopy(scenario["outputs"][task_id]))
            fail = fault == "persistent" or (fault == "replan" and this_plan == 1)
            if task_id == "narrative" and fail:
                body["operations"][0]["domain"] = "items"
            if task_id == "world" and fault == "shared_reject":
                body["operations"][0]["patch"]["exits"] = {"bad_exit": {"target_region_id": "missing_region"}}
        return mock_response(json.dumps(body, ensure_ascii=False))

    profile = ModelProfile(profile_id="g4_test", model_id="mock", purpose="mock_test", provider="mock",
                           max_output_tokens=8192, concurrency_limit=3,
                           retry=RetryPolicy(max_format_retries=0, max_network_retries=0))
    client = ModelClient(profile, MockProvider(default=respond))
    limits = LIMITS.model_copy(update={"max_calls": 2 if fault == "budget" else 19, "max_output_tokens": 100000,
                                      "max_input_tokens": 1000000, "max_rq1_replans": 1, "max_concurrent_calls": 3})

    async def run():
        try:
            return await MultiAgentGenerator(client, limits).generate(context, cancel, audit, require_opening=True)
        finally:
            await client.aclose()

    status, outcome, envelope = asyncio.run(run())
    assert outcome == reason, audit.get("service_error") or audit.get("coordination_error")
    assert context == opening["world_context"]
    assert audit["budget"]["calls_sent"] == calls
    assert audit["budget"]["active"] == 0
    assert audit["execution_trace"]["total_llm_calls"] == calls
    assert audit["execution_trace"]["rq1_replan_count"] == (1 if fault in ("replan", "persistent") else 0)
    assert audit["engine_commit"] == "NOT_OBSERVED"
    if status == "completed":
        assert envelope["candidate_world"]["content_definitions"] == opening["validation"]["candidate_world"]["content_definitions"]
        assert envelope["opening_paths"] and envelope["provenance"]["architecture"] == "G4"
        assert all(op["agent_id"].startswith("agent_") for op in envelope["bundle"]["operations"])
    else:
        assert envelope is None
    if fault in ("replan", "persistent"):
        assert audit["plan_attempts"][0]["errors"][-1]["code"] == "DOWNSTREAM_BLOCKED"
    if fault == "cancel":
        assert audit["budget"]["unknown_usage_calls"] == 1


def test_e1_development_scenario_supports_b0_and_paired_g1(tmp_path):
    path = ROOT / ("docs/Task_3.10_Unified_Architecture/migration/migrated_datasets/"
                   "development/rq1/dev_rq1_002.json")
    scenario = json.loads(path.read_bytes())
    context = dict(
        contract_version=scenario["contract_version"], request_id=scenario["update_request"]["request_id"],
        checkpoint_type="combat_resolved", world_snapshot=scenario["world_snapshot_after_action"],
        player_observation=scenario["player_observation"], engine_capabilities=scenario["engine_capabilities"],
    )
    dialogue = context["world_snapshot"]["content_definitions"]["dialogues"]["dlg_merchant_hilda"]
    operations = [
        dict(op_id="world_report", op="update", domain="regions", target_id="reg_vc_sewers",
             patch={"description": "现在可以安全通过蓄水池。"}, reason="记录已完成的行动"),
        dict(op_id="narrative_report", op="update", domain="dialogues", target_id=dialogue["id"],
             patch={"nodes": {dialogue["entry_node"]: {"text": "谢谢你清理蓄水池。"}}}, reason="回应玩家"),
    ]
    intent = "记录蓄水池已经清理"
    fixture = tmp_path / "e1.json"
    fixture.write_text(json.dumps({"defeat_encounter": script_for_archive({
        "b0": {"operations": operations, "runtime_adjustments": [], "generation_intent": intent},
    })}), encoding="utf-8")
    g4 = scripted_g4_client(fixture)
    verdict = {"decision": "update", "generation_intent": intent, "runtime_adjustments": [],
               "operations": [dict(op, agent_id="single_agent_baseline", task_id="g1") for op in operations]}
    g1 = ModelClient(ModelProfile(profile_id="g1_fixture", model_id="mock", purpose="mock_test", provider="mock",
                                  max_output_tokens=2048), MockProvider(default=mock_response(json.dumps(verdict))))
    g4_limits = LIMITS.model_copy(update={"max_calls": 8, "max_input_tokens": 1000000, "max_output_tokens": 100000})
    g4_audit, g1_audit = {}, {}

    async def compare():
        try:
            return await asyncio.gather(
                MultiAgentGenerator(g4, g4_limits).generate(context, CancellationToken(), g4_audit),
                SingleAgentBaseline(g1).generate(context, CancellationToken(), g1_audit),
            )
        finally:
            await asyncio.gather(g4.aclose(), g1.aclose())

    result = asyncio.run(compare())
    assert [reason for _, reason, _ in result] == ["VALIDATED_UPDATE", "VALIDATED_UPDATE"]
    assert result[0][2]["candidate_state_hash"] == result[1][2]["candidate_state_hash"]
    assert g4_audit["world_context"] == g1_audit["world_context"]
    assert not g4_audit["rq2_repair_enabled"] and not g1_audit["rq2_repair_enabled"]


@pytest.mark.parametrize("mode", ["mock", "real"])
def test_api_selects_g4_and_preserves_job_idempotency(tmp_path, monkeypatch, opening, mode):
    from app.main import app

    fixture = tmp_path / "responses.json"
    fixture.write_text(json.dumps(scenarios()), encoding="utf-8")
    monkeypatch.setenv("FYP_GENERATION_ARCHITECTURE", "G4")
    monkeypatch.setenv("FYP_G4_MODE", mode)
    monkeypatch.setenv("FYP_G4_MOCK_SCRIPT", str(fixture))
    monkeypatch.setenv("FYP_G4_EVIDENCE_DIR", str(tmp_path))
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "0")
    monkeypatch.delenv("FYP_LLM_API_KEY", raising=False)
    monkeypatch.setenv("FYP_G4_MAX_CHECKPOINT_COST_USD", "0.1")
    # Keep the shared production app state independent of other TestClient tests.
    if hasattr(app.state, "g1_jobs"):
        monkeypatch.delattr(app.state, "g1_jobs")
    try:
        with TestClient(app) as driver:
            assert driver.get("/v1/health").json()["backend_mode"] == "contracts_validation_and_g4"
            original = opening["world_context"]
            first = driver.post("/v1/world/update", json=original)
            assert first.status_code in (200, 202), first.text
            first = first.json()
            duplicate = driver.post("/v1/world/update", json=original).json()
            assert duplicate["poll_url"] == first["poll_url"]
            assert driver.get(first["poll_url"].split("?")[0] + "?receipt=wrong").status_code == 404
            deadline = monotonic() + 3
            while monotonic() < deadline:
                result = driver.get(first["poll_url"]).json()
                if result["status"] != "running":
                    break
                sleep(0.01)
            if mode == "mock":
                assert result["termination_status"] == "VALIDATED_UPDATE", result
                assert result["generation_source"]["label"] == "MOCK_MULTI_AGENT_OUTPUT"
                assert result["envelope"]["provenance"]["architecture"] == "G4"
            else:
                assert result["termination_status"] == "UPSTREAM_LLM_ERROR", result
                assert result["generation_source"]["label"] == "REAL_CALL_BLOCKED"
                assert result["model_usage"]["calls_sent"] == 0
                assert result["envelope"] is None
        assert len(list((tmp_path / mode).glob("*.json"))) == 1
    finally:
        del app.state.g1_jobs
