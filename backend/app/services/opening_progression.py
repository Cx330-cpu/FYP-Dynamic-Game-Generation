"""Find candidate-world progression witnesses before Godot checks their physical execution."""

from collections import deque

from app.services.functional_validation import _Model, _initial, _replace

PROGRESSION_EFFECTS = frozenset({"set_flag", "give_item", "modify_npc_affinity", "unlock_exit"})


class _OpeningModel(_Model):
    def holds(self, cond, state):
        # The runtime treats an absent flag as null. Keep historical functional
        # validation untouched and apply exact runtime semantics to this witness.
        if cond and cond.get("predicate") == "flag_equals" and cond.get("key") not in dict(state.flags):
            return cond.get("value") is None
        return super().holds(cond, state)


def _interactive_steps(model, state, snapshot):
    runtime = snapshot["runtime_state"]
    for eid, encounter in sorted(model.encounters.items()):
        if (encounter.get("region_id") == state.region and encounter.get("status", "active") == "active"
                and eid not in state.defeated and encounter.get("enemies")):
            yield {"kind": "encounter", "region": state.region, "id": eid}
    for nid, npc in sorted(model.npcs.items()):
        if not model.npc_alive(nid) or model.npc_region(nid) != state.region:
            continue
        for qid, quest in sorted(model.quests.items()):
            if (quest.get("giver_npc_id") != nid or quest.get("status", "active") != "active"
                    or runtime.get("quest_runtime", {}).get(qid, {}).get("state", "not_started") != "not_started"
                    or any(r not in state.completed for r in quest.get("prerequisite_quest_ids", []))):
                continue
            rewards = quest.get("rewards") or {}
            has_required_step = any(not obj.get("optional") for obj in quest.get("objectives", {}).values())
            if ((has_required_step and not quest.get("optional")) or (not has_required_step
                    and (rewards.get("items") or rewards.get("gold", 0) > 0))):
                yield {"kind": "quest", "region": state.region, "id": nid, "quest": qid}
        did = npc.get("active_dialogue_id")
        dialogue = model.dialogues.get(did) or {}
        if dialogue.get("status", "active") != "active" or dialogue.get("speaker_npc_id") != nid:
            continue
        nodes = dialogue.get("nodes", {})
        entry = dialogue.get("entry_node")
        queue = deque([(entry, [])])
        seen = {entry}
        while queue and len(seen) <= 128:
            node, choices = queue.popleft()
            for i, choice in enumerate(nodes.get(node, {}).get("choices", [])):
                if not model.holds(choice.get("condition"), state):
                    continue
                sequence = [*choices, {"node": node, "index": i, "id": choice["id"]}]
                effects = choice.get("effects") or []
                if effects:
                    if any(e.get("op") in PROGRESSION_EFFECTS for e in effects):
                        after = model.apply_effects(effects, state)
                        if after is not None and after != state:
                            yield {"kind": "dialogue", "region": state.region, "id": nid,
                                   "dialogue": did, "choices": sequence}
                    continue
                next_node = choice.get("next_node")
                if next_node in nodes and next_node not in seen:
                    seen.add(next_node)
                    queue.append((next_node, sequence))


def opening_paths(candidate: dict, *, max_paths: int = 64) -> list[dict]:
    model = _OpeningModel(candidate, consume_keys=False, repeat_dialogue=False)
    initial = _initial(candidate, model)
    if initial.region not in model.regions:
        return []
    queue = deque([(initial, [], {initial.region})])
    visited_entries = set()
    paths = []
    while queue and len(paths) < max_paths:
        state, steps, visited = queue.popleft()
        for action in _interactive_steps(model, state, candidate):
            paths.append({"steps": [*steps, action]})
            if len(paths) >= max_paths:
                break
        if len(steps) >= 8:
            continue
        region = state.region
        for xid, exit_def in sorted(model.regions[region].get("exits", {}).items()):
            target = exit_def["target_region_id"]
            key = (region, xid)
            if target in visited or target not in model.regions or key in visited_entries:
                continue
            item = exit_def.get("lock_item_id")
            if (exit_def.get("locked") and key not in state.unlocked and not dict(state.inv).get(item, 0)
                    and not (exit_def.get("unlock_condition") and model.holds(exit_def["unlock_condition"], state))):
                continue
            visited_entries.add(key)
            step = {"kind": "exit", "region": region, "id": xid, "target": target}
            queue.append((_replace(state, region=target), [*steps, step], visited | {target}))
    return paths
