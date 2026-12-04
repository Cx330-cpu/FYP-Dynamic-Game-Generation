"""IMP-602 SharedValidator: raw input, input contracts, base snapshot, PatchProcessor integration."""
from __future__ import annotations

import copy
import json

import pytest

from app.contracts import ValidationReport
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, StageStatus, validate_update

from .conftest import adj, bundle_for, npc_patch, op, region_patch
from .imp602_support import fixture_context


@pytest.fixture
def ctx():
    return fixture_context()


def run(ctx, bundle, **kw):
    kw.setdefault("capability_profile", SYNTHETIC_TEST_CAPABILITIES)
    return validate_update(ctx, bundle, **kw)


def subtypes(r):
    return [c.subtype for c in r.validation_report.conflicts]


def stage(r, name):
    return r.stage(name).status


def test_legal_no_update(ctx):
    r = run(ctx, bundle_for(ctx["world_snapshot"]))
    assert r.overall_valid is True
    assert r.patch_status == "NO_UPDATE_DECLARED"
    assert stage(r, "referential_integrity") == StageStatus.NOT_APPLICABLE
    assert any("does not prove that the update intent is satisfied" in w for w in r.warnings)


def test_legal_cross_domain_candidate(ctx):
    s1 = ctx["world_snapshot"]
    b = bundle_for(s1, [
        op("op_r", "create", "regions", "reg_watchtower", region_patch("reg_watchtower", tile_theme="scribble_dungeon_forest")),
        op("op_n", "create", "npcs", "npc_lookout", npc_patch("npc_lookout", home_region_id="reg_watchtower", archetype_prefab="npc_guard_sprite")),
    ])
    r = run(ctx, b)
    assert r.overall_valid is True, subtypes(r)
    assert r.candidate_world is not None
    ValidationReport.model_validate(r.validation_report.model_dump(mode="json"))


@pytest.mark.parametrize("mutate,expected,path", [
    (lambda b: b.update(extra_field=1), "INVALID_CONTENT_UPDATE_BUNDLE", "extra_field"),
    (lambda b: b.pop("generation_intent"), "INVALID_CONTENT_UPDATE_BUNDLE", "generation_intent"),
    (lambda b: b.update(base_world_version="2"), "INPUT_NORMALIZATION_CHANGED", "bundle.base_world_version"),
    (lambda b: b.update(bundle_id="  padded  "), "INPUT_NORMALIZATION_CHANGED", "bundle.bundle_id"),
    (lambda b: b["operations"].append(op("o", "modify", "npcs", "npc_x", {"a": 1})), "INVALID_CONTENT_UPDATE_BUNDLE", "operations.0.op"),
    (lambda b: b["operations"].append(op("o", "update", "items", "item_iron_blade", {"value_gold": 2 ** 63})),
     "UNSUPPORTED_EXCHANGE_VALUE", "bundle.operations[0].patch.value_gold"),
    # MI-009 / AT-PAT-002: provenance is mandatory on every operation and runtime adjustment
    (lambda b: b["operations"].append({k: v for k, v in op("o", "update", "items", "item_iron_blade", {"value_gold": 2}).items() if k != "agent_id"}),
     "INVALID_CONTENT_UPDATE_BUNDLE", "operations.0.agent_id"),
    (lambda b: b["operations"].append({**op("o", "update", "items", "item_iron_blade", {"value_gold": 2}), "task_id": ""}),
     "INVALID_CONTENT_UPDATE_BUNDLE", "operations.0.task_id"),
    (lambda b: b["runtime_adjustments"].append({**adj("a1", "world_flags.brand_new", True), "task_id": ""}),
     "INVALID_CONTENT_UPDATE_BUNDLE", "runtime_adjustments.0.task_id"),
])
def test_bundle_input_errors_are_located(ctx, mutate, expected, path):
    b = bundle_for(ctx["world_snapshot"])
    mutate(b)
    r = run(ctx, b)
    assert r.overall_valid is False and r.failure_class == "INPUT_ERROR"
    assert expected in subtypes(r)
    assert path in [t.field_path for t in r.conflict_traces]
    assert stage(r, "input_contract") == StageStatus.FAILED
    for later in ("patch_processing", "referential_integrity", "functional_validation"):
        assert stage(r, later) == StageStatus.NOT_EXECUTED


def test_world_context_errors_are_input_errors(ctx):
    bad = copy.deepcopy(ctx)
    bad["unexpected"] = True
    r = run(bad, bundle_for(ctx["world_snapshot"]))
    assert r.failure_class == "INPUT_ERROR" and r.validation_report is None
    assert r.input_errors[0]["code"] == "INVALID_WORLD_CONTEXT"


def test_raw_text_inputs_use_strict_json_boundary(ctx):
    r = run(ctx, '{"bundle_id": "a", "bundle_id": "b"}')
    assert r.input_errors[0]["code"] == "DUPLICATE_KEY"
    r = run('{"a": NaN}', bundle_for(ctx["world_snapshot"]))
    assert r.input_errors[0]["code"] == "NON_FINITE_NUMBER"
    r = run(json.dumps(ctx), json.dumps(bundle_for(ctx["world_snapshot"])))
    assert r.overall_valid is True


def test_s1_hash_tampering_detected(ctx):
    bad = copy.deepcopy(ctx)
    bad["world_snapshot"]["runtime_state"]["player_state"]["gold"] = 999
    r = run(bad, bundle_for(ctx["world_snapshot"]))
    assert stage(r, "base_snapshot") == StageStatus.FAILED
    assert r.input_errors[0]["code"] == "S1_HASH_INVALID"


def test_stale_bundle_rejected(ctx):
    b = bundle_for(ctx["world_snapshot"], base_world_version=1)
    r = run(ctx, b)
    assert "STALE_WORLD_VERSION" in subtypes(r) and stage(r, "base_snapshot") == StageStatus.FAILED


def test_invalid_region_width_keeps_diagnostic_candidate(ctx):
    s1 = ctx["world_snapshot"]
    b = bundle_for(s1, [op("o", "create", "regions", "reg_new", region_patch("reg_new", grid_size={"width": 0, "height": 5}))])
    r = run(ctx, b)
    assert r.patch_status == "REJECTED_CANDIDATE_INVALID"
    assert "CANDIDATE_SCHEMA_INVALID" in subtypes(r)
    assert "content_definitions.regions.reg_new.grid_size.width" in [t.field_path for t in r.conflict_traces]
    assert r.candidate_world is None
    assert r.diagnostic_candidate["content_definitions"]["regions"]["reg_new"]["grid_size"]["width"] == 0
    assert r.validation_report.conflicts[0].involved_operations == ["o"]


def test_candidate_normalization_change_rejected(ctx):
    b = bundle_for(ctx["world_snapshot"], [op("o", "update", "regions", "reg_hub_oakwatch", {"name": "  Spaced  "})])
    r = run(ctx, b)
    assert "CANDIDATE_NORMALIZATION_CHANGED" in subtypes(r)


def test_inputs_are_never_mutated(ctx):
    s1 = ctx["world_snapshot"]
    b = bundle_for(s1, [op("o", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_unknown_sprite"))])
    ctx_before, b_before = copy.deepcopy(ctx), copy.deepcopy(b)
    r = run(ctx, b)
    assert r.overall_valid is False
    assert ctx == ctx_before and b == b_before


def test_contract_models_input_is_flagged_as_raw_unavailable(ctx):
    from app.contracts import ContentUpdateBundle, WorldContext

    r = run(WorldContext.model_validate(ctx), ContentUpdateBundle.model_validate(bundle_for(ctx["world_snapshot"])))
    assert r.overall_valid is True
    assert any("RAW_INPUT_UNAVAILABLE" in w for w in r.warnings)
