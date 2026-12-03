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

const CONTRACT_VERSION := "1.2.1"
const STAGE_S0 := "S0_PRE_PLAYER_ACTION"
const STAGE_S1 := "S1_POST_PLAYER_ACTION"
const MAX_RECENT_EVENTS := 64
const IMMUTABLE_PATHS := [
	"world_history.recent_events",
	"runtime_state.player_state.gold",
	"runtime_state.player_state.inventory",
	"runtime_state.player_state.hp",
]
const CAPABILITY_STATUS := "GODOT_RUNTIME_IMP401_OBSERVATION_ONLY: chest/key/coin/orb/key_door/combat/region_transition actions are recorded; no NPC prefabs, condition predicates, effect ops or patch applier exist in the runtime"
const CHECKPOINT_FOR_ACTION := {
	"chest_open": "item_interaction", "key_pickup": "item_interaction", "coin_pickup": "item_interaction",
	"orb_pickup": "item_interaction", "door_unlock": "item_interaction", "player_damaged": "combat_resolved",
	"enemy_engaged": "combat_resolved", "enemy_defeated": "combat_resolved", "region_transition": "region_transition",
	"region_enter": "region_transition",
}

const ASYNC_ACTIONS := ["region_transition", "region_enter"]
const ASYNC_TIMEOUT_S := 10.0

const DEFAULT_CONFIG := {
	"world_id": "world_arcane_quest_001",
	"world_family_id": "wf_arcane_quest",
	"title": "奥术征途",
	"macro_goal": "收集散落在各地牢中的四颗远古宝珠，击败终焉之地的首领并回到圣殿。",
	"epoch_unix": 1767225600,
}

signal committed(snapshot_version: int)

var catalog: WorldCatalog
var config := DEFAULT_CONFIG.duplicate(true)
var generation := 0
var world_version := 0
var event_seq := 0
var observation_seq := 0
var current_region_id := ""
var world_flags := {}
var encounter_runtime := {}
var history_events: Array = []
var compressed_count := 0
var observations: Array = []
var last_committed: Dictionary = {}
var last_committed_player := {}
var pending: Dictionary = {}
var diagnostics: Array = []
var _awaiting_baseline := true
var _token_seq := 0


func _ready() -> void:
	catalog = WorldCatalog.new()
	if not catalog.build():
		for e in catalog.errors:
			_diag("CATALOG_ERROR", str(e))
	world_flags = catalog.initial_world_flags()
	encounter_runtime = catalog.initial_encounter_runtime()


func _process(delta: float) -> void:
	if pending.is_empty():
		return
	if pending.action_type not in ASYNC_ACTIONS:
		if Engine.get_process_frames() > pending.frame:
			_cancel_orphan("hook did not commit in the frame it began")
		return
	pending.age_s += delta
	var scene := get_tree().current_scene
	if scene != null and scene.scene_file_path != "" and catalog.region_for_scene(scene.scene_file_path) == "":
		_cancel_orphan("left the world for %s" % scene.scene_file_path)
	elif pending.age_s > ASYNC_TIMEOUT_S:
		_cancel_orphan("no player spawned within %.0f s" % ASYNC_TIMEOUT_S)


func _cancel_orphan(reason: String) -> void:
	_diag("ORPHANED_TRANSACTION_CANCELLED", "%s (%s)" % [pending.action_type, reason])
	pending = {}


# --- configuration and reset ----------------------------------------------------

## Clears every piece of run state (registry and Globals inventory) so a new
## experiment run starts from the catalog defaults. The baseline (version 1)
## is created when the next player spawns.
func experiment_reset(overrides: Dictionary = {}) -> void:
	generation += 1
	config = DEFAULT_CONFIG.duplicate(true)
	for k in overrides:
		config[k] = overrides[k]
	pending = {}
	world_version = 0
	event_seq = 0
	observation_seq = 0
	current_region_id = ""
	world_flags = catalog.initial_world_flags()
	encounter_runtime = catalog.initial_encounter_runtime()
	history_events = []
	compressed_count = 0
	observations = []
	last_committed = {}
	last_committed_player = {}
	diagnostics = []
	_awaiting_baseline = true
	Globals.reset_inventory_for_experiment()


func has_pending() -> bool:
	return not pending.is_empty()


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
	var s0 := _capture_runtime()
	_token_seq += 1
	var token := _token_seq
	pending = {
		"token": token, "generation": generation, "action_type": action_type, "target_ids": target_ids.duplicate(),
		"region_id": region_id if region_id != "" else current_region_id, "s0_runtime": s0,
		"s0_version": world_version, "s0_snapshot": {}, "frame": Engine.get_process_frames(), "age_s": 0.0,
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


## Commits the transaction. record_failure=true records an observation even when
## nothing changed (a failed interaction); otherwise an empty diff cancels it.
func commit_action(token: int, summary: String, record_failure: bool = false) -> Dictionary:
	if token == 0 or pending.is_empty() or pending.token != token:
		return {"ok": false, "error": "UNKNOWN_TRANSACTION"}
	if pending.generation != generation:
		pending = {}
		return {"ok": false, "error": "STALE_GENERATION"}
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
	var before := world_version
	if not deltas.is_empty():
		world_version += 1
		event_seq += 1
		history_events.append({
			"event_seq": event_seq, "world_version": world_version, "timestamp": _timestamp(event_seq),
			"type": txn.action_type, "actor": "player", "region_id": txn.region_id, "summary": summary,
			"immutable_entity_refs": [],
		})
		while history_events.size() > MAX_RECENT_EVENTS:
			history_events.pop_front()
			compressed_count += 1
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


# --- hooks used by gameplay scripts --------------------------------------------------

func object_id(node: Node) -> String:
	var info := _locate(node)
	return catalog.object_id_for(info.region_id, info.path) if info.region_id != "" else ""


func encounter_id(node: Node) -> String:
	var info := _locate(node)
	return catalog.encounter_id_for(info.region_id, info.path) if info.region_id != "" else ""


func exit_id(node: Node) -> String:
	var info := _locate(node)
	if info.region_id == "":
		return ""
	for spec in WorldCatalog.REGIONS:
		if spec.id == info.region_id:
			return "exit_%s_%s" % [spec.key, WorldCatalog.sanitize(info.path)]
	return ""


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
		if enc_id == "" or not encounter_runtime.has(enc_id):
			return {}
		return {"token": begin_action("enemy_engaged", [enc_id]), "kind": "enemy", "enc_id": enc_id, "health": health,
			"hp_before": health.health_data.health}
	return {}


func commit_damage(record: Dictionary) -> void:
	if record.is_empty() or record.token == 0:
		return
	var hp_after: int = record.health.health_data.health
	if record.kind == "player":
		commit_action(record.token, "玩家受到%d点伤害，生命值%d→%d" % [record.hp_before - hp_after, record.hp_before, hp_after])
		return
	var region_id: String = catalog.encounters[record.enc_id].region_id
	if hp_after <= 0:
		set_encounter(record.enc_id, "engaged", true)
		set_encounter(record.enc_id, "defeated", true)
		amend_action(record.token, region_id, [record.enc_id], "enemy_defeated")
		commit_action(record.token, "玩家击败了敌人")
	else:
		set_encounter(record.enc_id, "engaged", true)
		amend_action(record.token, region_id, [record.enc_id])
		commit_action(record.token, "玩家与敌人交战")


func set_object_flag(obj_id: String, value: bool) -> void:
	var obj = catalog.objects.get(obj_id)
	if obj == null:
		_diag("UNKNOWN_OBJECT", obj_id)
		return
	world_flags[obj.flag] = value


func set_encounter(enc_id: String, field: String, value: bool) -> void:
	if not encounter_runtime.has(enc_id):
		_diag("UNKNOWN_ENCOUNTER", enc_id)
		return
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
	var region_id := catalog.region_for_scene(level_root.scene_file_path)
	var from_region := current_region_id
	current_region_id = region_id
	# A freshly loaded level resets its objects and enemies to the authored state.
	for flag in catalog.initial_world_flags_for(region_id):
		world_flags[flag] = catalog.initial_world_flags_for(region_id)[flag]
	for enc_id in catalog.encounters:
		if catalog.encounters[enc_id].region_id == region_id:
			encounter_runtime[enc_id] = {"defeated": false, "engaged": false}
	var region_name: String = catalog.content_definitions.regions[region_id].name
	var summary := "玩家进入%s" % region_name
	if from_region != "" and from_region != region_id:
		summary = "玩家从%s前往%s" % [catalog.content_definitions.regions[from_region].name, region_name]
	var targets: Array = pending.get("target_ids", []) if pending.get("token", -1) == token else []
	amend_action(token, region_id, targets + [region_id])
	commit_action(token, summary)


# --- exports ----------------------------------------------------------------------

func export_world_snapshot() -> Dictionary:
	if not pending.is_empty():
		return {"ok": false, "error": "TRANSACTION_IN_PROGRESS"}
	if last_committed.is_empty():
		return {"ok": false, "error": "NO_COMMITTED_STATE"}
	return {"ok": true, "snapshot": last_committed.duplicate(true)}


func engine_capabilities() -> Dictionary:
	return {
		"valid_tile_themes": catalog.tile_themes.duplicate(), "valid_npc_prefabs": [],
		"valid_enemy_prefabs": catalog.enemy_prefabs.duplicate(), "valid_item_prefabs": catalog.item_prefabs.duplicate(),
		"allowed_condition_predicates": [], "allowed_effect_ops": [], "allowed_patch_ops": [],
		"immutable_paths": IMMUTABLE_PATHS.duplicate(), "implemented_player_actions_status": CAPABILITY_STATUS,
	}


func export_world_context(checkpoint_type: String = "") -> Dictionary:
	var snap := export_world_snapshot()
	if not snap.ok:
		return snap
	if observations.is_empty():
		return {"ok": false, "error": "NO_PLAYER_OBSERVATION"}
	var obs: Dictionary = observations[-1].observation
	if checkpoint_type == "":
		checkpoint_type = CHECKPOINT_FOR_ACTION.get(obs.action_type, "manual_debug")
	return {"ok": true, "context": {
		"contract_version": CONTRACT_VERSION,
		"request_id": "req_%s_v%d_%s" % [config.world_id, world_version, obs.observation_id],
		"checkpoint_type": checkpoint_type, "world_snapshot": snap.snapshot, "player_observation": obs.duplicate(true),
		"engine_capabilities": engine_capabilities(),
	}}


## Compare-and-set precondition for a future S2 commit.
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


# --- internals ----------------------------------------------------------------------

func _diag(code: String, detail: String) -> void:
	diagnostics.append({"code": code, "detail": detail, "world_version": world_version})


func _timestamp(seq: int) -> String:
	return Time.get_datetime_string_from_unix_time(int(config.epoch_unix) + seq) + "Z"


func _locate(node: Node) -> Dictionary:
	var cur := node
	while cur != null:
		var region_id := catalog.region_for_scene(cur.scene_file_path) if cur.scene_file_path != "" else ""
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
	var ps := {
		"current_region_id": current_region_id if current_region_id != "" else "reg_prologue",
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
		var region_id := catalog.region_for_scene(level.scene_file_path) if level else ""
		if region_id == current_region_id and region_id != "":
			var grid = catalog.to_grid(region_id, level.to_local(p.global_position) if level is Node2D else p.global_position)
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
		if cur.scene_file_path != "" and catalog.region_for_scene(cur.scene_file_path) != "":
			return cur
		cur = cur.get_parent()
	return null


func _capture_runtime() -> Dictionary:
	return {
		"player_state": _capture_player(), "world_flags": world_flags.duplicate(true), "npc_runtime": {},
		"quest_runtime": {}, "encounter_runtime": encounter_runtime.duplicate(true), "faction_affinity": {},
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
		"content_definitions": catalog.content_definitions.duplicate(true), "runtime_state": runtime.duplicate(true),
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
