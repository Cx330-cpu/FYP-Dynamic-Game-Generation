"""IMP-602 ValidationReport / ConflictRecord production output."""
from __future__ import annotations

import copy

from app.contracts import ValidationReport
from app.services.functional_validation import FunctionalBudget, FunctionalConfig
from app.services.validator import SYNTHETIC_TEST_CAPABILITIES, StageStatus, ValidationConfig, validate_update

from .conftest import adj, bundle_for, npc_patch, op, region_patch
from .imp602_support import fixture_context


def run(ctx, bundle, **kw):
    kw.setdefault("capability_profile", SYNTHETIC_TEST_CAPABILITIES)
    return validate_update(ctx, bundle, **kw)


def two_independent_errors(s1):
    return bundle_for(s1, [
        op("o1", "create", "npcs", "npc_a", npc_patch("npc_a", archetype_prefab="npc_unknown_sprite")),
        op("o2", "create", "npcs", "npc_b", npc_patch("npc_b", archetype_prefab="npc_guard_sprite", home_region_id="reg_missing")),
    ])


def test_normal_report_is_contract_valid():
    ctx = fixture_context()
    r = run(ctx, bundle_for(ctx["world_snapshot"]))
    rep = r.validation_report
    ValidationReport.model_validate(rep.model_dump(mode="json"))
    assert rep.overall_valid and rep.deterministic_valid and rep.conflicts == []
    assert rep.world_state_hash == ctx["world_snapshot"]["state_hash"]
    assert rep.semantic_status == "SKIPPED"
    assert {c.check_name for c in rep.checks_executed} >= {"input_contract", "base_snapshot", "patch_processing"}


def test_conflict_report_with_paths_and_provenance():
    ctx = fixture_context()
    r = run(ctx, two_independent_errors(ctx["world_snapshot"]))
    rep = r.validation_report
    by_sub = {c.subtype: c for c in rep.conflicts}
    assert by_sub["ENGINE_NPC_PREFAB_UNSUPPORTED"].involved_operations == ["o1"]
    assert by_sub["DANGLING_REFERENCE"].involved_operations == ["o2"]
    assert by_sub["DANGLING_REFERENCE"].related_tasks == ["t_1"]
    assert "[field_path=content_definitions.npcs.npc_b.home_region_id]" in by_sub["DANGLING_REFERENCE"].evidence
    assert all(c.detection_mode.value == "REAL_DETERMINISTIC" for c in rep.conflicts)
    assert [c.conflict_id for c in rep.conflicts] == [f"CONF-{i:03d}" for i in range(1, len(rep.conflicts) + 1)]


def test_conflict_identity_is_stable_across_runs_and_op_order():
    ctx = fixture_context()
    b = two_independent_errors(ctx["world_snapshot"])
    a = run(ctx, b)
    b2 = copy.deepcopy(b)
    b2["operations"].reverse()
    c = run(ctx, b2)
    assert [(t.location_key, t.fingerprint) for t in a.conflict_traces] == [(t.location_key, t.fingerprint) for t in c.conflict_traces]
    assert a.validation_report.model_dump() == run(ctx, b).validation_report.model_dump()


def test_location_key_ignores_operation_attribution():
    ctx = fixture_context()
    s1 = ctx["world_snapshot"]
    a = run(ctx, bundle_for(s1, [op("oX", "create", "npcs", "npc_a", npc_patch("npc_a", archetype_prefab="npc_unknown_sprite"))]))
    b = run(ctx, bundle_for(s1, [op("oY", "create", "npcs", "npc_a", npc_patch("npc_a", archetype_prefab="npc_unknown_sprite"))]))
    assert a.conflict_traces[0].location_key == b.conflict_traces[0].location_key
    assert a.conflict_traces[0].fingerprint != b.conflict_traces[0].fingerprint


def test_same_root_cause_is_not_double_counted_but_evidence_kept():
    ctx = fixture_context()
    s1 = ctx["world_snapshot"]
    r = run(ctx, bundle_for(s1, [op("o2", "create", "regions", "reg_new", region_patch("reg_new")), op("o3", "remove", "regions", "reg_new")]))
    wc = [c for c in r.validation_report.conflicts if c.subtype == "WRITE_CONFLICT"]
    assert len(wc) == 1
    trace = r.trace_for(wc[0].conflict_id)
    assert len(trace.details["merged_diagnostics"]) > 1


def test_failed_candidate_evidence_preserved_and_later_stages_not_executed():
    ctx = fixture_context()
    s1 = ctx["world_snapshot"]
    r = run(ctx, bundle_for(s1, [op("o", "create", "regions", "reg_new", region_patch("reg_new", grid_size={"width": 0, "height": 1}))]))
    rep = r.validation_report
    assert r.diagnostic_candidate is not None and r.candidate_world is None
    names = {c.check_name for c in rep.checks_executed}
    assert "referential_integrity" not in names  # NOT_EXECUTED is never listed as a passed check
    assert any(w.startswith("STAGE_NOT_EXECUTED:referential_integrity") for w in rep.warnings)
    assert r.stage("functional_validation").status == StageStatus.NOT_EXECUTED
    assert rep.overall_valid is False and rep.deterministic_valid is False


def test_uncertain_functional_result_is_not_a_pass():
    ctx = fixture_context()
    s1 = ctx["world_snapshot"]
    b = bundle_for(s1, adjustments=[adj("a1", "world_flags.brand_new", True)])
    tiny = ValidationConfig(functional=FunctionalConfig(budget=FunctionalBudget(max_states=1)))
    r = run(ctx, b, config=tiny)
    rep = r.validation_report
    assert rep.functional_status == "UNKNOWN_INCONCLUSIVE"
    assert rep.overall_valid is False and rep.deterministic_valid is True
    check = next(c for c in rep.checks_executed if c.check_name == "functional_validation")
    assert check.inconclusive is True and check.passed is False
    lenient = run(ctx, b, config=ValidationConfig(functional=tiny.functional, unknown_policy="accept_with_warning"))
    assert lenient.validation_report.overall_valid is True
    assert lenient.validation_report.functional_status == "UNKNOWN_INCONCLUSIVE"


def test_functional_disabled_is_not_executed_not_passed():
    ctx = fixture_context()
    b = bundle_for(ctx["world_snapshot"], adjustments=[adj("a1", "world_flags.brand_new", True)])
    r = run(ctx, b, config=ValidationConfig(run_functional=False))
    assert r.validation_report.functional_status == "SKIPPED"
    assert r.validation_report.overall_valid is False  # a required deterministic stage did not run


def test_semantic_unavailable_is_reported_not_passed():
    ctx = fixture_context()
    r = run(ctx, bundle_for(ctx["world_snapshot"], adjustments=[adj("a1", "world_flags.brand_new", True)]))
    assert r.validation_report.semantic_status == "SKIPPED"
    assert r.stage("semantic_validation").status == StageStatus.NOT_EXECUTED
    assert "semantic_validation" not in {c.check_name for c in r.validation_report.checks_executed}


def test_pre_existing_s1_problems_are_info_not_blocking():
    ctx = fixture_context()
    r = run(ctx, bundle_for(ctx["world_snapshot"], adjustments=[adj("a1", "world_flags.brand_new", True)]))
    infos = [c for c in r.validation_report.conflicts if c.severity.value == "INFO"]
    assert infos and all("PRE_EXISTING_IN_S1" in (c.epistemic_note or "") for c in infos)
    assert r.validation_report.overall_valid is True
    assert any(w.startswith("FUNCTIONAL_BASELINE_") for w in r.warnings)


def test_read_write_overlaps_reported_once():
    ctx = fixture_context()
    s1 = ctx["world_snapshot"]
    b = bundle_for(s1, [
        op("o1", "create", "regions", "reg_new", region_patch("reg_new")),
        op("o2", "create", "npcs", "npc_x", npc_patch("npc_x", archetype_prefab="npc_guard_sprite", home_region_id="reg_new")),
    ])
    rep = run(ctx, b).validation_report
    pairs = [(o.entity_id, o.reader_operation, o.writer_operation, o.field_path) for o in rep.read_write_overlaps]
    assert len(pairs) == len(set(pairs)) and any(p[1] == "o2" and p[2] == "o1" for p in pairs)
