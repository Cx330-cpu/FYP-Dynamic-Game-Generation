"""IMP-602 against the IMP-401 REAL_GODOT_EXPORTED_CONTEXT (read-only)."""
from __future__ import annotations

import copy
import hashlib

from app.core.hashing import verify_world_state_hash
from app.services.raw_json import parse_json_text
from app.services.validator import REAL_RUNTIME_CAPABILITIES, validate_update

from .conftest import bundle_for, npc_patch, op
from .imp602_support import REAL_CONTEXT_PATH, real_context


def test_real_export_parses_strictly_and_hash_verifies():
    text = REAL_CONTEXT_PATH.read_text(encoding="utf-8")
    parsed = parse_json_text(text)
    assert parsed.wrapper_removed is None
    assert verify_world_state_hash(parsed.value["world_snapshot"])


def test_real_no_update_is_valid_with_real_capabilities():
    ctx = real_context()
    r = validate_update(ctx, bundle_for(ctx["world_snapshot"]))
    assert r.capability_profile == REAL_RUNTIME_CAPABILITIES
    assert r.overall_valid is True
    assert r.validation_report.world_state_hash == ctx["world_snapshot"]["state_hash"]


def test_real_unsupported_candidate_is_rejected_and_s1_unchanged():
    ctx = real_context()
    before = hashlib.sha256(REAL_CONTEXT_PATH.read_bytes()).hexdigest()
    snapshot = copy.deepcopy(ctx)
    r = validate_update(ctx, bundle_for(ctx["world_snapshot"], [
        op("op1", "create", "npcs", "npc_x", npc_patch("npc_x", home_region_id="reg_level1_fireorb", archetype_prefab="npc_any"))]))
    assert r.overall_valid is False
    subs = {c.subtype for c in r.validation_report.conflicts}
    assert {"ENGINE_PATCH_OP_UNSUPPORTED", "ENGINE_NPC_PREFAB_UNSUPPORTED"} <= subs
    assert ctx == snapshot
    assert hashlib.sha256(REAL_CONTEXT_PATH.read_bytes()).hexdigest() == before


def test_real_s1_has_no_deterministic_findings():
    from app.contracts import EngineCapabilities
    from app.services.validation_rules import check_candidate_capabilities, check_references

    ctx = real_context()
    s1 = ctx["world_snapshot"]
    assert check_references(s1) == []
    assert check_candidate_capabilities(s1, EngineCapabilities.model_validate(ctx["engine_capabilities"])) == []
