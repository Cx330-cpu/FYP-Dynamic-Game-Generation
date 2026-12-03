extends Node

# Shared driver for the IMP-401 runtime probes. Each probe runs as the main
# scene of a disposable, imported copy of the project (fyp/tests/imp401/run_imp401.py).
# A second root child owns the run so the upstream SceneManager can replace the
# main scene. Gameplay is driven through the shipped SceneManager, PlayerSpawn,
# LevelExit and interaction signals, so every transaction comes from the hooks.

const MENU = "res://Scenes/main_menu.tscn"
const PROLOGUE = "res://Scenes/Levels/prologue_start.tscn"
const FIRE = "res://Scenes/Levels/Level1-Fireorb.tscn"
const WATER = "res://Scenes/Levels/Level2-Waterorb.tscn"
const BALLOON = "res://Scenes/UI/Dialogue/balloon.tscn"

var persistent_worker := false
var args := {}
var notes: Array = []


func _ready() -> void:
	if persistent_worker:
		_start.call_deferred()
	else:
		var worker = Node.new()
		worker.set_script(get_script())
		worker.name = "IMP401Probe"
		worker.persistent_worker = true
		get_tree().root.add_child.call_deferred(worker)


func _start() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.find("=") > 0:
			args[a.substr(2, a.find("=") - 2)] = a.substr(a.find("=") + 1)
	await ticks(3)
	seed(4017)
	var report: Dictionary = await run()
	report["notes"] = notes
	report["godot_version"] = Engine.get_version_info().string
	var probe_name: String = args.get("name", "probe")
	var err := WorldRegistry.save_json(str(args.get("out", "user://")).path_join(probe_name + "_raw.json"), report)
	print("IMP401_SAVE %s %d" % [probe_name, err])
	print("FYP_IMP401_DONE")
	get_tree().quit(0)


## Overridden by each probe; returns the JSON report.
func run() -> Dictionary:
	return {}


func ticks(count: int) -> void:
	for i in count:
		await get_tree().process_frame


func scene_is(path: String) -> bool:
	var scene = get_tree().current_scene
	return scene != null and scene.scene_file_path == path and not SceneManager.is_transitioning


func wait_scene(path: String) -> bool:
	for i in 600:
		if scene_is(path) and is_instance_valid(Globals.player) and Globals.player.is_inside_tree() and not WorldRegistry.has_pending():
			await ticks(2)
			return true
		await get_tree().process_frame
	return false


func wait_menu() -> bool:
	for i in 600:
		if scene_is(MENU):
			await ticks(2)
			return true
		await get_tree().process_frame
	return false


func start_from_menu() -> bool:
	SceneManager.change_scene(MENU)
	if not await wait_menu():
		note("main menu did not load")
		return false
	get_tree().current_scene.play.pressed.emit()
	return await wait_scene(PROLOGUE)


func node(path: String) -> Node:
	return get_tree().current_scene.get_node_or_null(path)


func place_player(at: Vector2) -> void:
	Globals.player.velocity = Vector2.ZERO
	Globals.player.knockback_velocity = Vector2.ZERO
	Globals.player.global_position = at


func exit_to(path: String) -> bool:
	place_player(node("LevelExit/CollisionShape2D").global_position)
	return await wait_scene(path)


func finish_balloons() -> void:
	for child in get_tree().current_scene.get_children():
		if child.scene_file_path == BALLOON and not child.is_queued_for_deletion():
			for i in 700:
				if not is_instance_valid(child) or child.is_queued_for_deletion():
					break
				if child.dialogue_label.is_typing:
					child.dialogue_label.skip_typing()
				elif child.is_waiting_for_input:
					var event := InputEventAction.new()
					event.action = "dialogue_next"
					event.pressed = true
					child._on_balloon_gui_input(event)
				await get_tree().process_frame
	await ticks(2)


func note(msg: String) -> void:
	notes.append(msg)
	print("IMP401_NOTE ", msg)


func last_obs() -> Dictionary:
	return WorldRegistry.observations[-1] if WorldRegistry.observations.size() > 0 else {}


func inventory_values() -> Array:
	var inv = Globals.inventory
	return [inv.keys, inv.coins, inv.sword, inv.bow, inv.bomb, inv.boss_key, inv.fire_orb, inv.water_orb, inv.wind_orb, inv.earth_orb]


func step(steps: Array, label: String, expect: String) -> Dictionary:
	var o := last_obs()
	var entry := {"label": label, "expect": expect, "world_version": WorldRegistry.world_version,
		"observation_count": WorldRegistry.observations.size(), "state_hash": WorldRegistry.last_committed.get("state_hash", ""),
		"last_observation_id": o.get("observation", {}).get("observation_id", "")}
	steps.append(entry)
	return entry


func check(results: Array, id: String, description: String, actual: Variant, ok: bool) -> void:
	results.append({"id": id, "description": description, "actual": actual, "status": "PASS" if ok else "FAIL"})


func signal_connection_counts() -> Dictionary:
	return {
		"Globals.inventory_changed": Globals.inventory_changed.get_connections().size(),
		"Globals.player_changed": Globals.player_changed.get_connections().size(),
		"WorldRegistry.committed": WorldRegistry.committed.get_connections().size(),
		"SceneManager.scene_loaded": SceneManager.scene_loaded.get_connections().size(),
		"DialogueManager.dialogue_ended": DialogueManager.dialogue_ended.get_connections().size(),
	}
