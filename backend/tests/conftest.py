from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = BACKEND_ROOT / "tests" / "fixtures"
REPO_ROOT = BACKEND_ROOT.parent
TASK310_DIR = REPO_ROOT / "docs" / "Task_3.10_Unified_Architecture"


def load_fixture(name: str) -> Dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def s1_raw() -> Dict[str, Any]:
    return load_fixture("s1_world_snapshot.json")


@pytest.fixture
def s1(s1_raw):
    from app.contracts import WorldSnapshot

    return WorldSnapshot.model_validate(s1_raw)


def op(
    op_id: str,
    verb: str,
    domain: str,
    target_id: str,
    patch: Optional[Dict[str, Any]] = None,
    agent_id: str = "agent_world_combat",
    task_id: str = "t_1",
) -> Dict[str, Any]:
    return {
        "op_id": op_id,
        "op": verb,
        "domain": domain,
        "target_id": target_id,
        "patch": patch or {},
        "agent_id": agent_id,
        "task_id": task_id,
        "reason": f"test {verb} {target_id}",
    }


def adj(adjustment_id: str, path: str, value: Any, agent_id: str = "agent_quest_event", task_id: str = "t_2") -> Dict[str, Any]:
    return {
        "adjustment_id": adjustment_id,
        "path": path,
        "value": value,
        "agent_id": agent_id,
        "task_id": task_id,
        "reason": f"test adjust {path}",
    }


def bundle_for(s1_raw: Dict[str, Any], operations: List[dict] = (), adjustments: List[dict] = (), **extra) -> Dict[str, Any]:
    b = {
        "bundle_id": "bnd_test",
        "request_id": "req_test",
        "base_world_version": s1_raw["world_version"],
        "base_state_hash": s1_raw["state_hash"],
        "operations": list(operations),
        "runtime_adjustments": list(adjustments),
        "generation_intent": "unit test bundle",
    }
    b.update(extra)
    return b


def region_patch(region_id: str, **overrides) -> Dict[str, Any]:
    p = {
        "id": region_id,
        "name": "Test Region",
        "region_type": "exploration",
        "description": "A region created by a test.",
        "grid_size": {"width": 16, "height": 12},
        "tile_theme": "scribble_dungeon_village",
        "spawn_point": {"x": 1, "y": 1},
        "exits": {},
    }
    p.update(overrides)
    return p


def npc_patch(npc_id: str, home_region_id: str = "reg_hub_oakwatch", **overrides) -> Dict[str, Any]:
    p = {
        "id": npc_id,
        "name": "Test NPC",
        "role": "guard",
        "faction": "oakwatch",
        "archetype_prefab": "npc_guard",
        "personality": "Stern.",
        "home_region_id": home_region_id,
        "default_position": {"x": 2, "y": 2},
    }
    p.update(overrides)
    return p


def exit_to(target_region_id: str) -> Dict[str, Any]:
    return {"target_region_id": target_region_id, "entry_coords": {"x": 0, "y": 0}, "target_spawn": {"x": 1, "y": 1}}


def deep(obj):
    return copy.deepcopy(obj)
