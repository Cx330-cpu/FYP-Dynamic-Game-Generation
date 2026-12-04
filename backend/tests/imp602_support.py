"""
IMP-602 test support: SYNTHETIC_VALIDATION_FIXTURE builders.

Worlds built here are synthetic test worlds, not Godot exports. Functional-search worlds are
plain v1.2.1-shaped WorldSnapshot dicts (only the fields the search reads are filled), so
they are exercised through `validate_functional` directly. Full contract-valid scenarios are
built from the IMP-601 fixture context with ContentUpdateBundles instead.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from app.core.hashing import compute_world_state_hash

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
REAL_CONTEXT_PATH = REPO_ROOT / "fyp" / "results" / "phase4" / "imp401" / "actual_world_context.json"
FIXTURE_CONTEXT_PATH = BACKEND_ROOT / "tests" / "fixtures" / "world_context.json"
SYNTHETIC_LABEL = "SYNTHETIC_VALIDATION_FIXTURE"


def real_context() -> Dict[str, Any]:
    return json.loads(REAL_CONTEXT_PATH.read_text(encoding="utf-8"))


def fixture_context() -> Dict[str, Any]:
    return json.loads(FIXTURE_CONTEXT_PATH.read_text(encoding="utf-8"))


def rehash(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Recompute S1 state_hash after a deliberate synthetic edit of a test context."""
    ctx["world_snapshot"]["state_hash"] = compute_world_state_hash(ctx["world_snapshot"])
    return ctx


# --------------------------------------------------------------------------- functional worlds
def cond(predicate: str, **kw: Any) -> Dict[str, Any]:
    return {"predicate": predicate, **kw}


def has_item(item: str, qty: int = 1) -> Dict[str, Any]:
    return cond("has_item", item_id=item, quantity=qty)


def in_region(region: str) -> Dict[str, Any]:
    return cond("in_region", region_id=region)


def flag_is(key: str, value: Any) -> Dict[str, Any]:
    return cond("flag_equals", key=key, value=value)


def gold_gte(amount: int) -> Dict[str, Any]:
    return cond("player_gold_gte", amount=amount)


def eff(op: str, **kw: Any) -> Dict[str, Any]:
    return {"op": op, **kw}


def exit_(target: str, locked: bool = False, lock_item: Optional[str] = None, unlock: Optional[dict] = None) -> Dict[str, Any]:
    return {"target_region_id": target, "entry_coords": {"x": 0, "y": 0}, "target_spawn": {"x": 1, "y": 1},
            "locked": locked, "lock_item_id": lock_item, "unlock_condition": unlock}


class World:
    """Tiny builder for synthetic functional-search worlds."""

    def __init__(self, start: str = "r_hub") -> None:
        self.defs: Dict[str, Dict[str, Any]] = {k: {} for k in ("regions", "npcs", "items", "dialogues", "quests", "encounters", "world_events")}
        self.player = {"current_region_id": start, "position": {"x": 1, "y": 1}, "hp": 10, "max_hp": 10, "gold": 0,
                       "equipped_weapon_id": None, "inventory": {}}
        self.flags: Dict[str, Any] = {}
        self.npc_rt: Dict[str, Any] = {}
        self.quest_rt: Dict[str, Any] = {}
        self.enc_rt: Dict[str, Any] = {}
        self.region(start)

    def region(self, rid: str, **exits: Dict[str, Any]) -> "World":
        self.defs["regions"][rid] = {"id": rid, "status": "active", "exits": dict(exits)}
        return self

    def link(self, src: str, xid: str, ex: Dict[str, Any]) -> "World":
        self.defs["regions"][src]["exits"][xid] = ex
        return self

    def item(self, iid: str, effects: Iterable[dict] = ()) -> "World":
        self.defs["items"][iid] = {"id": iid, "status": "active", "effects": list(effects)}
        return self

    def npc(self, nid: str, region: str, dialogue: Optional[str] = None, stock: Iterable[str] = (), alive: bool = True) -> "World":
        self.defs["npcs"][nid] = {"id": nid, "status": "active", "home_region_id": region, "active_dialogue_id": dialogue,
                                  "inventory_stock": list(stock)}
        self.npc_rt[nid] = {"region_id": region, "alive": alive, "affinity_to_player": 0}
        return self

    def dialogue(self, did: str, npc: str, choices: List[dict], entry: str = "n0") -> "World":
        self.defs["dialogues"][did] = {"id": did, "speaker_npc_id": npc, "status": "active", "entry_node": entry,
                                       "nodes": {entry: {"text": "t", "choices": choices}}}
        return self

    def encounter(self, eid: str, region: str, loot: Iterable[str] = ()) -> "World":
        self.defs["encounters"][eid] = {"id": eid, "region_id": region, "status": "active", "loot_table": list(loot)}
        self.enc_rt[eid] = {"defeated": False, "engaged": False}
        return self

    def quest(self, qid: str, giver: str, objectives: Dict[str, dict], optional: bool = False, prereq: Iterable[str] = (),
              failure: Optional[dict] = None, rewards: Optional[dict] = None, state: Optional[str] = None) -> "World":
        self.defs["quests"][qid] = {
            "id": qid, "giver_npc_id": giver, "status": "active", "optional": optional,
            "objectives": {o: {"description": o, "completion_condition": c, "optional": False} for o, c in objectives.items()},
            "rewards": rewards or {"gold": 0, "items": []}, "prerequisite_quest_ids": list(prereq), "failure_condition": failure,
        }
        if state:
            self.quest_rt[qid] = {"state": state, "completed_objectives": []}
        return self

    def build(self) -> Dict[str, Any]:
        return copy.deepcopy({
            "world_version": 1, "state_hash": "sha256:" + "0" * 64,
            "content_definitions": self.defs,
            "runtime_state": {"player_state": self.player, "world_flags": self.flags, "npc_runtime": self.npc_rt,
                              "quest_runtime": self.quest_rt, "encounter_runtime": self.enc_rt, "faction_affinity": {}},
            "world_history": {"compressed_summary": "", "recent_events": [], "immutable_history_ids": []},
        })


def fetch_world() -> World:
    """Hub with a giver; the quest item is loot in the next region (legal baseline)."""
    w = World()
    w.region("r_field").link("r_hub", "x_field", exit_("r_field")).link("r_field", "x_hub", exit_("r_hub"))
    w.item("item_relic").npc("npc_giver", "r_hub").encounter("enc_guard", "r_field", ["item_relic"])
    w.quest("q_main", "npc_giver", {"o_get": has_item("item_relic")})
    return w
