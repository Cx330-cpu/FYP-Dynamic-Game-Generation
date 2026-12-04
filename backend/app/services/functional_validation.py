"""
Bounded functional validation (Layer A functional, IMP-602; MI-005 / P0-005).

Breadth-first search over an explicit abstract game state built only from v1.2.1 fields:
player region, inventory counts, gold, world flags, defeated encounters, NPC affinity,
unlocked exits, accepted / completed / failed quests, latched objectives and used dialogue
choices. Transitions with clear contract semantics:

- move through an exit that is unlocked, unlocked earlier, opened by a held `lock_item_id`,
  or whose `unlock_condition` holds;
- defeat an active, undefeated encounter in the current region and receive its loot
  (assumption: combat is winnable; combat balance is a runtime property);
- take a dialogue choice of an alive NPC in the current region whose node is reachable
  from the entry node through enabled choices, applying its effects;
- accept a quest from its alive giver once every prerequisite is completed; objectives
  latch when their condition holds; a quest completes when every non-optional objective
  is latched (rewards are granted) and fails when its failure_condition holds first.

Semantics the contract does not fix are searched twice. The strict pass consumes keys and
allows each dialogue choice once; the permissive pass keeps keys and repeats choices.
Mechanisms with no contract semantics (NPC inventory_stock acquisition, world-event timing,
using item effects) and predicates / effect ops outside the model are never used, only
recorded when reached.

Outcomes per goal: FOUND (strict pass) -> PASSED; not found in either pass after full
exhaustion with no outcome-relevant unmodelled mechanism reached -> PROVEN_INFEASIBLE; found
only in the permissive pass or with such a mechanism reached -> UNMODELLED; any budget hit
before a decision -> BUDGET_EXHAUSTED. The last two are UNKNOWN_INCONCLUSIVE, never PASSED.

Levels: spatial reachability, required object accessibility, condition/effect reachability
and quest completion feasibility are checked within this model. Actual runtime
executability and gameplay playability require Godot and are reported NOT_VERIFIED.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List, Mapping, Optional, Set, Tuple

from app.contracts import ConflictCategory, ConflictSeverity, EvidenceStatus
from app.core.hashing import canonical_json_bytes
from app.services.references import iter_conditions, iter_effects
from app.services.validation_rules import LAYER_FUNC, Finding

FOUND = "FOUND"
PROVEN_INFEASIBLE = "PROVEN_INFEASIBLE"
BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
UNMODELLED = "UNMODELLED"

ITEM_COUNT_CAP = 64
GOLD_CAP = 1_000_000

FUNCTIONAL_LEVELS = {
    "spatial_reachability": "CHECKED_IN_MODEL",
    "required_object_accessibility": "CHECKED_IN_MODEL",
    "condition_effect_reachability": "CHECKED_IN_MODEL",
    "quest_completion_feasibility": "CHECKED_IN_MODEL",
    "actual_runtime_executability": "NOT_VERIFIED_REQUIRES_GODOT",
    "actual_gameplay_playability": "NOT_VERIFIED_REQUIRES_GODOT",
}


@dataclass(frozen=True)
class FunctionalBudget:
    max_states: int = 20_000
    max_depth: int = 200
    max_transitions: int = 200_000
    max_runtime_ms: int = 2_000


@dataclass(frozen=True)
class FunctionalConfig:
    budget: FunctionalBudget = FunctionalBudget()
    lock_key_rule: str = "evaluate_both"  # consume | keep | evaluate_both
    dialogue_repeat_rule: str = "evaluate_both"  # once | repeatable | evaluate_both


@dataclass(frozen=True)
class _State:
    region: str
    inv: Tuple[Tuple[str, int], ...]
    gold: int
    flags: Tuple[Tuple[str, bytes], ...]
    defeated: FrozenSet[str]
    affinity: Tuple[Tuple[str, int], ...]
    unlocked: FrozenSet[Tuple[str, str]]
    accepted: FrozenSet[str]
    completed: FrozenSet[str]
    failed: FrozenSet[str]
    latched: FrozenSet[Tuple[str, str]]
    used_choices: FrozenSet[Tuple[str, str, int]]


@dataclass
class _SearchStats:
    states: int = 0
    transitions: int = 0
    max_depth: int = 0
    runtime_ms: float = 0.0
    budget_hit: Optional[str] = None
    regions_reached: Set[str] = field(default_factory=set)
    items_seen: Set[str] = field(default_factory=set)
    accepted_seen: Set[str] = field(default_factory=set)
    latched_seen: Set[Tuple[str, str]] = field(default_factory=set)
    unmodelled: Set[str] = field(default_factory=set)
    completed_found: Set[str] = field(default_factory=set)
    joint_found: bool = False


@dataclass
class FunctionalResult:
    status: str  # PASSED | FAILED | UNKNOWN_INCONCLUSIVE | SKIPPED
    detail: str
    findings: List[Finding]
    goals: Dict[str, Dict[str, Any]]
    stats: Dict[str, Any]
    levels: Dict[str, str] = field(default_factory=lambda: dict(FUNCTIONAL_LEVELS))


def _fb(value: Any) -> bytes:
    return canonical_json_bytes(value)


class _Model:
    def __init__(self, snap: Mapping[str, Any], consume_keys: bool, repeat_dialogue: bool) -> None:
        defs = snap.get("content_definitions", {})
        rt = snap.get("runtime_state", {})
        self.regions = {k: v for k, v in defs.get("regions", {}).items() if v.get("status", "active") == "active"}
        self.items = defs.get("items", {})
        self.npcs = defs.get("npcs", {})
        self.dialogues = defs.get("dialogues", {})
        self.quests = defs.get("quests", {})
        self.encounters = defs.get("encounters", {})
        self.world_events = defs.get("world_events", {})
        self.npc_rt = rt.get("npc_runtime", {})
        self.consume_keys = consume_keys
        self.repeat_dialogue = repeat_dialogue
        self.quest_rt = rt.get("quest_runtime", {})
        self.unsupported: Set[str] = set()

    def npc_alive(self, nid: str) -> bool:
        npc = self.npcs.get(nid)
        return bool(npc) and npc.get("status", "active") == "active" and self.npc_rt.get(nid, {}).get("alive", True)

    def npc_region(self, nid: str) -> Optional[str]:
        return self.npc_rt.get(nid, {}).get("region_id", (self.npcs.get(nid) or {}).get("home_region_id"))

    # --- conditions and effects
    def holds(self, cond: Optional[Mapping[str, Any]], st: _State) -> bool:
        if not cond:
            return True
        p = cond.get("predicate")
        if p == "has_item":
            return dict(st.inv).get(cond.get("item_id"), 0) >= (cond.get("quantity") or 1)
        if p == "in_region":
            return st.region == cond.get("region_id")
        if p == "flag_equals":
            return dict(st.flags).get(cond.get("key")) == _fb(cond.get("value"))
        if p == "encounter_defeated":
            return cond.get("encounter_id") in st.defeated
        if p == "player_gold_gte":
            return st.gold >= (cond.get("amount") or 0)
        if p == "npc_affinity_gte":
            return dict(st.affinity).get(cond.get("npc_id"), 0) >= (cond.get("min_affinity") or 0)
        if p == "npc_alive":
            return self.npc_alive(cond.get("npc_id"))
        if p == "all_of":
            return all(self.holds(c, st) for c in cond.get("conditions") or [])
        if p == "any_of":
            return any(self.holds(c, st) for c in cond.get("conditions") or [])
        self.unsupported.add(f"unsupported_predicate:{p}")
        return False

    def apply_effects(self, effects: List[Mapping[str, Any]], st: _State) -> Optional[_State]:
        inv, gold, flags, aff = dict(st.inv), st.gold, dict(st.flags), dict(st.affinity)
        unlocked, defeated = set(st.unlocked), st.defeated
        for eff in effects or []:
            op = eff.get("op")
            if op == "set_flag":
                flags[eff.get("key")] = _fb(eff.get("value"))
            elif op == "give_item":
                inv[eff["item_id"]] = min(ITEM_COUNT_CAP, inv.get(eff["item_id"], 0) + (eff.get("quantity") or 1))
            elif op == "remove_item":
                q = eff.get("quantity") or 1
                if inv.get(eff.get("item_id"), 0) < q:
                    return None
                inv[eff["item_id"]] -= q
            elif op == "modify_gold":
                gold = min(GOLD_CAP, gold + (eff.get("delta") or 0))
                if gold < 0:
                    return None
            elif op == "modify_npc_affinity":
                aff[eff.get("npc_id")] = max(-100, min(100, aff.get(eff.get("npc_id"), 0) + (eff.get("delta") or 0)))
            elif op == "unlock_exit":
                unlocked.add((eff.get("region_id"), eff.get("exit_id")))
            elif op not in ("trigger_encounter", "heal_player"):  # these two do not change reachability in this model
                self.unsupported.add(f"unsupported_effect:{op}")
        return _replace(st, inv=_inv(inv), gold=gold, flags=tuple(sorted(flags.items())), affinity=tuple(sorted(aff.items())),
                        unlocked=frozenset(unlocked), defeated=defeated)

    # --- quest bookkeeping applied after every transition
    def settle(self, st: _State) -> _State:
        changed = True
        while changed:
            changed = False
            for qid in sorted(st.accepted - st.completed - st.failed):
                q = self.quests[qid]
                if q.get("failure_condition") and self.holds(q["failure_condition"], st):
                    st = _replace(st, failed=st.failed | {qid})
                    changed = True
                    continue
                latched = set(st.latched)
                for oid, obj in (q.get("objectives") or {}).items():
                    if (qid, oid) not in latched and self.holds(obj.get("completion_condition"), st):
                        latched.add((qid, oid))
                if latched != set(st.latched):
                    st = _replace(st, latched=frozenset(latched))
                    changed = True
                required = [oid for oid, obj in (q.get("objectives") or {}).items() if not obj.get("optional")]
                if all((qid, oid) in st.latched for oid in required):
                    rewards = q.get("rewards") or {}
                    effects = [{"op": "give_item", "item_id": it} for it in rewards.get("items") or []]
                    if rewards.get("gold"):
                        effects.append({"op": "modify_gold", "delta": rewards["gold"]})
                    st = self.apply_effects(effects, st) or st
                    st = _replace(st, completed=st.completed | {qid})
                    changed = True
        return st

    def successors(self, st: _State, stats: _SearchStats) -> List[_State]:
        out: List[_State] = []
        reg = self.regions.get(st.region, {})
        for xid, ex in (reg.get("exits") or {}).items():
            dst = ex.get("target_region_id")
            if dst not in self.regions:
                continue
            nxt = None
            if not ex.get("locked") or (st.region, xid) in st.unlocked:
                nxt = _replace(st, region=dst)
            elif ex.get("unlock_condition") and self.holds(ex["unlock_condition"], st):
                nxt = _replace(st, region=dst, unlocked=st.unlocked | {(st.region, xid)})
            elif ex.get("lock_item_id") and dict(st.inv).get(ex["lock_item_id"], 0) >= 1:
                inv = dict(st.inv)
                if self.consume_keys:
                    inv[ex["lock_item_id"]] -= 1
                nxt = _replace(st, region=dst, inv=_inv(inv), unlocked=st.unlocked | {(st.region, xid)})
            if nxt is not None:
                out.append(nxt)
        for eid, enc in self.encounters.items():
            if enc.get("status", "active") == "active" and enc.get("region_id") == st.region and eid not in st.defeated:
                inv = dict(st.inv)
                for it in enc.get("loot_table") or []:
                    inv[it] = min(ITEM_COUNT_CAP, inv.get(it, 0) + 1)
                out.append(_replace(st, defeated=st.defeated | {eid}, inv=_inv(inv)))
        for nid, npc in self.npcs.items():
            if not self.npc_alive(nid) or self.npc_region(nid) != st.region:
                continue
            if npc.get("inventory_stock"):
                stats.unmodelled.add(f"npc_inventory_stock:{nid}")
            for qid, q in self.quests.items():
                if (q.get("giver_npc_id") == nid and q.get("status", "active") == "active" and qid not in st.accepted
                        and all(p in st.completed for p in q.get("prerequisite_quest_ids") or [])):
                    out.append(_replace(st, accepted=st.accepted | {qid}))
            did = npc.get("active_dialogue_id")
            dlg = self.dialogues.get(did) if did else None
            if not dlg or dlg.get("status", "active") != "active" or dlg.get("speaker_npc_id") != nid:
                continue
            nodes = dlg.get("nodes") or {}
            seen, queue = {dlg.get("entry_node")}, deque([dlg.get("entry_node")])
            while queue:
                node_id = queue.popleft()
                for i, ch in enumerate((nodes.get(node_id) or {}).get("choices") or []):
                    if not self.holds(ch.get("condition"), st):
                        continue
                    key = (did, node_id, i)
                    if ch.get("effects") and (self.repeat_dialogue or key not in st.used_choices):
                        nxt = self.apply_effects(ch["effects"], st)
                        if nxt is not None:
                            out.append(_replace(nxt, used_choices=st.used_choices | {key}))
                    nn = ch.get("next_node")
                    if nn in nodes and nn not in seen:
                        seen.add(nn)
                        queue.append(nn)
        for wid, ev in self.world_events.items():
            if ev.get("status", "active") == "active" and ev.get("effects") and self.holds(ev.get("trigger_condition"), st):
                stats.unmodelled.add(f"world_event_effects:{wid}")
        for it, n in st.inv:
            if n > 0 and (self.items.get(it) or {}).get("effects"):
                stats.unmodelled.add(f"item_effects:{it}")
        return [self.settle(s) for s in out]


_NO_REACHABILITY_EFFECT = ("heal_player", "trigger_encounter")


def _items_that_matter(snap: Mapping[str, Any]) -> Set[str]:
    """Items whose possession can enable anything: has_item conditions, exit keys, remove_item costs."""
    out: Set[str] = set()

    def walk(c: Any) -> None:
        if isinstance(c, Mapping):
            if c.get("predicate") == "has_item" and c.get("item_id"):
                out.add(c["item_id"])
            for s in c.get("conditions") or []:
                walk(s)

    for *_, c in iter_conditions(snap):
        walk(c)
    for reg in snap.get("content_definitions", {}).get("regions", {}).values():
        for ex in (reg.get("exits") or {}).values():
            if ex.get("lock_item_id"):
                out.add(ex["lock_item_id"])
    for *_, e in iter_effects(snap):
        if isinstance(e, Mapping) and e.get("op") == "remove_item" and e.get("item_id"):
            out.add(e["item_id"])
    return out


def relevant_unmodelled(snap: Mapping[str, Any], mechanisms: Set[str]) -> List[str]:
    """
    Unmodelled mechanisms that could change a search outcome. Conditions have no negation, so
    gaining items / flags / gold only ever enables transitions; a mechanism is irrelevant when
    everything it can produce is unused by any condition, key or cost (e.g. buying a healing
    herb nothing requires, or an item whose only effect is heal_player).
    """
    defs = snap.get("content_definitions", {})
    needed = _items_that_matter(snap)
    out = []
    for tag in sorted(mechanisms):
        kind, _, ident = tag.partition(":")
        if kind == "npc_inventory_stock":
            relevant = any(i in needed for i in (defs.get("npcs", {}).get(ident, {}).get("inventory_stock") or []))
        elif kind in ("item_effects", "world_event_effects"):
            ent = defs.get("items" if kind == "item_effects" else "world_events", {}).get(ident, {})
            relevant = any(e.get("op") not in _NO_REACHABILITY_EFFECT for e in ent.get("effects") or [])
        else:
            relevant = True
        if relevant:
            out.append(tag)
    return out


def _inv(d: Mapping[str, int]) -> Tuple[Tuple[str, int], ...]:
    return tuple(sorted((k, v) for k, v in d.items() if v > 0))


def _replace(st: _State, **kw: Any) -> _State:
    data = dict(st.__dict__)
    data.update(kw)
    return _State(**data)


def _initial(snap: Mapping[str, Any], model: _Model) -> _State:
    rt = snap.get("runtime_state", {})
    ps = rt.get("player_state", {})
    accepted, completed, failed, latched = set(), set(), set(), set()
    for qid, qrt in (rt.get("quest_runtime") or {}).items():
        state = qrt.get("state")
        if state in ("in_progress", "completed", "failed"):
            accepted.add(qid)
        if state == "completed":
            completed.add(qid)
        if state in ("failed", "abandoned"):
            failed.add(qid)
        latched.update((qid, o) for o in qrt.get("completed_objectives") or [])
    st = _State(
        region=ps.get("current_region_id"),
        inv=_inv({k: min(ITEM_COUNT_CAP, v) for k, v in (ps.get("inventory") or {}).items() if isinstance(v, int)}),
        gold=min(GOLD_CAP, ps.get("gold", 0)),
        flags=tuple(sorted((k, _fb(v)) for k, v in (rt.get("world_flags") or {}).items())),
        defeated=frozenset(e for e, r in (rt.get("encounter_runtime") or {}).items() if r.get("defeated")),
        affinity=tuple(sorted((n, r.get("affinity_to_player", 0)) for n, r in (rt.get("npc_runtime") or {}).items())),
        unlocked=frozenset(),
        accepted=frozenset(a for a in accepted if a in model.quests),
        completed=frozenset(completed),
        failed=frozenset(failed),
        latched=frozenset(latched),
        used_choices=frozenset(),
    )
    return model.settle(st)


def _search(snap: Mapping[str, Any], goals: List[str], required: List[str], cfg: FunctionalConfig, consume: bool, repeat: bool) -> _SearchStats:
    model = _Model(snap, consume, repeat)
    stats = _SearchStats()
    start = time.monotonic()
    init = _initial(snap, model)
    seen = {init}
    queue = deque([(init, 0)])
    pending = set(goals)
    b = cfg.budget
    while queue:
        st, depth = queue.popleft()
        stats.states += 1
        stats.max_depth = max(stats.max_depth, depth)
        stats.regions_reached.add(st.region)
        stats.items_seen.update(i for i, _ in st.inv)
        stats.accepted_seen.update(st.accepted)
        stats.latched_seen.update(st.latched)
        for q in list(pending):
            if q in st.completed:
                stats.completed_found.add(q)
                pending.discard(q)
        if required and all(q in st.completed for q in required):
            stats.joint_found = True
        if not pending and (stats.joint_found or not required):
            break
        if (time.monotonic() - start) * 1000 > b.max_runtime_ms:
            stats.budget_hit = "max_runtime_ms"
            break
        if depth >= b.max_depth:
            if any(s not in seen for s in model.successors(st, stats)):
                stats.budget_hit = stats.budget_hit or "max_depth"
            continue
        for nxt in model.successors(st, stats):
            stats.transitions += 1
            if stats.transitions > b.max_transitions:
                stats.budget_hit = "max_transitions"
                break
            if nxt not in seen:
                if len(seen) >= b.max_states:
                    stats.budget_hit = "max_states"
                    break
                seen.add(nxt)
                queue.append((nxt, depth + 1))
        if stats.budget_hit in ("max_transitions", "max_states"):
            break
    stats.unmodelled |= model.unsupported
    stats.runtime_ms = round((time.monotonic() - start) * 1000, 3)
    return stats


def _prereq_cycle(quests: Mapping[str, Any], qid: str) -> Optional[List[str]]:
    path: List[str] = []

    def visit(q: str) -> Optional[List[str]]:
        if q in path:
            return path[path.index(q):] + [q]
        if q not in quests:
            return None
        path.append(q)
        for p in quests[q].get("prerequisite_quest_ids") or []:
            cyc = visit(p)
            if cyc:
                return cyc
        path.pop()
        return None

    return visit(qid)


def validate_functional(snap: Mapping[str, Any], cfg: FunctionalConfig = FunctionalConfig()) -> FunctionalResult:
    """Bounded functional validation of one candidate (or S1) WorldSnapshot dict."""
    findings: List[Finding] = []
    defs = snap.get("content_definitions", {})
    rt = snap.get("runtime_state", {})
    regions = defs.get("regions", {})
    cur = rt.get("player_state", {}).get("current_region_id")
    if cur not in regions or regions[cur].get("status", "active") != "active":
        findings.append(Finding(ConflictCategory.FUNCTIONAL, "PLAYER_REGION_INVALID", ConflictSeverity.BLOCKING, LAYER_FUNC,
                                "player_current_region_exists_and_active",
                                f"player current_region_id '{cur}' is missing or not active in the candidate",
                                ("player", str(cur)), "runtime_state.player_state.current_region_id", stage="functional_validation"))
        return FunctionalResult("FAILED", "player region invalid; search not started", findings, {}, {})

    quests = defs.get("quests", {})
    q_rt = rt.get("quest_runtime", {})
    goals = [q for q, v in sorted(quests.items())
             if v.get("status", "active") == "active" and q_rt.get(q, {}).get("state") not in ("completed", "failed", "abandoned")]
    required = [q for q in goals if not quests[q].get("optional")]
    if not goals:
        stats = _search(snap, [], [], cfg, True, False)
        return FunctionalResult(
            "SKIPPED", "NOT_APPLICABLE: no active quest goals to check; player region valid", findings, {},
            {"strict": _stats_dict(stats)},
        )

    variants = []
    consume_opts = {"consume": [True], "keep": [False], "evaluate_both": [True, False]}[cfg.lock_key_rule]
    repeat_opts = {"once": [False], "repeatable": [True], "evaluate_both": [False, True]}[cfg.dialogue_repeat_rule]
    strict = _search(snap, goals, required, cfg, consume_opts[0], repeat_opts[0])
    variants.append(("strict", strict))
    permissive = None
    needs_permissive = (set(goals) - strict.completed_found) or (required and not strict.joint_found)
    if needs_permissive and (len(consume_opts) > 1 or len(repeat_opts) > 1):
        permissive = _search(snap, goals, required, cfg, consume_opts[-1], repeat_opts[-1])
        variants.append(("permissive", permissive))

    relevant = relevant_unmodelled(snap, set().union(*(s.unmodelled for _, s in variants)))

    def outcome(found_strict: bool, found_perm: bool) -> str:
        if found_strict:
            return FOUND
        if any(s.budget_hit for _, s in variants):
            return BUDGET_EXHAUSTED
        if found_perm or relevant:
            return UNMODELLED
        return PROVEN_INFEASIBLE

    goal_info: Dict[str, Dict[str, Any]] = {}
    for q in goals:
        res = outcome(q in strict.completed_found, bool(permissive and q in permissive.completed_found))
        info: Dict[str, Any] = {"required": q in required, "outcome": res}
        if res != FOUND:
            info["diagnosis"] = _diagnose(snap, q, strict)
        goal_info[q] = info
    joint = outcome(strict.joint_found, bool(permissive and permissive.joint_found)) if required else FOUND

    unmodelled = sorted(set().union(*(s.unmodelled for _, s in variants)))
    budget_hits = [f"{n}:{s.budget_hit}" for n, s in variants if s.budget_hit]
    for q, info in goal_info.items():
        sev = ConflictSeverity.BLOCKING if info["required"] else ConflictSeverity.WARNING
        if info["outcome"] == PROVEN_INFEASIBLE:
            findings.append(Finding(ConflictCategory.FUNCTIONAL, "QUEST_COMPLETION_INFEASIBLE", sev, LAYER_FUNC,
                                    "active_quest_completable_within_model",
                                    f"quest '{q}' cannot be completed in the fully explored model state space: {info['diagnosis']['summary']}",
                                    tuple([q] + info["diagnosis"]["entities"]), f"content_definitions.quests.{q}",
                                    stage="functional_validation", details=info["diagnosis"]))
        elif info["outcome"] in (UNMODELLED, BUDGET_EXHAUSTED):
            findings.append(Finding(ConflictCategory.FUNCTIONAL, f"QUEST_FEASIBILITY_{info['outcome']}", ConflictSeverity.WARNING, LAYER_FUNC,
                                    "active_quest_completable_within_model",
                                    f"quest '{q}' feasibility undecided ({info['outcome']}); budget hits={budget_hits}, unmodelled mechanisms={unmodelled}",
                                    tuple([q] + info["diagnosis"]["entities"]), f"content_definitions.quests.{q}",
                                    evidence_status=EvidenceStatus.SUSPECTED_UNCERTAIN,
                                    epistemic_note="undecided is not a pass and not a proof of infeasibility",
                                    stage="functional_validation", details=info["diagnosis"]))
    individually_ok = all(goal_info[q]["outcome"] == FOUND for q in required)
    if required and individually_ok and joint != FOUND:
        sev = ConflictSeverity.BLOCKING if joint == PROVEN_INFEASIBLE else ConflictSeverity.WARNING
        findings.append(Finding(ConflictCategory.FUNCTIONAL, "REQUIRED_GOALS_JOINTLY_INFEASIBLE" if joint == PROVEN_INFEASIBLE else f"JOINT_FEASIBILITY_{joint}",
                                sev, LAYER_FUNC, "required_quests_jointly_completable",
                                f"each required quest {required} is completable alone but not all together ({joint}); "
                                "they compete for a finite resource or exclude each other",
                                tuple(required), "content_definitions.quests",
                                evidence_status=EvidenceStatus.DETERMINISTICALLY_PROVEN if joint == PROVEN_INFEASIBLE else EvidenceStatus.SUSPECTED_UNCERTAIN,
                                stage="functional_validation"))

    outcomes = [i["outcome"] for q, i in goal_info.items() if i["required"]] + ([joint] if required else [])
    if PROVEN_INFEASIBLE in outcomes:
        status = "FAILED"
    elif any(o != FOUND for o in outcomes):
        status = "UNKNOWN_INCONCLUSIVE"
    else:
        status = "PASSED"
    detail = (f"goals={len(goals)} required={len(required)} joint={joint}; unmodelled={unmodelled} "
              f"(outcome-relevant={relevant}); budget_hits={budget_hits}")
    return FunctionalResult(status, detail, findings, goal_info,
                            {name: _stats_dict(s) for name, s in variants} | {"joint_outcome": joint, "relevant_unmodelled": relevant})


def _diagnose(snap: Mapping[str, Any], qid: str, st: _SearchStats) -> Dict[str, Any]:
    defs = snap.get("content_definitions", {})
    q = defs.get("quests", {}).get(qid, {})
    reasons, entities = [], []
    giver = q.get("giver_npc_id")
    model = _Model(snap, True, False)
    if giver and not model.npc_alive(giver):
        reasons.append(f"giver '{giver}' is dead or inactive")
        entities.append(giver)
    elif giver and model.npc_region(giver) not in st.regions_reached:
        reasons.append(f"giver '{giver}' is in unreachable region '{model.npc_region(giver)}'")
        entities += [giver, str(model.npc_region(giver))]
    cyc = _prereq_cycle(defs.get("quests", {}), qid)
    if cyc:
        reasons.append(f"prerequisite cycle {cyc}")
        entities += cyc
    for p in q.get("prerequisite_quest_ids") or []:
        if p in defs.get("quests", {}) and p not in st.completed_found and not cyc:
            reasons.append(f"prerequisite '{p}' never completed")
            entities.append(p)
    if qid in st.accepted_seen:
        missing = [o for o, obj in (q.get("objectives") or {}).items() if not obj.get("optional") and (qid, o) not in st.latched_seen]
        if missing:
            reasons.append(f"objectives never satisfied: {missing}")
    regions_needed = sorted({r for r in _cond_values(q, "region_id") if r not in st.regions_reached})
    items_needed = sorted({i for i in _cond_values(q, "item_id") if i not in st.items_seen})
    if regions_needed:
        reasons.append(f"required regions never reached: {regions_needed}")
        entities += regions_needed
    if items_needed:
        reasons.append(f"required items never obtained: {items_needed}")
        entities += items_needed
    return {"summary": "; ".join(reasons) or "no explored state satisfies every required objective at once",
            "entities": sorted(set(entities)), "regions_reached": sorted(st.regions_reached)}


def _cond_values(q: Mapping[str, Any], key: str) -> List[str]:
    out: List[str] = []

    def walk(c: Any) -> None:
        if isinstance(c, Mapping):
            if c.get(key):
                out.append(c[key])
            for s in c.get("conditions") or []:
                walk(s)

    for obj in (q.get("objectives") or {}).values():
        if not obj.get("optional"):
            walk(obj.get("completion_condition"))
    return out


def _stats_dict(s: _SearchStats) -> Dict[str, Any]:
    return {"states": s.states, "transitions": s.transitions, "max_depth": s.max_depth, "runtime_ms": s.runtime_ms,
            "budget_hit": s.budget_hit, "regions_reached": sorted(s.regions_reached), "unmodelled_mechanisms": sorted(s.unmodelled)}
