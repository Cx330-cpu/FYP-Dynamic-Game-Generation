"""IMP-501 POST /v1/validate: deterministic Shared Validator envelope, no LLM."""
from __future__ import annotations

import copy

from fastapi.testclient import TestClient

from app.core.hashing import compute_world_state_hash
from app.main import app
from app.services.validator import REAL_RUNTIME_CAPABILITIES, validate_update

from .conftest import bundle_for, npc_patch, op
from .imp602_support import fixture_context, real_context

client = TestClient(app)
PROVENANCE = {"label": "MANUAL_TEST_BUNDLE", "source": "backend/tests", "llm_called": False}


def _post(body):
    return client.post("/v1/validate", json=body)


def test_validate_rejects_bad_requests():
    assert _post({}).status_code == 400
    assert _post({"world_context": {}, "bundle": {}, "provenance": {"label": "LLM"}}).json()["error"] == "INVALID_PROVENANCE"
    assert _post({"world_context": {}, "bundle": {}, "extra": 1, "provenance": PROVENANCE}).json()["error"] == "UNKNOWN_REQUEST_FIELD"
    big = {"world_context": {"x": "y" * 5_000_000}, "bundle": {}, "provenance": PROVENANCE}
    assert _post(big).status_code == 413


def test_validate_valid_bundle_returns_bound_envelope():
    ctx = fixture_context()
    bundle = bundle_for(ctx["world_snapshot"], [op("o", "create", "npcs", "npc_x",
                                                  npc_patch("npc_x", archetype_prefab="npc_guard_sprite"))])
    r = _post({"world_context": ctx, "bundle": bundle, "provenance": PROVENANCE})
    assert r.status_code == 200
    env = r.json()
    assert env["endpoint"] == "/v1/validate"
    assert env["validation_mode"] == "DETERMINISTIC_SHARED_VALIDATOR_NO_LLM"
    assert env["semantic_validation"].startswith("NOT_EXECUTED")
    assert env["overall_valid"] is True
    assert env["status"] == "CANDIDATE_STRUCTURALLY_VALID"
    assert env["base_world_version"] == ctx["world_snapshot"]["world_version"]
    assert env["base_state_hash"] == ctx["world_snapshot"]["state_hash"]
    assert env["bundle_sha256"].startswith("sha256:") and len(env["bundle_sha256"]) == 71
    assert env["capabilities_sha256"].startswith("sha256:")
    assert env["candidate_world"] is not None
    assert env["candidate_state_hash"] == env["candidate_world"]["state_hash"]
    assert compute_world_state_hash(env["candidate_world"]) == env["candidate_state_hash"]
    assert env["provenance"] == PROVENANCE
    assert env["bundle"]["bundle_id"] == bundle["bundle_id"]
    assert "npc_x" in env["candidate_world"]["content_definitions"]["npcs"] or "npc_gen_" in str(env["temp_id_map"])


def test_validate_invalid_bundle_keeps_bindings_and_report():
    ctx = fixture_context()
    bundle = bundle_for(ctx["world_snapshot"], [op("o", "create", "npcs", "npc_x",
                                                  npc_patch("npc_x", archetype_prefab="npc_dragon"))])
    r = _post({"world_context": ctx, "bundle": bundle, "provenance": PROVENANCE})
    assert r.status_code == 200
    env = r.json()
    assert env["overall_valid"] is False
    assert env["validation_report"]["overall_valid"] is False
    assert env["bundle_sha256"].startswith("sha256:")
    assert any(c["subtype"] for c in env["validation_report"]["conflicts"])


def test_validate_matches_in_process_shared_validator():
    ctx = real_context()
    bundle = bundle_for(ctx["world_snapshot"], [])
    http = _post({"world_context": ctx, "bundle": bundle, "provenance": PROVENANCE}).json()
    direct = validate_update(ctx, bundle, capability_profile=REAL_RUNTIME_CAPABILITIES)
    assert http["overall_valid"] == direct.overall_valid
    assert http["status"] == (direct.patch_status or direct.failure_class)
    if direct.candidate_world is not None:
        assert http["candidate_state_hash"] == direct.patch_result.candidate_state_hash


def test_validate_adversarial_label_accepted():
    ctx = fixture_context()
    bundle = bundle_for(ctx["world_snapshot"], [op("o", "noop", "regions", "reg_hub_oakwatch", {})])
    r = _post({"world_context": ctx, "bundle": bundle,
               "provenance": {"label": "SYNTHETIC_ADVERSARIAL_BUNDLE", "source": "test", "llm_called": False}})
    assert r.status_code == 200
    assert r.json()["provenance"]["label"] == "SYNTHETIC_ADVERSARIAL_BUNDLE"
