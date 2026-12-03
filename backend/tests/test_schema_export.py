"""Schema export verification (AT-CON-001): count, dialect validity, model parity, re-export stability, sample validation."""
from __future__ import annotations

import json

import pytest
from jsonschema import Draft202012Validator

from app.contracts import CONTRACT_REGISTRY
from app.contracts.schema_export import DEFAULT_SCHEMA_DIR, build_schema, check_schemas, export_all_schemas
from app.core.version import CONTRACT_VERSION, SCHEMA_DIALECT

from .conftest import TASK310_DIR, load_fixture


def _committed():
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DEFAULT_SCHEMA_DIR.glob("*.schema.json"))}


def test_exactly_22_committed_schemas():
    committed = _committed()
    assert len(committed) == 22
    assert set(committed) == {f"{n}.schema.json" for n in CONTRACT_REGISTRY}


@pytest.mark.parametrize("name", sorted(CONTRACT_REGISTRY))
def test_schema_is_valid_draft_2020_12_and_matches_live_model(name):
    on_disk = json.loads((DEFAULT_SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    assert on_disk["$schema"] == SCHEMA_DIALECT
    assert on_disk["x-contract-version"] == CONTRACT_VERSION
    assert on_disk["$id"].endswith(f"/v{CONTRACT_VERSION}/{name}.schema.json")
    Draft202012Validator.check_schema(on_disk)
    assert on_disk == build_schema(name)


def test_committed_schemas_have_no_drift():
    assert check_schemas() == []


def test_reexport_is_byte_identical(tmp_path):
    export_all_schemas(tmp_path)
    export_all_schemas(tmp_path)
    for path in tmp_path.glob("*.schema.json"):
        assert path.read_bytes() == (DEFAULT_SCHEMA_DIR / path.name).read_bytes()
    assert check_schemas(tmp_path) == []


def test_check_detects_structural_drift_and_missing_files(tmp_path):
    export_all_schemas(tmp_path)
    p = tmp_path / "WorldSnapshot.schema.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["required"] = []
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (tmp_path / "TaskPlan.schema.json").unlink()
    problems = check_schemas(tmp_path)
    assert "structural drift: WorldSnapshot.schema.json" in problems
    assert "missing: TaskPlan.schema.json" in problems


@pytest.mark.skipif(not (TASK310_DIR / "contracts" / "schemas").is_dir(), reason="Task 3.10 reference schemas not present")
def test_production_schemas_structurally_equal_task310_reference():
    ref_dir = TASK310_DIR / "contracts" / "schemas"
    diffs = []
    for name, schema in _committed().items():
        ref = json.loads((ref_dir / name).read_text(encoding="utf-8"))
        if ref != schema:
            diffs.append(name)
    assert diffs == [], f"structural differences vs v1.2.0 reference: {diffs}"


@pytest.mark.parametrize(
    "fixture,name",
    [
        ("s1_world_snapshot.json", "WorldSnapshot"),
        ("expected_candidate_world.json", "WorldSnapshot"),
        ("world_context.json", "WorldContext"),
        ("player_observation.json", "PlayerObservation"),
        ("repaired_content_update_bundle.json", "ContentUpdateBundle"),
    ],
)
def test_fixtures_validate_against_exported_json_schema(fixture, name):
    validator = Draft202012Validator(json.loads((DEFAULT_SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8")))
    data = load_fixture(fixture)
    assert list(validator.iter_errors(data)) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(unknown_property=True),
        lambda d: d.pop("runtime_state"),
        lambda d: d.update(state_stage="S9_UNKNOWN"),
        lambda d: d["content_definitions"]["regions"]["reg_hub_oakwatch"]["grid_size"].update(width=-123),
    ],
    ids=["unknown_field", "missing_required", "bad_enum", "width_out_of_range"],
)
def test_json_schema_rejects_invalid_world(mutate):
    validator = Draft202012Validator(json.loads((DEFAULT_SCHEMA_DIR / "WorldSnapshot.schema.json").read_text(encoding="utf-8")))
    data = load_fixture("s1_world_snapshot.json")
    mutate(data)
    assert list(validator.iter_errors(data)) != []
