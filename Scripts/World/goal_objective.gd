class_name GoalObjective extends Node

## Fixed terminal objective of the goal world (IMP-702, RD-003, RD-006, RD-015):
## collect item_orb_fire, item_orb_water, item_orb_wind and item_orb_earth.
## Progress is read from the committed player inventory only; this node never grants
## an item. The first acquisition of each orb is recorded inside the same transaction as
## an engine-reserved flag naming the version, observation, action type and targets that
## caused it, and the orb joins that history event's immutable_entity_refs. Victory is one
## recorded goal_completed action, decided here without any model call.
## Inactive outside the goal profile, so legacy evidence is unchanged.

signal progress_changed(count: int)
signal victory(result: Dictionary)

const ORB_IDS: Array = WorldProfiles.ORB_IDS
const OPENING_FLAG := "__goal__opening_done"
const ORB_FLAG_PREFIX := "__goal__orb__"
const VICTORY_FLAG := "__goal__victory"
const VICTORY_SCENE := "res://Scenes/UI/victory_screen.tscn"
const BALLOON_SCENE := "res://Scenes/UI/Dialogue/balloon.tscn"
const SLOT_WAIT_FRAMES := 600

var victory_result: Dictionary = {}
## In-game seconds since the run started (frame deltas, so fixed-fps tests report game time).
var play_time_s := 0.0
var _victory_scheduled := false
var _last_count := 0


func _ready() -> void:
	WorldRegistry.pre_commit_hooks.append(_record_orbs)
	WorldRegistry.committed.connect(_on_committed)
	WorldRegistry.experiment_reset_done.connect(_on_reset)


func _process(delta: float) -> void:
	if active() and not victory_result.get("achieved", false):
		play_time_s += delta


func active() -> bool:
	return WorldRegistry.uses_goal_objective()


func opening_done() -> bool:
	return WorldRegistry.world_flags.get(OPENING_FLAG, false) == true


func achieved() -> bool:
	return WorldRegistry.world_flags.has(VICTORY_FLAG)


## Orbs in the committed inventory, in fixed ID order.
func collected() -> Array:
	var inv: Dictionary = WorldRegistry.last_committed.get("runtime_state", {}).get("player_state", {}).get("inventory", {})
	return ORB_IDS.filter(func(o): return int(inv.get(o, 0)) > 0)


## Orbs in acquisition order, with the recorded cause of each first acquisition.
func acquisition_log() -> Array:
	var out: Array = []
	for orb in ORB_IDS:
		var record = WorldRegistry.world_flags.get(ORB_FLAG_PREFIX + orb)
		if typeof(record) != TYPE_STRING:
			continue
		var parts: PackedStringArray = record.split(":", true, 3)
		out.append({"item_id": orb, "world_version": int(parts[0].trim_prefix("v")),
			"observation_id": parts[1] if parts.size() > 1 else "",
			"action_type": parts[2] if parts.size() > 2 else "",
			"target_ids": parts[3].split(",", false) if parts.size() > 3 else PackedStringArray()})
	out.sort_custom(func(a, b): return a.world_version < b.world_version)
	return out


func progress() -> Dictionary:
	var orbs := collected()
	return {"collected": orbs, "count": orbs.size(), "required": ORB_IDS.size(),
		"achieved": achieved(), "acquisitions": acquisition_log()}


## Records the end of the sanctuary opening as one player action.
func complete_opening() -> Dictionary:
	if not active() or opening_done():
		return {"ok": false, "error": "NOT_APPLICABLE"}
	var token := await _begin_when_free("opening_completed", [WorldRegistry.home_region_id()])
	if token == 0:
		return {"ok": false, "error": "TRANSACTION_SLOT_UNAVAILABLE"}
	WorldRegistry.world_flags[OPENING_FLAG] = true
	return WorldRegistry.commit_action(token, "玩家听完圣殿之声的开场：集齐火、水、风、土四颗宝珠即可拯救世界")


func _record_orbs(token: int) -> void:
	if not active():
		return
	var inv: Dictionary = WorldRegistry._capture_player().get("inventory", {})
	var p: Dictionary = WorldRegistry.pending
	for orb in ORB_IDS:
		if int(inv.get(orb, 0)) <= 0 or WorldRegistry.world_flags.has(ORB_FLAG_PREFIX + orb):
			continue
		WorldRegistry.world_flags[ORB_FLAG_PREFIX + orb] = "v%d:obs_%06d:%s:%s" % [
			WorldRegistry.world_version + 1, WorldRegistry.observation_seq + 1,
			p.get("action_type", ""), ",".join(PackedStringArray(p.get("target_ids", [])))]
		WorldRegistry.add_refs(token, [orb])
		var count := ORB_IDS.filter(func(o): return int(inv.get(o, 0)) > 0).size()
		WorldRegistry.add_note(token, "获得%s（宝珠 %d/%d）" % [WorldCatalog.ITEMS[orb].name, count, ORB_IDS.size()])


func _on_committed(_version: int) -> void:
	if not active():
		return
	var count := collected().size()
	if count != _last_count:
		_last_count = count
		progress_changed.emit(count)
	if count == ORB_IDS.size() and not achieved() and not _victory_scheduled:
		_victory_scheduled = true
		_complete_goal.call_deferred()


func _complete_goal() -> void:
	var token := await _begin_when_free("goal_completed", collected())
	if token == 0 or collected().size() != ORB_IDS.size() or achieved():
		WorldRegistry.cancel_action(token)
		_victory_scheduled = false
		return
	WorldRegistry.world_flags[VICTORY_FLAG] = "v%d" % (WorldRegistry.world_version + 1)
	var result := WorldRegistry.commit_action(token, "四颗宝珠齐聚，世界得救")
	victory_result = {
		"achieved": true, "world_version": result.get("world_version", WorldRegistry.world_version),
		"observation_id": result.get("observation_id", ""),
		"state_hash": WorldRegistry.last_committed.get("state_hash", ""),
		"acquisitions": acquisition_log(),
		"play_time_s": snappedf(play_time_s, 0.01),
		"content_updates": WorldRegistry.content_updates.size(),
		"generated_regions": WorldRegistry.content_definitions.get("regions", {}).keys().filter(
			func(r): return WorldRegistry.catalog.region_spec(r).is_empty()).size(),
	}
	victory.emit(victory_result)
	_show_victory_screen()


func _show_victory_screen() -> void:
	for i in SLOT_WAIT_FRAMES:
		if ContentRuntime.session.is_empty() and not SceneManager.is_transitioning and not _balloon_open():
			break
		await get_tree().process_frame
	if achieved():
		SceneManager.change_scene(VICTORY_SCENE)


func _balloon_open() -> bool:
	var scene := get_tree().current_scene
	if scene == null:
		return false
	for child in scene.get_children():
		if child.scene_file_path == BALLOON_SCENE and not child.is_queued_for_deletion():
			return true
	return false


## Waits for the single transaction slot instead of dropping the action.
func _begin_when_free(action_type: String, targets: Array) -> int:
	for i in SLOT_WAIT_FRAMES:
		if not WorldRegistry.has_pending():
			var token := WorldRegistry.begin_action(action_type, targets, WorldRegistry.current_region_id)
			if token != 0:
				return token
		await get_tree().process_frame
	WorldRegistry._diag("GOAL_ACTION_DEFERRED_TIMEOUT", action_type)
	return 0


func _on_reset(_generation: int) -> void:
	victory_result = {}
	_victory_scheduled = false
	_last_count = 0
	play_time_s = 0.0
	progress_changed.emit(0)
