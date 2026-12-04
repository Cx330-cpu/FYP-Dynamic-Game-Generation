"""
Deterministic extraction of the objective cross-object references declared by the
v1.2.1 domain models (app/contracts/world.py and the condition/effect primitives).

Each Reference names the referring entity, the full dot-path of the referring field,
the target domain and id, and whether the field is required for the referrer to work.
Local targets are scoped to their parent: dialogue nodes (scope = dialogue id), POI
anchors (scope = region id), region exits (scope = region id) and quest objectives
(scope = quest id).

This module only reports what the data says. It is used by referential-integrity
validation and as evidence for ConflictRecords; it is not an impact analysis and it
assigns no "affected entity" sets.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterator, List, Mapping, Optional

DOMAINS = ("regions", "npcs", "items", "dialogues", "quests", "encounters", "world_events")
LOCAL_TARGETS = ("dialogue_node", "poi_anchor", "region_exit", "quest_objective")

_CONDITION_REFS = (("item_id", "items"), ("region_id", "regions"), ("encounter_id", "encounters"), ("npc_id", "npcs"))
_EFFECT_REFS = (("item_id", "items"), ("npc_id", "npcs"), ("encounter_id", "encounters"), ("region_id", "regions"))


@dataclass(frozen=True)
class Reference:
    source_domain: str  # a DomainName value, "runtime_state" or "world_history"
    source_id: str
    field_path: str  # full dot-path from the WorldSnapshot root
    target_domain: str  # a DomainName value or one of LOCAL_TARGETS
    target_id: str
    required: bool
    kind: str  # content | condition | effect | runtime | history
    scope: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return dict(self.__dict__)


def condition_predicates(cond: Any) -> Iterator[str]:
    if isinstance(cond, Mapping):
        if cond.get("predicate"):
            yield cond["predicate"]
        for sub in cond.get("conditions") or []:
            yield from condition_predicates(sub)


def _condition_refs(cond: Any, src_dom: str, src_id: str, path: str, required: bool) -> Iterator[Reference]:
    if not isinstance(cond, Mapping):
        return
    for key, dom in _CONDITION_REFS:
        if cond.get(key):
            yield Reference(src_dom, src_id, f"{path}.{key}", dom, cond[key], required, "condition")
    for i, sub in enumerate(cond.get("conditions") or []):
        yield from _condition_refs(sub, src_dom, src_id, f"{path}.conditions[{i}]", required)


def _effect_refs(effects: Any, src_dom: str, src_id: str, path: str, required: bool) -> Iterator[Reference]:
    for i, eff in enumerate(effects or []):
        if not isinstance(eff, Mapping):
            continue
        p = f"{path}[{i}]"
        for key, dom in _EFFECT_REFS:
            if eff.get(key):
                yield Reference(src_dom, src_id, f"{p}.{key}", dom, eff[key], required, "effect")
        if eff.get("exit_id"):
            yield Reference(src_dom, src_id, f"{p}.exit_id", "region_exit", eff["exit_id"], required, "effect", scope=eff.get("region_id"))


def iter_conditions(snapshot: Mapping[str, Any]) -> Iterator[tuple]:
    """(domain, entity_id, path, condition) for every top-level condition in content."""
    defs = snapshot.get("content_definitions", {})
    for rid, reg in defs.get("regions", {}).items():
        for xid, ex in (reg.get("exits") or {}).items():
            if ex.get("unlock_condition"):
                yield "regions", rid, f"content_definitions.regions.{rid}.exits.{xid}.unlock_condition", ex["unlock_condition"]
    for did, dlg in defs.get("dialogues", {}).items():
        for nid, node in (dlg.get("nodes") or {}).items():
            for i, ch in enumerate(node.get("choices") or []):
                if ch.get("condition"):
                    yield "dialogues", did, f"content_definitions.dialogues.{did}.nodes.{nid}.choices[{i}].condition", ch["condition"]
    for qid, q in defs.get("quests", {}).items():
        for oid, obj in (q.get("objectives") or {}).items():
            if obj.get("completion_condition"):
                yield "quests", qid, f"content_definitions.quests.{qid}.objectives.{oid}.completion_condition", obj["completion_condition"]
        if q.get("failure_condition"):
            yield "quests", qid, f"content_definitions.quests.{qid}.failure_condition", q["failure_condition"]
    for wid, ev in defs.get("world_events", {}).items():
        if ev.get("trigger_condition"):
            yield "world_events", wid, f"content_definitions.world_events.{wid}.trigger_condition", ev["trigger_condition"]


def iter_effects(snapshot: Mapping[str, Any]) -> Iterator[tuple]:
    """(domain, entity_id, path, effect) for every effect primitive in content."""
    defs = snapshot.get("content_definitions", {})
    for iid, item in defs.get("items", {}).items():
        for i, eff in enumerate(item.get("effects") or []):
            yield "items", iid, f"content_definitions.items.{iid}.effects[{i}]", eff
    for did, dlg in defs.get("dialogues", {}).items():
        for nid, node in (dlg.get("nodes") or {}).items():
            for c, ch in enumerate(node.get("choices") or []):
                for i, eff in enumerate(ch.get("effects") or []):
                    yield "dialogues", did, f"content_definitions.dialogues.{did}.nodes.{nid}.choices[{c}].effects[{i}]", eff
    for wid, ev in defs.get("world_events", {}).items():
        for i, eff in enumerate(ev.get("effects") or []):
            yield "world_events", wid, f"content_definitions.world_events.{wid}.effects[{i}]", eff


def extract_references(snapshot: Mapping[str, Any]) -> List[Reference]:
    """Every reference declared in a WorldSnapshot dict (model_dump(mode='json'))."""
    refs: List[Reference] = []
    add = refs.append
    defs = snapshot.get("content_definitions", {})
    cd = "content_definitions"

    for rid, reg in defs.get("regions", {}).items():
        for xid, ex in (reg.get("exits") or {}).items():
            base = f"{cd}.regions.{rid}.exits.{xid}"
            add(Reference("regions", rid, f"{base}.target_region_id", "regions", ex.get("target_region_id"), True, "content"))
            if ex.get("lock_item_id"):
                add(Reference("regions", rid, f"{base}.lock_item_id", "items", ex["lock_item_id"], True, "content"))
            refs.extend(_condition_refs(ex.get("unlock_condition"), "regions", rid, f"{base}.unlock_condition", True))

    for nid, npc in defs.get("npcs", {}).items():
        base = f"{cd}.npcs.{nid}"
        add(Reference("npcs", nid, f"{base}.home_region_id", "regions", npc.get("home_region_id"), True, "content"))
        if npc.get("active_dialogue_id"):
            add(Reference("npcs", nid, f"{base}.active_dialogue_id", "dialogues", npc["active_dialogue_id"], True, "content"))
        for i, it in enumerate(npc.get("inventory_stock") or []):
            add(Reference("npcs", nid, f"{base}.inventory_stock[{i}]", "items", it, False, "content"))
        for other in (npc.get("relationships") or {}):
            add(Reference("npcs", nid, f"{base}.relationships.{other}", "npcs", other, False, "content"))

    for iid, item in defs.get("items", {}).items():
        refs.extend(_effect_refs(item.get("effects"), "items", iid, f"{cd}.items.{iid}.effects", True))

    for did, dlg in defs.get("dialogues", {}).items():
        base = f"{cd}.dialogues.{did}"
        add(Reference("dialogues", did, f"{base}.speaker_npc_id", "npcs", dlg.get("speaker_npc_id"), True, "content"))
        add(Reference("dialogues", did, f"{base}.entry_node", "dialogue_node", dlg.get("entry_node"), True, "content", scope=did))
        for node_id, node in (dlg.get("nodes") or {}).items():
            for c, ch in enumerate(node.get("choices") or []):
                cp = f"{base}.nodes.{node_id}.choices[{c}]"
                if ch.get("next_node"):
                    add(Reference("dialogues", did, f"{cp}.next_node", "dialogue_node", ch["next_node"], True, "content", scope=did))
                refs.extend(_condition_refs(ch.get("condition"), "dialogues", did, f"{cp}.condition", True))
                refs.extend(_effect_refs(ch.get("effects"), "dialogues", did, f"{cp}.effects", True))

    for qid, q in defs.get("quests", {}).items():
        base = f"{cd}.quests.{qid}"
        add(Reference("quests", qid, f"{base}.giver_npc_id", "npcs", q.get("giver_npc_id"), True, "content"))
        for oid, obj in (q.get("objectives") or {}).items():
            refs.extend(_condition_refs(obj.get("completion_condition"), "quests", qid, f"{base}.objectives.{oid}.completion_condition", True))
        for i, it in enumerate((q.get("rewards") or {}).get("items") or []):
            add(Reference("quests", qid, f"{base}.rewards.items[{i}]", "items", it, False, "content"))
        for i, pre in enumerate(q.get("prerequisite_quest_ids") or []):
            add(Reference("quests", qid, f"{base}.prerequisite_quest_ids[{i}]", "quests", pre, True, "content"))
        refs.extend(_condition_refs(q.get("failure_condition"), "quests", qid, f"{base}.failure_condition", True))

    for eid, enc in defs.get("encounters", {}).items():
        base = f"{cd}.encounters.{eid}"
        add(Reference("encounters", eid, f"{base}.region_id", "regions", enc.get("region_id"), True, "content"))
        add(Reference("encounters", eid, f"{base}.trigger_anchor", "poi_anchor", enc.get("trigger_anchor"), True, "content", scope=enc.get("region_id")))
        if enc.get("leader_npc_id"):
            add(Reference("encounters", eid, f"{base}.leader_npc_id", "npcs", enc["leader_npc_id"], True, "content"))
        for i, it in enumerate(enc.get("loot_table") or []):
            add(Reference("encounters", eid, f"{base}.loot_table[{i}]", "items", it, False, "content"))

    for wid, ev in defs.get("world_events", {}).items():
        base = f"{cd}.world_events.{wid}"
        for i, r in enumerate(ev.get("affected_region_ids") or []):
            add(Reference("world_events", wid, f"{base}.affected_region_ids[{i}]", "regions", r, False, "content"))
        for i, n in enumerate(ev.get("affected_npc_ids") or []):
            add(Reference("world_events", wid, f"{base}.affected_npc_ids[{i}]", "npcs", n, False, "content"))
        refs.extend(_condition_refs(ev.get("trigger_condition"), "world_events", wid, f"{base}.trigger_condition", True))
        refs.extend(_effect_refs(ev.get("effects"), "world_events", wid, f"{base}.effects", True))

    rt = snapshot.get("runtime_state", {})
    ps = rt.get("player_state", {})
    rs = "runtime_state"
    add(Reference(rs, "player_state", f"{rs}.player_state.current_region_id", "regions", ps.get("current_region_id"), True, "runtime"))
    if ps.get("equipped_weapon_id"):
        add(Reference(rs, "player_state", f"{rs}.player_state.equipped_weapon_id", "items", ps["equipped_weapon_id"], True, "runtime"))
    for it in (ps.get("inventory") or {}):
        add(Reference(rs, "player_state", f"{rs}.player_state.inventory.{it}", "items", it, False, "runtime"))
    for nid, nrt in (rt.get("npc_runtime") or {}).items():
        add(Reference(rs, f"npc_runtime.{nid}", f"{rs}.npc_runtime.{nid}", "npcs", nid, True, "runtime"))
        add(Reference(rs, f"npc_runtime.{nid}", f"{rs}.npc_runtime.{nid}.region_id", "regions", nrt.get("region_id"), True, "runtime"))
    for qid, qrt in (rt.get("quest_runtime") or {}).items():
        add(Reference(rs, f"quest_runtime.{qid}", f"{rs}.quest_runtime.{qid}", "quests", qid, True, "runtime"))
        for i, oid in enumerate(qrt.get("completed_objectives") or []):
            add(Reference(rs, f"quest_runtime.{qid}", f"{rs}.quest_runtime.{qid}.completed_objectives[{i}]", "quest_objective", oid, True, "runtime", scope=qid))
    for eid in (rt.get("encounter_runtime") or {}):
        add(Reference(rs, f"encounter_runtime.{eid}", f"{rs}.encounter_runtime.{eid}", "encounters", eid, True, "runtime"))

    hist = snapshot.get("world_history", {})
    for i, ev in enumerate(hist.get("recent_events") or []):
        for j, ref in enumerate(ev.get("immutable_entity_refs") or []):
            add(Reference("world_history", f"event_{ev.get('event_seq')}", f"world_history.recent_events[{i}].immutable_entity_refs[{j}]", "any", ref, False, "history"))
    return refs


def entity_index(snapshot: Mapping[str, Any]) -> Dict[str, List[str]]:
    """id -> list of domains that define it (ids are expected unique across domains)."""
    idx: Dict[str, List[str]] = {}
    for dom, entities in snapshot.get("content_definitions", {}).items():
        for eid in entities:
            idx.setdefault(eid, []).append(dom)
    return idx
