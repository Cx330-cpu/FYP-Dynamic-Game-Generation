extends Node

## Authoritative world state of the running game (Unified Contract v1.2.1).
##
## Gameplay code reports player actions through begin_action()/commit_action().
## A commit diffs runtime_state between the S0 capture and the live S1 state; a
## non-empty diff increments world_version, appends one WorldHistoryEvent and one
## PlayerObservation, and freezes the committed snapshot with its canonical hash.
## Exports always return deep copies of the last committed snapshot.
## Gameplay hooks commit within the call that opened them; a transaction left open
## after that (aborted hook, region change that never spawns a player) is cancelled.
##
## IMP-501: content_definitions is mutable and only changes through
## publish_candidate() (called by AtomicPatchApplier after CAS) which freezes an
## S2_COMMITTED snapshot. Committed runtime state persists across region re-entry.

const CONTRACT_VERSION := "1.2.1"
const STAGE_S0 := "S0_PRE_PLAYER_ACTION"
const STAGE_S1 := "S1_POST_PLAYER_ACTION"
const STAGE_S2 := "S2_COMMITTED"
const MAX_RECENT_EVENTS := 64
const IMMUTABLE_PATHS := [
	"world_history.recent_events",
	"runtime_state.player_state.gold",
	"runtime_state.player_state.inventory",
	"runtime_state.player_state.hp",
]
const CAPABILITY_STATUS := "GODOT_RUNTIME_IMP501: chest/key/coin/orb/key_door/combat/region_transition actions plus NPC dialogue choices, quest accept/turn-in/objectives, dynamic item pickups, dynamic encounters and world events are recorded; content updates are applied by AtomicPatchApplier (CAS, staging, all-or-nothing publish)"
const CHECKPOINT_FOR_ACTION := {
	"chest_open": "item_interaction", "key_pickup": "item_interaction", "coin_pickup": "item_interaction",
	"orb_pickup": "item_interaction", "door_unlock": "item_interaction", "player_damaged": "combat_resolved",
	"enemy_engaged": "combat_resolved", "enemy_defeated": "combat_resolved", "region_transition": "region_transition",
	"region_enter": "region_transition", "dialogue_choice": "dialogue_completed", "quest_accepted": "quest_milestone",
	"quest_completed": "quest_milestone", "item_pickup": "item_interaction", "checkpoint_sync": "manual_debug",
	"opening_completed": "dialogue_completed", "player_respawned": "region_transition", "goal_completed": "manual_debug",
}
## WorldContext.checkpoint_type enum (v1.2.1).
const CHECKPOINT_TYPES := ["quest_milestone", "combat_resolved", "dialogue_completed", "region_transition",
	"world_event_triggered", "item_interaction", "manual_debug"]

const ASYNC_ACTIONS := ["region_transition", "region_enter"]
const ASYNC_TIMEOUT_S := 10.0
const DYNAMIC_REGION_META := "fyp_region_id"
const ENCOUNTER_META := "fyp_encounter_id"

const DEFAULT_CONFIG := {
	"world_id": "world_arcane_quest_001",
	"world_family_id": "wf_arcane_quest",
	"title": "奥术征途",
	"macro_goal": "收集散落在各地牢中的四颗远古宝珠，击败终焉之地的首领并回到圣殿。",
	"epoch_unix": 1767225600,
}

signal committed(snapshot_version: int)
## Emitted after an S2 snapshot is frozen (AtomicPatchApplier publish).
signal content_published(snapshot_version: int)
signal experiment_reset_done(generation: int)

var catalog: WorldCatalog
## Active environment profile (WorldProfiles); fixed for the process unless select_profile() is called.
var profile_id := ""
var profile: Dictionary = {}
var config := DEFAULT_CONFIG.duplicate(true)
var generation := 0
var world_version := 0
var event_seq := 0
var observation_seq := 0
var current_region_id := ""
var content_definitions := {}
var world_flags := {}
var npc_runtime := {}
var quest_runtime := {}
var encounter_runtime := {}
var faction_affinity := {}
var history_events: Array = []
var compressed_count := 0
var observations: Array = []
var content_updates: Array = []
var last_committed: Dictionary = {}
var last_committed_player := {}
var pending: Dictionary = {}
var diagnostics: Array = []
var capability_usage := {}
## Callables run inside commit_action while the transaction is still open, so that
## derived state (quest objectives, world events) commits atomically with its cause.
var pre_commit_hooks: Array[Callable] = []
var _applied_effect_keys := {}
var _awaiting_baseline := true
var _token_seq := 0
var _in_hooks := false
var _respawn_pending := false


func _ready() -> void:
	_load_profile(WorldProfiles.resolve())
	_reset_state()
	_apply_start_kit()


func _load_profile(id: String) -> void:
	if not WorldProfiles.PROFILES.has(id):
		push_error("Unknown world profile '%s'; using %s" % [id, WorldProfiles.DEFAULT])
		_diag("UNKNOWN_WORLD_PROFILE", id)
		id = WorldProfiles.DEFAULT
	profile_id = id
	profile = WorldProfiles.get_profile(id)
	config = _profile_config()
	catalog = WorldCatalog.new()
	if not catalog.build(profile.regions, profile.item_descriptions):
		for e in catalog.errors:
			_diag("CATALOG_ERROR", str(e))


func _profile_config() -> Dictionary:
	return (profile.config if not profile.get("config", {}).is_empty() else DEFAULT_CONFIG).duplicate(true)


## Switches the environment profile and starts a fresh run in it (debug scenes that
## reproduce historical evidence select legacy_arcane_v1). No-op for the active profile.
func select_profile(id: String) -> void:
	if id == profile_id:
		return
	_load_profile(id)
	experiment_reset()


func uses_goal_objective() -> bool:
	return profile.get("goal_objective", false) == true


func home_region_id() -> String:
	return str(profile.get("home_region_id", "reg_prologue"))


func start_scene() -> String:
	return str(profile.get("start_scene", "res://Scenes/Levels/prologue_start.tscn"))


## Main menu Play: a goal-world game always starts from a fresh S0 with the start kit;
## the legacy profile keeps the original behaviour (no reset).
func start_new_game() -> String:
	if uses_goal_objective():
		experiment_reset()
	return start_scene()


func _apply_start_kit() -> void:
	var items: Dictionary = profile.get("start_inventory", {})
	if not items.is_empty() or int(profile.get("start_gold", 0)) != 0:
		_write_inventory(int(profile.get("start_gold", 0)), items)


## Death in the goal world: the next region entry (the sanctuary) is recorded as a respawn.
func note_respawn() -> void:
	_respawn_pending = true


func _reset_state() -> void:
	content_definitions = catalog.content_definitions.duplicate(true)
	world_flags = catalog.initial_world_flags()
	encounter_runtime = catalog.initial_encounter_runtime()
	npc_runtime = {}
	quest_runtime = {}
	faction_affinity = {}


func _process(delta: float) -> void:
	if pending.is_empty():
		return
	if pending.action_type not in ASYNC_ACTIONS:
		if Engine.get_process_frames() > pending.frame:
			_cancel_orphan("hook did not commit in the frame it began")
		return
	pending.age_s += delta
	var scene := get_tree().current_scene
	if scene != null and scene.scene_file_path != "" and region_of_root(scene) == "":
		_cancel_orphan("left the world for %s" % scene.scene_file_path)
	elif pending.age_s > ASYNC_TIMEOUT_S:
		_cancel_orphan("no player spawned within %.0f s" % ASYNC_TIMEOUT_S)


func _cancel_orphan(reason: String) -> void:
	_diag("ORPHANED_TRANSACTION_CANCELLED", "%s (%s)" % [pending.action_type, reason])
	pending = {}


# --- configuration and reset ----------------------------------------------------

## Clears every piece of run state (registry, generated content, Globals inventory)
## so a new experiment run starts from the catalog defaults. The baseline
## (version 1) is created when the next player spawns.
func experiment_reset(overrides: Dictionary = {}) -> void:
	generation += 1
	config = _profile_config()
	for k in overrides:
		config[k] = overrides[k]
	pending = {}
	world_version = 0
	event_seq = 0
	observation_seq = 0
	current_region_id = ""
	_reset_state()
	history_events = []
	compressed_count = 0
	observations = []
	content_updates = []
	last_committed = {}
	last_committed_player = {}
	diagnostics = []
	_applied_effect_keys = {}
	_awaiting_baseline = true
	_respawn_pending = false
	Globals.reset_inventory_for_experiment()
	_apply_start_kit()
	experiment_reset_done.emit(generation)


func has_pending() -> bool:
	return not pending.is_empty()


func owns_pending(token: int) -> bool:
	return token != 0 and pending.get("token", -1) == token and pending.get("generation", -1) == generation


func committed_stage() -> String:
	return last_committed.get("state_stage", "")


# --- transactions -----------------------------------------------------------------

## Starts a player action; returns a token (>0) or 0 when another transaction is
## still open (the late action's changes then fold into the open transaction).
func begin_action(action_type: String, target_ids: Array = [], region_id: String = "") -> int:
	if not pending.is_empty():
		if pending.action_type != action_type or pending.target_ids != target_ids:
			_diag("TRANSACTION_IN_PROGRESS", "%s ignored while %s is open" % [action_type, pending.action_type])
		return 0
	if _awaiting_baseline and action_type != "region_enter" and action_type != "region_transition":
		return 0
	# checkpoint_sync records movement that already happened since the last commit,
	# so its S0 is the committed runtime rather than the live one.
	var s0: Dictionary = _capture_runtime() if action_type != "checkpoint_sync" or last_committed.is_empty() \
		else last_committed.runtime_state.duplicate(true)
	_token_seq += 1
	var token := _token_seq
	pending = {
		"token": token, "generation": generation, "action_type": action_type, "target_ids": target_ids.duplicate(),
		"region_id": region_id if region_id != "" else current_region_id, "s0_runtime": s0,
		"s0_version": world_version, "s0_snapshot": {}, "frame": Engine.get_process_frames(), "age_s": 0.0,
		"refs": [], "notes": [],
	}
	if world_version >= 1:
		pending.s0_snapshot = _build_snapshot(world_version, STAGE_S0, s0, _history_dict())
	return token


## Updates an open transaction once its outcome is known.
func amend_action(token: int, region_id: String, target_ids: Array, action_type: String = "") -> void:
	if token != 0 and pending.get("token", -1) == token:
		pending.region_id = region_id
		pending.target_ids = target_ids.duplicate()
		if action_type != "":
			pending.action_type = action_type


## Entity IDs the committed history event will reference (immutable_entity_refs).
func add_refs(token: int, refs: Array) -> void:
	if owns_pending(token):
		for r in refs:
			if typeof(r) == TYPE_STRING and r != "" and not pending.refs.has(r):
				pending.refs.append(r)


## Extra summary fragments appended by derived-state hooks (quest progress, events).
func add_note(token: int, note: String) -> void:
	if owns_pending(token) and note != "":
		pending.notes.append(note)


## Commits the transaction. record_failure=true records an observation even when
## nothing changed (a failed interaction); otherwise an empty diff cancels it.
func commit_action(token: int, summary: String, record_failure: bool = false) -> Dictionary:
	if token == 0 or pending.is_empty() or pending.token != token:
		return {"ok": false, "error": "UNKNOWN_TRANSACTION"}
	if pending.generation != generation:
		pending = {}
		return {"ok": false, "error": "STALE_GENERATION"}
	if not _awaiting_baseline and not _in_hooks:
		_in_hooks = true
		for hook in pre_commit_hooks:
			if hook.is_valid():
				hook.call(token)
		_in_hooks = false
		if pending.is_empty() or pending.token != token:
			return {"ok": false, "error": "TRANSACTION_LOST_IN_HOOK"}
	var txn := pending
	pending = {}
	var s1 := _capture_runtime()
	if _awaiting_baseline:
		_awaiting_baseline = false
		world_version = 1
		_freeze(s1, STAGE_S0)
		return {"ok": true, "baseline": true, "world_version": 1}
	var deltas := {}
	_diff("runtime_state", txn.s0_runtime, s1, deltas)
	if deltas.is_empty() and not record_failure:
		return {"ok": true, "cancelled": true}
	if not txn.notes.is_empty():
		summary = summary + "；" + "；".join(PackedStringArray(txn.notes))
	var before := world_version
	if not deltas.is_empty():
		world_version += 1
		event_seq += 1
		var refs: Array = txn.refs.duplicate()
		refs.sort()
		history_events.append({
			"event_seq": event_seq, "world_version": world_version, "timestamp": _timestamp(event_seq),
			"type": txn.action_type, "actor": "player", "region_id": txn.region_id, "summary": summary,
			"immutable_entity_refs": refs,
		})
		_trim_history()
		_freeze(s1, STAGE_S1)
	observation_seq += 1
	var obs := {
		"observation_id": "obs_%06d" % observation_seq, "world_version_before": before, "world_version_after": world_version,
		"action_type": txn.action_type, "actor": "player", "region_id": txn.region_id,
		"target_ids": txn.target_ids, "committed_state_deltas": deltas, "summary": summary,
	}
	observations.append({"observation": obs, "s0": txn.s0_snapshot, "s1": last_committed.duplicate(true)})
	committed.emit(world_version)
	return {"ok": true, "world_version": world_version, "observation_id": obs.observation_id, "delta_count": deltas.size()}


## Records a failed interaction: an observation with before == after, no history.
func fail_action(token: int, summary: String) -> Dictionary:
	return commit_action(token, summary, true)


func cancel_action(token: int) -> void:
	if token != 0 and pending.get("token", -1) == token:
		pending = {}


func _trim_history() -> void:
	while history_events.size() > MAX_RECENT_EVENTS:
		history_events.pop_front()
		compressed_count += 1


# --- S2 publish (AtomicPatchApplier only) ----------------------------------------

## Replaces content_definitions and the non-player runtime records with the
## validated candidate and freezes S2_COMMITTED (world_version + 1, one
## content_update history event, recomputed hash). Synchronous; the caller has
## already verified CAS in the same call stack. player_state is not touched: the
## candidate's copy is the S1 capture (protected paths).
func publish_candidate(candidate: Dictionary, summary: String, update_record: Dictionary) -> Dictionary:
	if not pending.is_empty():
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	var rt: Dictionary = candidate.runtime_state
	content_definitions = candidate.content_definitions.duplicate(true)
	world_flags = rt.get("world_flags", {}).duplicate(true)
	npc_runtime = rt.get("npc_runtime", {}).duplicate(true)
	quest_runtime = rt.get("quest_runtime", {}).duplicate(true)
	encounter_runtime = rt.get("encounter_runtime", {}).duplicate(true)
	faction_affinity = rt.get("faction_affinity", {}).duplicate(true)
	world_version += 1
	event_seq += 1
	history_events.append({
		"event_seq": event_seq, "world_version": world_version, "timestamp": _timestamp(event_seq),
		"type": "content_update", "actor": "system",
		"region_id": current_region_id if current_region_id != "" else home_region_id(), "summary": summary,
		"immutable_entity_refs": [],
	})
	_trim_history()
	var runtime := _capture_runtime()
	runtime.player_state = last_committed_player.duplicate(true)
	_freeze(runtime, STAGE_S2)
	var rec := update_record.duplicate(true)
	rec["s2_world_version"] = world_version
	rec["s2_state_hash"] = last_committed.state_hash
	content_updates.append(rec)
	return {"ok": true, "world_version": world_version, "state_hash": last_committed.state_hash}


# --- effect support (EffectExecutor only) ------------------------------------------

func live_state() -> Dictionary:
	return {"content_definitions": content_definitions, "runtime_state": _capture_runtime()}


func effect_key_used(key: String) -> bool:
	return _applied_effect_keys.has(key)


func default_npc_runtime(npc_id: String) -> Dictionary:
	var npc: Dictionary = content_definitions.get("npcs", {}).get(npc_id, {})
	return {"region_id": npc.get("home_region_id", home_region_id()),
		"position": npc.get("default_position", {"x": 0, "y": 0}).duplicate(), "alive": true,
		"disposition_to_player": "neutral", "affinity_to_player": 0}


func effect_working_copy() -> Dictionary:
	var ps := _capture_player()
	var p = Globals.player
	return {"gold": ps.gold, "inventory": ps.inventory.duplicate(true), "flags": world_flags.duplicate(true),
		"npc_runtime": npc_runtime.duplicate(true), "encounter_runtime": encounter_runtime.duplicate(true),
		"heal": 0, "spawn_encounters": [], "player_present": is_instance_valid(p) and p.is_inside_tree()}


## Publishes a fully validated working copy (EffectExecutor.execute) in one step.
func publish_effect_working_copy(w: Dictionary, idempotency_key: String) -> void:
	world_flags = w.flags
	npc_runtime = w.npc_runtime
	encounter_runtime = w.encounter_runtime
	_write_inventory(int(w.gold), w.inventory)
	if w.heal > 0 and is_instance_valid(Globals.player) and Globals.player.health:
		Globals.player.health.heal_health(int(w.heal))
	if idempotency_key != "":
		_applied_effect_keys[idempotency_key] = true
	var cr := content_runtime()
	if cr and not w.spawn_encounters.is_empty():
		cr.on_encounters_triggered(w.spawn_encounters)


func _write_inventory(gold: int, items: Dictionary) -> void:
	var inv = Globals.inventory
	inv.coins = gold
	inv.keys = int(items.get("item_key", 0))
	inv.boss_key = items.has("item_boss_key")
	inv.sword = items.has("item_sword")
	inv.bow = items.has("item_bow")
	inv.bomb = items.has("item_bomb")
	var orbs := {"item_orb_fire": Globals.Inventory.ORB_TYPE.RED_ORB, "item_orb_water": Globals.Inventory.ORB_TYPE.BLUE_ORB,
		"item_orb_wind": Globals.Inventory.ORB_TYPE.YELLOW_ORB, "item_orb_earth": Globals.Inventory.ORB_TYPE.GREEN_ORB}
	for item in orbs:
		if items.has(item):
			inv.set_orb(orbs[item])
	var dyn := {}
	for item in items:
		if not WorldCatalog.ITEMS.has(item):
			dyn[item] = int(items[item])
	inv.dynamic_items = dyn
	Globals.inventory_changed.emit(inv)


# --- hooks used by gameplay scripts --------------------------------------------------

func content_runtime() -> Node:
	return get_node_or_null("/root/ContentRuntime")


func object_id(node: Node) -> String:
	var info := _locate(node)
	return catalog.object_id_for(info.region_id, info.path) if info.region_id != "" else ""


func encounter_id(node: Node) -> String:
	if node.has_meta(ENCOUNTER_META):
		return str(node.get_meta(ENCOUNTER_META))
	var info := _locate(node)
	return catalog.encounter_id_for(info.region_id, info.path) if info.region_id != "" else ""


func exit_id(node: Node) -> String:
	var info := _locate(node)
	if info.region_id == "":
		return ""
	var key := catalog.region_key(info.region_id)
	return "exit_%s_%s" % [key, WorldCatalog.sanitize(info.path)] if key != "" else ""


func chest_summary(chest_type: int, num_coins: int) -> String:
	match chest_type:
		0: return "玩家打开宝箱，获得%d枚金币" % num_coins
		1: return "玩家打开宝箱，获得基础剑"
		2: return "玩家打开宝箱，获得弓"
		3: return "玩家打开宝箱，获得炸弹"
		4: return "玩家打开宝箱，获得钥匙"
		5: return "玩家打开宝箱，获得首领钥匙"
	return "玩家打开宝箱"


## Opens a combat transaction for a hit on the player or on an enemy; returns
## an empty record for other damageable objects.
func begin_damage(health: Health) -> Dictionary:
	var target := health.get_parent() if health else null
	if target is Player:
		return {"token": begin_action("player_damaged", []), "kind": "player", "health": health,
			"hp_before": health.health_data.health}
	if target is Enemy:
		var enc_id := encounter_id(target)
		if enc_id == "" or not content_definitions.get("encounters", {}).has(enc_id):
			return {}
		return {"token": begin_action("enemy_engaged", [enc_id]), "kind": "enemy", "enc_id": enc_id, "health": health,
			"hp_before": health.health_data.health, "enemy": target, "dynamic": target.has_meta(ENCOUNTER_META)}
	return {}


func commit_damage(record: Dictionary) -> void:
	if record.is_empty() or record.token == 0:
		return
	var hp_after: int = record.health.health_data.health
	if record.kind == "player":
		commit_action(record.token, "玩家受到%d点伤害，生命值%d→%d" % [record.hp_before - hp_after, record.hp_before, hp_after])
		return
	var enc_id: String = record.enc_id
	var region_id: String = content_definitions.encounters[enc_id].region_id
	var defeated := hp_after <= 0
	var cr := content_runtime()
	if record.dynamic:
		defeated = hp_after <= 0 and cr != null and cr.encounter_cleared_after(enc_id, record.enemy)
	set_encounter(enc_id, "engaged", true)
	if defeated:
		set_encounter(enc_id, "defeated", true)
		amend_action(record.token, region_id, [enc_id], "enemy_defeated")
		if record.dynamic:
			add_refs(record.token, [enc_id])
		commit_action(record.token, "玩家击败了敌人")
		if cr:
			cr.on_encounter_defeated(enc_id)
	else:
		amend_action(record.token, region_id, [enc_id])
		if record.dynamic:
			add_refs(record.token, [enc_id])
		commit_action(record.token, "玩家击败了一名敌人" if hp_after <= 0 else "玩家与敌人交战")


func set_object_flag(obj_id: String, value: bool) -> void:
	var obj = catalog.objects.get(obj_id)
	if obj == null:
		_diag("UNKNOWN_OBJECT", obj_id)
		return
	world_flags[obj.flag] = value


func set_encounter(enc_id: String, field: String, value: bool) -> void:
	if not encounter_runtime.has(enc_id):
		if not content_definitions.get("encounters", {}).has(enc_id):
			_diag("UNKNOWN_ENCOUNTER", enc_id)
			return
		encounter_runtime[enc_id] = {"defeated": false, "engaged": false}
	encounter_runtime[enc_id][field] = value


## Called by a level's PlayerSpawn before the player is created: continues the
## region_transition opened by a LevelExit, or opens a region_enter action.
func begin_region_entry() -> int:
	if pending.get("action_type", "") == "region_transition":
		return pending.token
	return begin_action("region_enter")


## Called by the level's PlayerSpawn after the player node is ready.
func on_player_spawned(spawn: Node, token: int) -> void:
	if token == 0 or pending.get("token", -1) != token:
		# The entry transaction was discarded (experiment_reset or orphan cleanup)
		# while the player was being created; the arrival still has to be recorded.
		token = begin_action("region_enter")
	var level_root := _level_root(spawn)
	if level_root == null:
		_diag("UNKNOWN_REGION_SCENE", str(spawn.get_path()))
		cancel_action(token)
		return
	var region_id := region_of_root(level_root)
	var from_region := current_region_id
	current_region_id = region_id
	# Committed state persists: consumed static objects stay consumed, defeated
	# enemies stay defeated, generated content is attached for this region.
	StaticRegionState.apply(level_root, region_id, self)
	var cr := content_runtime()
	if cr:
		cr.on_region_entered(level_root, region_id)
	var region_name := region_name_of(region_id)
	var summary := "玩家进入%s" % region_name
	if from_region != "" and from_region != region_id:
		summary = "玩家从%s前往%s" % [region_name_of(from_region), region_name]
	var targets: Array = pending.get("target_ids", []) if pending.get("token", -1) == token else []
	if _respawn_pending:
		_respawn_pending = false
		summary = "玩家倒下后在%s复活" % region_name
		amend_action(token, region_id, targets + [region_id], "player_respawned")
	else:
		amend_action(token, region_id, targets + [region_id])
	commit_action(token, summary)


func region_name_of(region_id: String) -> String:
	return str(content_definitions.get("regions", {}).get(region_id, {}).get("name", region_id))


# --- exports ----------------------------------------------------------------------

func export_world_snapshot() -> Dictionary:
	if not pending.is_empty():
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	if last_committed.is_empty():
		return {"ok": false, "error": "NO_COMMITTED_STATE"}
	return {"ok": true, "snapshot": last_committed.duplicate(true)}


## Declared from the implemented registries: tile themes the builder can draw,
## prefabs that exist as scenes, executor predicates/ops and applier patch ops.
func engine_capabilities() -> Dictionary:
	var cr := content_runtime()
	var themes: Array = catalog.tile_themes.duplicate()
	var npc_prefabs: Array = []
	var enemy_prefabs: Array = catalog.enemy_prefabs.duplicate()
	var patch_ops: Array = []
	var predicates: Array = []
	var effect_ops: Array = []
	if cr:
		npc_prefabs = cr.npc_prefabs()
		patch_ops = AtomicPatchApplier.SUPPORTED_PATCH_OPS.duplicate()
		predicates = ConditionExecutor.PREDICATES.duplicate()
		effect_ops = EffectExecutor.OPS.duplicate()
		for t in cr.tile_themes():
			if not themes.has(t):
				themes.append(t)
		for e in cr.enemy_prefabs():
			if not enemy_prefabs.has(e):
				enemy_prefabs.append(e)
	themes.sort()
	enemy_prefabs.sort()
	return {
		"valid_tile_themes": themes, "valid_npc_prefabs": npc_prefabs,
		"valid_enemy_prefabs": enemy_prefabs, "valid_item_prefabs": catalog.item_prefabs.duplicate(),
		"allowed_condition_predicates": predicates, "allowed_effect_ops": effect_ops, "allowed_patch_ops": patch_ops,
		"immutable_paths": IMMUTABLE_PATHS.duplicate(), "implemented_player_actions_status": CAPABILITY_STATUS,
	}


func export_world_context(checkpoint_type: String = "") -> Dictionary:
	var snap := export_world_snapshot()
	if not snap.ok:
		return snap
	if observations.is_empty():
		return {"ok": false, "error": "NO_PLAYER_OBSERVATION"}
	var obs: Dictionary = {}
	for i in range(observations.size() - 1, -1, -1):
		var entry: Dictionary = observations[i]
		var row: Dictionary = entry.observation
		if row.world_version_after < world_version:
			break
		if row.world_version_after == world_version and row.world_version_before + 1 == world_version \
				and not row.committed_state_deltas.is_empty() and entry.s1.state_hash == snap.snapshot.state_hash:
			obs = row
			break
	if obs.is_empty():
		return {"ok": false, "error": "NO_MATCHING_PLAYER_OBSERVATION"}
	if checkpoint_type == "":
		checkpoint_type = CHECKPOINT_FOR_ACTION.get(obs.action_type, "manual_debug")
	if not CHECKPOINT_TYPES.has(checkpoint_type):
		return {"ok": false, "error": "INVALID_CHECKPOINT_TYPE"}
	return {"ok": true, "context": {
		"contract_version": CONTRACT_VERSION,
		"request_id": "req_%s_v%d_%s" % [config.world_id, world_version, obs.observation_id],
		"checkpoint_type": checkpoint_type, "world_snapshot": snap.snapshot, "player_observation": obs.duplicate(true),
		"engine_capabilities": engine_capabilities(),
	}}


## Compare-and-set precondition for an S2 commit.
func check_candidate_base(base_version: int, base_hash: String) -> Dictionary:
	if not pending.is_empty():
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	if last_committed.is_empty():
		return {"ok": false, "error": "NO_COMMITTED_STATE"}
	if base_version != world_version:
		return {"ok": false, "error": "STALE_WORLD_VERSION", "current_version": world_version}
	if base_hash != last_committed.state_hash:
		return {"ok": false, "error": "STATE_HASH_MISMATCH", "current_hash": last_committed.state_hash}
	return {"ok": true}


## Live runtime (player position, inventory, flags...) equals the committed snapshot.
func live_matches_committed(allow_position_delta: bool = false) -> bool:
	if last_committed.is_empty():
		return false
	var runtime := _capture_runtime()
	if allow_position_delta:
		runtime.player_state.position = last_committed.runtime_state.player_state.position
	var a := CanonicalHash.plain_json(runtime)
	var b := CanonicalHash.plain_json(last_committed.runtime_state)
	return a.ok and b.ok and a.text == b.text


func save_json(path: String, value: Variant) -> Error:
	var encoded := CanonicalHash.plain_json(value)
	if not encoded.ok:
		_diag("EXPORT_ENCODE_ERROR", str(encoded.error))
		return ERR_INVALID_DATA
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		return FileAccess.get_open_error()
	f.store_string(encoded.text)
	f.close()
	return OK


# --- regions ----------------------------------------------------------------------

## Region of a level root: shipped level scenes by path, generated regions by meta.
func region_of_root(n: Node) -> String:
	if n == null:
		return ""
	if n.has_meta(DYNAMIC_REGION_META):
		return str(n.get_meta(DYNAMIC_REGION_META))
	return catalog.region_for_scene(n.scene_file_path) if n.scene_file_path != "" else ""


func to_grid(region_id: String, local_pos: Vector2) -> Variant:
	if catalog.geometry.has(region_id):
		return catalog.to_grid(region_id, local_pos)
	var region: Dictionary = content_definitions.get("regions", {}).get(region_id, {})
	if region.is_empty():
		return null
	var x := int(floor(local_pos.x / WorldCatalog.TILE_SIZE))
	var y := int(floor(local_pos.y / WorldCatalog.TILE_SIZE))
	if x < 0 or y < 0 or x >= int(region.grid_size.width) or y >= int(region.grid_size.height):
		return null
	return {"x": x, "y": y}


# --- internals ----------------------------------------------------------------------

## Records that a capability value went through a real runtime path in this process
## (evidence for the IMP-501 capability-admission check; not part of the world state).
func note_capability(field: String, value: Variant) -> void:
	if typeof(value) != TYPE_STRING or value == "":
		return
	if not capability_usage.has(field):
		capability_usage[field] = {}
	capability_usage[field][value] = int(capability_usage[field].get(value, 0)) + 1


func _diag(code: String, detail: String) -> void:
	diagnostics.append({"code": code, "detail": detail, "world_version": world_version})


func _timestamp(seq: int) -> String:
	return Time.get_datetime_string_from_unix_time(int(config.epoch_unix) + seq) + "Z"


func _locate(node: Node) -> Dictionary:
	var cur := node
	while cur != null:
		var region_id := region_of_root(cur)
		if region_id != "":
			return {"region_id": region_id, "path": str(cur.get_path_to(node))}
		cur = cur.get_parent()
	_diag("NODE_OUTSIDE_REGION", str(node.get_path()) if node.is_inside_tree() else str(node.name))
	return {"region_id": "", "path": ""}


func _capture_player() -> Dictionary:
	var inv = Globals.inventory
	var items := {}
	if inv.keys > 0: items["item_key"] = inv.keys
	if inv.boss_key: items["item_boss_key"] = 1
	if inv.sword: items["item_sword"] = 1
	if inv.bow: items["item_bow"] = 1
	if inv.bomb: items["item_bomb"] = 1
	if inv.fire_orb: items["item_orb_fire"] = 1
	if inv.water_orb: items["item_orb_water"] = 1
	if inv.wind_orb: items["item_orb_wind"] = 1
	if inv.earth_orb: items["item_orb_earth"] = 1
	for item in inv.dynamic_items:
		if int(inv.dynamic_items[item]) > 0:
			items[item] = int(inv.dynamic_items[item])
	var ps := {
		"current_region_id": current_region_id if current_region_id != "" else home_region_id(),
		"position": last_committed_player.get("position", {"x": 0, "y": 0}),
		"hp": last_committed_player.get("hp", 0), "max_hp": last_committed_player.get("max_hp", 1),
		"gold": inv.coins, "equipped_weapon_id": last_committed_player.get("equipped_weapon_id", null),
		"inventory": items,
	}
	var p = Globals.player
	if is_instance_valid(p) and p.is_inside_tree() and p.health and p.health.health_data:
		ps.hp = int(p.health.health_data.health)
		ps.max_hp = int(p.health.health_data.max_health)
		ps.equipped_weapon_id = _weapon_in_hand(p)
		var level := _level_root(p)
		var region_id := region_of_root(level)
		if region_id == current_region_id and region_id != "":
			var grid = to_grid(region_id, level.to_local(p.global_position) if level is Node2D else p.global_position)
			if grid == null:
				_diag("PLAYER_OUTSIDE_GRID", str(p.global_position))
			else:
				ps.position = grid
	return ps


## The weapon the player is holding, from CombatManager: the bow only while the
## bow state has it active, otherwise the sword when it is attached and shown.
func _weapon_in_hand(p: Player) -> Variant:
	var cm: CombatManager = p.combat_manager
	if cm == null:
		return null
	if cm.has_bow and is_instance_valid(cm.bow) and cm.bow._active:
		return "item_bow"
	if cm.has_sword and is_instance_valid(cm.sword) and cm.sword.visible:
		return "item_sword"
	return null


func _level_root(n: Node) -> Node:
	var cur := n
	while cur != null:
		if region_of_root(cur) != "":
			return cur
		cur = cur.get_parent()
	return null


func _capture_runtime() -> Dictionary:
	return {
		"player_state": _capture_player(), "world_flags": world_flags.duplicate(true),
		"npc_runtime": npc_runtime.duplicate(true), "quest_runtime": quest_runtime.duplicate(true),
		"encounter_runtime": encounter_runtime.duplicate(true), "faction_affinity": faction_affinity.duplicate(true),
	}


func _history_dict() -> Dictionary:
	var summary := ""
	if compressed_count > 0:
		summary = "已压缩 %d 条早期事件" % compressed_count
	return {"compressed_summary": summary, "recent_events": history_events.duplicate(true), "immutable_history_ids": []}


func _meta() -> Dictionary:
	return {"world_id": config.world_id, "world_family_id": config.world_family_id, "title": config.title,
		"macro_goal": config.macro_goal, "created_at": _timestamp(0), "seed_snapshot": false}


func _build_snapshot(version: int, stage: String, runtime: Dictionary, history: Dictionary) -> Dictionary:
	var snap := {
		"contract_version": CONTRACT_VERSION, "schema_version": CONTRACT_VERSION, "world_version": version,
		"state_stage": stage, "state_hash": "", "meta": _meta(),
		"content_definitions": content_definitions.duplicate(true), "runtime_state": runtime.duplicate(true),
		"world_history": history,
	}
	var h := CanonicalHash.compute_world_state_hash(snap)
	if not h.ok:
		_diag("HASH_ERROR", str(h.error))
	snap.state_hash = h.get("hash", "")
	return snap


func _freeze(runtime: Dictionary, stage: String) -> void:
	last_committed = _build_snapshot(world_version, stage, runtime, _history_dict())
	last_committed_player = runtime.player_state.duplicate(true)


func _diff(prefix: String, a: Variant, b: Variant, out: Dictionary) -> void:
	if a is Dictionary and b is Dictionary and not (prefix.ends_with("inventory") or prefix.ends_with("position")):
		var keys := {}
		for k in a: keys[k] = true
		for k in b: keys[k] = true
		var ordered := keys.keys()
		ordered.sort()
		for k in ordered:
			_diff(prefix + "." + k, a.get(k), b.get(k), out)
		return
	if typeof(a) != typeof(b) or a != b:
		out[prefix] = {"from": a, "to": b}
