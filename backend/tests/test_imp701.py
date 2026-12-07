"""Checkpoint API tests. Scripted model output only, including negative U-19 examples."""
import copy
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.world_update import Jobs, router
from app.core.hashing import compute_world_state_hash
from app.llm.client import ModelClient
from app.llm.errors import ErrorClass, ProviderError
from app.llm.providers.mock import MockProvider, mock_response
from app.services.single_agent import LIMITS, SingleAgentBaseline, development_client
from .conftest import REPO_ROOT

URL = "/v1/world/update"


@pytest.fixture
def context():
    path = REPO_ROOT / "fyp/results/phase5/imp501/vertical_slice_results.json"
    return json.loads(path.read_text())["artefacts"]["s1_context"]


def api(tmp_path, provider, limits=LIMITS, profile=None):
    model = ModelClient(profile or development_client("mock").profile, provider)
    app = FastAPI()
    app.include_router(router)
    app.state.g1_jobs = Jobs(SingleAgentBaseline(model, limits), tmp_path)
    return TestClient(app)


def wait(http, handle):
    for _ in range(150):
        value = http.get(handle["poll_url"]).json()
        if value["status"] != "running":
            return value
        time.sleep(.02)
    pytest.fail("job did not finish")


def proposal(operations=(), **extra):
    return dict(decision="update", generation_intent="synthetic API exercise",
                operations=list(operations), runtime_adjustments=[]) | extra


def op(domain, target, patch):
    return dict(op_id="op_test", op="update", domain=domain, target_id=target, patch=patch,
                agent_id="single_agent_baseline", task_id="g1", reason="synthetic field change")


def read_audit(path):
    return json.loads(next(path.glob("*.json")).read_text())


def test_concurrent_idempotency_and_bound_result(tmp_path, context):
    from app.services.g1_mock import playtest_response
    provider = MockProvider(default=playtest_response, delay_s=.12)
    with api(tmp_path, provider) as http, ThreadPoolExecutor(4) as pool:
        handles = list(pool.map(lambda _: http.post(URL, json=context), range(4)))
        assert all(r.status_code == 202 for r in handles)
        handle = handles[0].json()
        assert all(r.json()["poll_url"] == handle["poll_url"] for r in handles)
        conflict = copy.deepcopy(context)
        conflict["checkpoint_type"] = "item_interaction"
        denied = http.post(URL, json=conflict)
        assert denied.status_code == 409 and "poll_url" not in denied.json()
        assert http.get(URL + "/" + context["request_id"]).status_code == 404
        done = wait(http, handle)
        env = done["envelope"]
        assert done["termination_status"] == "VALIDATED_UPDATE"
        assert env["overall_valid"] and env["provenance"]["label"] == "MOCK_MODEL_CALL"
        assert set(o["domain"] for o in env["bundle"]["operations"]) == {"npcs", "dialogues"}
        assert http.post(handle["cancel_url"]).json() == done
        assert http.post(URL, json=context).json() == done
        assert http.get(handle["poll_url"]).json() == done
    audit = read_audit(tmp_path)
    assert audit["budget"]["calls_sent"] == len(provider.requests) == 1
    assert json.loads(provider.requests[0].messages[-1]["content"]) == context
    assert audit["b0"]["operations"] == json.loads(audit["model_call"]["raw_text"])["operations"]
    assert audit["validation"]["capabilities_sha256"] == env["capabilities_sha256"]
    assert audit["layer_b"]["calls"] == audit["budget"]["retries"] == 0


@pytest.mark.parametrize("variant,reason", [
    ("abstain", "NO_UPDATE_DECLARED"), ("empty", "NO_LEGAL_OPERATIONS"), ("equal", "NO_EFFECTIVE_CHANGE"),
    ("malformed", "INVALID_MODEL_OUTPUT"), ("schema", "INVALID_MODEL_OUTPUT"), ("spoof", "INVALID_MODEL_OUTPUT"),
    ("capability", "REJECTED_KEEP_S1"), ("reference", "REJECTED_KEEP_S1"), ("history", "REJECTED_KEEP_S1"),
    ("budget", "BUDGET_EXHAUSTED"), ("context_limit", "CONTEXT_LIMIT"), ("upstream", "UPSTREAM_LLM_ERROR"),
])
def test_failure_and_no_change(tmp_path, context, variant, reason):
    snap = context["world_snapshot"]
    region = snap["runtime_state"]["player_state"]["current_region_id"]
    details = snap["content_definitions"]["regions"][region]
    values = {"abstain": proposal(decision="no_update"), "empty": proposal(),
              "equal": proposal([op("regions", region, {"description": details["description"]})]),
              "schema": proposal(forbidden=True), "spoof": proposal([op("regions", region, {"name": "X"}) | {"agent_id": "llm_manager"}]),
              "capability": proposal([op("regions", region, {"tile_theme": "unavailable"})]),
              "reference": proposal([op("regions", region, {"exits": {"absent": {"target_region_id": "does_not_exist",
                          "entry_coords": {"x": 1, "y": 1}, "target_spawn": {"x": 1, "y": 1}}}})]),
              "history": proposal([op("regions", region, {"name": "改写历史身份"})])}
    if variant == "history":
        snap["world_history"]["recent_events"][-1]["immutable_entity_refs"].append(region)
        snap["state_hash"] = compute_world_state_hash(snap)
    step = mock_response(json.dumps(values.get(variant, proposal())))
    if variant == "malformed":
        step = mock_response('{"decision":"update","decision":"no_update"}')
    if variant == "upstream":
        step = ProviderError(ErrorClass.PROVIDER_SERVER, "synthetic transient error")
    provider = MockProvider([step])
    limits = LIMITS.model_copy(update={"max_calls": 0}) if variant == "budget" else LIMITS
    profile = development_client("mock").profile
    if variant == "context_limit":
        profile = profile.model_copy(update={"max_context_tokens": 100})
    with api(tmp_path, provider, limits, profile) as http:
        handle = http.post(URL, json=context)
        assert handle.status_code == 202
        done = wait(http, handle.json())
    assert done["termination_status"] == reason and done["envelope"] is None
    audit = read_audit(tmp_path)
    assert not audit["generation_success"] and audit["budget"]["retries"] == 0
    assert len(provider.requests) == audit["budget"]["calls_sent"] == (0 if variant in ("budget", "context_limit") else 1)
    if variant == "history":
        assert audit["b0"]["operations"] == values["history"]["operations"]
        assert any(t["field_path"] == f"content_definitions.regions.{region}.name" for t in audit["validation"]["conflict_traces"])
    if variant == "malformed":
        assert audit["model_call"]["raw_text"] == step.text
    if variant in ("abstain", "empty", "equal"):
        assert audit["validation_accepted"]


def test_cancel_before_completion(tmp_path, context):
    provider = MockProvider(default=mock_response("{}"), delay_s=1)
    with api(tmp_path, provider) as http:
        handle = http.post(URL, json=context).json()
        for _ in range(100):
            if provider.requests:
                break
            time.sleep(.005)
        cancelled = http.post(handle["cancel_url"]).json()
        assert cancelled["status"] == "cancelled" and cancelled["envelope"] is None
        assert http.post(handle["cancel_url"]).json() == cancelled
        for _ in range(100):
            if list(tmp_path.glob("*.json")):
                break
            time.sleep(.01)
        assert http.get(handle["poll_url"]).json() == cancelled
    audit = read_audit(tmp_path)
    assert audit["budget"]["unknown_usage_calls"] == audit["budget"]["calls_sent"] == 1


def test_input_boundary_precedes_generation(tmp_path, context):
    provider = MockProvider()
    with api(tmp_path, provider) as http:
        assert http.get(URL + "/absent").status_code == 404
        assert http.post(URL, content='{"x":1,"x":2}').status_code == 422
        for change in ({"contract_version": "2"}, {"request_id": "../other"}):
            assert http.post(URL, json=context | change).status_code == 422
        context["world_snapshot"]["runtime_state"]["world_flags"]["nested"] = [{"must_inspect_entities": ["spoiler"]}]
        assert http.post(URL, json=context).json()["detail"] == "evaluation data in generation input"
        del context["world_snapshot"]["runtime_state"]["world_flags"]["nested"]
        context["player_observation"]["world_version_after"] += 1
        assert http.post(URL, json=context).json()["error_code"] == "STALE_WORLD_VERSION"
    assert not provider.requests


def test_legacy_input_binds_new_temp_id_bundle_without_editing_text(tmp_path, context):
    from app.services.g1_mock import playtest_response
    from app.llm.providers.base import ProviderRequest

    context["contract_version"] = "1.2.0"
    snap = context["world_snapshot"]
    snap.update(contract_version="1.2.0", schema_version="1.2.0")
    scripted = playtest_response(ProviderRequest(model_id="mock", messages=[{"role": "user", "content": json.dumps(context)}], timeout_s=1))
    raw = scripted.text.replace("npc_g1_scribe", "$tmp_scribe").replace("dlg_g1_scribe", "$tmp_talk")
    content = json.loads(raw)
    content["operations"][1]["patch"]["nodes"]["start"]["text"] = "$tmp_scribe"
    provider = MockProvider([mock_response(json.dumps(content))])
    with api(tmp_path, provider) as http:
        result = wait(http, http.post(URL, json=context).json())
    env = result["envelope"]
    assert env and env["bundle"]["contract_version"] == env["bundle"]["schema_version"] == "1.2.1"
    assert env["bundle"]["operations"] == content["operations"]
    ids = env["temp_id_map"]
    definitions = env["candidate_world"]["content_definitions"]
    assert definitions["npcs"][ids["$tmp_scribe"]]["active_dialogue_id"] == ids["$tmp_talk"]
    assert definitions["dialogues"][ids["$tmp_talk"]]["nodes"]["start"]["text"] == "$tmp_scribe"
    assert env["bundle"]["base_state_hash"] == snap["state_hash"]


def test_bad_snapshot_hash_and_missing_receipt(tmp_path, context):
    with api(tmp_path, MockProvider()) as http:
        context["world_snapshot"]["state_hash"] = "sha256:" + "0" * 64
        assert http.post(URL, json=context).status_code == 422
        assert http.post(URL + "/absent/cancel").status_code == 404


def test_quest_milestone_context_fits_real_budget_and_allows_seven_domain_evolution(tmp_path):
    from app.llm.config import RetryPolicy, load_profiles
    from app.services.single_agent import REAL_LIMITS

    raw_path = REPO_ROOT / "fyp/results/phase7/imp701/quest-preflight-20261204/engine-mock/quest_mock_raw.json"
    quest_ctx = json.loads(raw_path.read_text(encoding="utf-8"))["artefacts"]["s1_context"]
    quest_ctx["request_id"] = "req_quest_milestone_preflight_test"
    slice_v2 = json.loads((REPO_ROOT / "fyp/tests/imp501/bundles/slice_v2_seven_domains.json").read_text(encoding="utf-8"))
    ops = [item | {"agent_id": "single_agent_baseline", "task_id": "g1"} for item in copy.deepcopy(slice_v2["operations"])]
    adjs = [item | {"agent_id": "single_agent_baseline", "task_id": "g1"} for item in copy.deepcopy(slice_v2["runtime_adjustments"])]
    scripted = proposal(ops, runtime_adjustments=adjs, generation_intent="药草委托完成后的七域世界演化验证")
    real_profile = load_profiles(REPO_ROOT / "backend/config/llm_profiles.json")["deepseek_flash_dev"].model_copy(
        update={"provider": "mock", "retry": RetryPolicy(max_network_retries=0, max_format_retries=0)}
    )
    provider = MockProvider([mock_response(json.dumps(scripted, ensure_ascii=False))])
    with api(tmp_path, provider, limits=REAL_LIMITS, profile=real_profile) as http:
        submitted = http.post(URL, json=quest_ctx)
        assert submitted.status_code == 202
        result = wait(http, submitted.json())
    assert result["status"] == "completed" and result["termination_status"] == "VALIDATED_UPDATE"
    assert result["envelope"] is not None and result["envelope"]["overall_valid"] is True
    audit = read_audit(tmp_path)
    assert audit["model_call"]["input_size"]["estimated_tokens"] <= REAL_LIMITS.max_input_tokens
    assert audit["budget"]["calls_sent"] == 1 and audit["budget"]["retries"] == 0


def test_prompt_v1_preserved_and_v1_1_generic_without_answer_leakage():
    from app.contracts.baseline import BaselineProposal
    from app.contracts.world import ContentDefinitions
    from app.llm.accounting import ceiling_cost
    from app.llm.client import estimate_tokens
    from app.llm.config import load_profiles
    from app.llm.prompts import SHARED_CONTRACT_AND_RUNTIME_SEMANTICS
    from app.services.single_agent import PROMPT, PROMPT_V1, PROMPT_V1_1, PROMPT_VERSIONS, REAL_LIMITS, compact
    from app.services.validation_rules import HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_CONTENT_FIELDS

    assert PROMPT is PROMPT_V1_1
    assert {k: PROMPT_VERSIONS[k] for k in ("1", "1.1")} == {"1": PROMPT_V1, "1.1": PROMPT_V1_1}
    assert PROMPT_V1.version == "1" and PROMPT_V1_1.version == "1.1"
    assert PROMPT_V1.user == PROMPT_V1_1.user == "{context}"

    r2_path = REPO_ROOT / "fyp/results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json"
    r2_audit = json.loads(r2_path.read_text(encoding="utf-8"))
    render_vars = dict(
        context=compact(r2_audit["world_context"]),
        schema=compact(BaselineProposal.model_json_schema()),
        entities=compact(ContentDefinitions.model_json_schema()),
        mutable=compact(HISTORY_MUTABLE_CONTENT_FIELDS),
        append_only=compact(HISTORY_APPEND_ONLY_FIELDS),
    )
    v1_msgs, v1_sha = PROMPT_V1.render(**render_vars)
    assert v1_sha == r2_audit["model_call"]["prompt"]["sha256"]
    v1_1_msgs, v1_1_sha = PROMPT_V1_1.render(**render_vars)
    assert v1_1_sha != v1_sha
    assert "or explain why no update is warranted" in PROMPT_V1_1.system

    forbidden_tokens = (
        "药草", "月光草", "护符", "艾琳", "米拉", "守林人", "祝福", "古球",
        "herb_quest", "warden", "herbalist", "mira", "ailin", "reg_prologue",
        "slice_v1", "slice_v2", "dialogue_gen_", "quest_gen_", "npc_gen_", "item_gen_", "event_gen_",
        "must generate at least one", "must return non-empty",
    )
    lower_sys = (PROMPT_V1_1.system + " " + SHARED_CONTRACT_AND_RUNTIME_SEMANTICS).lower()
    assert not [tok for tok in forbidden_tokens if tok.lower() in lower_sys]

    est_tokens = estimate_tokens(v1_1_msgs)
    assert est_tokens <= REAL_LIMITS.max_input_tokens
    pricing = load_profiles(REPO_ROOT / "backend/config/llm_profiles.json")["deepseek_flash_dev"].pricing
    est_cost = ceiling_cost(est_tokens, REAL_LIMITS.max_output_tokens, pricing)
    assert est_cost <= REAL_LIMITS.max_cost


def test_round2_illegal_b0_rejected_and_legal_npc_and_flag_semantics_verified():
    from app.services.validator import REAL_RUNTIME_CAPABILITIES, validate_update

    r2_path = REPO_ROOT / "fyp/results/phase7/imp701/real-quest-manual-20261204/requests/real/1523882aa317294e41f474207d692882ab5db5c03d14ffd0f1374f742614ed3e.json"
    r2_audit = json.loads(r2_path.read_text(encoding="utf-8"))
    ctx = r2_audit["world_context"]
    b0 = r2_audit["b0"]

    # 1. Original Round-2 illegal B0 must remain rejected with identical CONF-001 / CONF-002.
    orig_verdict = validate_update(ctx, b0, capability_profile=REAL_RUNTIME_CAPABILITIES)
    assert not orig_verdict.overall_valid
    assert [(c.conflict_id, c.subtype, tuple(c.involved_entities)) for c in orig_verdict.validation_report.conflicts] == [
        ("CONF-001", "DANGLING_REFERENCE", ("npc_gen_herbalist", "player")),
        ("CONF-002", "DANGLING_REFERENCE", ("npc_gen_warden", "player")),
    ]

    def make_bundle(operations=(), runtime_adjustments=(), bundle_id="b0_semantic_check"):
        return {
            "contract_version": "1.2.1",
            "schema_version": "1.2.1",
            "bundle_id": bundle_id,
            "request_id": ctx["request_id"],
            "base_world_version": ctx["world_snapshot"]["world_version"],
            "base_state_hash": ctx["world_snapshot"]["state_hash"],
            "generation_intent": "semantic verification",
            "operations": list(operations),
            "runtime_adjustments": list(runtime_adjustments),
        }

    # 2. Legal NPC-to-NPC relationships (existing + $tmp_* mutual reference) pass.
    npc_rel_ops = [
        {
            "op_id": "op_create_scout",
            "op": "create",
            "domain": "npcs",
            "target_id": "$tmp_scout",
            "patch": {
                "name": "巡林斥候",
                "role": "scout",
                "faction": "wardens",
                "personality": "警觉稳重",
                "archetype_prefab": "npc_guard",
                "home_region_id": "reg_prologue",
                "default_position": {"x": 2, "y": 4},
                "relationships": {"npc_gen_warden": {"type": "ally", "affinity": 35}},
            },
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "create scout with existing NPC relationship",
        },
        {
            "op_id": "op_update_warden_rel",
            "op": "update",
            "domain": "npcs",
            "target_id": "npc_gen_warden",
            "patch": {
                "relationships": {
                    "npc_gen_herbalist": {"type": "ally", "affinity": 30},
                    "$tmp_scout": {"type": "subordinate", "affinity": 25},
                }
            },
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "update NPC-to-NPC relationships",
        },
    ]
    rel_verdict = validate_update(ctx, make_bundle(npc_rel_ops, bundle_id="b0_legal_npc_rel"), capability_profile=REAL_RUNTIME_CAPABILITIES)
    assert rel_verdict.overall_valid and not rel_verdict.validation_report.conflicts

    # 3. Legal NPC-to-player state expressions vs protected U-19 affinity_to_player.
    legal_player_state_ops = [
        {
            "op_id": "op_dlg_affinity",
            "op": "create",
            "domain": "dialogues",
            "target_id": "$tmp_warden_followup",
            "patch": {
                "speaker_npc_id": "npc_gen_warden",
                "entry_node": "start",
                "nodes": {
                    "start": {
                        "text": "多谢相助。",
                        "choices": [
                            {
                                "id": "ack",
                                "text": "职责所在。",
                                "next_node": None,
                                "effects": [{"op": "modify_npc_affinity", "npc_id": "npc_gen_warden", "delta": 10}],
                            }
                        ],
                    }
                },
            },
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "express affinity delta through authorised dialogue effect",
        },
        {
            "op_id": "op_warden_use_dlg",
            "op": "update",
            "domain": "npcs",
            "target_id": "npc_gen_warden",
            "patch": {"active_dialogue_id": "$tmp_warden_followup"},
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "point warden to new dialogue",
        },
    ]
    legal_player_adjs = [
        {
            "adjustment_id": "adj_herbalist_disp",
            "path": "npc_runtime.npc_gen_herbalist.disposition_to_player",
            "value": "friendly",
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "existing parent leaf disposition update",
        },
        {
            "adjustment_id": "adj_warden_full_rt",
            "path": "npc_runtime.npc_gen_warden",
            "value": {
                "alive": True,
                "affinity_to_player": 0,
                "disposition_to_player": "friendly",
                "region_id": "reg_prologue",
                "position": {"x": 4, "y": 2},
            },
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "absent parent complete NpcRuntimeState preserving historical affinity=0 and alive=True",
        },
    ]
    ps_verdict = validate_update(ctx, make_bundle(legal_player_state_ops, legal_player_adjs, "b0_legal_player_state"), capability_profile=REAL_RUNTIME_CAPABILITIES)
    assert ps_verdict.overall_valid and not ps_verdict.validation_report.conflicts

    # Direct affinity_to_player write on historical NPC remains blocked by U-19.
    illegal_u19_adjs = [
        {
            "adjustment_id": "adj_herbalist_aff_bypass",
            "path": "npc_runtime.npc_gen_herbalist.affinity_to_player",
            "value": 25,
            "agent_id": "single_agent_baseline",
            "task_id": "g1",
            "reason": "attempt direct historical affinity write",
        }
    ]
    u19_verdict = validate_update(ctx, make_bundle((), illegal_u19_adjs, "b0_u19_blocked"), capability_profile=REAL_RUNTIME_CAPABILITIES)
    assert not u19_verdict.overall_valid
    assert any(c.subtype == "IMMUTABLE_ENTITY_RUNTIME_MODIFIED" for c in u19_verdict.validation_report.conflicts)

    # 4. Condition semantics: unset/null vs explicit false (strict JSON value + type comparison).
    from app.services.functional_validation import _Model, _initial

    m_unset = _Model(ctx["world_snapshot"], True, False)
    s_unset = _initial(ctx["world_snapshot"], m_unset)
    assert not m_unset.holds({"predicate": "flag_equals", "key": "unset_stage_flag", "value": False}, s_unset)

    def quest_gated_on_flag(expected_value, init_adjs=()):
        return make_bundle(
            [
                {
                    "op_id": "op_flag_dlg",
                    "op": "create",
                    "domain": "dialogues",
                    "target_id": "$tmp_flag_dlg",
                    "patch": {
                        "speaker_npc_id": "npc_gen_warden",
                        "entry_node": "start",
                        "nodes": {
                            "start": {
                                "text": "准备好了吗？",
                                "choices": [
                                    {
                                        "id": "go",
                                        "text": "出发",
                                        "next_node": None,
                                        "condition": {"predicate": "flag_equals", "key": "stage_gate_flag", "value": expected_value},
                                        "effects": [{"op": "set_flag", "key": "stage_ready", "value": True}],
                                    }
                                ],
                            }
                        },
                    },
                    "agent_id": "single_agent_baseline",
                    "task_id": "g1",
                    "reason": "dialogue gated on stage_gate_flag",
                },
                {
                    "op_id": "op_warden_dlg",
                    "op": "update",
                    "domain": "npcs",
                    "target_id": "npc_gen_warden",
                    "patch": {"active_dialogue_id": "$tmp_flag_dlg"},
                    "agent_id": "single_agent_baseline",
                    "task_id": "g1",
                    "reason": "attach dialogue",
                },
                {
                    "op_id": "op_flag_quest",
                    "op": "create",
                    "domain": "quests",
                    "target_id": "$tmp_flag_quest",
                    "patch": {
                        "title": "巡查准备",
                        "description": "向守林人确认准备状态。",
                        "giver_npc_id": "npc_gen_warden",
                        "objectives": {
                            "confirm": {
                                "description": "确认出发旗标",
                                "completion_condition": {"predicate": "flag_equals", "key": "stage_ready", "value": True},
                                "optional": False,
                            }
                        },
                        "rewards": {"gold": 2, "items": []},
                    },
                    "agent_id": "single_agent_baseline",
                    "task_id": "g1",
                    "reason": "required quest whose only path depends on stage_gate_flag check",
                },
            ],
            init_adjs,
            "b0_flag_semantics",
        )

    null_init_adj = [{
        "adjustment_id": "adj_init_null",
        "path": "world_flags.stage_gate_flag",
        "value": None,
        "agent_id": "single_agent_baseline",
        "task_id": "g1",
        "reason": "explicit null game flag",
    }]
    false_init_adj = [{
        "adjustment_id": "adj_init_false",
        "path": "world_flags.stage_gate_flag",
        "value": False,
        "agent_id": "single_agent_baseline",
        "task_id": "g1",
        "reason": "explicit false game flag",
    }]

    # Missing flag compared against false fails closed; null flag matches null (passes) and rejects false; false flag matches false (passes) and rejects null.
    assert not validate_update(ctx, quest_gated_on_flag(False), capability_profile=REAL_RUNTIME_CAPABILITIES).overall_valid
    assert validate_update(ctx, quest_gated_on_flag(None, null_init_adj), capability_profile=REAL_RUNTIME_CAPABILITIES).overall_valid
    assert not validate_update(ctx, quest_gated_on_flag(False, null_init_adj), capability_profile=REAL_RUNTIME_CAPABILITIES).overall_valid
    assert validate_update(ctx, quest_gated_on_flag(False, false_init_adj), capability_profile=REAL_RUNTIME_CAPABILITIES).overall_valid
    assert not validate_update(ctx, quest_gated_on_flag(None, false_init_adj), capability_profile=REAL_RUNTIME_CAPABILITIES).overall_valid



def test_pro_diagnostic_quest_through_sdk_mock_transport(monkeypatch, tmp_path, context):
    """Exercise the real routing and SDK serialization with a dummy key and an in-memory transport."""
    import httpx2
    import openai
    from app.api.world_update import lifespan
    from app.llm.accounting import ceiling_cost
    from app.services.single_agent import PRO_DIAGNOSTIC_PROFILE, REAL_PROFILE_LIMITS

    case = REPO_ROOT / "fyp/results/phase7/imp701/real-quest-v1_1-manual-20261204/requests/real"
    original = json.loads(next(case.glob("*.json")).read_bytes())
    checkpoint = original["world_context"]
    requests = []

    def handle(request):
        assert request.url.host == "api.deepseek.com" and request.url.path == "/chat/completions"
        assert request.headers["authorization"] == "Bearer offline-placeholder"
        body = json.loads(request.content)
        requests.append(body)
        return httpx2.Response(200, json={
            "id": "offline", "created": 1, "object": "chat.completion", "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content":
                json.dumps(proposal() | {"decision": "no_update"})}}],
        })

    sdk = openai.AsyncOpenAI

    def offline_sdk(**kwargs):
        assert kwargs["max_retries"] == 0
        return sdk(**kwargs, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle)))

    monkeypatch.setattr(openai, "AsyncOpenAI", offline_sdk)
    monkeypatch.setenv("FYP_G1_MODE", "real")
    monkeypatch.setenv("FYP_G1_PROFILE", PRO_DIAGNOSTIC_PROFILE)
    monkeypatch.setenv("FYP_G1_EVIDENCE_DIR", str(tmp_path))
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "1")
    monkeypatch.setenv("FYP_LLM_API_KEY", "offline-placeholder")
    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    with TestClient(app) as http:
        assert http.post(URL, json=context).json()["error_code"] == "DIAGNOSTIC_CHECKPOINT_MISMATCH"
        receipt = http.post(URL, json=checkpoint)
        assert receipt.status_code == 202
        done = wait(http, receipt.json())
        assert done["termination_status"] == "NO_UPDATE_DECLARED" and done["envelope"] is None
        assert http.post(URL, json=checkpoint).json() == done
        assert http.post(URL, json=checkpoint | {"request_id": "next_checkpoint"}).status_code == 429
    assert len(requests) == 1
    body = requests[0]
    assert body.keys() == {"model", "messages", "max_tokens", "response_format", "stream", "thinking"}
    assert body["model"] == "deepseek-v4-pro" and body["max_tokens"] == 2048 and not body["stream"]
    assert body["thinking"] == {"type": "disabled"} and body["response_format"] == {"type": "json_object"}
    assert json.loads(body["messages"][1]["content"]) == checkpoint
    audit = read_audit(tmp_path / "real")
    assert audit["model_call"]["prompt"] == original["model_call"]["prompt"]
    assert audit["model_call"]["input_size"]["estimated_tokens"] == 38517
    assert audit["budget"]["calls_sent"] == 1 and audit["budget"]["retries"] == 0
    assert "offline-placeholder" not in json.dumps(audit)
    assert not audit["rq2_repair_enabled"] and not audit["layer_b"]["enabled"]
    limits = REAL_PROFILE_LIMITS[PRO_DIAGNOSTIC_PROFILE]
    assert limits.max_cost == ceiling_cost(40000, 2048, app.state.g1_jobs.baseline.client.profile.pricing)


def test_pro_diagnostic_credentials_and_profile_selection(monkeypatch):
    from app.services.single_agent import PRO_DIAGNOSTIC_PROFILE

    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "0")
    monkeypatch.setenv("FYP_LLM_API_KEY", "offline-placeholder")
    assert development_client("real", PRO_DIAGNOSTIC_PROFILE).mode == "REAL_MODEL_CALL_BLOCKED"
    assert development_client("real").profile.profile_id == "deepseek_flash_dev"
    assert development_client("mock", PRO_DIAGNOSTIC_PROFILE).mode == "MOCK_MODEL_CALL"
    monkeypatch.delenv("FYP_LLM_API_KEY")
    monkeypatch.setenv("FYP_LLM_REAL_CALLS", "1")
    assert development_client("real", PRO_DIAGNOSTIC_PROFILE).mode == "REAL_MODEL_CALL_BLOCKED"
    with pytest.raises(ValueError, match="Unknown G1 development profile"):
        development_client("real", "typo")


def test_prompt_v1_2_adds_only_the_shared_delete_rule_and_history_reproduces():
    from app.contracts.baseline import BaselineProposal
    from app.contracts.world import ContentDefinitions
    from app.llm.prompts import SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1, SHARED_PATCH_DELETE_SEMANTICS
    from app.services.patch_semantics import recursive_merge
    from app.services.single_agent import PROMPT, PROMPT_V1_1, PROMPT_V1_2, PROMPT_VERSIONS, compact
    from app.services.validation_rules import HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_CONTENT_FIELDS
    from app.services.validator import REAL_RUNTIME_CAPABILITIES, validate_update

    assert PROMPT is PROMPT_V1_1 and PROMPT_VERSIONS["1.2"] is PROMPT_V1_2 and PROMPT_V1_2.user == PROMPT_V1_1.user
    end = PROMPT_V1_1.system.index(SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1) + len(SHARED_CONTRACT_AND_RUNTIME_SEMANTICS_V1_1)
    assert PROMPT_V1_2.system == PROMPT_V1_1.system[:end] + " " + SHARED_PATCH_DELETE_SEMANTICS + PROMPT_V1_1.system[end:]

    r4 = json.loads((REPO_ROOT / "fyp/results/phase7/imp701/pro-integration-20261204/live/requests/real/"
                     "f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json").read_text(encoding="utf-8"))
    variables = dict(context=compact(r4["world_context"]), schema=compact(BaselineProposal.model_json_schema()),
                     entities=compact(ContentDefinitions.model_json_schema()),
                     mutable=compact(HISTORY_MUTABLE_CONTENT_FIELDS), append_only=compact(HISTORY_APPEND_ONLY_FIELDS))
    assert PROMPT_V1_1.render(**variables)[1] == r4["model_call"]["prompt"]["sha256"]
    rendered = PROMPT_V1_2.render(**variables)[0][0]["content"]
    assert '{"existing_key": "__DELETE__"}' in rendered and '{"__DELETE__": null}' in rendered

    assert recursive_merge({"keep": 1, "drop": 2}, {"drop": "__DELETE__"}) == {"keep": 1}
    assert recursive_merge({"keep": 1}, {"__DELETE__": None}) == {"keep": 1, "__DELETE__": None}
    assert recursive_merge({"field": 1}, {"field": None}) == {"field": None}
    verdict = validate_update(r4["world_context"], copy.deepcopy(r4["b0"]), capability_profile=REAL_RUNTIME_CAPABILITIES)
    assert [(c.conflict_id, c.subtype) for c in verdict.validation_report.conflicts] == [("CONF-001", "CANDIDATE_SCHEMA_INVALID")]


def test_pro_round5_explicit_prompt_v1_2_through_sdk_mock_transport(monkeypatch, tmp_path):
    """Round 5 selects PROMPT v1.2 per session; the default prompt and profile file stay unchanged."""
    import httpx2
    import openai
    from app.api.world_update import lifespan
    from app.contracts.baseline import BaselineProposal
    from app.contracts.world import ContentDefinitions
    from app.llm.config import load_profiles
    from app.services.single_agent import PRO_DIAGNOSTIC_PROFILE, PROMPT, PROMPT_V1_1, PROMPT_V1_2, compact, select_prompt
    from app.services.validation_rules import HISTORY_APPEND_ONLY_FIELDS, HISTORY_MUTABLE_CONTENT_FIELDS

    assert PROMPT is PROMPT_V1_1 and select_prompt() is PROMPT_V1_1 and select_prompt("1.2") is PROMPT_V1_2
    with pytest.raises(ValueError, match="Unknown G1 prompt version"):
        select_prompt("9")
    assert load_profiles(REPO_ROOT / "backend/config/llm_profiles.json")[PRO_DIAGNOSTIC_PROFILE].prompt_version == "1.1"

    r4 = json.loads((REPO_ROOT / "fyp/results/phase7/imp701/pro-integration-20261204/live/requests/real/"
                     "f8146c09e928a277bbd38c8212deb987ef708841c6ff8a8f8094ddef17301f26.json").read_bytes())
    checkpoint = r4["world_context"]
    expected_messages, expected_sha = PROMPT_V1_2.render(
        context=compact(checkpoint), schema=compact(BaselineProposal.model_json_schema()),
        entities=compact(ContentDefinitions.model_json_schema()),
        mutable=compact(HISTORY_MUTABLE_CONTENT_FIELDS), append_only=compact(HISTORY_APPEND_ONLY_FIELDS))
    requests = []

    def handle(request):
        body = json.loads(request.content)
        requests.append(body)
        return httpx2.Response(200, json={
            "id": "offline", "created": 1, "object": "chat.completion", "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content":
                json.dumps(proposal() | {"decision": "no_update"})}}],
        })

    sdk = openai.AsyncOpenAI
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **kw: sdk(**kw, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle))))
    for key, value in {"FYP_G1_MODE": "real", "FYP_G1_PROFILE": PRO_DIAGNOSTIC_PROFILE, "FYP_G1_PROMPT_VERSION": "1.2",
                       "FYP_G1_EVIDENCE_DIR": str(tmp_path), "FYP_LLM_REAL_CALLS": "1", "FYP_LLM_API_KEY": "offline-placeholder"}.items():
        monkeypatch.setenv(key, value)
    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    with TestClient(app) as http:
        done = wait(http, http.post(URL, json=checkpoint).json())
        assert done["termination_status"] == "NO_UPDATE_DECLARED"
        assert http.post(URL, json=checkpoint | {"request_id": "next_checkpoint"}).status_code == 429
    assert len(requests) == 1
    body = requests[0]
    assert body["messages"] == expected_messages
    assert '{"existing_key": "__DELETE__"}' in body["messages"][0]["content"]
    assert body["model"] == "deepseek-v4-pro" and body["max_tokens"] == 2048 and body["thinking"] == {"type": "disabled"}
    audit = read_audit(tmp_path / "real")
    assert audit["model_call"]["prompt"] == {"prompt_id": "single_agent_baseline", "version": "1.2", "sha256": expected_sha}
    assert audit["model_call"]["requested_config"]["prompt_version"] == "1.2"
    assert audit["model_call"]["input_size"]["estimated_tokens"] == 39060
    assert audit["budget"]["calls_sent"] == 1 and audit["budget"]["retries"] == 0
    assert not audit["rq2_repair_enabled"] and not audit["layer_b"]["enabled"]
