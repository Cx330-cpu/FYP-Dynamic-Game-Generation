extends Node

## Runtime for generated content (IMP-501), autoloaded as ContentRuntime after
## WorldRegistry. It turns committed content_definitions into live game objects that
## reuse the shipped mechanics (InteractionArea, Dialogue Manager balloon, Enemy +
## HurtBox combat, TileMapLayer art, SceneManager transitions) and reports every
## player interaction as a WorldRegistry transaction.
##
## It never edits content_definitions: those change only through the
## AtomicPatchApplier publish. Derived runtime state (quest objectives, world events)
## is computed inside the commit of the player action that caused it.

const GenerationClient = preload("res://Scripts/World/generated_checkpoint.gd")
const NPC_PREFABS := {
	"npc_villager": {"scene": "res://Scenes/Entities/Characters/npc.tscn", "tint": Color(1.0, 0.9, 0.75)},
	"npc_guard": {"scene": "res://Scenes/Entities/Characters/npc.tscn", "tint": Color(0.7, 0.8, 1.0)},
}
const ENEMY_SCENES := {"spike_spin": "res://Scenes/Entities/Hazards/spike_spin.tscn"}
const DYNAMIC_REGION_SCENE := "res://Scenes/Levels/dynamic_region.tscn"
const EVENT_FLAG := "__evt__"
const LOOT_FLAG := "__loot__"
const MAX_EVENT_FIRINGS := 16
const MAX_EVENT_DEPTH := 4
const MAX_ENEMIES_PER_ENCOUNTER := 20
const ENEMY_SPREAD := 3
const MAX_REWARD_GOLD := 99
const STATIC_MUTABLE_FIELDS := {
	"regions": ["name", "description", "managed_by", "exits", "poi_anchors"],
	"items": ["name", "description", "value_gold"],
	"encounters": ["loot_table"],
}

var applier: AtomicPatchApplier
var level_root: Node = null
var region_id := ""
## key -> live node ("npc:<id>", "exit:<region>:<exit>", "enc:<id>:<n>", "loot:<enc>:<item>")
var nodes := {}
var session := {}
var tracker: QuestTracker
var checkpoint: GenerationClient
var goal: GoalObjective
var policy: CheckpointPolicy
var adventure_start: AdventureStart
var event_log: Array = []
var _region_request := {}
var _blocked_cache := {}


func _ready() -> void:
	applier = AtomicPatchApplier.new(WorldRegistry, self)
	WorldRegistry.pre_commit_hooks.append(_derive_state)
	WorldRegistry.experiment_reset_done.connect(_on_reset)
	tracker = QuestTracker.new()
	tracker.name = "QuestTracker"
	add_child(tracker)
	checkpoint = GenerationClient.new()
	checkpoint.name = "CheckpointClient"
	var url := OS.get_environment("FYP_BACKEND_URL")
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--backend="):
			url = a.substr(10)
	if url != "":
		checkpoint.base_url = url
	add_child(checkpoint)
	# After _derive_state, so orb records see the inventory that this commit produces.
	goal = GoalObjective.new()
	goal.name = "GoalObjective"
	add_child(goal)
	policy = CheckpointPolicy.new()
	policy.name = "CheckpointPolicy"
	add_child(policy)
	adventure_start = AdventureStart.new()
	adventure_start.name = "AdventureStart"
	add_child(adventure_start)


func _on_reset(_generation: int) -> void:
	applier.cancel_all("experiment_reset")
	_close_session()
	_blocked_cache = {}
	for n in nodes.values():
		if is_instance_valid(n):
			n.queue_free()
	nodes = {}
	event_log = []
	_region_request = {}


# --- capability registries ----------------------------------------------------------

func npc_prefabs() -> Array:
	var out := NPC_PREFABS.keys()
	out.sort()
	return out


func tile_themes() -> Array:
	return RegionBuilder.THEMES.keys()


func enemy_prefabs() -> Array:
	return ENEMY_SCENES.keys()


# --- region entry and node sync ------------------------------------------------------

func on_region_entered(root: Node, rid: String) -> void:
	_close_session()
	level_root = root
	region_id = rid
	nodes = {}
	var defs: Dictionary = WorldRegistry.content_definitions
	var rt := _runtime_now()
	for spec in desired_specs(rid, defs, rt):
		var node := build_node(spec, defs, rt)
		if node:
			root.add_child(node)
			nodes[spec.key] = node


func _runtime_now() -> Dictionary:
	return {"world_flags": WorldRegistry.world_flags, "npc_runtime": WorldRegistry.npc_runtime,
		"quest_runtime": WorldRegistry.quest_runtime, "encounter_runtime": WorldRegistry.encounter_runtime}


func origin_of(rid: String) -> Vector2:
	return WorldRegistry.catalog.geometry[rid].origin if WorldRegistry.catalog.geometry.has(rid) else Vector2.ZERO


func is_static_region(rid: String) -> bool:
	return WorldRegistry.catalog.geometry.has(rid)


## Generated objects that should exist in region `rid` for the given state.
func desired_specs(rid: String, defs: Dictionary, rt: Dictionary) -> Array:
	var out: Array = []
	var static_defs: Dictionary = WorldRegistry.catalog.content_definitions
	var region: Dictionary = defs.get("regions", {}).get(rid, {})
	if region.is_empty():
		return out
	var npc_ids: Array = defs.get("npcs", {}).keys()
	npc_ids.sort()
	for id in npc_ids:
		var npc: Dictionary = defs.npcs[id]
		var r: Dictionary = rt.npc_runtime.get(id, {})
		if npc.get("status", "active") != "active" or r.get("alive", true) != true:
			continue
		if r.get("region_id", npc.get("home_region_id", "")) != rid:
			continue
		var cell = r.get("position") if r.has("position") else npc.get("default_position", {"x": 0, "y": 0})
		out.append({"key": "npc:" + id, "kind": "npc", "id": id, "cell": cell, "sig": _sig([npc, cell, rid])})
	var exit_ids: Array = region.get("exits", {}).keys()
	exit_ids.sort()
	var static_exits: Dictionary = static_defs.get("regions", {}).get(rid, {}).get("exits", {})
	for exit_id in exit_ids:
		if static_exits.has(exit_id):
			continue
		var exit_def: Dictionary = region.exits[exit_id]
		var target: String = exit_def.target_region_id
		var destination: String = defs.regions.get(target, {}).get("name", target)
		out.append({"key": "exit:%s:%s" % [rid, exit_id], "kind": "exit", "id": exit_id,
			"destination": destination, "sig": _sig([exit_def, destination])})
	var enc_ids: Array = defs.get("encounters", {}).keys()
	enc_ids.sort()
	for enc_id in enc_ids:
		var enc: Dictionary = defs.encounters[enc_id]
		if enc.get("region_id", "") != rid:
			continue
		var er: Dictionary = rt.encounter_runtime.get(enc_id, {})
		if er.get("defeated", false) == true:
			for item_id in enc.get("loot_table", []):
				if rt.world_flags.get(loot_flag(enc_id, item_id), false) != true and defs.get("items", {}).has(item_id):
					out.append({"key": "loot:%s:%s" % [enc_id, item_id], "kind": "loot", "enc": enc_id, "id": item_id,
						"sig": _sig(defs.items[item_id])})
			continue
		if static_defs.get("encounters", {}).has(enc_id) or enc.get("status", "active") != "active":
			continue
		var n := 0
		for group in enc.get("enemies", []):
			for i in int(group.get("count", 1)):
				out.append({"key": "enc:%s:%d" % [enc_id, n], "kind": "enemy", "id": enc_id, "index": n, "group": group,
					"sig": _sig([enc, n])})
				n += 1
	return out


func _sig(v: Variant) -> String:
	return CanonicalHash.plain_json(v).get("text", "")


static func loot_flag(enc_id: String, item_id: String) -> String:
	return "%s%s__%s" % [LOOT_FLAG, enc_id, item_id]


func build_node(spec: Dictionary, defs: Dictionary, _rt: Dictionary) -> Node:
	var rid := region_id
	var origin := origin_of(rid)
	var node: Node = null
	match spec.kind:
		"npc":
			var npc: Dictionary = defs.npcs[spec.id]
			var prefab: Dictionary = NPC_PREFABS.get(npc.get("archetype_prefab", ""), {})
			if prefab.is_empty():
				return null
			var actor: NpcActor = (load(prefab.scene) as PackedScene).instantiate()
			actor.setup(spec.id, str(npc.get("name", spec.id)), prefab.tint)
			actor.position = RegionBuilder.cell_center(spec.cell, origin)
			WorldRegistry.note_capability("valid_npc_prefabs", npc.get("archetype_prefab"))
			node = actor
		"exit":
			var ex: Dictionary = defs.regions[rid].exits[spec.id]
			node = DynamicExit.create(rid, spec.id, ex.entry_coords, origin, spec.destination)
		"enemy":
			var enc: Dictionary = defs.encounters[spec.id]
			var anchor: Dictionary = defs.regions[rid].get("poi_anchors", {}).get(enc.get("trigger_anchor", ""), {})
			if anchor.is_empty():
				return null
			var scene_path: String = ENEMY_SCENES.get(spec.group.get("archetype_prefab", ""), "")
			if scene_path == "":
				return null
			var enemy: Node2D = (load(scene_path) as PackedScene).instantiate()
			enemy.name = "Enc_%s_%d" % [spec.id, spec.index]
			enemy.set_meta(WorldRegistry.ENCOUNTER_META, spec.id)
			var cells := enemy_cells(rid, anchor, spec.index + 1, defs)
			if cells.size() <= spec.index:
				enemy.free()
				return null
			enemy.position = RegionBuilder.cell_center(cells[spec.index], origin)
			enemy.ready.connect(_configure_enemy.bind(enemy, int(spec.group.get("hp", 1)), int(spec.group.get("damage", 1))),
				CONNECT_ONE_SHOT)
			WorldRegistry.note_capability("valid_enemy_prefabs", spec.group.get("archetype_prefab"))
			node = enemy
		"loot":
			var enc: Dictionary = defs.encounters[spec.enc]
			var anchor: Dictionary = defs.regions[rid].get("poi_anchors", {}).get(enc.get("trigger_anchor", ""), {})
			var pickup := DynamicPickup.create(spec.enc, defs.items[spec.id], loot_flag(spec.enc, spec.id))
			WorldRegistry.note_capability("valid_item_prefabs", defs.items[spec.id].get("archetype_prefab"))
			var idx: int = enc.get("loot_table", []).find(spec.id)
			pickup.position = RegionBuilder.cell_center(anchor if not anchor.is_empty() else defs.regions[rid].spawn_point, origin) \
				+ Vector2(24 * idx, 20)
			node = pickup
	if node:
		node.set_meta("fyp_key", spec.key)
		node.set_meta("fyp_sig", spec.sig)
	return node


func _configure_enemy(enemy: Node, hp: int, damage: int) -> void:
	var health: Health = enemy.get("health")
	if health and health.health_data:
		health.health_data.max_health = hp
		health.health_data.health = hp
	var hitbox := enemy.get_node_or_null("Hitbox")
	if hitbox is HitBox:
		hitbox.damage_amount = damage


# --- staging / attach (AtomicPatchApplier) -----------------------------------------

func stage_candidate(cand: Dictionary, s1: Dictionary, changes: Dictionary) -> Dictionary:
	var errors := compat_errors(cand, s1, changes)
	if not errors.is_empty():
		return {"ok": false, "errors": errors, "staged": {}}
	var staged := {"region_id": region_id, "nodes": {}, "desired": []}
	if is_instance_valid(level_root) and region_id != "":
		var defs: Dictionary = cand.content_definitions
		var rt: Dictionary = cand.runtime_state
		for spec in desired_specs(region_id, defs, rt):
			staged.desired.append(spec.key)
			var cur = nodes.get(spec.key)
			if is_instance_valid(cur) and cur.get_meta("fyp_sig", "") == spec.sig:
				continue
			var node := build_node(spec, defs, rt)
			if node == null:
				discard_staged(staged)
				return {"ok": false, "errors": ["cannot build %s" % spec.key], "staged": {}}
			staged.nodes[spec.key] = node
	return {"ok": true, "errors": [], "staged": staged}


func discard_staged(staged: Dictionary) -> void:
	for n in staged.get("nodes", {}).values():
		if is_instance_valid(n) and not n.is_inside_tree():
			n.free()
	staged["nodes"] = {}


func attach_staged(staged: Dictionary, _changes: Dictionary) -> Dictionary:
	var out := {"ok": true, "added": [], "hidden": [], "errors": []}
	if staged.is_empty() or staged.get("region_id", "") != region_id or not is_instance_valid(level_root):
		discard_staged(staged)
		return out
	for key in nodes:
		var old = nodes[key]
		if is_instance_valid(old) and (staged.nodes.has(key) or not staged.desired.has(key)):
			_set_live(old, false)
			out.hidden.append([key, old])
	for key in staged.nodes:
		var n: Node = staged.nodes[key]
		level_root.add_child(n)
		out.added.append([key, n])
	staged.nodes = {}
	return out


func detach_attached(a: Dictionary) -> void:
	for pair in a.get("added", []):
		if is_instance_valid(pair[1]):
			pair[1].queue_free()
	for pair in a.get("hidden", []):
		if is_instance_valid(pair[1]):
			_set_live(pair[1], true)


func finalize_attach(a: Dictionary) -> void:
	for pair in a.get("hidden", []):
		nodes.erase(pair[0])
		if is_instance_valid(pair[1]):
			pair[1].queue_free()
	for pair in a.get("added", []):
		nodes[pair[0]] = pair[1]
	tracker.refresh()


func _set_live(n: Node, live: bool) -> void:
	if n is CanvasItem:
		n.visible = live
	n.process_mode = Node.PROCESS_MODE_INHERIT if live else Node.PROCESS_MODE_DISABLED


# --- runtime compatibility ------------------------------------------------------------

func compat_errors(cand: Dictionary, s1: Dictionary, changes: Dictionary) -> Array:
	var errors: Array = []
	var defs: Dictionary = cand.content_definitions
	var s1defs: Dictionary = s1.content_definitions
	var static_defs: Dictionary = WorldRegistry.catalog.content_definitions
	for dom in PatchSemantics.DOMAINS:
		var ch: Dictionary = changes.get(dom, {})
		for id in ch.get("removed", []):
			if static_defs.get(dom, {}).has(id):
				errors.append("STATIC_CONTENT_NOT_REMOVABLE: %s.%s belongs to a shipped level" % [dom, id])
		for id in ch.get("updated", []):
			if static_defs.get(dom, {}).has(id):
				errors.append_array(_static_update_errors(dom, id, s1defs[dom][id], defs[dom][id]))
		for id in ch.get("created", []) + ch.get("updated", []):
			if static_defs.get(dom, {}).has(id):
				continue
			var e: Dictionary = defs[dom][id]
			match dom:
				"regions": errors.append_array(_region_errors(id, e, defs))
				"npcs": errors.append_array(_npc_errors(id, e, defs))
				"dialogues": errors.append_array(_dialogue_errors(id, e, defs))
				"quests": errors.append_array(_quest_errors(id, e, defs))
				"encounters": errors.append_array(_encounter_errors(id, e, defs))
				"items": errors.append_array(_item_errors(id, e))
				"world_events": errors.append_array(_event_errors(id, e, defs))
	for id in cand.runtime_state.get("npc_runtime", {}):
		var r: Dictionary = cand.runtime_state.npc_runtime[id]
		if CanonicalHash.plain_json(r).text == CanonicalHash.plain_json(s1.runtime_state.get("npc_runtime", {}).get(id)).text:
			continue
		if not _cell_free(r.get("region_id", ""), r.get("position", {}), defs):
			errors.append("npc_runtime.%s.position %s is not a free cell of %s" % [id, str(r.get("position")), r.get("region_id", "")])
	errors.sort()
	return errors


func _static_update_errors(dom: String, id: String, before: Dictionary, after: Dictionary) -> Array:
	var errors: Array = []
	var allowed: Array = STATIC_MUTABLE_FIELDS.get(dom, [])
	var keys := {}
	for k in before: keys[k] = true
	for k in after: keys[k] = true
	for k in keys:
		var same: bool = CanonicalHash.plain_json(before.get(k)).text == CanonicalHash.plain_json(after.get(k)).text
		if same:
			continue
		if not allowed.has(k):
			errors.append("STATIC_FIELD_NOT_RUNTIME_MUTABLE: %s.%s.%s is fixed by the shipped level" % [dom, id, k])
		elif k in ["exits", "poi_anchors"]:
			var b: Dictionary = before.get(k, {})
			var a: Dictionary = after.get(k, {})
			for sub in b:
				if not a.has(sub) or CanonicalHash.plain_json(a[sub]).text != CanonicalHash.plain_json(b[sub]).text:
					errors.append("STATIC_FIELD_NOT_RUNTIME_MUTABLE: %s.%s.%s.%s exists in the shipped level" % [dom, id, k, sub])
			for sub in a:
				if b.has(sub):
					continue
				var cell = a[sub].get("entry_coords") if k == "exits" else a[sub]
				if not _cell_free(id, cell, WorldRegistry.content_definitions):
					errors.append("%s.%s.%s.%s at %s is not a free cell of the shipped level" % [dom, id, k, sub, str(cell)])
				if k == "exits":
					errors.append_array(_exit_errors(id, sub, a[sub], {"regions": {id: after}}))
	return errors


func _region_errors(id: String, region: Dictionary, defs: Dictionary) -> Array:
	var errors: Array = []
	var p := RegionBuilder.plan(region)
	if not p.ok:
		return p.errors.map(func(e): return "regions.%s: %s" % [id, e])
	var extra := {}
	for npc_id in defs.get("npcs", {}):
		var npc: Dictionary = defs.npcs[npc_id]
		if npc.get("home_region_id", "") == id:
			extra["npc " + npc_id] = npc.get("default_position", {})
	for e in RegionBuilder.reachability_errors(region, p, extra):
		errors.append("regions.%s: %s" % [id, e])
	for exit_id in region.get("exits", {}):
		errors.append_array(_exit_errors(id, exit_id, region.exits[exit_id], defs))
	return errors


func _exit_errors(rid: String, exit_id: String, ex: Dictionary, defs: Dictionary) -> Array:
	var errors: Array = []
	var cond = ex.get("unlock_condition")
	if cond != null:
		var r := ConditionExecutor.check(cond)
		if r.status != ConditionExecutor.SATISFIED:
			errors.append("regions.%s.exits.%s.unlock_condition: %s" % [rid, exit_id, r.detail])
	var target: String = ex.get("target_region_id", "")
	var target_def: Dictionary = defs.get("regions", {}).get(target, WorldRegistry.content_definitions.get("regions", {}).get(target, {}))
	if not is_static_region(target) and not target_def.is_empty():
		var tp := RegionBuilder.plan(target_def)
		var cell = RegionBuilder._cell(ex.get("target_spawn"), tp.get("w", 0), tp.get("h", 0)) if tp.ok else null
		if cell == null or tp.blocked.has(cell):
			errors.append("regions.%s.exits.%s.target_spawn is not walkable in %s" % [rid, exit_id, target])
	return errors


func _npc_errors(id: String, npc: Dictionary, defs: Dictionary) -> Array:
	var errors: Array = []
	if not NPC_PREFABS.has(npc.get("archetype_prefab", "")):
		errors.append("npcs.%s: archetype_prefab '%s' has no scene" % [id, npc.get("archetype_prefab", "")])
	if not _cell_free(npc.get("home_region_id", ""), npc.get("default_position", {}), defs):
		errors.append("npcs.%s: default_position %s is not a free cell of %s" % [id, str(npc.get("default_position")), npc.get("home_region_id", "")])
	return errors


func _dialogue_errors(id: String, dlg: Dictionary, defs: Dictionary) -> Array:
	var errors: Array = []
	var b := DialogueAdapter.build(dlg)
	if not b.ok:
		return b.errors.map(func(e): return "dialogues.%s: %s" % [id, e])
	var c := DialogueAdapter.compile(b.source)
	if not c.ok:
		errors.append("dialogues.%s: compiled source rejected by Dialogue Manager: %s" % [id, c.errors])
	for nid in dlg.get("nodes", {}):
		for ch in dlg.nodes[nid].get("choices", []):
			if ch.get("condition") != null:
				var r := ConditionExecutor.check(ch.condition)
				if r.status != ConditionExecutor.SATISFIED:
					errors.append("dialogues.%s.%s.%s.condition: %s" % [id, nid, ch.get("id", "?"), r.detail])
			for e in ch.get("effects", []):
				var err := _effect_error(e, defs)
				if err != "":
					errors.append("dialogues.%s.%s.%s.effects: %s" % [id, nid, ch.get("id", "?"), err])
	return errors


func _quest_errors(id: String, q: Dictionary, _defs: Dictionary) -> Array:
	var errors: Array = []
	if q.get("objectives", {}).is_empty():
		errors.append("quests.%s: no objectives" % id)
	for o in q.get("objectives", {}):
		var r := ConditionExecutor.check(q.objectives[o].get("completion_condition"))
		if r.status != ConditionExecutor.SATISFIED:
			errors.append("quests.%s.objectives.%s: %s" % [id, o, r.detail])
	if q.get("failure_condition") != null:
		var r := ConditionExecutor.check(q.failure_condition)
		if r.status != ConditionExecutor.SATISFIED:
			errors.append("quests.%s.failure_condition: %s" % [id, r.detail])
	var gold = q.get("rewards", {}).get("gold", 0)
	if typeof(gold) != TYPE_INT or gold < 0 or gold > MAX_REWARD_GOLD:
		errors.append("quests.%s.rewards.gold must be 0..%d" % [id, MAX_REWARD_GOLD])
	return errors


func _encounter_errors(id: String, enc: Dictionary, defs: Dictionary) -> Array:
	var errors: Array = []
	var total := 0
	for g in enc.get("enemies", []):
		if not ENEMY_SCENES.has(g.get("archetype_prefab", "")):
			errors.append("encounters.%s: enemy prefab '%s' has no scene" % [id, g.get("archetype_prefab", "")])
		total += int(g.get("count", 1))
	if total < 1 or total > MAX_ENEMIES_PER_ENCOUNTER:
		errors.append("encounters.%s: %d enemies (1..%d supported)" % [id, total, MAX_ENEMIES_PER_ENCOUNTER])
	if enc.get("leader_npc_id") != null:
		errors.append("encounters.%s: leader_npc_id combatants are not implemented" % id)
	var region: Dictionary = defs.get("regions", {}).get(enc.get("region_id", ""), {})
	var anchor = region.get("poi_anchors", {}).get(enc.get("trigger_anchor", ""))
	if anchor == null or not _cell_free(enc.get("region_id", ""), anchor, defs):
		errors.append("encounters.%s: trigger_anchor is not a free cell" % id)
	elif enemy_cells(enc.get("region_id", ""), anchor, total, defs).size() < total:
		errors.append("encounters.%s: fewer than %d free cells within %d of the anchor" % [id, total, ENEMY_SPREAD])
	return errors


## One free cell per enemy, nearest to the anchor first (Chebyshev rings, then y, x).
## Shipped hitboxes damage every other HurtBox, so enemies never share a cell.
func enemy_cells(rid: String, anchor: Dictionary, count: int, defs: Dictionary) -> Array:
	var exits := {}
	for ex in defs.get("regions", {}).get(rid, {}).get("exits", {}).values():
		exits["%d:%d" % [ex.entry_coords.x, ex.entry_coords.y]] = true
	var out: Array = []
	for ring in ENEMY_SPREAD + 1:
		for dy in range(-ring, ring + 1):
			for dx in range(-ring, ring + 1):
				if maxi(absi(dx), absi(dy)) != ring:
					continue
				var cell := {"x": int(anchor.x) + dx, "y": int(anchor.y) + dy}
				if exits.has("%d:%d" % [cell.x, cell.y]) or not _cell_free(rid, cell, defs):
					continue
				out.append(cell)
				if out.size() >= count:
					return out
	return out


func _item_errors(id: String, item: Dictionary) -> Array:
	var errors: Array = []
	if not WorldRegistry.catalog.item_prefabs.has(item.get("archetype_prefab", "")):
		errors.append("items.%s: archetype_prefab '%s' has no scene" % [id, item.get("archetype_prefab", "")])
	if not item.get("effects", []).is_empty():
		errors.append("items.%s: item use effects are not implemented (no use-item action exists)" % id)
	return errors


func _event_errors(id: String, ev: Dictionary, defs: Dictionary) -> Array:
	var errors: Array = []
	if ev.get("trigger_condition") != null:
		var r := ConditionExecutor.check(ev.trigger_condition)
		if r.status != ConditionExecutor.SATISFIED:
			errors.append("world_events.%s.trigger_condition: %s" % [id, r.detail])
	for e in ev.get("effects", []):
		var err := _effect_error(e, defs)
		if err != "":
			errors.append("world_events.%s.effects: %s" % [id, err])
	var delay = ev.get("delay_turns", 0)
	if typeof(delay) != TYPE_INT or delay < 0:
		errors.append("world_events.%s.delay_turns must be a non-negative integer" % id)
	return errors


func _effect_error(e: Variant, defs: Dictionary) -> String:
	var err := EffectExecutor.check(e)
	if err != "":
		return err
	if e.op == "set_flag" and EffectExecutor.protected_flag_reason(e.key) != "":
		return "set_flag key '%s' is reserved or protected" % e.key
	if e.op == "unlock_exit" and not defs.get("regions", {}).get(e.region_id, {}).get("exits", {}).has(e.exit_id):
		return "unlock_exit names a missing exit %s.%s" % [e.region_id, e.exit_id]
	return ""


## A grid cell of `rid` that is inside the grid and not covered by walls.
func _cell_free(rid: String, cell: Variant, defs: Dictionary) -> bool:
	if not cell is Dictionary or typeof(cell.get("x")) != TYPE_INT or typeof(cell.get("y")) != TYPE_INT:
		return false
	if is_static_region(rid):
		var g: Dictionary = WorldRegistry.catalog.geometry[rid]
		if cell.x < 0 or cell.y < 0 or cell.x >= g.size.x or cell.y >= g.size.y:
			return false
		var key := "%s:%d:%d" % [rid, cell.x, cell.y]
		if not _blocked_cache.has(key):
			var scene: String = WorldRegistry.catalog.region_spec(rid).get("scene", "")
			_blocked_cache[key] = RegionBuilder.static_cell_blocked(scene, g.origin, cell)
		return not _blocked_cache[key]
	var region: Dictionary = defs.get("regions", {}).get(rid, {})
	if region.is_empty():
		return false
	var p := RegionBuilder.plan(region)
	if not p.ok:
		return false
	var c = RegionBuilder._cell(cell, p.w, p.h)
	return c != null and not p.blocked.has(c)


# --- derived state (WorldRegistry pre-commit hook) ----------------------------------

func _derive_state(token: int) -> void:
	_update_quests(token)
	_evaluate_events(token)
	_update_quests(token)


func _update_quests(token: int) -> void:
	var defs: Dictionary = WorldRegistry.content_definitions
	var ids: Array = WorldRegistry.quest_runtime.keys()
	ids.sort()
	for q in ids:
		var rt: Dictionary = WorldRegistry.quest_runtime[q]
		var quest: Dictionary = defs.get("quests", {}).get(q, {})
		if rt.get("state", "") != "in_progress" or quest.get("status", "active") != "active":
			continue
		var state := WorldRegistry.live_state()
		var obj_ids: Array = quest.get("objectives", {}).keys()
		obj_ids.sort()
		for o in obj_ids:
			if rt.get("completed_objectives", []).has(o):
				continue
			var r := ConditionExecutor.evaluate(quest.objectives[o].get("completion_condition"), state)
			if r.status == ConditionExecutor.SATISFIED:
				var done: Array = rt.get("completed_objectives", []).duplicate()
				done.append(o)
				rt["completed_objectives"] = done
				WorldRegistry.add_refs(token, [q])
				WorldRegistry.add_note(token, "任务「%s」目标完成：%s" % [quest.get("title", q), quest.objectives[o].get("description", o)])
		if quest.get("failure_condition") != null:
			var f := ConditionExecutor.evaluate(quest.failure_condition, WorldRegistry.live_state())
			if f.status == ConditionExecutor.SATISFIED:
				rt["state"] = "failed"
				WorldRegistry.add_refs(token, [q])
				WorldRegistry.add_note(token, "任务「%s」失败" % quest.get("title", q))


func _evaluate_events(token: int) -> void:
	var defs: Dictionary = WorldRegistry.content_definitions
	var next_version: int = WorldRegistry.world_version + 1
	var firings := 0
	var ids: Array = defs.get("world_events", {}).keys()
	ids.sort()
	for depth in MAX_EVENT_DEPTH + 1:
		var fired := 0
		for ev_id in ids:
			var ev: Dictionary = defs.world_events[ev_id]
			var flag: String = EVENT_FLAG + ev_id
			var st = WorldRegistry.world_flags.get(flag)
			var pending: bool = typeof(st) == TYPE_STRING and st.begins_with("pending:")
			if ev.get("status", "active") != "active":
				if pending:
					WorldRegistry.world_flags[flag] = "cancelled"
					event_log.append({"event": ev_id, "result": "cancelled", "world_version": next_version})
				continue
			if st != null and not pending:
				continue
			var due := false
			if pending:
				due = next_version >= int(st.get_slice(":", 1))
			else:
				var cond = ev.get("trigger_condition")
				var r := ConditionExecutor.evaluate(cond, WorldRegistry.live_state()) if cond != null else {"status": ConditionExecutor.SATISFIED}
				if r.status != ConditionExecutor.SATISFIED:
					continue
				var delay := int(ev.get("delay_turns", 0))
				if delay > 0:
					WorldRegistry.world_flags[flag] = "pending:%d" % (next_version + delay)
					event_log.append({"event": ev_id, "result": "scheduled", "due": next_version + delay})
					continue
				due = true
			if not due:
				continue
			if depth == MAX_EVENT_DEPTH or firings >= MAX_EVENT_FIRINGS:
				WorldRegistry._diag("EVENT_BUDGET_EXCEEDED", "%s not fired (depth %d, firings %d)" % [ev_id, depth, firings])
				event_log.append({"event": ev_id, "result": "budget_exceeded", "depth": depth, "firings": firings})
				return
			var res := EffectExecutor.execute(ev.get("effects", []), {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": token,
				"idempotency_key": "evt:" + ev_id})
			WorldRegistry.world_flags[flag] = "fired" if res.ok else "failed:" + str(res.error)
			WorldRegistry.add_refs(token, [ev_id])
			WorldRegistry.add_note(token, ("世界事件「%s」发生" if res.ok else "世界事件「%s」未能生效") % ev.get("title", ev_id))
			event_log.append({"event": ev_id, "result": "fired" if res.ok else "failed", "error": res.error, "depth": depth,
				"world_version": next_version})
			firings += 1
			fired += 1
		if fired == 0:
			return


# --- dialogue --------------------------------------------------------------------

func talk_to(npc_id: String) -> bool:
	if not session.is_empty() or WorldRegistry.has_pending():
		return false
	var defs: Dictionary = WorldRegistry.content_definitions
	var npc: Dictionary = defs.get("npcs", {}).get(npc_id, {})
	if npc.is_empty() or npc.get("status", "active") != "active" \
			or WorldRegistry.npc_runtime.get(npc_id, {}).get("alive", true) != true:
		return false
	var dlg: Dictionary = defs.get("dialogues", {}).get(npc.get("active_dialogue_id", ""), {})
	if dlg.is_empty() or dlg.get("status", "active") != "active":
		dlg = {"id": "", "entry_node": "start", "nodes": {"start": {"text": "……", "choices": []}}}
	var injected := _injected_choices(npc_id, npc)
	if not injected.is_empty():
		injected.append({"text": "离开", "kind": "leave"})
	var b := DialogueAdapter.build(dlg, injected)
	if not b.ok:
		WorldRegistry._diag("DIALOGUE_BUILD_FAILED", "%s: %s" % [npc_id, b.errors])
		return false
	var c := DialogueAdapter.compile(b.source)
	if not c.ok:
		WorldRegistry._diag("DIALOGUE_COMPILE_FAILED", "%s: %s" % [npc_id, c.errors])
		return false
	var bridge := DialogueAdapter.Bridge.new()
	bridge.speaker = str(npc.get("name", npc_id))
	bridge.texts = b.texts
	bridge.allowed = _choice_allowed
	bridge.picked = _choice_picked
	session = {"npc_id": npc_id, "dialogue_id": dlg.get("id", ""), "choices": b.choices, "bridge": bridge,
		"resource": c.resource, "results": []}
	if is_instance_valid(Globals.player):
		Globals.player.lock_controls()
	DialogueManager.dialogue_ended.connect(_on_dialogue_ended)
	session.balloon = DialogueManager.show_dialogue_balloon(c.resource, b.entry_title, [bridge])
	return true


func _injected_choices(npc_id: String, npc: Dictionary) -> Array:
	var out: Array = []
	var defs: Dictionary = WorldRegistry.content_definitions
	var qids: Array = defs.get("quests", {}).keys()
	qids.sort()
	for q in qids:
		var quest: Dictionary = defs.quests[q]
		if quest.get("giver_npc_id", "") != npc_id or quest.get("status", "active") != "active":
			continue
		var state: String = WorldRegistry.quest_runtime.get(q, {}).get("state", "not_started")
		if state == "not_started":
			out.append({"text": "接受任务：" + str(quest.get("title", q)), "kind": "quest_accept", "data": {"quest_id": q}})
		elif state == "in_progress":
			out.append({"text": "提交任务：" + str(quest.get("title", q)), "kind": "quest_turn_in", "data": {"quest_id": q}})
	for item_id in npc.get("inventory_stock", []):
		var item: Dictionary = defs.get("items", {}).get(item_id, {})
		if item.get("status", "active") == "active" and int(item.get("value_gold", 0)) > 0:
			out.append({"text": "购买%s（%d金币）" % [item.get("name", item_id), int(item.value_gold)], "kind": "buy",
				"data": {"item_id": item_id, "price": int(item.value_gold)}})
	return out


func _choice_allowed(i: int) -> bool:
	if session.is_empty() or i < 0 or i >= session.choices.size():
		return false
	var ch: Dictionary = session.choices[i]
	match ch.kind:
		"authored":
			var cond = ch.choice.get("condition")
			return cond == null or ConditionExecutor.evaluate(cond, WorldRegistry.live_state()).status == ConditionExecutor.SATISFIED
		"quest_accept":
			return quest_can_accept(ch.data.quest_id)
		"quest_turn_in":
			return quest_ready(ch.data.quest_id)
		"buy":
			return Globals.inventory.coins >= int(ch.data.price)
		"leave":
			return true
	return false


func _choice_picked(i: int) -> void:
	if session.is_empty() or i < 0 or i >= session.choices.size():
		return
	var ch: Dictionary = session.choices[i]
	var npc_id: String = session.npc_id
	var result := {}
	match ch.kind:
		"authored":
			result = _pick_authored(npc_id, ch)
		"quest_accept":
			result = accept_quest(ch.data.quest_id)
		"quest_turn_in":
			result = turn_in_quest(ch.data.quest_id)
		"buy":
			result = _buy(npc_id, ch.data.item_id, int(ch.data.price))
		"leave":
			result = {"ok": true, "kind": "leave"}
	result["choice_kind"] = ch.kind
	session.results.append(result)


func _pick_authored(npc_id: String, ch: Dictionary) -> Dictionary:
	var npc_name := str(WorldRegistry.content_definitions.npcs.get(npc_id, {}).get("name", npc_id))
	var txn := WorldRegistry.begin_action("dialogue_choice", [npc_id, session.dialogue_id])
	if txn == 0:
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	var summary := "玩家与%s对话，选择「%s」" % [npc_name, ch.text]
	var cond = ch.choice.get("condition")
	if cond != null and ConditionExecutor.evaluate(cond, WorldRegistry.live_state()).status != ConditionExecutor.SATISFIED:
		WorldRegistry.fail_action(txn, summary + "，但条件已不满足")
		return {"ok": false, "error": "CONDITION_NOT_SATISFIED"}
	var effects: Array = ch.choice.get("effects", [])
	if not effects.is_empty():
		var res := EffectExecutor.execute(effects, {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn})
		if not res.ok:
			WorldRegistry.fail_action(txn, summary + "，效果未执行（%s）" % res.error)
			return {"ok": false, "error": res.error, "detail": res.get("detail", "")}
	WorldRegistry.add_refs(txn, [npc_id])
	var c := WorldRegistry.commit_action(txn, summary, true)
	return {"ok": true, "commit": c}


func _buy(npc_id: String, item_id: String, price: int) -> Dictionary:
	var defs: Dictionary = WorldRegistry.content_definitions
	var txn := WorldRegistry.begin_action("dialogue_choice", [npc_id, item_id])
	if txn == 0:
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	var item_name := str(defs.items.get(item_id, {}).get("name", item_id))
	var res := EffectExecutor.execute([{"op": "modify_gold", "delta": -price}, {"op": "give_item", "item_id": item_id, "quantity": 1}],
		{"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn})
	if not res.ok:
		WorldRegistry.fail_action(txn, "玩家无法购买%s（%s）" % [item_name, res.error])
		return {"ok": false, "error": res.error}
	WorldRegistry.add_refs(txn, [npc_id, item_id])
	return {"ok": true, "commit": WorldRegistry.commit_action(txn, "玩家向%s购买了%s" % [defs.npcs[npc_id].name, item_name])}


func _on_dialogue_ended(resource: Resource) -> void:
	if not session.is_empty() and session.resource == resource:
		_close_session()


func _close_session() -> void:
	if DialogueManager.dialogue_ended.is_connected(_on_dialogue_ended):
		DialogueManager.dialogue_ended.disconnect(_on_dialogue_ended)
	if not session.is_empty():
		if is_instance_valid(session.get("balloon")):
			session.balloon.queue_free()
		if is_instance_valid(Globals.player):
			Globals.player.unlock_controls()
	session = {}


# --- quests -------------------------------------------------------------------------

func quest_can_accept(q: String) -> bool:
	return quest_can_accept_in(q, WorldRegistry.live_state())


func quest_can_accept_in(q: String, state: Dictionary, expected_giver: String = "") -> bool:
	var defs: Dictionary = state.content_definitions
	var quest: Dictionary = defs.get("quests", {}).get(q, {})
	var quests: Dictionary = state.runtime_state.quest_runtime
	if quest.is_empty() or quest.get("status", "active") != "active":
		return false
	if quests.get(q, {}).get("state", "not_started") != "not_started":
		return false
	var giver: String = quest.get("giver_npc_id", "")
	if expected_giver != "" and giver != expected_giver:
		return false
	if giver != "" and ConditionExecutor.evaluate({"predicate": "npc_alive", "npc_id": giver}, state).status != ConditionExecutor.SATISFIED:
		return false
	for pre in quest.get("prerequisite_quest_ids", []):
		if quests.get(pre, {}).get("state", "") != "completed":
			return false
	return true


func quest_ready(q: String) -> bool:
	var quest: Dictionary = WorldRegistry.content_definitions.get("quests", {}).get(q, {})
	var rt: Dictionary = WorldRegistry.quest_runtime.get(q, {})
	if quest.is_empty() or rt.get("state", "") != "in_progress":
		return false
	for o in quest.get("objectives", {}):
		if quest.objectives[o].get("optional", false) != true and not rt.get("completed_objectives", []).has(o):
			return false
	return true


func accept_quest(q: String) -> Dictionary:
	var quest: Dictionary = WorldRegistry.content_definitions.get("quests", {}).get(q, {})
	var txn := WorldRegistry.begin_action("quest_accepted", [q, quest.get("giver_npc_id", "")])
	if txn == 0:
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	if not quest_can_accept(q):
		WorldRegistry.fail_action(txn, "玩家无法接受任务「%s」" % quest.get("title", q))
		return {"ok": false, "error": "QUEST_NOT_AVAILABLE"}
	WorldRegistry.quest_runtime[q] = {"state": "in_progress", "completed_objectives": []}
	WorldRegistry.add_refs(txn, [q, quest.get("giver_npc_id", "")])
	return {"ok": true, "commit": WorldRegistry.commit_action(txn, "玩家接受了任务「%s」" % quest.get("title", q))}


## Completion and reward are one transaction; `completed` therefore implies the
## reward was granted, and a second turn-in is impossible.
func turn_in_quest(q: String) -> Dictionary:
	var quest: Dictionary = WorldRegistry.content_definitions.get("quests", {}).get(q, {})
	var txn := WorldRegistry.begin_action("quest_completed", [q, quest.get("giver_npc_id", "")])
	if txn == 0:
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	var title := str(quest.get("title", q))
	if not quest_ready(q):
		WorldRegistry.fail_action(txn, "任务「%s」尚未达成，无法提交" % title)
		return {"ok": false, "error": "QUEST_NOT_READY"}
	var effects: Array = []
	var rewards: Dictionary = quest.get("rewards", {})
	if int(rewards.get("gold", 0)) > 0:
		effects.append({"op": "modify_gold", "delta": int(rewards.gold)})
	for item_id in rewards.get("items", []):
		effects.append({"op": "give_item", "item_id": item_id, "quantity": 1})
	var res := EffectExecutor.execute(effects, {"source": EffectExecutor.AUTHORIZED_GAMEPLAY, "token": txn,
		"idempotency_key": "quest_reward:" + q})
	if not res.ok:
		WorldRegistry.fail_action(txn, "任务「%s」的奖励无法发放（%s），任务保持进行中" % [title, res.error])
		return {"ok": false, "error": res.error}
	WorldRegistry.quest_runtime[q]["state"] = "completed"
	WorldRegistry.add_refs(txn, [q, quest.get("giver_npc_id", "")])
	return {"ok": true, "commit": WorldRegistry.commit_action(txn, "玩家完成任务「%s」并领取奖励" % title)}


# --- encounters -------------------------------------------------------------------

func encounter_cleared_after(enc_id: String, dying: Node) -> bool:
	for key in nodes:
		if not key.begins_with("enc:%s:" % enc_id):
			continue
		var n = nodes[key]
		if is_instance_valid(n) and n != dying and n.is_inside_tree() and n.health and n.health.health_data.health > 0:
			return false
	return true


func on_encounter_defeated(enc_id: String) -> void:
	_spawn_missing(func(spec): return spec.kind == "loot" and spec.enc == enc_id)


func on_encounters_triggered(enc_ids: Array) -> void:
	_spawn_missing(func(spec): return spec.kind == "enemy" and enc_ids.has(spec.id))


func _spawn_missing(filter: Callable) -> void:
	if not is_instance_valid(level_root):
		return
	var defs: Dictionary = WorldRegistry.content_definitions
	var rt := _runtime_now()
	for spec in desired_specs(region_id, defs, rt):
		if not filter.call(spec) or is_instance_valid(nodes.get(spec.key)):
			continue
		var node := build_node(spec, defs, rt)
		if node:
			level_root.add_child.call_deferred(node)
			nodes[spec.key] = node


# --- exits ------------------------------------------------------------------------

func exit_unlocked(rid: String, exit_id: String) -> bool:
	return exit_unlocked_in(rid, exit_id, WorldRegistry.live_state())


func exit_unlocked_in(rid: String, exit_id: String, state: Dictionary) -> bool:
	var ex: Dictionary = state.content_definitions.get("regions", {}).get(rid, {}).get("exits", {}).get(exit_id, {})
	if ex.is_empty():
		return false
	if ex.get("locked", false) != true or state.runtime_state.world_flags.get(EffectExecutor.exit_unlock_flag(rid, exit_id)) == true:
		return true
	if ex.get("lock_item_id") != null and ConditionExecutor.evaluate({"predicate": "has_item", "item_id": ex.lock_item_id}, state).status == ConditionExecutor.SATISFIED:
		return true
	if ex.get("unlock_condition") != null and ConditionExecutor.evaluate(ex.unlock_condition, state).status == ConditionExecutor.SATISFIED:
		return true
	return false


func use_exit(rid: String, exit_id: String) -> Dictionary:
	if not session.is_empty() or WorldRegistry.has_pending():
		return {"ok": false, "error": "BUSY"}
	var defs: Dictionary = WorldRegistry.content_definitions
	var ex: Dictionary = defs.get("regions", {}).get(rid, {}).get("exits", {}).get(exit_id, {})
	if ex.is_empty():
		return {"ok": false, "error": "UNKNOWN_EXIT"}
	var target: String = ex.target_region_id
	var txn := WorldRegistry.begin_action("region_transition", [exit_id])
	if not exit_unlocked(rid, exit_id):
		WorldRegistry.fail_action(txn, "出口被锁住，玩家无法前往%s" % WorldRegistry.region_name_of(target))
		return {"ok": false, "error": "EXIT_LOCKED"}
	if defs.get("regions", {}).get(target, {}).get("status", "active") != "active":
		WorldRegistry.fail_action(txn, "%s目前无法进入" % WorldRegistry.region_name_of(target))
		return {"ok": false, "error": "TARGET_INACTIVE"}
	if is_static_region(target):
		SceneManager.change_scene(WorldRegistry.catalog.region_spec(target).scene)
	else:
		_region_request = {"region_id": target, "spawn": ex.get("target_spawn", {})}
		SceneManager.change_scene(DYNAMIC_REGION_SCENE)
	return {"ok": true, "target": target}


func take_region_request() -> Dictionary:
	var r := _region_request
	_region_request = {}
	return r
