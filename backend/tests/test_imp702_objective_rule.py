"""IMP-702 Objective Integrity Rule (RD-015, U-25): OBJECTIVE_ITEM_DEFINITION_IMMUTABLE."""
import copy
import json

import pytest

from app.core.version import CONTRACT_VERSION
from app.services.validation_rules import objective_item_ids
from app.services.validator import ValidationConfig, validate_update
from .conftest import REPO_ROOT

RULE = "OBJECTIVE_ITEM_DEFINITION_IMMUTABLE"
ORBS = ["item_orb_earth", "item_orb_fire", "item_orb_water", "item_orb_wind"]
R5_AUDIT = REPO_ROOT / ("fyp/results/phase7/imp701/pro-v1_2-round5-20261204/live/requests/real/"
                        "64d81ac730073592af9a2c41fc84fd0d766cb0087ad75a5caa866ce5cc75f7f7.json")
B1_AUDITS = REPO_ROOT / "fyp/results/phase7/imp702/human-control-full-adventure/backend-audit/replay"


def legacy_context():
    return json.loads(R5_AUDIT.read_bytes())["world_context"]


def goal_context():
    """Goal-world S1 after the opening (B1, world_version 2): the orbs exist, none is held or referenced."""
    for path in sorted(B1_AUDITS.glob("*.json")):
        context = json.loads(path.read_bytes())["world_context"]
        if context["world_snapshot"]["world_version"] == 2:
            return context
    raise AssertionError("B1 opening audit missing")


CONTEXTS = {"legacy_r5_s1": legacy_context, "goal_b1_s1": goal_context}


def op(domain, target, kind, patch):
    return {"op_id": "o1", "domain": domain, "target_id": target, "op": kind, "patch": patch,
            "agent_id": "single_agent_baseline", "task_id": "g1", "reason": "objective rule test"}


def run(context, operations=(), adjustments=(), config=None):
    snap = context["world_snapshot"]
    bundle = {"contract_version": CONTRACT_VERSION, "schema_version": CONTRACT_VERSION, "bundle_id": "b_imp702_rule",
              "request_id": context["request_id"], "base_world_version": snap["world_version"],
              "base_state_hash": snap["state_hash"], "generation_intent": "objective rule test",
              "operations": list(operations), "runtime_adjustments": list(adjustments)}
    kwargs = {"config": config} if config is not None else {}
    return validate_update(copy.deepcopy(context), bundle, **kwargs)


def subtypes(result):
    return {c.subtype for c in result.validation_report.conflicts if c.severity.value == "BLOCKING"}


EDITS = {
    "rename": [op("items", "item_orb_fire", "update", {"name": "普通石头"})],
    "description": [op("items", "item_orb_fire", "update", {"description": "改写的说明"})],
    "value_gold": [op("items", "item_orb_wind", "update", {"value_gold": 99})],
    "stackable": [op("items", "item_orb_fire", "update", {"stackable": True})],
    "deactivate": [op("items", "item_orb_fire", "deactivate", {})],
    "remove": [op("items", "item_orb_water", "remove", {})],
}


@pytest.mark.parametrize("world", sorted(CONTEXTS))
def test_both_environments_identify_the_four_orbs(world):
    assert objective_item_ids(CONTEXTS[world]()["world_snapshot"]) == ORBS


@pytest.mark.parametrize("world", sorted(CONTEXTS))
@pytest.mark.parametrize("edit", sorted(EDITS))
def test_any_change_to_an_existing_orb_definition_is_blocked(world, edit):
    result = run(CONTEXTS[world](), EDITS[edit])
    assert not result.overall_valid
    assert RULE in subtypes(result)
    conflict = next(c for c in result.validation_report.conflicts if c.subtype == RULE)
    assert conflict.category.value == "WORLD_STATE"


@pytest.mark.parametrize("world", sorted(CONTEXTS))
def test_forged_inventory_and_victory_writes_stay_blocked_by_the_earlier_rules(world):
    adj = {"agent_id": "single_agent_baseline", "task_id": "g1", "reason": "t"}
    inv = run(CONTEXTS[world](), adjustments=[dict(adj, adjustment_id="a1", path="player_state.inventory.item_orb_fire", value=1)])
    flag = run(CONTEXTS[world](), adjustments=[dict(adj, adjustment_id="a1", path="world_flags.__goal__victory", value="x")])
    assert not inv.overall_valid and not flag.overall_valid
    assert RULE not in subtypes(inv) | subtypes(flag)


def test_a_new_impersonating_item_is_not_covered_by_the_rule():
    fake = op("items", "item_gen_fake_orb", "create", {"name": "火之宝珠", "item_type": "relic", "archetype_prefab": "orb",
                                                       "status": "active", "description": "看起来像宝珠", "value_gold": 0,
                                                       "stackable": False, "effects": []})
    result = run(goal_context(), [fake])
    assert RULE not in subtypes(result)
    assert result.overall_valid


def test_unrelated_item_edits_are_unaffected():
    context = legacy_context()
    other = next(i for i, d in context["world_snapshot"]["content_definitions"]["items"].items()
                 if i not in ORBS and d.get("status", "active") == "active" and i.startswith("item_gen_"))
    result = run(context, [op("items", other, "update", {"description": "新的描述"})])
    assert RULE not in subtypes(result)


def test_disabling_the_rule_reproduces_the_archived_rule_set_and_verdict():
    archived = json.loads(R5_AUDIT.read_bytes())["validation"]["config_fingerprint"]
    assert ValidationConfig(objective_item_integrity=False).fingerprint() == archived
    assert ValidationConfig().fingerprint() != archived
    old = run(legacy_context(), EDITS["rename"], config=ValidationConfig(objective_item_integrity=False))
    assert old.overall_valid and RULE not in subtypes(old)
