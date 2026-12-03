"""IMP-401: v1.2.1 EngineCapabilities revision, v1.2.0 compatibility and hash invariance."""
from __future__ import annotations

import copy
import json

import pytest
from pydantic import ValidationError

from app.contracts.world import EngineCapabilities, WorldContext, WorldSnapshot
from app.core.hashing import compute_world_state_hash
from app.core.version import CONTRACT_VERSION, HASH_SPEC_VERSION, SUPPORTED_CONTRACT_VERSIONS
from app.services.patch_processor import PatchStatus, process_bundle

from .conftest import BACKEND_ROOT, TASK310_DIR, adj, bundle_for, load_fixture

EMPTY_ALLOWED = ("valid_npc_prefabs", "allowed_condition_predicates", "allowed_effect_ops", "allowed_patch_ops")
STILL_NON_EMPTY = ("valid_tile_themes", "valid_enemy_prefabs", "valid_item_prefabs", "immutable_paths")


@pytest.fixture
def caps():
    return copy.deepcopy(load_fixture("world_context.json")["engine_capabilities"])


def test_versions():
    assert CONTRACT_VERSION == "1.2.1" and SUPPORTED_CONTRACT_VERSIONS == ("1.2.0", "1.2.1") and HASH_SPEC_VERSION == "1.2.0"


@pytest.mark.parametrize("field", EMPTY_ALLOWED)
def test_unimplemented_capability_may_be_empty(caps, field):
    caps[field] = []
    assert getattr(EngineCapabilities.model_validate(caps), field) == []


@pytest.mark.parametrize("field", EMPTY_ALLOWED)
def test_empty_is_not_missing_or_null(caps, field):
    missing = {k: v for k, v in caps.items() if k != field}
    with pytest.raises(ValidationError) as exc:
        EngineCapabilities.model_validate(missing)
    assert [(e["loc"], e["type"]) for e in exc.value.errors()] == [((field,), "missing")]
    caps[field] = None
    with pytest.raises(ValidationError) as exc:
        EngineCapabilities.model_validate(caps)
    assert [(e["loc"], e["type"]) for e in exc.value.errors()] == [((field,), "list_type")]


@pytest.mark.parametrize("field", EMPTY_ALLOWED)
def test_element_type_unchanged(caps, field):
    caps[field] = [{"op": "x"}]
    with pytest.raises(ValidationError) as exc:
        EngineCapabilities.model_validate(caps)
    assert exc.value.errors()[0]["type"] == "string_type"


@pytest.mark.parametrize("field", STILL_NON_EMPTY)
def test_other_capability_lists_still_require_an_entry(caps, field):
    caps[field] = []
    with pytest.raises(ValidationError) as exc:
        EngineCapabilities.model_validate(caps)
    assert [(e["loc"], e["type"]) for e in exc.value.errors()] == [((field,), "too_short")]


def test_v120_documents_still_validate():
    """Policy: v1.2.1 only relaxes v1.2.0, so every valid v1.2.0 document stays valid."""
    ctx = load_fixture("world_context.json")
    assert ctx["contract_version"] == "1.2.0"
    assert WorldContext.model_validate(ctx).contract_version == "1.2.0"
    task310_ctx = TASK310_DIR / "examples" / "end_to_end_success" / "04_world_context.json"
    if task310_ctx.is_file():
        WorldContext.model_validate(json.loads(task310_ctx.read_text(encoding="utf-8")))


def test_new_documents_default_to_v121(s1_raw):
    raw = {k: v for k, v in s1_raw.items() if k not in ("contract_version", "schema_version")}
    snap = WorldSnapshot.model_validate(raw)
    assert snap.contract_version == "1.2.1" and snap.schema_version == "1.2.1"


def test_contract_version_label_does_not_change_the_hash(s1_raw):
    relabelled = copy.deepcopy(s1_raw)
    relabelled["contract_version"] = relabelled["schema_version"] = "1.2.1"
    assert compute_world_state_hash(relabelled) == compute_world_state_hash(s1_raw) == s1_raw["state_hash"]


@pytest.mark.parametrize("world_label,bundle_label", [("1.2.0", "1.2.0"), ("1.2.1", "1.2.1"), ("1.2.0", "1.2.1"), ("1.2.1", "1.2.0")])
def test_patch_processor_accepts_supported_labels(s1_raw, world_label, bundle_label):
    s1_raw["contract_version"] = s1_raw["schema_version"] = world_label
    bundle = bundle_for(s1_raw, [], [adj("adj_1", "world_flags.x", True)], contract_version=bundle_label, schema_version=bundle_label)
    r = process_bundle(s1_raw, bundle)
    assert r.status == PatchStatus.CANDIDATE_STRUCTURALLY_VALID, r.errors
    assert r.base_state_hash == s1_raw["state_hash"]
    assert r.candidate_world.contract_version == world_label


def test_patch_processor_rejects_unsupported_label(s1_raw):
    s1_raw["contract_version"] = "1.3.0"
    r = process_bundle(s1_raw, bundle_for(s1_raw, [], [adj("adj_1", "world_flags.x", True)]))
    assert r.status == PatchStatus.REJECTED_INVALID_INPUT and r.error_codes() == ["CONTRACT_VERSION_UNSUPPORTED"]


def test_original_hash_vectors_stay_v120():
    doc = json.loads((BACKEND_ROOT / "test_vectors" / "canonical_hash_vectors.json").read_text(encoding="utf-8"))
    assert doc["contract_version"] == HASH_SPEC_VERSION == "1.2.0"
    assert len(doc["vectors"]) == 15
